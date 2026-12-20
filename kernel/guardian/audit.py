"""Denetim kaydı: yalnızca eklenir, zincirleme özetlidir. Payload ve sır yazılmaz; yalnızca kimlik/özet."""
from __future__ import annotations

import hashlib
import json
import sqlite3

from kernel import contracts as C
from kernel.clock import Clock

GENESIS = "sha256:" + "0" * 64
_FIELDS = ("at", "actor", "kind", "subject", "decision", "policy_version", "reason", "detail_json", "prev_hash")


def _digest(row: dict) -> str:
    return "sha256:" + hashlib.sha256(C.canonical_bytes({k: row[k] for k in _FIELDS})).hexdigest()


def append(conn: sqlite3.Connection, clock: Clock, *, actor: str, kind: str, subject: str, decision: str,
           reason: str, policy_version: str | None = None, detail: dict | None = None) -> int:
    """Çağıranın işlemi içinde çalışır (karar ile kaydı aynı commit)."""
    prev = conn.execute("SELECT hash FROM audit_log ORDER BY seq DESC LIMIT 1").fetchone()
    row = {"at": clock.iso(), "actor": actor, "kind": kind, "subject": subject, "decision": decision,
           "policy_version": policy_version, "reason": reason,
           "detail_json": json.dumps(detail or {}, sort_keys=True, ensure_ascii=False),
           "prev_hash": prev["hash"] if prev else GENESIS}
    cur = conn.execute(
        "INSERT INTO audit_log (at,actor,kind,subject,decision,policy_version,reason,detail_json,prev_hash,hash) "
        "VALUES (:at,:actor,:kind,:subject,:decision,:policy_version,:reason,:detail_json,:prev_hash,:hash)",
        {**row, "hash": _digest(row)})
    return cur.lastrowid


def verify(conn: sqlite3.Connection) -> int:
    """Zinciri doğrular; kayıt sayısını döner. Kopukluk → ValueError."""
    prev, n = GENESIS, 0
    for r in conn.execute("SELECT * FROM audit_log ORDER BY seq"):
        d = dict(r)
        if d["prev_hash"] != prev or _digest(d) != d["hash"]:
            raise ValueError(f"denetim zinciri seq={d['seq']} noktasında kopuk")
        prev, n = d["hash"], n + 1
    return n


def entries(conn: sqlite3.Connection, **where) -> list[dict]:
    q = "SELECT * FROM audit_log"
    if where:
        q += " WHERE " + " AND ".join(f"{k}=?" for k in where)
    return [dict(r) for r in conn.execute(q + " ORDER BY seq", tuple(where.values()))]
