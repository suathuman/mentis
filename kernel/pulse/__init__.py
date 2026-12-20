"""Pulse / Task Authority (G02): görev deposu, durum makinesi, lease + fencing token, checkpoint.

İzinli geçişler çalışma anında contracts/state_machines.yaml'dan okunur; burada kopyası yoktur.
Her geçiş state_version koşullu güncellemedir, sürümü bir artırır ve aynı işlemde bir olay yazar.
"""
from __future__ import annotations

import hmac
import json
import re
import secrets
import sqlite3

from kernel import allocation
from kernel import contracts as C
from kernel.clock import Clock
from kernel.crashpoints import crashpoint
from kernel.guardian import audit, registry, stop
from kernel.pulse import events
from kernel.storage import record_always, tx

PRIORITY = (("TASK-OZ-", 0), ("TASK-GIRISIM-", 0), ("TASK-UYGULA-", 0), ("TASK-YAP-", 0), ("TASK-STRATEJI-", 0), ("TASK-KASIF-", 0), ("TASK-HAZIRLIK-", 0), ("TASK-TALEP-", 0), ("TASK-TALEPKART-", 1), ("TASK-SINAV-", 0), ("TASK-OTONOMI-", 0), ("TASK-CALISMA-", 1), ("TASK-BECERI-", 1))


VEN_REF = re.compile(r"\bVEN-[A-Z0-9][A-Z0-9-]*")


def _priority(task_id: str, conn: sqlite3.Connection | None = None) -> int:
    """Kıt kotada sıra (ADR-116): düşünme ve karar işleri (öz değerlendirme, girişim, rapor sonrası, kullanıcı emri) önce; büyük sentez notlardan önce;
    toplu öğrenme ve ölçüm en son. Önceliği yalnız sıralar; yetki ya da kota doğurmaz."""
    if task_id.startswith("TASK-CALISMA-") and "-2-" in task_id:
        return 0
    if conn is not None and task_id.startswith("TASK-OGRENME-S-"):
        return _validation_priority(conn, task_id)
    return next((v for pre, v in PRIORITY if task_id.startswith(pre)), 2)


def _validation_priority(conn: sqlite3.Connection, task_id: str) -> int:
    """Ticari doğrulama sırası (ADR-138; kullanıcı 15.11.2026): sistemin ticari soruları genel öğrenme ve ölçüm sorularından önce gelir (1).
    Gerekçesi durdurulmuş bir girişime dayanan soru en sona iner (3): reddedilmiş fikre kota harcanmaz. Hiçbir soru silinmez, yalnız sıralanır."""
    iid = "OGR-" + task_id.split("TASK-OGRENME-", 1)[1].split("-R")[0]
    try:
        r = conn.execute("SELECT why FROM learning_items WHERE item_id=?", (iid,)).fetchone()
        for ven in set(VEN_REF.findall((r[0] if r else "") or "")):
            s = conn.execute("SELECT stage FROM ventures WHERE venture_id=? ORDER BY version DESC LIMIT 1", (ven,)).fetchone()
            if s is not None and s[0] == "DURDURULDU":
                return 3
    except sqlite3.OperationalError:                       # tablo yoksa (eski kurulum/test) olağan sıraya düşer
        return 2
    return 1



MAX_IDLE_RECOVERIES = 5      # art arda bu kadar ilerlemesiz lease dolması: görev FAILED (çökme döngüsü), kuyruk serbest kalır

class PulseError(Exception):
    code = "pulse_error"


class IllegalTransition(PulseError):
    code = "illegal_transition"


class StaleVersion(PulseError):
    code = "stale_version"


class FencingRejected(PulseError):
    code = "fencing_rejected"


class GoalRejected(PulseError):
    """Görev kayıtlı, etkin ve aynı alandaki bir hedefe bağlı değil."""


class NotFound(PulseError):
    code = "not_found"


class EvidenceMissing(PulseError):
    code = "evidence_missing"


class UnknownOutcomePending(PulseError):
    code = "unknown_outcome_pending"


