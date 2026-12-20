"""G34 — Acil durdurma (çekirdek düzeyi). Süreçli hâli (S2 işçi davranışı, S3): test_G34_processes.py"""
import pytest

from kernel.guardian import audit, registry, stop
from kernel.pulse import PulseError
from tests.fake_provider.server import effects, set_modes


def authorized_note(env, key, worker, **task_over):
    tid, tok = env.running_task(worker=worker, **task_over)
    v = env.propose(tid, tok, "fake.note", key=key, worker=worker, target=f"note:{key}", target_type="note", body="x")
    assert v["state"] == "AUTHORIZED", v
    return tid, tok, v["action_id"]


def test_G34_S1_task_stop_blocks_only_that_task(env, provider):
    env.grant()
    t1, k1, a1 = authorized_note(env, "a", "w1")
    t2, k2, a2 = authorized_note(env, "b", "w2")
    stop.stop(env.conn, env.clock, "TASK", t1, actor="user")
    out = env.gw.execute(a1, worker_id="w1", token=k1)
    assert out["state"] == "PAUSED" and "durduruldu (TASK:" in out["reason"]
    assert env.gw.execute(a2, worker_id="w2", token=k2)["outcome"] == "SUCCEEDED"       # diğer görev sürer
    assert [e["action_id"] for e in effects(provider)] == [a2]
    t3, k3 = env.running_task(worker="w3")                                              # durdurulan görev yeni eylem başlatamaz
    stop.stop(env.conn, env.clock, "TASK", t3, actor="user")
    v = env.propose(t3, k3, "fake.note", key="c", worker="w3", target="note:c", target_type="note")
    assert env.gw.execute(v["action_id"], worker_id="w3", token=k3)["state"] == "PAUSED"
    assert len(effects(provider)) == 1


def test_G34_S2_global_stop_no_new_dispatch(env, provider):
    env.grant()
    acts = [authorized_note(env, f"n{i}", f"w{i}") for i in range(3)]
    stop.stop(env.conn, env.clock, "GLOBAL", actor="user")
    env.gw.tick()                                                                        # gönderim öncesi her eylem PAUSED
    assert {env.gw.view(a)["state"] for _, _, a in acts} == {"PAUSED"}
    for tid, tok, aid in acts:
        assert env.gw.execute(aid, worker_id=env.pulse.runtime(tid)["lease_owner"], token=tok)["state"] == "PAUSED"
    assert effects(provider) == []
    assert env.gw.budget.status()["reserved_rappen"] == 0
    assert env.pulse.claim_next("w-new") is None                                         # yeni iş de alınmaz
    assert not env.conn.execute("SELECT 1 FROM events WHERE type='action.dispatched'").fetchone()


def test_G34_S2_stop_between_reserve_and_dispatch(env, provider, monkeypatch):
    from kernel.gateways import action as gw_mod
    env.grant()
    tid, tok, aid = authorized_note(env, "a", "w1")
    monkeypatch.setattr(gw_mod, "crashpoint", lambda n: stop.stop(env.conn, env.clock, "GLOBAL", actor="user")
                        if n == "gateway.before_dispatch" else None)
    assert env.gw.execute(aid, worker_id="w1", token=tok)["state"] == "PAUSED"           # aynı işlemde durdurma kaydına bakılır
    assert effects(provider) == []


def test_G34_S4_dispatched_action_is_not_shown_as_undone(env, provider):
    env.grant()
    tid, tok, aid = authorized_note(env, "a", "w1")
    set_modes(provider, send=["do_then_drop"], query=["drop"])
    assert env.gw.execute(aid, worker_id="w1", token=tok)["state"] == "UNKNOWN"
    stop.stop(env.conn, env.clock, "GLOBAL", actor="user")
    env.gw.apply_stops()
    assert env.gw.view(aid)["state"] == "UNKNOWN"                                        # geri alınmış/iptal gösterilmez
    env.gw.tick()                                                                        # mutabakat durdurma altında da sürer
    v = env.gw.view(aid)
    assert (v["state"], v["outcome"]) == ("FINALIZED", "SUCCEEDED") and len(effects(provider)) == 1


def test_G34_S4_stop_never_resurrects_or_cancels_post_dispatch(env, provider):
    env.grant()
    tid, tok, aid = authorized_note(env, "a", "w1")
    assert env.gw.execute(aid, worker_id="w1", token=tok)["outcome"] == "SUCCEEDED"
    stop.stop(env.conn, env.clock, "TASK", tid, actor="user")
    env.gw.tick()
    assert env.gw.view(aid)["state"] == "FINALIZED"


def test_G34_S5_resume_revalidates_and_old_approval_is_not_reused(env, provider):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.send", body="x")
    old = env.signer.sign(env.gw.approval_template(v["action_id"], env.signer.device_id))
    env.gw.approve(v["action_id"], old)
    assert env.gw.get(v["action_id"])["authorization"]["approval_id"] == old["approval_id"]
    stop.stop(env.conn, env.clock, "GLOBAL", actor="user")
    env.gw.tick()
    assert env.gw.view(v["action_id"])["state"] == "PAUSED"
    stop.resume(env.conn, env.clock, "GLOBAL", actor="user")
    env.gw.tick()
    after = env.gw.view(v["action_id"])
    assert after["state"] == "WAITING_APPROVAL"                                          # baştan doğrulandı; onay yeniden gerekli
    assert env.gw.get(v["action_id"])["authorization"]["approval_id"] is None
    with pytest.raises(Exception, match="daha önce kullanılmış"):
        env.gw.approve(v["action_id"], old)
    assert effects(provider) == []
    env.approve(v["action_id"])
    tok = env.reclaim(tid)
    assert env.gw.execute(v["action_id"], worker_id="w1", token=tok)["outcome"] == "SUCCEEDED"


