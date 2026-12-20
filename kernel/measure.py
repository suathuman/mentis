"""Ölçüm kaydı. EŞİK kapılarında sayı uydurulmaz: önce ölçüm kaydedilir, eşiği kullanıcı sonra yazar (ADR-044)."""
from __future__ import annotations

import json
import sqlite3

from kernel.clock import Clock
from kernel.ids import new_id
from kernel.storage import tx


def record(conn: sqlite3.Connection, clock: Clock, *, gate: str, metric: str, value: float, sample_size: int,
           dataset_sha256: str, detail: dict | None = None) -> str:
    mid = new_id("MSR")
    with tx(conn):
        conn.execute("INSERT INTO measurements VALUES (?,?,?,?,?,?,?,?)",
                     (mid, gate, metric, float(value), int(sample_size), dataset_sha256, json.dumps(detail or {}, ensure_ascii=False), clock.now_ms()))
    return mid


def latest(conn: sqlite3.Connection, gate: str, metric: str) -> dict | None:
    r = conn.execute("SELECT * FROM measurements WHERE gate=? AND metric=? ORDER BY measured_ms DESC, rowid DESC LIMIT 1", (gate, metric)).fetchone()
    return dict(r) if r else None