LEASED_STATES = ("RUNNING",)


class Pulse:
    def __init__(self, conn: sqlite3.Connection, clock: Clock, lease_ttl_ms: int = 15_000):
        self.conn, self.clock, self.lease_ttl_ms = conn, clock, lease_ttl_ms
        self._idle: dict[str, tuple[int, int]] = {}             # görev → (son kurtarmadaki checkpoint sırası, ilerlemesiz art arda kurtarma)

    # ---- okuma ----
    def _row(self, task_id: str) -> sqlite3.Row:
        r = self.conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        if r is None:
            raise NotFound(task_id)
        return r

    def get_task(self, task_id: str) -> dict:
        """Sözleşme kaydı (güncel sürüme yükseltilmiş); state/state_version yetkili sütunlardan."""
        r = self._row(task_id)
        rec = json.loads(r["record_json"])
        rec["state"], rec["state_version"] = r["state"], r["state_version"]
        return C.read_record("task", rec)

    def runtime(self, task_id: str) -> dict:
        r = self._row(task_id)
        return {k: r[k] for k in ("task_id", "state", "state_version", "agent_id", "lease_owner", "lease_expires_ms",
                                  "fencing_token", "checkpoint_seq")} | {
            "checkpoint": json.loads(r["checkpoint_json"]) if r["checkpoint_json"] else None,
            "lease_valid": bool(r["lease_owner"]) and r["lease_expires_ms"] > self.clock.now_ms()}

    # ---- oluşturma ----
    def create_task(self, record: dict, *, agent_id: str, actor: str) -> dict:
        m = C.state_machines()["task"]
        rec = dict(record)
        rec["state"], rec["state_version"] = m["initial"], 1
        C.validate("task", rec)
        now = self.clock.now_ms()
        with tx(self.conn):
            if rec["parent_task_id"]:
                self._row(rec["parent_task_id"])
            g = self.conn.execute("SELECT record_json FROM goals WHERE goal_id=?", (rec["goal_id"],)).fetchone()
            g = json.loads(g["record_json"]) if g else None
            why = (f"hedef kayıtlı değil: {rec['goal_id']}" if g is None else f"hedef etkin değil: {rec['goal_id']} ({g['status']})" if g["status"] != "ACTIVE"
                   else f"görev alanı {rec['owner_domain']} hedefin alanıyla ({g['domain']}) uyuşmuyor" if g["domain"] != rec["owner_domain"] else None)
            if why:                                                  # §4.1, CLAUDE.md madde 1: her görev kayıtlı bir kullanıcı hedefine bağlıdır
                self._deny(actor, "task.create", rec["task_id"], why, {"goal_id": rec["goal_id"], "owner_domain": rec["owner_domain"]})
                raise GoalRejected(why)
            self.conn.execute(
                "INSERT INTO tasks (task_id, schema_version, record_json, state, state_version, parent_task_id, goal_id,"
                " project_id, agent_id, created_ms, updated_ms) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (rec["task_id"], rec["schema_version"], json.dumps(rec, ensure_ascii=False), rec["state"], 1,
                 rec["parent_task_id"], rec["goal_id"], rec["project_id"], agent_id, now, now))
            self._emit(rec["task_id"], rec, "created", 1)
            registry.grant_task_effects(self.conn, self.clock, rec)
            if rec["parent_task_id"]:
                self.conn.execute("UPDATE tasks SET taint_class=(SELECT taint_class FROM tasks WHERE task_id=?) WHERE task_id=?",
                                  (rec["parent_task_id"], rec["task_id"]))
            audit.append(self.conn, self.clock, actor=actor, kind="task.create", subject=rec["task_id"],
                         decision="RECORDED", reason="görev oluşturuldu", detail={"agent_id": agent_id})
        return rec

    def _emit(self, task_id: str, rec: dict, what: str, version: int) -> None:
        events.emit(self.conn, self.clock, type=f"task.{what}", producer="pulse", subject_type="task",
                    subject_id=task_id, aggregate_version=version, correlation_id=task_id,
                    refs={"domain": rec["owner_domain"], "project_id": rec["project_id"], "goal_id": rec["goal_id"],
                          "task_id": task_id, "action_id": None})

    def _deny(self, actor: str, kind: str, subject: str, reason: str, detail: dict) -> None:
        """Red kaydı: reddedilen iş geri alınsa bile kalıcıdır."""
        clock = self.clock
        record_always(self.conn, lambda c: audit.append(c, clock, actor=actor, kind=kind, subject=subject,
                                                        decision="DENY", reason=reason, detail=detail))

    # ---- lease + fencing ----
    def _check_token(self, r: sqlite3.Row, worker_id: str | None, token: int | None) -> None:
        if token is None or worker_id is None:
            raise FencingRejected("fencing token gerekli")
        if r["fencing_token"] != token or r["lease_owner"] != worker_id:
            raise FencingRejected(f"eski fencing token ({token} ≠ {r['fencing_token']})")
        if r["lease_expires_ms"] is None or r["lease_expires_ms"] <= self.clock.now_ms():
            raise FencingRejected("lease süresi dolmuş")

    def acquire_lease(self, task_id: str, worker_id: str) -> int | None:
        """Tek koşullu UPDATE: iki işçi aynı anda isterse yalnızca biri alır. Token tekdüze artar."""
        now = self.clock.now_ms()
        with tx(self.conn):
            cur = self.conn.execute(
                "UPDATE tasks SET lease_owner=?, lease_expires_ms=?, fencing_token=fencing_token+1, updated_ms=?, lease_secret=? "
                "WHERE task_id=? AND state IN ('READY','RUNNING','RECONCILING') AND (lease_owner IS NULL OR lease_expires_ms<=?)",
                (worker_id, now + self.lease_ttl_ms, now, secrets.token_urlsafe(24), task_id, now))
            if cur.rowcount != 1:
                return None
            return self._row(task_id)["fencing_token"]

    def check_lease_secret(self, task_id: str, secret: str | None) -> None:
        """İşçi yüzeyi için: çağıran, lease alınırken üretilen sırrı bilmek zorundadır."""
        r = self._row(task_id)
        if not secret or not r["lease_secret"] or not hmac.compare_digest(str(secret), r["lease_secret"]):
            raise FencingRejected("lease sırrı geçersiz")

    def renew_lease(self, task_id: str, worker_id: str, token: int) -> int:
        """Lease'i uzatır. Geç kalan yenileme (14.11.2026, G21 aralıklı hatası): yenileme bir veritabanı yazımıdır; SQLite yazma kilidi, GC ya da
        yük yüzünden ~1 sn gecikirse 1,5 sn'lik lease dolar ve eskiden yenileme REDDEDİLİRDİ — görevi başka kimse almamışken bile. Artık sahibi ve
        fencing token'ı DEĞİŞMEMİŞ, hâlâ kiralı durumdaki görevde geç yenileme kabul edilir. Güvenlik fencing token'ındadır: görev başka bir işçiye
        geçtiyse (token +1) ya da kurtarmaya alındıysa (sahip NULL) yenileme yine reddedilir (docs/06 §6.4: 'eski worker'ın geç yazmaları reddedilir')."""
        with tx(self.conn):
            r = self._row(task_id)
            try:
                self._check_token(r, worker_id, token)
            except FencingRejected:
                if not (r["fencing_token"] == token and r["lease_owner"] == worker_id and r["state"] in LEASED_STATES):
                    raise
            exp = self.clock.now_ms() + self.lease_ttl_ms
            cur = self.conn.execute("UPDATE tasks SET lease_expires_ms=? WHERE task_id=? AND fencing_token=? AND lease_owner=? AND state IN ('RUNNING')",
                                    (exp, task_id, token, worker_id))      # koşullu: okuma ile yazma arasında devir olduysa hiçbir şey değişmez (BEGIN IMMEDIATE'e ek güvence)
            if cur.rowcount != 1:
                raise FencingRejected("lease bu arada devredildi")
            return exp

    def checkpoint(self, task_id: str, worker_id: str, token: int, data: dict) -> int:
        with tx(self.conn):
            r = self._row(task_id)
            try:
                self._check_token(r, worker_id, token)
            except FencingRejected as e:
                self._deny(f"worker:{worker_id}", "task.checkpoint", task_id, str(e), {"token": token})
                raise
            if r["state"] != "RUNNING":
                raise IllegalTransition(f"checkpoint yalnızca RUNNING durumunda ({r['state']})")
            self.conn.execute("UPDATE tasks SET checkpoint_seq=checkpoint_seq+1, checkpoint_json=?, updated_ms=? "
                              "WHERE task_id=?", (json.dumps(data, ensure_ascii=False), self.clock.now_ms(), task_id))
            crashpoint("pulse.checkpoint.before_commit")
            return r["checkpoint_seq"] + 1

    def claim_next(self, worker_id: str, agent_id: str | None = None) -> dict | None:
        """READY (ya da mutabakatı bitmiş RECONCILING) bir görevi alır: lease + →RUNNING tek işlemde."""
        with tx(self.conn):
            now = self.clock.now_ms()
            q = ("SELECT task_id FROM tasks WHERE state IN ('READY','RECONCILING') AND (lease_owner IS NULL OR lease_expires_ms<=?)"
                 + (" AND agent_id=?" if agent_id else "") + " ORDER BY created_ms, task_id")
            rows = sorted(self.conn.execute(q, (now, agent_id) if agent_id else (now,)).fetchall(), key=lambda r: _priority(r["task_id"], self.conn))   # kararlı: aynı öncelikte eskiden yeniye
            for row in rows:
                if self._claim_blocked(row["task_id"]):
                    continue
                token = self.acquire_lease(row["task_id"], worker_id)
                if token is None:
                    continue
                self.transition(row["task_id"], "RUNNING", worker_id=worker_id, token=token, actor=f"worker:{worker_id}")
                rt = self.runtime(row["task_id"])
                return {"task_id": row["task_id"], "token": token, "checkpoint": rt["checkpoint"],
                        "lease_secret": self._row(row["task_id"])["lease_secret"],
                        "lease_expires_ms": rt["lease_expires_ms"], "task": self.get_task(row["task_id"])}
        return None

    def _home(self):
        from pathlib import Path
        for row in self.conn.execute("PRAGMA database_list").fetchall():
            if row[1] == "main" and row[2]:
                return Path(row[2]).parent
        return None

    def _claim_blocked(self, task_id: str) -> bool:
        """Durdurma kapsamındaki görev alınmaz (G34); bilinmeyen dış sonucu olan görev mutabakatı bekler."""
        r = self._row(task_id)
        if stop.blocking(self.conn, task_id=task_id, agent_id=r["agent_id"], project_id=r["project_id"]):
            return True
        why = allocation.defer_reason(self.conn, json.loads(r["record_json"])["owner_domain"])
        if why:                                                # korunmuş alanın ayrılmış kapasitesi başka alana verilmez (G39)
            allocation.note_deferral(self.conn, self.clock, task_id, why)
            return True
        # MBS-011 §1 (ADR-145): makine sıkışınca MENTIS kendi yükünü azaltır; iş düşmez, bekler
        from kernel import resources as _res
        from kernel.gateways import model as _m
        rec = json.loads(r["record_json"])
        fams = _m.families((rec.get("inputs") or {}).get("plan"))
        why = _res.defer_reason(self.conn, self.clock, self._home(), task_id, rec, heavy=bool(fams), user=_m.user_command(task_id))
        if why:
            allocation.note_deferral(self.conn, self.clock, task_id, why)
            return True
        self.conn.execute("DELETE FROM deferrals WHERE task_id=?", (task_id,))
        from kernel.gateways import (
            model as _model,  # hesap limiti dolduysa Claude'a giden işler bekler; başka sağlayıcının işleri sürer (ADR-098)
        )
        if any(_model.blocked(self.conn, self.clock.now_ms(), f, user=_model.user_command(task_id), task_id=task_id) for f in _model.families((json.loads(r["record_json"]).get("inputs") or {}).get("plan"))):
            return True                                        # limit beklemesi ya da MENTIS'in günlük Claude payı (ADR-116): iş sırada bekler, düşmez
        return r["state"] == "RECONCILING" and self._has_unknown_outcome(task_id)

    # ---- geçiş ----
    def transition(self, task_id: str, to: str, *, actor: str, expected_version: int | None = None,
                   worker_id: str | None = None, token: int | None = None, system: bool = False,
                   reason: str = "") -> dict:
        m = C.state_machines()["task"]
        with tx(self.conn):
            r = self._row(task_id)
            frm = r["state"]
            try:
                if expected_version is not None and expected_version != r["state_version"]:
                    raise StaleVersion(f"state_version {r['state_version']} ≠ beklenen {expected_version}")
                if to not in m["transitions"].get(frm, []):
                    raise IllegalTransition(f"{frm} → {to} state_machines.yaml'da yok")
                # Kural: RUNNING'e yalnızca geçerli lease sahibi geçirir; RUNNING'den işçi yalnızca geçerli tokenla çıkar.
                if to in LEASED_STATES or (frm in LEASED_STATES and not system):
                    self._check_token(r, worker_id, token)
                if frm in LEASED_STATES and system and to == "RECOVERING":
                    if r["lease_owner"] and r["lease_expires_ms"] > self.clock.now_ms():
                        raise IllegalTransition("lease geçerliyken RECOVERING'e alınamaz")
                if to in ("VERIFYING", "COMPLETED") and self._has_unknown_outcome(task_id):
                    raise UnknownOutcomePending("bilinmeyen dış sonuç varken önce RECONCILING")
                if to == "COMPLETED":
                    self._require_evidence(task_id, json.loads(r["record_json"]))
            except PulseError as e:
                self._deny(actor, "task.transition", task_id, f"{e.code}: {e}", {"from": frm, "to": to})
                raise
            new_v = r["state_version"] + 1
            keep_lease = to in LEASED_STATES
            cur = self.conn.execute(
                "UPDATE tasks SET state=?, state_version=?, updated_ms=?, "
                "lease_owner=CASE WHEN ? THEN lease_owner ELSE NULL END, lease_secret=CASE WHEN ? THEN lease_secret ELSE NULL END, "
                "lease_expires_ms=CASE WHEN ? THEN lease_expires_ms ELSE NULL END "
                "WHERE task_id=? AND state_version=?",
                (to, new_v, self.clock.now_ms(), keep_lease, keep_lease, keep_lease, task_id, r["state_version"]))
            if cur.rowcount != 1:
                raise StaleVersion("eşzamanlı değişiklik")
            self._emit(task_id, json.loads(r["record_json"]), to.lower(), new_v)
            audit.append(self.conn, self.clock, actor=actor, kind="task.transition", subject=task_id,
                         decision="ALLOW", reason=reason or "izinli geçiş", detail={"from": frm, "to": to, "v": new_v})
            crashpoint("pulse.transition.before_commit")
        crashpoint("pulse.transition.after_commit")
        return {"task_id": task_id, "state": to, "state_version": new_v}

    def _has_unknown_outcome(self, task_id: str) -> bool:
        return self.conn.execute("SELECT 1 FROM actions WHERE task_id=? AND state IN ('DISPATCHED','UNKNOWN') LIMIT 1",
                                 (task_id,)).fetchone() is not None

    def _require_evidence(self, task_id: str, rec: dict) -> None:
        have = {r["kind"] for r in self.conn.execute("SELECT DISTINCT kind FROM evidence WHERE task_id=?", (task_id,))}
        missing = [k for k in rec["evidence_required"] if k not in have]
        if missing:
            raise EvidenceMissing(f"kayıtlı kanıt eksik: {missing}")

    # ---- kurtarma ----
    def _idle_recoveries(self, task_id: str) -> int:
        """Son ilerlemeden bu yana art arda kaç kez lease doldu. İlerleme = kurtarma döngüsünün kendisi dışındaki herhangi bir denetim kaydı
        (adım çıktısı, model/araç kararı, bilgi demeti…). Döngü kayıtları: lease doldu → sürdürülecek → yeniden alındı."""
        n = 0
        for r in self.conn.execute("SELECT kind, reason, detail_json FROM audit_log WHERE subject=? ORDER BY seq DESC LIMIT ?",
                                   (task_id, 3 * MAX_IDLE_RECOVERIES + 3)).fetchall():
            if r["kind"] != "task.transition":
                break
            reason = str(r["reason"] or "")
            if reason == "lease süresi doldu":
                n += 1
            elif reason == "checkpoint'ten sürdürülecek" or ('"to": "RUNNING"' in str(r["detail_json"] or "") and '"from": "READY"' in str(r["detail_json"] or "")):
                continue
            else:
                break
        return n

    def sweep(self) -> list[str]:
        """Lease'i dolmuş RUNNING görevleri RECOVERING üzerinden READY'ye döndürür (checkpoint korunur)."""
        out = []
        now = self.clock.now_ms()
        rows = self.conn.execute("SELECT task_id FROM tasks WHERE state='RUNNING' AND "
                                 "(lease_expires_ms IS NULL OR lease_expires_ms<=?)", (now,)).fetchall()
        for row in rows:
            with tx(self.conn):
                try:
                    self.transition(row["task_id"], "RECOVERING", actor="pulse:sweeper", system=True,
                                    reason="lease süresi doldu")
                    seq = self.conn.execute("SELECT checkpoint_seq FROM tasks WHERE task_id=?", (row["task_id"],)).fetchone()[0]
                    prev = self._idle.get(row["task_id"])
                    mem = prev[1] + 1 if prev and prev[0] == seq else 1          # checkpoint ilerlediyse sayaç sıfırlanır (checkpoint denetim kaydı yazmaz)
                    self._idle[row["task_id"]] = (seq, mem)
                    n = min(self._idle_recoveries(row["task_id"]), mem)       # iki kanıt da "ilerleme yok" demeli
                    if n >= MAX_IDLE_RECOVERIES and self._has_unknown_outcome(row["task_id"]):
                        self.transition(row["task_id"], "RECONCILING", actor="pulse:sweeper", system=True,   # dış sonucu belirsiz eylem varken FAILED
                                        reason=f"çökme döngüsü ({n} kez), dış sonucu belirsiz eylem var: önce mutabakat")  # yeniden denemeyi açmaz
                    elif n >= MAX_IDLE_RECOVERIES:            # çökme döngüsü: kuyruğu sonsuza dek tutmaz (20.11: TASK-KASIF 2.112 kez, 10 saat)
                        self.transition(row["task_id"], "FAILED", actor="pulse:sweeper", system=True,
                                        reason=f"çökme döngüsü: lease art arda {n} kez doldu, arada hiçbir ilerleme kaydı yok")
                    else:
                        self.transition(row["task_id"], "READY", actor="pulse:sweeper", system=True,
                                        reason="checkpoint'ten sürdürülecek")
                    out.append(row["task_id"])
                except PulseError:
                    continue
        for row in self.conn.execute("SELECT task_id, agent_id, project_id FROM tasks WHERE state='PAUSED'").fetchall():
            if not stop.blocking(self.conn, task_id=row["task_id"], agent_id=row["agent_id"], project_id=row["project_id"]):
                self.transition(row["task_id"], "READY", actor="pulse:sweeper", system=True, reason="durdurma kalktı")
        for row in self.conn.execute("SELECT task_id FROM tasks WHERE state='RECOVERING'").fetchall():
            self.transition(row["task_id"], "READY", actor="pulse:sweeper", system=True, reason="kurtarma tamamlandı")
            out.append(row["task_id"])
        return out
