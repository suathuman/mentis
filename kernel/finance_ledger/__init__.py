"""Finance Ledger (ADR-042): gerçekleşen giderin sahibi. Faz 1'de yalnızca gider kaydı; yalnızca eklenir."""
from __future__ import annotations

import sqlite3

from kernel.clock import Clock
from kernel.ids import new_id


def record_expense(conn: sqlite3.Connection, clock: Clock, *, period: str, path: str, amount_rappen: int,
                   reservation_id: str, action_id: str | None, description: str) -> str:
    """Rezervasyon başına tek kayıt (UNIQUE): aynı gider iki kez yazılamaz."""
    eid = new_id("LED")
    conn.execute("INSERT INTO ledger_entries VALUES (?,?,?,?,?,?,?,?)",
                 (eid, clock.iso(), period, path, amount_rappen, reservation_id, action_id, description))
    return eid


def spent(conn: sqlite3.Connection, period: str, path_prefix: str = "system") -> int:
    r = conn.execute("SELECT COALESCE(SUM(amount_rappen),0) FROM ledger_entries WHERE period=? AND (path=? OR substr(path,1,?)=?)",
                     (period, path_prefix, len(path_prefix) + 1, path_prefix + "/")).fetchone()
    return r[0]
