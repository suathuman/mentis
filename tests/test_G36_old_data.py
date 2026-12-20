"""G36-S1, G36-S4 — eski şema sürümünde yazılmış gerçek veri güncel kodla açılır ve tamamlanır."""
import sqlite3

import pytest

from kernel import contracts as C
from kernel.pulse import events, evidence
from kernel.storage import check_integrity, connect
from kernel.storage.migrate import discover, migrate, schema_version
from tests.conftest import ROOT
from tests.proc import Procs, wait_until

DUMP = ROOT / "tests/fixtures/db_v0002_running_task.sql"


@pytest.fixture
def old_db(tmp_path):
    p = tmp_path / "home" / "control.db"
    p.parent.mkdir()
    raw = sqlite3.connect(p)
    raw.executescript(DUMP.read_text())
    raw.close()
    c = connect(p)
    assert schema_version(c) == 2
    c.close()
    return p


def test_G36_S1_task_running_in_old_schema_completes_after_migration(old_db):
    r = migrate(old_db)
    assert r["from"] == 2 and r["to"] == discover()[-1].version
    assert r["snapshot"] is not None or r["to"] == 2          # dolu veritabanında göç öncesi kopya
    c = connect(old_db)
    check_integrity(c)
    row = c.execute("SELECT state, checkpoint_json FROM tasks WHERE task_id='TASK-OLD-V2'").fetchone()
    assert row["state"] == "RUNNING" and '"next_step": 2' in row["checkpoint_json"]
    c.close()
    procs = Procs(old_db.parent)
    try:
        procs.daemon()
        procs.worker("new-worker")
        wait_until(lambda: connect(old_db).execute("SELECT state FROM tasks").fetchone()[0] == "COMPLETED", 30,
                   "eski sürümdeki görev göçten sonra tamamlanmadı")
    finally:
        procs.cleanup()
    c = connect(old_db)
    assert evidence.for_task(c, "TASK-OLD-V2")[0]["content_hash"] == evidence.expected_sample_digest("TASK-OLD-V2", 5)
    import json
    log = json.loads(c.execute("SELECT checkpoint_json FROM tasks").fetchone()[0])["log"]
    assert [e["step"] for e in log] == [0, 1, 2, 3, 4] and [e["pid"] for e in log][:2] == [1, 1]


def test_G36_S4_event_written_in_old_version_is_readable(old_db):
    migrate(old_db)
    c = connect(old_db)
    rows = c.execute("SELECT * FROM events ORDER BY seq").fetchall()
    assert len(rows) == 4
    for row in rows:
        ev = events.read_event(row)
        assert ev["schema_version"] == C.current_version("event") and ev["refs"]["task_id"] == "TASK-OLD-V2"
    assert events.dispatch_once(c, __import__("kernel.clock", fromlist=["Clock"]).Clock(), events.DEFAULT_CONSUMERS) == 4
    assert c.execute("SELECT event_count FROM task_activity").fetchone()[0] == 4


def test_G36_S4_upcaster_chain_reads_old_record_version(monkeypatch, tmp_path):
    """Yükseltici düzeneği: v1 kaydı v2 şemasına taşınır; yükselticisi olmayan sürüm açık hatadır."""
    import json
    import shutil
    contracts = tmp_path / "contracts"
    shutil.copytree(C.CONTRACTS, contracts)
    v2 = contracts / "schemas/v2"
    v2.mkdir(exist_ok=True)
    s = json.loads((contracts / "schemas/v1/event.schema.json").read_text())
    s["properties"]["schema_version"] = {"const": 2}
    s["properties"]["severity"] = {"enum": ["INFO", "WARN"]}
    s["required"].append("severity")
    (v2 / "event.schema.json").write_text(json.dumps(s))
    monkeypatch.setattr(C, "CONTRACTS", contracts)
    C._versions.cache_clear()
    C._validator.cache_clear()
    try:
        old = C.load_yaml(contracts / "examples/event.yaml")
        with pytest.raises(C.ContractError, match="yükselticisi yok"):
            C.read_record("event", old)
        monkeypatch.setitem(C._UPCASTERS, ("event", 1), lambda r: {**r, "schema_version": 2, "severity": "INFO"})
        new = C.read_record("event", old)
        assert new["schema_version"] == 2 and new["severity"] == "INFO" and old["schema_version"] == 1
    finally:
        C._versions.cache_clear()
        C._validator.cache_clear()
