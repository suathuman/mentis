"""G02 — Görev dayanıklılığı: süreç içi senaryolar (S3, S4, S5) ve kurallar. Süreç öldürme: test_G02_processes.py"""
import threading

import pytest

from kernel import contracts as C
from kernel.guardian import audit
from kernel.pulse import EvidenceMissing, FencingRejected, IllegalTransition, Pulse, StaleVersion
from kernel.storage import connect
from tests.helpers import ready_task, task_record


@pytest.fixture
def pulse(conn, clock):
    return Pulse(conn, clock, lease_ttl_ms=1000)


def test_task_record_roundtrips_contract(pulse):
    rec = pulse.create_task(task_record(), agent_id="a", actor="user")
    got = pulse.get_task(rec["task_id"])
    C.validate("task", got)
    assert got["state"] == "CREATED" and got["state_version"] == 1


def test_G02_S3_late_write_rejected_by_fencing(pulse, clock, conn):
    tid = ready_task(pulse)
    c1 = pulse.claim_next("w1")
    pulse.checkpoint(tid, "w1", c1["token"], {"next_step": 1})
    clock.advance(1001)                                   # w1 lease'i yenileyemedi
    assert pulse.sweep() == [tid]
    c2 = pulse.claim_next("w2")
    assert c2["token"] > c1["token"] and c2["checkpoint"] == {"next_step": 1}
    for late in (lambda: pulse.checkpoint(tid, "w1", c1["token"], {"next_step": 99}),
                 lambda: pulse.renew_lease(tid, "w1", c1["token"]),
                 lambda: pulse.transition(tid, "VERIFYING", actor="worker:w1", worker_id="w1", token=c1["token"])):
        with pytest.raises(FencingRejected):
            late()
    rt = pulse.runtime(tid)
    assert rt["checkpoint"] == {"next_step": 1} and rt["lease_owner"] == "w2" and rt["state"] == "RUNNING"
    denied = [e for e in audit.entries(conn, decision="DENY") if e["subject"] == tid]
    assert len(denied) == 2 and all("fencing" in e["reason"] or "token" in e["reason"] for e in denied)


def test_G02_S3_expired_lease_without_takeover_also_rejected(pulse, clock):
    tid = ready_task(pulse)
    c1 = pulse.claim_next("w1")
    clock.advance(1001)
    with pytest.raises(FencingRejected, match="dolmuş"):
        pulse.checkpoint(tid, "w1", c1["token"], {"x": 1})


def test_G02_S4_two_workers_race_for_lease(db_path, clock):
    p0 = Pulse(connect(db_path), clock)
    tids = [ready_task(p0) for _ in range(20)]
    wins = {t: [] for t in tids}
    barrier = threading.Barrier(8)

    def worker(n):
        p = Pulse(connect(db_path), clock)
        barrier.wait()
        for t in tids:
            tok = p.acquire_lease(t, f"w{n}")
            if tok is not None:
                wins[t].append((n, tok))

    th = [threading.Thread(target=worker, args=(n,)) for n in range(8)]
    [t.start() for t in th]
    [t.join() for t in th]
    assert all(len(v) == 1 and v[0][1] == 1 for v in wins.values()), wins


def test_G02_S5_illegal_transition_rejected_and_audited(pulse, conn):
    rec = pulse.create_task(task_record(), agent_id="a", actor="user")
    with pytest.raises(IllegalTransition):
        pulse.transition(rec["task_id"], "COMPLETED", actor="agent:a", system=True)
    assert pulse.get_task(rec["task_id"])["state"] == "CREATED"
    (e,) = [e for e in audit.entries(conn, decision="DENY") if e["subject"] == rec["task_id"]]
    assert '"to": "COMPLETED"' in e["detail_json"] and "illegal_transition" in e["reason"]
    assert audit.verify(conn) >= 2


