"""Ticari doğrulama sırası (ADR-138): sistemin ticari soruları genel öğrenme ve ölçümden önce; durdurulmuş girişime dayanan soru en sonda."""
import sqlite3

from kernel.pulse import _priority


def _db() -> sqlite3.Connection:
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE learning_items (item_id TEXT PRIMARY KEY, track TEXT, question TEXT, why TEXT, origin TEXT, norm TEXT, created_ms INTEGER)")
    c.execute("CREATE TABLE ventures (venture_id TEXT, version INTEGER, stage TEXT)")
    c.executemany("INSERT INTO ventures VALUES (?,?,?)", [("VEN-KAR-PANELI", 1, "FIKIR"), ("VEN-KAR-PANELI", 2, "DURDURULDU"), ("VEN-HUMAN-KURTARMA", 1, "FIKIR")])
    c.executemany("INSERT INTO learning_items (item_id, why) VALUES (?,?)", [
        ("OGR-S-AAAA0001", "VEN-KAR-PANELI: ödeyen müşteri grubu eksik"),
        ("OGR-S-AAAA0002", "Kanal izni olmadan hiçbir ileti gönderemiyorum"),
        ("OGR-S-AAAA0003", "VEN-HUMAN-KURTARMA: fiyat kanıtı eksik")])
    return c


def test_validation_before_learning_and_measurement_stopped_venture_last():
    c = _db()
    stopped, channel, alive = (_priority(f"TASK-OGRENME-S-AAAA000{i}", c) for i in (1, 2, 3))
    user, olcum = _priority("TASK-OGRENME-U-BBBB0001", c), _priority("TASK-OLCUM2-23I", c)
    assert channel == alive == 1 < user == olcum == 2 < stopped == 3
    assert _priority("TASK-OGRENME-S-AAAA0002-R1", c) == 1                     # yeniden deneme aynı sırayı korur
    assert _priority("TASK-KASIF-2026-11-15", c) == 0                          # korunan önceliklere dokunulmaz


def test_without_conn_or_tables_order_is_unchanged():
    assert _priority("TASK-OGRENME-S-AAAA0001") == 2
    assert _priority("TASK-OGRENME-S-AAAA0001", sqlite3.connect(":memory:")) == 2
