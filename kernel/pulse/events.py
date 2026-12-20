"""Olay outbox/inbox (G07). Olay, onu doğuran durum değişikliğiyle AYNI işlemde yazılır."""
from __future__ import annotations

import json
import sqlite3
from collections.abc import Callable

from kernel import contracts as C
from kernel.clock import Clock
from kernel.crashpoints import crashpoint
from kernel.ids import new_id
from kernel.storage import tx

Handler = Callable[[sqlite3.Connection, dict], None]


def emit(conn: sqlite3.Connection, clock: Clock, *, type: str, producer: str, subject_type: str,
         subject_id: str, aggregate_version: int, refs: dict, correlation_id: str,
         causation_id: str | None = None, classification: str = "INTERNAL") -> dict:
    """Çağıranın işlemi içinde çalışır. Şemadan geçmeyen olay yazılmaz (işlem de geri alınır)."""
    if not conn.in_transaction:
        raise RuntimeError("olay yalnızca durum değişikliğinin işlemi içinde yazılır")
    now = clock.iso()
    rec = {
        "schema_version": C.current_version("event"), "event_id": new_id("EVT"), "type": type,
        "occurred_at": now, "recorded_at": now, "producer": producer,
        "subject_entity": {"type": subject_type, "id": subject_id}, "aggregate_version": aggregate_version,
        "correlation_id": correlation_id, "causation_id": causation_id, "refs": refs,
        "classification": classification, "payload_ref": None,
        "source_provenance": {"source": producer}, "verification_status": "VERIFIED",
        "retention_policy": "OPERATIONAL_DEFAULT",
    }
    C.validate("event", rec)
    conn.execute("INSERT INTO events (event_id, schema_version, type, record_json) VALUES (?,?,?,?)",
                 (rec["event_id"], rec["schema_version"], type, json.dumps(rec, ensure_ascii=False)))
    return rec


def read_event(row: sqlite3.Row) -> dict:
    """Saklanan olayı güncel sürüme yükselterek okur (G36-S4)."""
    return C.read_record("event", json.loads(row["record_json"]))


def deliver(conn: sqlite3.Connection, clock: Clock, consumer: str, handler: Handler, event: dict) -> bool:
    """Tüketicinin etkisi ile inbox kaydı tek işlemde. Tekrar gelen olay etkisizdir → False."""
    with tx(conn):
        try:
            conn.execute("INSERT INTO inbox (consumer, event_id, processed_ms) VALUES (?,?,?)",
                         (consumer, event["event_id"], clock.now_ms()))
        except sqlite3.IntegrityError:
            return False
        handler(conn, event)
        crashpoint("consumer.before_commit")
    return True


def dispatch_once(conn: sqlite3.Connection, clock: Clock, consumers: dict[str, Handler], limit: int = 200) -> int:
    """Yayınlanmamış olayları sırayla tüm tüketicilere teslim eder (en az bir kez)."""
    rows = conn.execute("SELECT * FROM events WHERE published_ms IS NULL ORDER BY seq LIMIT ?", (limit,)).fetchall()
    for row in rows:
        ev = read_event(row)
        for name, handler in consumers.items():
            deliver(conn, clock, name, handler, ev)
        crashpoint("dispatcher.before_mark_published")
        with tx(conn):
            conn.execute("UPDATE events SET published_ms=? WHERE seq=? AND published_ms IS NULL",
                         (clock.now_ms(), row["seq"]))
    return len(rows)


def task_activity_consumer(conn: sqlite3.Connection, event: dict) -> None:
    """Örnek tüketici: görev başına olay sayacı ve son olay."""
    tid = event["refs"].get("task_id")
    if not tid:
        return
    conn.execute(
        "INSERT INTO task_activity (task_id, event_count, last_event_type, last_event_at) VALUES (?,1,?,?) "
        "ON CONFLICT(task_id) DO UPDATE SET event_count=event_count+1, last_event_type=excluded.last_event_type, "
        "last_event_at=excluded.last_event_at", (tid, event["type"], event["occurred_at"]))


DEFAULT_CONSUMERS: dict[str, Handler] = {"task_activity": task_activity_consumer}
