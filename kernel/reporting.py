"""Rapor kademeleri (§4.2): built → functional → reliable → value_verified. "Çalışıyor" ile "değer üretti" ayrıdır.
value_verified yalnızca kullanıcının imzalı kabul kaydına dayanır; ajan ya da değerlendirici bunu yazamaz."""
from __future__ import annotations

import sqlite3


def task_level(conn: sqlite3.Connection, task_id: str) -> dict:
    t = conn.execute("SELECT state FROM tasks WHERE task_id=?", (task_id,)).fetchone()
    if t is None:
        return {"level": "none", "reason": "görev yok"}
    if t["state"] != "COMPLETED":
        return {"level": "built", "reason": f"görev {t['state']} durumunda; kanıtla tamamlanmadı"}
    a = conn.execute("SELECT * FROM acceptances WHERE task_id=?", (task_id,)).fetchone()
    if a is None:
        return {"level": "functional", "reason": "kanıtla tamamlandı; kullanıcı kabul kaydı yok"}
    return {"level": "value_verified", "reason": "kullanıcı kabul etti", "approval_id": a["approval_id"], "note": a["note"]}
