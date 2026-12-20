"""Durdurma (G34). Durdurma bir veritabanı kaydıdır, sinyal değildir: kontrol süreci yanıt vermese de yazılır.
Durdurma komutu hiçbir işe yeni yetki vermez; yalnızca yeni eylemin başlamasını engeller."""
from __future__ import annotations

import sqlite3

from kernel.clock import Clock
from kernel.guardian import audit
from kernel.storage import tx

LEVELS = ("GLOBAL", "TASK", "AGENT", "PROJECT", "TOOL")


def stop(conn: sqlite3.Connection, clock: Clock, level: str, target: str = "*", *, actor: str, reason: str = "") -> int:
    if level not in LEVELS:
        raise ValueError(f"bilinmeyen durdurma düzeyi: {level}")
    if level == "GLOBAL":
        target = "*"
    with tx(conn):
        cur = conn.execute("INSERT INTO stops (level, target, reason, actor, created_ms) VALUES (?,?,?,?,?)",
                           (level, target, reason or "kullanıcı durdurdu", actor, clock.now_ms()))
        audit.append(conn, clock, actor=actor, kind="stop", subject=f"{level}:{target}", decision="RECORDED",
                     reason=reason or "kullanıcı durdurdu", detail={"stop_id": cur.lastrowid})
        _event(conn, clock, "system.stopped", cur.lastrowid)
        return cur.lastrowid


def resume(conn: sqlite3.Connection, clock: Clock, level: str, target: str = "*", *, actor: str) -> int:
    if level == "GLOBAL":
        target = "*"
    with tx(conn):
        cur = conn.execute("UPDATE stops SET lifted_ms=?, lifted_by=? WHERE level=? AND target=? AND lifted_ms IS NULL",
                           (clock.now_ms(), actor, level, target))
        audit.append(conn, clock, actor=actor, kind="resume", subject=f"{level}:{target}", decision="RECORDED",
                     reason="durdurma kaldırıldı; bekleyen eylemler baştan doğrulanacak", detail={"rows": cur.rowcount})
        if cur.rowcount:
            _event(conn, clock, "system.resumed", conn.execute("SELECT MAX(stop_id) FROM stops").fetchone()[0])
        return cur.rowcount


def _event(conn: sqlite3.Connection, clock: Clock, type_: str, stop_id: int) -> None:
    from kernel.pulse import events  # geç içe aktarma: pulse bu modülü kullanır
    n = conn.execute("SELECT COUNT(*) FROM events WHERE type=? AND json_extract(record_json,'$.subject_entity.id')=?", (type_, f"STOP-{stop_id}")).fetchone()[0]
    events.emit(conn, clock, type=type_, producer="guardian", subject_type="stop", subject_id=f"STOP-{stop_id}", aggregate_version=n + 1,
                correlation_id=f"STOP-{stop_id}", refs={"domain": "SYSTEM"})


def blocking(conn: sqlite3.Connection, *, task_id: str | None = None, agent_id: str | None = None,
             project_id: str | None = None, tool: str | None = None) -> str | None:
    """Bu iş için geçerli bir durdurma varsa onu ("DÜZEY:hedef") döner."""
    for level, target in (("GLOBAL", "*"), ("TASK", task_id), ("AGENT", agent_id), ("PROJECT", project_id), ("TOOL", tool)):
        if target is None:
            continue
        if conn.execute("SELECT 1 FROM stops WHERE level=? AND target=? AND lifted_ms IS NULL", (level, target)).fetchone():
            return f"{level}:{target}"
    if tool:                                                  # sağlayıcı karantinası: "provider." öneki
        prov = tool.split(".")[0] + ".*"
        if conn.execute("SELECT 1 FROM stops WHERE level='TOOL' AND target=? AND lifted_ms IS NULL", (prov,)).fetchone():
            return f"TOOL:{prov}"
    return None


def active(conn: sqlite3.Connection) -> list[dict]:
    return [dict(r) for r in conn.execute("SELECT * FROM stops WHERE lifted_ms IS NULL ORDER BY stop_id")]
