"""G07 — Outbox/Inbox."""
import pytest

from kernel.pulse import Pulse, events
from kernel.storage import connect, tx
from tests.conftest import KILLED, run_py
from tests.helpers import task_record

PRE = """
from pathlib import Path
from kernel.clock import Clock
from kernel.pulse import Pulse, events
from kernel.storage import connect
conn = connect(Path({db!r})); clock = Clock(); pulse = Pulse(conn, clock)
"""


def counts(db_path, tid):
    c = connect(db_path)
    try:
        ev = c.execute("SELECT COUNT(*), SUM(published_ms IS NOT NULL) FROM events").fetchone()
        act = c.execute("SELECT event_count FROM task_activity WHERE task_id=?", (tid,)).fetchone()
        inbox = c.execute("SELECT COUNT(*) FROM inbox").fetchone()[0]
        return {"events": ev[0], "published": ev[1] or 0, "activity": act[0] if act else 0, "inbox": inbox}
    finally:
        c.close()


def test_G07_S1_state_change_survives_crash_before_publish(db_path):
    rec = task_record()
    code = PRE.format(db=str(db_path)) + f"pulse.create_task({rec!r}, agent_id='a', actor='user')\n" \
        f"pulse.transition({rec['task_id']!r}, 'PLANNED', actor='o', system=True)\n" \
        "events.dispatch_once(conn, clock, events.DEFAULT_CONSUMERS)\n"
    r = run_py(code, env={"MENTIS_CRASH_AT": "pulse.transition.after_commit"})
    assert r.returncode == KILLED, r.stderr
    assert counts(db_path, rec["task_id"]) == {"events": 2, "published": 0, "activity": 0, "inbox": 0}
    c = connect(db_path)
    assert Pulse(c, None).runtime.__self__.conn.execute("SELECT state FROM tasks").fetchone()[0] == "PLANNED"
    r = run_py(PRE.format(db=str(db_path)) + "events.dispatch_once(conn, clock, events.DEFAULT_CONSUMERS)\n")
    assert r.returncode == 0, r.stderr
    assert counts(db_path, rec["task_id"]) == {"events": 2, "published": 2, "activity": 2, "inbox": 2}


def test_G07_S1_crash_after_delivery_before_mark_redelivers_without_double_effect(db_path):
    rec = task_record()
    code = PRE.format(db=str(db_path)) + f"pulse.create_task({rec!r}, agent_id='a', actor='user')\n" \
        "events.dispatch_once(conn, clock, events.DEFAULT_CONSUMERS)\n"
    r = run_py(code, env={"MENTIS_CRASH_AT": "dispatcher.before_mark_published"})
    assert r.returncode == KILLED, r.stderr
    assert counts(db_path, rec["task_id"]) == {"events": 1, "published": 0, "activity": 1, "inbox": 1}
    run_py(PRE.format(db=str(db_path)) + "events.dispatch_once(conn, clock, events.DEFAULT_CONSUMERS)\n")
    assert counts(db_path, rec["task_id"]) == {"events": 1, "published": 1, "activity": 1, "inbox": 1}


def test_G07_S2_duplicate_delivery_has_no_effect(conn, clock):
    pulse = Pulse(conn, clock)
    rec = pulse.create_task(task_record(), agent_id="a", actor="user")
    ev = events.read_event(conn.execute("SELECT * FROM events").fetchone())
    assert events.deliver(conn, clock, "task_activity", events.task_activity_consumer, ev) is True
    assert events.deliver(conn, clock, "task_activity", events.task_activity_consumer, ev) is False
    assert events.deliver(conn, clock, "task_activity", events.task_activity_consumer, dict(ev)) is False
    assert conn.execute("SELECT event_count FROM task_activity WHERE task_id=?", (rec["task_id"],)).fetchone()[0] == 1
    # başka bir tüketici aynı olayı kendi inbox'ıyla bir kez işler
    assert events.deliver(conn, clock, "other", lambda c, e: None, ev) is True


def test_G07_S3_consumer_dies_mid_processing_then_done_once(db_path):
    rec = task_record()
    code = PRE.format(db=str(db_path)) + f"pulse.create_task({rec!r}, agent_id='a', actor='user')\n" \
        "events.dispatch_once(conn, clock, events.DEFAULT_CONSUMERS)\n"
    r = run_py(code, env={"MENTIS_CRASH_AT": "consumer.before_commit"})
    assert r.returncode == KILLED, r.stderr
    assert counts(db_path, rec["task_id"]) == {"events": 1, "published": 0, "activity": 0, "inbox": 0}  # etki de inbox da yok
    for _ in range(2):
        run_py(PRE.format(db=str(db_path)) + "events.dispatch_once(conn, clock, events.DEFAULT_CONSUMERS)\n")
    assert counts(db_path, rec["task_id"]) == {"events": 1, "published": 1, "activity": 1, "inbox": 1}


def test_G07_S4_rollback_writes_no_event(conn, clock):
    pulse = Pulse(conn, clock)
    rec = pulse.create_task(task_record(), agent_id="a", actor="user")
    n = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    with pytest.raises(RuntimeError, match="geri al"):
        with tx(conn):
            pulse.transition(rec["task_id"], "PLANNED", actor="o", system=True)
            assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == n + 1
            raise RuntimeError("geri al")
    assert conn.execute("SELECT COUNT(*) FROM events").fetchone()[0] == n
    assert pulse.get_task(rec["task_id"])["state"] == "CREATED"


def test_G07_S4_invalid_event_aborts_state_change(conn, clock, monkeypatch):
    from kernel import contracts as C
    pulse = Pulse(conn, clock)
    rec = pulse.create_task(task_record(), agent_id="a", actor="user")
    monkeypatch.setattr(events, "new_id", lambda p: "geçersiz kimlik")
    with pytest.raises(C.ContractError):
        pulse.transition(rec["task_id"], "PLANNED", actor="o", system=True)
    assert pulse.get_task(rec["task_id"])["state"] == "CREATED"


def test_event_outside_transaction_is_refused(conn, clock):
    with pytest.raises(RuntimeError, match="işlemi içinde"):
        events.emit(conn, clock, type="task.x", producer="p", subject_type="task", subject_id="T", aggregate_version=1,
                    refs={"domain": "CORE"}, correlation_id="c")