def test_G02_S5_every_pair_matches_yaml(pulse, conn, clock):
    """Kodda geçiş tablosu kopyası olmadığının kanıtı: her (durum, hedef) çifti YAML ile aynı sonucu verir."""
    m = C.state_machines()["task"]
    states = C.enums()["task_state"]
    tid = pulse.create_task(task_record(), agent_id="a", actor="user")["task_id"]
    for frm in states:
        for to in states:
            conn.execute("UPDATE tasks SET state=?, lease_owner='w', lease_expires_ms=?, fencing_token=5 WHERE task_id=?",
                         (frm, clock.now_ms() - 1 if to == "RECOVERING" else clock.now_ms() + 10_000, tid))
            conn.execute("INSERT OR IGNORE INTO evidence VALUES ('EVD-X',1,?,'result_artifact','{}',0)", (tid,))
            ok = True
            try:
                pulse.transition(tid, to, actor="t", worker_id="w", token=5, system=(to == "RECOVERING"))
            except IllegalTransition:
                ok = False
            assert ok == (to in m["transitions"].get(frm, [])), (frm, to)


def test_running_requires_valid_lease(pulse):
    tid = ready_task(pulse)
    with pytest.raises(FencingRejected):
        pulse.transition(tid, "RUNNING", actor="x", system=True)


def test_completed_requires_recorded_evidence(pulse, conn):
    tid = ready_task(pulse)
    c = pulse.claim_next("w1")
    pulse.transition(tid, "VERIFYING", actor="worker:w1", worker_id="w1", token=c["token"])
    with pytest.raises(EvidenceMissing):
        pulse.transition(tid, "COMPLETED", actor="evaluator", system=True)
    assert pulse.get_task(tid)["state"] == "VERIFYING"


def test_optimistic_concurrency(pulse):
    rec = pulse.create_task(task_record(), agent_id="a", actor="user")
    with pytest.raises(StaleVersion):
        pulse.transition(rec["task_id"], "PLANNED", actor="o", system=True, expected_version=7)
    r = pulse.transition(rec["task_id"], "PLANNED", actor="o", system=True, expected_version=1)
    assert r["state_version"] == 2


def test_G02_S6_clock_jump_like_sleep_wake(pulse, clock):
    """Uyku/uyanma: duvar saati sıçrar, lease dolar; görev RECOVERING üzerinden döner, checkpoint korunur."""
    tid = ready_task(pulse)
    c1 = pulse.claim_next("w1")
    pulse.checkpoint(tid, "w1", c1["token"], {"next_step": 2})
    clock.advance(8 * 3600 * 1000)                         # kapak kapalı 8 saat
    with pytest.raises(FencingRejected):                   # uyanan işçi eski tokenla yazamaz
        pulse.checkpoint(tid, "w1", c1["token"], {"next_step": 3})
    assert pulse.sweep() == [tid]
    types = [r["type"] for r in pulse.conn.execute("SELECT type FROM events ORDER BY seq")]
    assert types[-2:] == ["task.recovering", "task.ready"]
    c2 = pulse.claim_next("w1")
    assert c2["checkpoint"] == {"next_step": 2} and c2["token"] == c1["token"] + 1


def test_task_requires_registered_active_goal_in_same_domain(conn, clock):
    """§4.1, CLAUDE.md madde 1: kayıtsız, etkin olmayan ya da başka alandaki hedefe görev açılamaz; red denetim kaydına düşer."""
    import json

    from kernel.pulse import GoalRejected, Pulse
    from tests.helpers import task_record
    pulse = Pulse(conn, clock)
    with pytest.raises(GoalRejected, match="kayıtlı değil"):
        pulse.create_task(task_record(goal_id="GOAL-YOK"), agent_id="sample_agent", actor="user")
    with pytest.raises(GoalRejected, match="uyuşmuyor"):
        pulse.create_task(task_record(owner_domain="VENTURES", goal_id="GOAL-CORE-DEMO"), agent_id="sample_agent", actor="user")
    g = json.loads(conn.execute("SELECT record_json FROM goals WHERE goal_id='GOAL-CORE-DEMO'").fetchone()[0]) | {"status": "PAUSED"}
    conn.execute("UPDATE goals SET record_json=? WHERE goal_id='GOAL-CORE-DEMO'", (json.dumps(g),))
    conn.commit()
    with pytest.raises(GoalRejected, match="etkin değil"):
        pulse.create_task(task_record(), agent_id="sample_agent", actor="user")
    assert conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='task.create' AND decision='DENY'").fetchone()[0] == 3