def test_G34_S5_resume_rechecks_permission(env, provider):
    env.grant()
    tid, tok, aid = authorized_note(env, "a", "w1")
    stop.stop(env.conn, env.clock, "GLOBAL", actor="user")
    env.gw.tick()
    registry.revoke_permission(env.conn, env.clock, "PERM-TEST", actor="user", reason="durdurma sırasında iptal")
    stop.resume(env.conn, env.clock, "GLOBAL", actor="user")
    env.gw.tick()
    assert env.gw.view(aid)["state"] == "DENIED" and effects(provider) == []


def test_G34_S6_agent_stop_only_that_agent(env, provider):
    env.grant(subject={"roles": ["sample_agent", "other_agent"]})
    t1, k1, a1 = authorized_note(env, "a", "w1", agent_id="sample_agent")
    t2, k2, a2 = authorized_note(env, "b", "w2", agent_id="other_agent")
    stop.stop(env.conn, env.clock, "AGENT", "sample_agent", actor="user")
    assert env.gw.execute(a1, worker_id="w1", token=k1)["state"] == "PAUSED"
    assert env.gw.execute(a2, worker_id="w2", token=k2)["outcome"] == "SUCCEEDED"
    assert [e["action_id"] for e in effects(provider)] == [a2]


def test_G34_S7_stop_grants_nothing_and_is_audited(env, provider):
    tid, tok = env.running_task()                                                        # izin YOK
    before = (env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0],
              env.conn.execute("SELECT COUNT(*) FROM approvals").fetchone()[0], registry.task_effects(env.conn, tid))
    sid = stop.stop(env.conn, env.clock, "GLOBAL", actor="user", reason="deneme")
    stop.resume(env.conn, env.clock, "GLOBAL", actor="user")
    after = (env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0],
             env.conn.execute("SELECT COUNT(*) FROM approvals").fetchone()[0], registry.task_effects(env.conn, tid))
    assert before == after
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note")
    assert v["state"] == "DENIED"                                                        # durdur/devam yetki doğurmadı
    kinds = [(e["kind"], e["actor"], e["decision"]) for e in audit.entries(env.conn) if e["kind"] in ("stop", "resume")]
    assert kinds == [("stop", "user", "RECORDED"), ("resume", "user", "RECORDED")]
    assert f'"stop_id": {sid}' in audit.entries(env.conn, kind="stop")[0]["detail_json"]
    with pytest.raises(ValueError):
        stop.stop(env.conn, env.clock, "EVERYTHING", actor="user")


def test_G34_S8_project_stop_only_that_project(env, provider):
    env.grant()
    t1, k1, a1 = authorized_note(env, "a", "w1", project_id="PRJ-A")
    t2, k2, a2 = authorized_note(env, "b", "w2", project_id="PRJ-B")
    stop.stop(env.conn, env.clock, "PROJECT", "PRJ-A", actor="user")
    assert env.gw.execute(a1, worker_id="w1", token=k1)["state"] == "PAUSED"
    assert env.gw.execute(a2, worker_id="w2", token=k2)["outcome"] == "SUCCEEDED"
    assert stop.blocking(env.conn, task_id=t1, agent_id="sample_agent", project_id="PRJ-A") == "PROJECT:PRJ-A"
    assert stop.blocking(env.conn, task_id=t2, agent_id="sample_agent", project_id="PRJ-B") is None


def test_G34_S9_tool_and_provider_quarantine(env, provider):
    env.grant()
    t1, k1, a1 = authorized_note(env, "a", "w1")
    stop.stop(env.conn, env.clock, "TOOL", "fake.note", actor="user", reason="karantina")
    assert env.gw.execute(a1, worker_id="w1", token=k1)["state"] == "PAUSED"
    t2, k2 = env.running_task(worker="w2")
    other = env.propose(t2, k2, "fake.shred", worker="w2", target="note:z", target_type="note")
    assert env.gw.execute(other["action_id"], worker_id="w2", token=k2)["outcome"] == "SUCCEEDED"   # başka araç sürer
    stop.stop(env.conn, env.clock, "TOOL", "fake.*", actor="user", reason="sağlayıcı karantinası")
    t3, k3 = env.running_task(worker="w3")
    q = env.propose(t3, k3, "fake.shred", worker="w3", target="note:y", target_type="note")
    assert env.gw.execute(q["action_id"], worker_id="w3", token=k3)["state"] == "PAUSED"
    assert len(effects(provider)) == 1


def test_stopped_task_cannot_be_claimed_and_paused_task_returns_on_resume(env):
    tid, tok = env.running_task()
    stop.stop(env.conn, env.clock, "TASK", tid, actor="user")
    env.pulse.transition(tid, "PAUSED", actor="worker:w1", worker_id="w1", token=tok)
    env.pulse.sweep()
    assert env.pulse.get_task(tid)["state"] == "PAUSED" and env.pulse.claim_next("w2") is None
    stop.resume(env.conn, env.clock, "TASK", tid, actor="user")
    env.pulse.sweep()
    assert env.pulse.get_task(tid)["state"] == "READY"
    with pytest.raises(PulseError):
        env.pulse.checkpoint(tid, "w1", tok, {})                                         # eski lease geri gelmez
    assert env.pulse.claim_next("w2")["token"] == tok + 1
