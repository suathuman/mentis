from tests.fake_provider.server import effects


def test_send_needs_approval_then_executes_once(env, provider):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, body="merhaba")
    assert v["state"] == "WAITING_APPROVAL" and v["risk"] == "R4", v   # R3 + ilk kez kullanılan alıcı
    env.approve(v["action_id"])
    tok = env.reclaim(tid)
    v = env.gw.execute(v["action_id"], worker_id="w1", token=tok)
    assert v["state"] == "FINALIZED" and v["outcome"] == "SUCCEEDED", v
    assert len(effects(provider)) == 1
