"""G02 — Görev dayanıklılığı: gerçek süreç öldürme (S1, S2, S6'nın süreçli hâli)."""
import json

from kernel.clock import Clock
from kernel.pulse import Pulse, evidence
from kernel.storage import check_integrity, connect
from tests.helpers import ready_task
from tests.proc import wait_until


def state(db_path, tid):
    c = connect(db_path)
    try:
        r = c.execute("SELECT state, state_version, checkpoint_json, fencing_token FROM tasks WHERE task_id=?", (tid,)).fetchone()
        return dict(r) | {"cp": json.loads(r["checkpoint_json"]) if r["checkpoint_json"] else None}
    finally:
        c.close()


def mk(db_path, **inputs):
    c = connect(db_path)
    tid = ready_task(Pulse(c, Clock()), inputs=inputs, success_criteria={"evaluator": "sample_steps_evaluator", "rule": "özet yeniden hesaplanır"})
    c.close()
    return tid


def test_happy_path_completes_with_verified_evidence(db_path, procs):
    tid = mk(db_path, steps=4, step_ms=5)
    procs.daemon()
    procs.worker("w1")
    wait_until(lambda: state(db_path, tid)["state"] == "COMPLETED", msg="görev tamamlanmadı")
    c = connect(db_path)
    (ev,) = evidence.for_task(c, tid)
    assert ev["content_hash"] == evidence.expected_sample_digest(tid, 4) and ev["verified_by"] == "sample_steps_evaluator"
    wait_until(lambda: c.execute("SELECT event_count FROM task_activity WHERE task_id=?", (tid,)).fetchone())


def test_G02_S1_worker_killed_resumes_from_checkpoint(db_path, procs):
    tid = mk(db_path, steps=6, step_ms=30)
    procs.daemon()
    w1 = procs.worker("w1", env={"MENTIS_CRASH_AT": "worker.step.2.after_checkpoint"})
    w1.wait(20)
    assert w1.returncode == -9
    s = state(db_path, tid)
    assert s["state"] == "RUNNING" and s["cp"]["next_step"] == 3
    pid1 = s["cp"]["log"][0]["pid"]
    procs.worker("w2")
    wait_until(lambda: state(db_path, tid)["state"] == "COMPLETED", msg="görev sürdürülmedi")
    s = state(db_path, tid)
    log = s["cp"]["log"]
    assert [e["step"] for e in log] == [0, 1, 2, 3, 4, 5]            # baştan başlamadı, adım atlamadı
    assert [e["pid"] == pid1 for e in log] == [True] * 3 + [False] * 3
    assert s["fencing_token"] == 2
    c = connect(db_path)
    assert evidence.for_task(c, tid)[0]["content_hash"] == evidence.expected_sample_digest(tid, 6)


def test_G02_S1_killed_before_checkpoint_redoes_only_that_step(db_path, procs):
    tid = mk(db_path, steps=4, step_ms=10)
    procs.daemon()
    w1 = procs.worker("w1", env={"MENTIS_CRASH_AT": "worker.step.2.before_checkpoint"})
    w1.wait(20)
    assert state(db_path, tid)["cp"]["next_step"] == 2
    procs.worker("w2")
    wait_until(lambda: state(db_path, tid)["state"] == "COMPLETED")
    assert [e["step"] for e in state(db_path, tid)["cp"]["log"]] == [0, 1, 2, 3]


def test_G02_S2_control_process_killed_record_intact(db_path, procs):
    tid = mk(db_path, steps=40, step_ms=40)
    d1 = procs.daemon()
    procs.worker("w1")
    wait_until(lambda: (state(db_path, tid)["cp"] or {}).get("next_step", 0) >= 3)
    procs.kill(d1)
    before = state(db_path, tid)
    assert before["state"] == "RUNNING"
    c = connect(db_path)
    check_integrity(c)
    assert Pulse(c, Clock()).get_task(tid)["state_version"] == before["state_version"]   # kayıt sözleşmeden geçiyor
    c.close()
    procs.daemon()
    wait_until(lambda: state(db_path, tid)["state"] == "COMPLETED", timeout=30, msg="kontrol süreci dönünce görev sürmedi")
    after = state(db_path, tid)
    assert after["state_version"] > before["state_version"]
    assert [e["step"] for e in after["cp"]["log"]] == list(range(40))    # kayıp yok, çift adım yok
    c = connect(db_path)
    vs = [r[0] for r in c.execute("SELECT json_extract(record_json,'$.aggregate_version') FROM events "
                                  "WHERE json_extract(record_json,'$.refs.task_id')=? ORDER BY seq", (tid,))]
    assert vs == list(range(1, len(vs) + 1))                             # state_version kesintisiz


def test_G02_S6_sleep_wake_clock_jump_across_processes(db_path, procs, tmp_path):
    clockf = tmp_path / "clock"
    clockf.write_text("0")
    env = {"MENTIS_CLOCK_FILE": str(clockf)}
    tid = mk(db_path, steps=30, step_ms=40)
    procs.daemon(env=env)
    procs.worker("w1", env=env)
    wait_until(lambda: (state(db_path, tid)["cp"] or {}).get("next_step", 0) >= 3)
    clockf.write_text(str(6 * 3600 * 1000))                              # "uyandı": duvar saati 6 saat ileride
    wait_until(lambda: state(db_path, tid)["fencing_token"] >= 2, msg="lease devri olmadı")
    wait_until(lambda: state(db_path, tid)["state"] == "COMPLETED", timeout=30)
    c = connect(db_path)
    types = [r[0] for r in c.execute("SELECT type FROM events ORDER BY seq")]
    assert "task.recovering" in types
    log = state(db_path, tid)["cp"]["log"]
    assert [e["step"] for e in log] == list(range(30))
    assert evidence.for_task(c, tid)[0]["content_hash"] == evidence.expected_sample_digest(tid, 30)
