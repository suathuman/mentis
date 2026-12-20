"""Şifreli payload deposu. Eylem kaydında yalnızca başvuru ve özet durur; içerik veri anahtarıyla şifrelidir."""
from __future__ import annotations

import json
import sqlite3

from kernel import contracts as C
from kernel.clock import Clock
from kernel.guardian.keys import Keys
from kernel.ids import new_id

PURPOSE = "control_payloads"


def put(conn: sqlite3.Connection, clock: Clock, keys: Keys, payload: dict) -> tuple[str, str]:
    ref = new_id("PAY")
    gen, nonce, ct = keys.seal(PURPOSE, C.canonical_bytes(payload), ref)
    conn.execute("INSERT INTO payloads (ref, key_generation, nonce, ciphertext, created_ms) VALUES (?,?,?,?,?)",
                 (ref, gen, nonce, ct, clock.now_ms()))
    return ref, C.payload_hash(payload)


def get(conn: sqlite3.Connection, keys: Keys, ref: str) -> dict:
    r = conn.execute("SELECT * FROM payloads WHERE ref=?", (ref,)).fetchone()
    if r is None:
        raise KeyError(f"payload yok: {ref}")
    return json.loads(keys.open(PURPOSE, r["key_generation"], r["nonce"], r["ciphertext"], ref))
