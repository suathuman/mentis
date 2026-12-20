"""Guardian'ın kanonik kayıtları: izinler, görev etkileri, araç manifestleri, cihazlar, görülen hedefler.

İzin YAZMA yalnızca `UserAuthority` ile mümkündür; bu nesneyi yalnızca doğrulanmış bir R4 onayı
(guardian.control) ya da ilk kurulum üretir. İşçi yüzeyinde bu modüle yazan hiçbir yöntem yoktur.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass

from kernel import contracts as C
from kernel.clock import Clock
from kernel.guardian import audit
from kernel.storage import tx

_AUTH_TOKEN = object()


class NotAuthorized(Exception):
    pass


@dataclass(frozen=True)
class UserAuthority:
    """Kullanıcı kimliğiyle verilmiş yazma yetkisi. `ref` onay kimliği ya da 'init'tir."""
    ref: str
    _token: object = None

    def check(self) -> None:
        if self._token is not _AUTH_TOKEN:
            raise NotAuthorized("Guardian kaydı yalnızca kullanıcı kimliğiyle yazılır")


def _authority(ref: str) -> UserAuthority:
    """Yalnızca guardian.control (doğrulanmış onay) ve guardian.bootstrap (ilk kurulum) çağırır."""
    return UserAuthority(ref, _AUTH_TOKEN)


# ---- izinler ----
def grant_permission(conn: sqlite3.Connection, clock: Clock, record: dict, authority: UserAuthority) -> None:
    if not isinstance(authority, UserAuthority):
        raise NotAuthorized("Guardian kaydı yalnızca kullanıcı kimliğiyle yazılır")
    authority.check()
    C.validate("permission", record)
    if record["schema_version"] != C.current_version("permission"):
        raise C.ContractError("izin güncel şema sürümünde verilmelidir")
    with tx(conn):
        conn.execute("INSERT INTO permissions (permission_id, version, schema_version, record_json, granted_ms, granted_by) "
                     "VALUES (?,?,?,?,?,?)", (record["permission_id"], record["version"], record["schema_version"],
                                              json.dumps(record, ensure_ascii=False), clock.now_ms(), authority.ref))
        conn.execute("UPDATE permissions SET revoked_ms=?, revoked_reason='yeni sürüm' WHERE permission_id=? AND version<? "
                     "AND revoked_ms IS NULL", (clock.now_ms(), record["permission_id"], record["version"]))
        audit.append(conn, clock, actor="user", kind="permission.grant", subject=record["permission_id"],
                     decision="RECORDED", reason="izin verildi", detail={"version": record["version"], "by": authority.ref})


def revoke_permission(conn: sqlite3.Connection, clock: Clock, permission_id: str, *, actor: str, reason: str) -> int:
    """İptal yetki daraltır; onay istemez, denetim kaydına düşer."""
    with tx(conn):
        cur = conn.execute("UPDATE permissions SET revoked_ms=?, revoked_reason=? WHERE permission_id=? AND revoked_ms IS NULL",
                           (clock.now_ms(), reason, permission_id))
        audit.append(conn, clock, actor=actor, kind="permission.revoke", subject=permission_id, decision="RECORDED",
                     reason=reason, detail={"rows": cur.rowcount})
        return cur.rowcount


def active_permissions(conn: sqlite3.Connection) -> list[dict]:
    """İptal edilmemiş izinler, güncel şemaya yükseltilmiş. Okunamayan kayıt açık hatadır (fail closed)."""
    return [C.read_record("permission", json.loads(r["record_json"]))
            for r in conn.execute("SELECT record_json FROM permissions WHERE revoked_ms IS NULL ORDER BY permission_id, version")]


def permission_usage(conn: sqlite3.Connection, now_ms: int) -> dict[str, dict]:
    out: dict[str, dict] = {}
    day_ago = now_ms - 86_400_000
    month_ago = now_ms - 30 * 86_400_000       # tutar sınırı 30 günlük kayan penceredir (ADR-084): süresiz izin ilk tavanda sonsuza dek durmasın
    q = ("SELECT permission_id, "
         "SUM(CASE WHEN authorized_ms>=? THEN 1 ELSE 0 END) AS calls, "
         "SUM(CASE WHEN authorized_ms>=? AND (outcome='SUCCEEDED' OR state IN ('AUTHORIZED','RESERVED','DISPATCHED','UNKNOWN')) THEN cost_rappen ELSE 0 END) AS cost, "
         "SUM(CASE WHEN state IN ('AUTHORIZED','RESERVED','DISPATCHED','UNKNOWN') THEN 1 ELSE 0 END) AS flight "
         "FROM actions WHERE permission_id IS NOT NULL AND authorized_ms IS NOT NULL GROUP BY permission_id")
    for r in conn.execute(q, (day_ago, month_ago)):
        out[r["permission_id"]] = {"calls_today": r["calls"] or 0, "cost_rappen": r["cost"] or 0, "in_flight": r["flight"] or 0}
    # Model çağrıları ayrı tabloda tutulur; izin sınırları (günlük çağrı, toplam tutar, eşzamanlılık) onlar için de sayılır.
    # (12.11.2026'ya kadar sayılmıyordu: model izinlerindeki sınırlar fiilen uygulanmıyordu.)
    mq = ("SELECT permission_id, "
          # Günlük çağrı sınırı YAPILAN çağrıları sayar (ADR-111): gönderilemeyen (FAILED) ve sağlayıcının işlemediği KESİN olan çağrı (hesap limiti reddi,
          # yerel disk hatası) sayılmaz. Sonucu belirsiz çağrı (ör. yeniden başlatmada yanıtı kaybolan) işlenmiş olabilir: sayılır.
          "SUM(CASE WHEN created_ms>=? AND (state IN ('AUTHORIZED','DISPATCHED','SUCCEEDED') OR (state='UNKNOWN' AND COALESCE(last_reason,'') NOT LIKE '%hit your%limit%' "
          "AND COALESCE(last_reason,'') NOT LIKE '%No space left on device%')) THEN 1 ELSE 0 END) AS calls, "
          "SUM(CASE WHEN created_ms<? THEN 0 WHEN state IN ('SUCCEEDED','UNKNOWN') THEN COALESCE(actual_cost_rappen, est_cost_rappen, 0) "
          "         WHEN state IN ('AUTHORIZED','DISPATCHED') THEN COALESCE(est_cost_rappen, 0) ELSE 0 END) AS cost, "
          "SUM(CASE WHEN state IN ('AUTHORIZED','DISPATCHED') THEN 1 ELSE 0 END) AS flight "
          "FROM model_calls WHERE permission_id IS NOT NULL GROUP BY permission_id")
    try:
        rows = conn.execute(mq, (day_ago, month_ago)).fetchall()
    except sqlite3.OperationalError:                          # model_calls tablosu olmayan eski şema
        rows = []
    for r in rows:
        u = out.setdefault(r["permission_id"], {"calls_today": 0, "cost_rappen": 0, "in_flight": 0})
        u["calls_today"] += r["calls"] or 0
        u["cost_rappen"] += r["cost"] or 0
        u["in_flight"] += r["flight"] or 0
    return out


# ---- görev etkileri ----
def grant_task_effects(conn: sqlite3.Connection, clock: Clock, task: dict) -> set[str]:
    """Görev oluşturulurken bir kez yazılır. Alt görev yalnızca üst görevin etkilerinin alt kümesini alır."""
    want = set(task["requested_effects"])
    if task["parent_task_id"]:
        parent = task_effects(conn, task["parent_task_id"]) or set()
        dropped = want - parent
        want &= parent
    else:
        dropped = set()
    with tx(conn):
        conn.execute("INSERT INTO task_grants (task_id, effects_json, granted_ms) VALUES (?,?,?)",
                     (task["task_id"], json.dumps(sorted(want)), clock.now_ms()))
        audit.append(conn, clock, actor="guardian", kind="task.effects", subject=task["task_id"],
                     decision="RECORDED" if not dropped else "NARROWED",
                     reason="görev etkileri kaydedildi" if not dropped else "üst görevde olmayan etkiler verilmedi",
                     detail={"granted": sorted(want), "dropped": sorted(dropped)})
    return want


def task_effects(conn: sqlite3.Connection, task_id: str) -> set[str] | None:
    r = conn.execute("SELECT effects_json FROM task_grants WHERE task_id=?", (task_id,)).fetchone()
    return set(json.loads(r["effects_json"])) if r else None


# ---- araç manifestleri ----
def register_manifest(conn: sqlite3.Connection, clock: Clock, record: dict, authority: UserAuthority) -> None:
    authority.check()
    C.validate("tool_manifest", record)
    with tx(conn):
        conn.execute("INSERT INTO tool_manifests (tool_id, version, schema_version, record_json, registered_ms, registered_by) "
                     "VALUES (?,?,?,?,?,?)", (record["tool_id"], record["version"], record["schema_version"],
                                              json.dumps(record, ensure_ascii=False), clock.now_ms(), authority.ref))
        audit.append(conn, clock, actor="user", kind="tool.register", subject=record["tool_id"], decision="RECORDED",
                     reason="araç manifesti kaydedildi", detail={"version": record["version"], "by": authority.ref})


def manifest(conn: sqlite3.Connection, tool_id: str) -> dict | None:
    r = conn.execute("SELECT record_json FROM tool_manifests WHERE tool_id=? ORDER BY version DESC LIMIT 1", (tool_id,)).fetchone()
    return C.read_record("tool_manifest", json.loads(r["record_json"])) if r else None


def manifest_cost_rappen(m: dict) -> int | None:
    est = m["cost_model"]["estimate_chf"]
    return None if isinstance(est, str) else round(est * 100)


def target_seen(conn: sqlite3.Connection, tool_id: str, target_ref: str | None) -> bool:
    if target_ref is None:
        return True
    return conn.execute("SELECT 1 FROM seen_targets WHERE tool_id=? AND target_ref=?", (tool_id, target_ref)).fetchone() is not None


def mark_target_seen(conn: sqlite3.Connection, clock: Clock, tool_id: str, target_ref: str | None, action_id: str) -> None:
    if target_ref is not None:
        conn.execute("INSERT OR IGNORE INTO seen_targets VALUES (?,?,?,?)", (tool_id, target_ref, action_id, clock.now_ms()))


# ---- cihazlar ----
def enroll_device(conn: sqlite3.Connection, clock: Clock, *, device_id: str, kind: str, public_key_pem: str,
                  presence_bound: bool, authority: UserAuthority, identity: str = "USER") -> None:
    authority.check()
    with tx(conn):
        if identity not in ("USER", "ENTITY_OFFICER"):
            raise NotAuthorized(f"bilinmeyen kimlik: {identity}")
        conn.execute("INSERT INTO devices (device_id, kind, public_key_pem, presence_bound, enrolled_ms, enrolled_by, identity) "
                     "VALUES (?,?,?,?,?,?,?)", (device_id, kind, public_key_pem, int(presence_bound), clock.now_ms(), authority.ref, identity))
        audit.append(conn, clock, actor="user", kind="device.enroll", subject=device_id, decision="RECORDED",
                     reason="onay cihazı kaydedildi", detail={"kind": kind, "presence_bound": presence_bound, "by": authority.ref})


def device(conn: sqlite3.Connection, device_id: str) -> dict | None:
    r = conn.execute("SELECT * FROM devices WHERE device_id=?", (device_id,)).fetchone()
    return dict(r) if r else None
