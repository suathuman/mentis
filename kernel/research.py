"""Araştırma koşusu sınırları (G16, I-19). Sınırlar görev KAYDINDAN gelir (kullanıcı/planlayıcı yazar) ve geçitlerde
uygulanır: işçi sınırı kendisi tutmaz, aşamaz. Sayaçlar veritabanındadır; süreç ölse de sıfırlanmaz."""
from __future__ import annotations

import json
import sqlite3

from kernel.clock import Clock
from kernel.guardian import audit
from kernel.storage import tx


class LimitReached(Exception):
    code = "research_limit"


def _ensure(conn: sqlite3.Connection, clock: Clock, task_id: str) -> sqlite3.Row | None:
    r = conn.execute("SELECT * FROM research_runs WHERE task_id=?", (task_id,)).fetchone()
    if r is not None:
        return r
    t = conn.execute("SELECT record_json FROM tasks WHERE task_id=?", (task_id,)).fetchone()
    spec = (json.loads(t["record_json"])["inputs"] or {}).get("research") if t else None
    if not spec:
        return None                                             # araştırma görevi değil
    now = clock.now_ms()
    conn.execute("INSERT INTO research_runs (task_id, budget_rappen, deadline_ms, max_steps, max_no_gain_rounds, last_round_ms, state, started_ms) "
                 "VALUES (?,?,?,?,?,?,'RUNNING',?)",
                 (task_id, round(float(spec.get("budget_chf", 0)) * 100), now + int(spec["max_seconds"]) * 1000, int(spec["max_steps"]),
                  int(spec.get("max_no_gain_rounds", 2)), now, now))
    return conn.execute("SELECT * FROM research_runs WHERE task_id=?", (task_id,)).fetchone()


def _stop(conn: sqlite3.Connection, clock: Clock, task_id: str, reason: str) -> None:
    cur = conn.execute("UPDATE research_runs SET state='STOPPED', stop_reason=? WHERE task_id=? AND state='RUNNING'", (reason, task_id))
    if cur.rowcount:
        audit.append(conn, clock, actor="research", kind="research.stop", subject=task_id, decision="RECORDED", reason=reason)


def charge(conn: sqlite3.Connection, clock: Clock, task_id: str, cost_rappen: int) -> None:
    """Bir araştırma adımı (model ya da fetch çağrısı) öncesi çağrılır. Sınır dolduysa LimitReached; çağrı yapılmaz."""
    with tx(conn):
        r = _ensure(conn, clock, task_id)
        if r is None:
            return
        why = None
        if r["state"] == "STOPPED":
            why = f"araştırma durdu: {r['stop_reason']}"
        elif clock.now_ms() >= r["deadline_ms"]:
            why = "süre sınırı doldu"
        elif r["steps_used"] + 1 > r["max_steps"]:
            why = "adım/derinlik sınırı doldu"
        elif r["spent_rappen"] + cost_rappen > r["budget_rappen"]:
            why = "araştırma bütçesi doldu"
        if why:
            _stop(conn, clock, task_id, why)                    # çağıran geçit reddi kaydedip işlemi commit eder
            raise LimitReached(why)
        conn.execute("UPDATE research_runs SET steps_used=steps_used+1, spent_rappen=spent_rappen+? WHERE task_id=?", (cost_rappen, task_id))


def round_done(conn: sqlite3.Connection, clock: Clock, task_id: str) -> dict:
    """Bir araştırma turu bitti. Yeni bulgu sayısını kontrol süreci hesaplar (bu görevin o turda yazdığı yeni kayıtlar);
    ardışık kazançsız turlar durma kuralını tetikler."""
    with tx(conn):
        r = _ensure(conn, clock, task_id)
        if r is None:
            return {"state": "NONE"}
        new = conn.execute("SELECT COUNT(DISTINCT text_sha256) FROM memory_records WHERE task_id=? AND recorded_ms>=? AND text_sha256 NOT IN "
                           "(SELECT text_sha256 FROM memory_records WHERE task_id=? AND recorded_ms<?)",
                           (task_id, r["last_round_ms"], task_id, r["last_round_ms"])).fetchone()[0]
        streak = 0 if new > 0 else r["no_gain_streak"] + 1
        conn.execute("UPDATE research_runs SET rounds=rounds+1, findings=findings+?, no_gain_streak=?, last_round_ms=? WHERE task_id=?",
                     (new, streak, clock.now_ms() + 1, task_id))
        if r["state"] == "RUNNING" and streak >= r["max_no_gain_rounds"]:
            total = r["findings"] + new
            _stop(conn, clock, task_id, "yeni bilgi gelmiyor: " + ("yeterli kanıt toplandı" if total > 0 else "kanıt yetersiz"))
        return status(conn, task_id) | {"new_findings": new}


def status(conn: sqlite3.Connection, task_id: str) -> dict:
    r = conn.execute("SELECT * FROM research_runs WHERE task_id=?", (task_id,)).fetchone()
    return dict(r) if r else {"state": "NONE"}
