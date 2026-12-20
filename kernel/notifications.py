"""Asgari bildirim (G37). Olay tüketicisidir: aynı olay = tek bildirim; kritik ve bilgi ayrı sınıflardır.
Bildirim içerik taşımaz: yalnızca kimlik ve kısa özet. Gecikme her bildirimde ölçülür."""
from __future__ import annotations

import sqlite3

from kernel.clock import Clock, parse_iso
from kernel.ids import new_id

CRITICAL = {"action.unknown": "Bir eylemin dış sonucu bilinmiyor", "system.stopped": "Durdurma kondu",
            "budget.limit_reached": "Bütçe sınırına ulaşıldı", "task.failed": "Görev başarısız oldu",
            "action.waiting_approval": "Bir eylem onayını bekliyor"}
INFO = {"task.completed": "Görev tamamlandı", "task.waiting_approval": "Görev onay bekliyor", "task.paused": "Görev duraklatıldı",
        "action.finalized": "Eylem sonuçlandı", "system.resumed": "Durdurma kaldırıldı"}


def make_consumer(clock: Clock):
    def consumer(conn: sqlite3.Connection, event: dict) -> None:
        t = event["type"]
        if t not in CRITICAL and t not in INFO:
            return
        subject = event["subject_entity"]["id"]
        occurred = parse_iso(event["occurred_at"])
        now = clock.now_ms()
        # dedupe: aynı varlığın aynı sürümdeki aynı olayı (yeniden teslim, kopya olay kaydı) tek bildirim üretir
        key = f"{t}:{subject}:{event['aggregate_version']}"
        conn.execute("INSERT OR IGNORE INTO notifications (notification_id, dedupe_key, severity, kind, subject, summary, event_occurred_ms,"
                     " created_ms, delay_ms) VALUES (?,?,?,?,?,?,?,?,?)",
                     (new_id("NTF"), key, "CRITICAL" if t in CRITICAL else "INFO", t, subject, CRITICAL.get(t) or INFO[t], occurred, now,
                      max(0, now - occurred)))
    return consumer


def pending(conn: sqlite3.Connection, severity: str | None = None) -> list[dict]:
    q = "SELECT * FROM notifications WHERE read_ms IS NULL" + (" AND severity=?" if severity else "") + " ORDER BY created_ms"
    return [dict(r) for r in conn.execute(q, (severity,) if severity else ())]


def delay_stats(conn: sqlite3.Connection) -> dict:
    rows = [r[0] for r in conn.execute("SELECT delay_ms FROM notifications WHERE severity='CRITICAL' ORDER BY delay_ms")]
    if not rows:
        return {"n": 0, "max_ms": 0, "median_ms": 0}
    return {"n": len(rows), "max_ms": rows[-1], "median_ms": rows[len(rows) // 2]}