def test_goal_register_is_signed_versioned_and_domain_locked(env):
    from kernel.guardian.control import ControlError
    from tests.helpers import demo_goal
    g = demo_goal("GOAL-YENI", "CORE")
    env.control("goal.register", {"record": g})
    assert env.conn.execute("SELECT COUNT(*) FROM goals WHERE goal_id='GOAL-YENI'").fetchone()[0] == 1
    for bad, msg in ((g, "sürümü artmalı"), (g | {"version": 2, "domain": "VENTURES"}, "alanı değiştirilemez"), ({"goal_id": "GOAL-X"}, "sözleşmeye uymuyor")):
        with pytest.raises(ControlError, match=msg):
            env.control("goal.register", {"record": bad})
    env.control("goal.register", {"record": g | {"version": 2, "status": "PAUSED"}})
    with pytest.raises(Exception, match="etkin değil"):
        env.pulse.create_task(__import__("tests.helpers", fromlist=["task_record"]).task_record(goal_id="GOAL-YENI"), agent_id="sample_agent", actor="user")


def test_crash_loop_without_progress_fails_after_cap_but_progress_resets_it(pulse, clock):
    """20.11.2026 canlı bulgu: TASK-KASIF 10 saatte 2.112 kez lease doldu, sıfır ilerleme; BASKI kipinde tek yuvayı tuttu, yama görevi bekledi.
    Art arda MAX_IDLE_RECOVERIES ilerlemesiz kurtarmadan sonra görev FAILED olur; checkpoint ilerlemesi sayacı sıfırlar."""
    from kernel.pulse import MAX_IDLE_RECOVERIES
    tid = ready_task(pulse)
    for i in range(MAX_IDLE_RECOVERIES - 1):
        c = pulse.claim_next("w1")
        if i == 1:
            pulse.checkpoint(tid, "w1", c["token"], {"next_step": 2})     # gerçek ilerleme: sayaç sıfırlanır
        clock.advance(1001)
        pulse.sweep()
        assert pulse.get_task(tid)["state"] == "READY"
    for _ in range(MAX_IDLE_RECOVERIES - 4):                                  # ilerlemeden (i=1) sonra 1'den yeniden sayılır: şu an 3
        pulse.claim_next("w1")
        clock.advance(1001)
        pulse.sweep()
    assert pulse.get_task(tid)["state"] == "READY"
    pulse.claim_next("w1")
    clock.advance(1001)
    pulse.sweep()
    assert pulse.get_task(tid)["state"] == "FAILED"
    assert pulse.runtime(tid)["checkpoint"] == {"next_step": 2}             # checkpoint korunur (inceleme için)


def test_crash_loop_with_unknown_external_outcome_goes_to_reconciling_not_failed(pulse, clock, conn, monkeypatch):
    from kernel.pulse import MAX_IDLE_RECOVERIES
    tid = ready_task(pulse)
    monkeypatch.setattr(pulse, "_has_unknown_outcome", lambda t: True)
    for _ in range(MAX_IDLE_RECOVERIES):
        if pulse.get_task(tid)["state"] != "READY":
            break
        pulse.claim_next("w1")
        clock.advance(1001)
        pulse.sweep()
    assert pulse.get_task(tid)["state"] == "RECONCILING"
