"""G34 — Acil durdurma: gerçek süreçlerle (S2 işçi davranışı, S3 ekran ve kontrol süreci kapalıyken)."""
import json

from kernel.guardian import audit, stop
from kernel.storage import connect
from tests.conftest import run_py
from tests.fake_provider.server import effects
from tests.helpers import task_record
from tests.proc import Procs, wait_until


def cli(env, *args, extra=None):
    return run_py(["-m", "apps.cli.main", "--home", str(env.home), *args], env={**env.proc_env(), **(extra or {})})


def make_task(env, steps=400, **over):
    rec = task_record(inputs={"plan": [{"op": "compute", "steps": steps, "step_ms": 20},
                                       {"op": "action", "key": "n", "tool": "fake.note", "target": "note:1",
                                        "payload": {"target_type": "note", "data_class": "INTERNAL", "body": "x"}}]},
                      requested_effects=["write_note"], evidence_required=["result_artifact", "action_receipt"],
                      success_criteria={"evaluator": "action_receipt_evaluator", "rule": "makbuz"}, **over)
    env.pulse.create_task(rec, agent_id="sample_agent", actor="user")
    return rec["task_id"]


def st(env, tid):
    c = connect(env.db)
    try:
        r = c.execute("SELECT state, checkpoint_json FROM tasks WHERE task_id=?", (tid,)).fetchone()
        return r["state"], json.loads(r["checkpoint_json"] or "{}")
    finally:
        c.close()


def test_G34_S2_global_stop_running_work_checkpoints_and_stops(renv, rprovider):
    renv.grant()
    t1, t2 = make_task(renv), make_task(renv)
    p = Procs(renv.home)
    try:
        p.daemon(env=renv.proc_env())
        p.worker("w1", env=renv.proc_env())
        p.worker("w2", env=renv.proc_env())
        wait_until(lambda: all(st(renv, t)[1].get("next_step", 0) >= 3 for t in (t1, t2)), msg="işler başlamadı")
        assert cli(renv, "stop", "--global", "--reason", "tatbikat").returncode == 0
        wait_until(lambda: all(st(renv, t)[0] == "PAUSED" for t in (t1, t2)), msg="çalışan işler durmadı")
        at_stop = {t: st(renv, t)[1]["next_step"] for t in (t1, t2)}
        assert all(0 < n < 400 for n in at_stop.values())                    # checkpoint alınmış, yarıda durmuş
        import time
        time.sleep(1.0)
        assert {t: st(renv, t)[1]["next_step"] for t in (t1, t2)} == at_stop  # durdurma altında ilerleme yok
        assert effects(rprovider) == []
        c = connect(renv.db)
        assert not c.execute("SELECT 1 FROM events WHERE type='action.dispatched'").fetchone()
        c.close()
        assert cli(renv, "resume", "--global").returncode == 0
        wait_until(lambda: all(st(renv, t)[1].get("next_step", 0) > at_stop[t] or st(renv, t)[1].get("op_index", 0) > 0 for t in (t1, t2)),
                   msg="devam edilmedi")
        log = st(renv, t1)[1]["log"]
        assert [e["step"] for e in log] == list(range(len(log)))             # kaldığı yerden; kayıp/çift adım yok
    finally:
        p.cleanup()


def test_G34_S3_cli_stop_works_with_screen_and_control_process_down(renv, rprovider):
    """Ekran kapalı ve kontrol süreci ÖLÜ iken `mentis stop --global` yine çalışır; süreç dönünce durdurma geçerlidir."""
    renv.grant()
    tid = make_task(renv, steps=2)
    r = cli(renv, "stop", "--global")                                          # hiçbir MENTIS süreci çalışmıyor
    assert r.returncode == 0 and "DURDURULDU: GLOBAL" in r.stdout, r.stderr
    c = connect(renv.db)
    assert [s["level"] for s in stop.active(c)] == ["GLOBAL"]
    assert [(e["actor"], e["decision"]) for e in audit.entries(c, kind="stop")] == [("user:cli", "RECORDED")]
    c.close()
    p = Procs(renv.home)
    try:
        p.daemon(env=renv.proc_env())
        p.worker("w1", env=renv.proc_env())
        import time
        time.sleep(1.5)
        assert st(renv, tid)[0] in ("READY", "CREATED", "PLANNED") and effects(rprovider) == []   # hiçbir iş başlamadı
        assert cli(renv, "resume", "--global").returncode == 0
        wait_until(lambda: st(renv, tid)[0] == "COMPLETED", 30, "devamdan sonra görev tamamlanmadı")
        assert len(effects(rprovider)) == 1
    finally:
        p.cleanup()


def test_G34_S3_cli_stop_while_control_process_is_killed_mid_work(renv, rprovider):
    renv.grant()
    tid = make_task(renv, steps=60)
    p = Procs(renv.home)
    try:
        d = p.daemon(env=renv.proc_env())
        p.worker("w1", env=renv.proc_env())
        wait_until(lambda: st(renv, tid)[1].get("next_step", 0) >= 3)
        p.kill(d)                                                             # kontrol süreci yanıt vermiyor
        assert cli(renv, "stop", "--task", tid).returncode == 0
        p.daemon(env=renv.proc_env())
        import time
        time.sleep(2.5)                                                       # lease dolar; görev durdurma altında alınmaz
        state, cp = st(renv, tid)
        assert state in ("READY", "PAUSED", "RECOVERING") and effects(rprovider) == []
        assert cli(renv, "resume", "--task", tid).returncode == 0
        wait_until(lambda: st(renv, tid)[0] == "COMPLETED", 40)
        assert len(effects(rprovider)) == 1
    finally:
        p.cleanup()


def test_cli_stop_requires_a_level(renv):
    r = cli(renv, "stop")
    assert r.returncode != 0 and "Düzey gerekli" in r.stderr + r.stdout
