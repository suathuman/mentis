"""Kaynak tahsisi (G39, I-01, I-13): korunmuş alana ayrılan kapasite başka alana verilmez; ertelenen iş görünür."""
from __future__ import annotations

import json
import sqlite3

from kernel.clock import Clock


def _running_by_domain(conn: sqlite3.Connection) -> dict[str, int]:
    out: dict[str, int] = {}
    for r in conn.execute("SELECT record_json FROM tasks WHERE state='RUNNING'"):
        d = json.loads(r["record_json"])["owner_domain"]
        out[d] = out.get(d, 0) + 1
    return out


def defer_reason(conn: sqlite3.Connection, domain: str) -> str | None:
    """Bu alandan bir iş ŞİMDİ başlatılırsa başka bir alanın ayrılmış kapasitesi yenir mi?"""
    cap = conn.execute("SELECT value FROM meta WHERE key='capacity_total'").fetchone()
    if cap is None:
        return None                                              # tahsis tanımlı değil
    total = int(cap["value"])
    running = _running_by_domain(conn)
    if sum(running.values()) >= total:
        return f"toplam kapasite dolu ({total})"
    held_for_others = 0
    for a in conn.execute("SELECT * FROM allocations").fetchall():
        if a["domain"] != domain:
            held_for_others += max(0, a["reserved_slots"] - running.get(a["domain"], 0))
    if sum(running.values()) + 1 > total - held_for_others:
        return f"kalan kapasite korunmuş alan(lar) için ayrılmış ({held_for_others} yer)"
    return None


def note_deferral(conn: sqlite3.Connection, clock: Clock, task_id: str, reason: str) -> None:
    now = clock.now_ms()
    conn.execute("INSERT INTO deferrals (task_id, reason, first_ms, last_ms, times) VALUES (?,?,?,?,1) "
                 "ON CONFLICT(task_id) DO UPDATE SET reason=excluded.reason, last_ms=excluded.last_ms, times=times+1", (task_id, reason, now, now))


def report(conn: sqlite3.Connection, clock: Clock) -> list[dict]:
    """Ertelenen işler: neden ve ne kadar süredir."""
    now = clock.now_ms()
    return [{"task_id": r["task_id"], "domain": json.loads(r["record_json"])["owner_domain"], "reason": r["reason"],
             "waiting_ms": now - r["first_ms"], "times": r["times"]}
            for r in conn.execute("SELECT d.*, t.record_json FROM deferrals d JOIN tasks t USING (task_id) WHERE t.state='READY' ORDER BY d.first_ms")]
