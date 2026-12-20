"""G03 — Dış eylemde idempotency (ayrı süreçteki sahte sağlayıcıyla)."""
import pytest

from kernel.gateways.action import GatewayError
from kernel.pulse import PulseError, evidence
from tests.conftest import KILLED, run_py
from tests.fake_provider.server import effects, set_down, set_modes


def authorized_send(env, key="k1", tool="fake.send", **kw):
    tid, tok = env.running_task(worker=f"w-{key}")
    v = env.propose(tid, tok, tool, key=key, worker=f"w-{key}", body="merhaba", **kw)
    if v["state"] == "WAITING_APPROVAL":
        env.approve(v["action_id"])
        tok = env.reclaim(tid, f"w-{key}")
    assert env.gw.view(v["action_id"])["state"] == "AUTHORIZED"
    return tid, tok, v["action_id"], f"w-{key}"


def attempts(env, tid):
    return [dict(r) for r in env.conn.execute("SELECT action_id, attempt, state, outcome, idempotency_key, logical_key, retry_of "
                                              "FROM actions WHERE task_id=? ORDER BY attempt", (tid,))]


def test_G03_S1_done_but_reply_lost_reconciles_to_succeeded(env, provider):
    env.grant()
    tid, tok, aid, w = authorized_send(env)
    set_modes(provider, send=["do_then_drop"], query=["drop"])            # ilk mutabakat denemesi de başarısız
    v = env.gw.execute(aid, worker_id=w, token=tok)
    assert v["state"] == "UNKNOWN" and env.pulse.get_task(tid)["state"] == "RECONCILING"
    env.gw.tick()                                                         # mutabakat sağlayıcıyı sorgular
    v = env.gw.view(aid)
    assert (v["state"], v["outcome"]) == ("FINALIZED", "SUCCEEDED")
    assert len(effects(provider)) == 1 and len(attempts(env, tid)) == 1   # ikinci gönderim yok
    assert [e["source_ref"] for e in evidence.for_task(env.conn, tid)] == [f"action:{aid}"]


def test_G03_S2_not_done_and_reply_lost_opens_new_record_same_logical_key(env, provider):
    env.grant()
    tid, tok, aid, w = authorized_send(env)
    set_modes(provider, send=["drop"])
    assert env.gw.execute(aid, worker_id=w, token=tok)["state"] in ("UNKNOWN", "FINALIZED")
    env.gw.tick()
    a1, a2 = attempts(env, tid)
    assert (a1["state"], a1["outcome"]) == ("FINALIZED", "NOT_EXECUTED")
    assert a2["logical_key"] == a1["logical_key"] and a2["attempt"] == 2 and a2["retry_of"] == aid
    assert a2["idempotency_key"] != a1["idempotency_key"]
    assert a2["state"] == "WAITING_APPROVAL" and effects(provider) == []  # yeni kayıt baştan yetkilendirilir
    env.approve(a2["action_id"])
    tok = env.reclaim(tid, w)
    assert env.gw.execute(a2["action_id"], worker_id=w, token=tok)["outcome"] == "SUCCEEDED"
    assert len(effects(provider)) == 1                                    # toplam dış etki bir


def test_G03_S3_same_idempotency_key_returns_first_result(env, provider):
    env.grant()
    tid, tok, aid, w = authorized_send(env)
    first = env.gw.execute(aid, worker_id=w, token=tok)
    assert first["outcome"] == "SUCCEEDED"
    again = env.propose(tid, tok, "fake.send", key="k1", worker=w, body="merhaba")
    assert again["action_id"] == aid and again["result"] == first["result"] and again["state"] == "FINALIZED"
    assert env.gw.execute(aid, worker_id=w, token=tok)["state"] == "FINALIZED"
    assert len(effects(provider)) == 1 and len(attempts(env, tid)) == 1
    with pytest.raises(GatewayError, match="farklı içerikle"):           # aynı anahtar, farklı içerik: reddedilir
        env.propose(tid, tok, "fake.send", key="k1", worker=w, body="BAŞKA içerik")


def test_G03_S3_same_key_while_pending_does_not_duplicate(env, provider):
    env.grant()
    tid, tok = env.running_task()
    a = env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="x")
    b = env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="x")
    assert a["action_id"] == b["action_id"] and len(attempts(env, tid)) == 1


SCRIPT = """
import os
from pathlib import Path
from kernel.clock import FakeClock
from kernel.capability_factory import tools
from kernel.gateways.action import ActionGateway
from kernel.guardian.keys import FileKeyStore, Keys
from kernel.pulse import Pulse
from kernel.storage import connect
tools.load_extra_adapters()
home = Path({home!r}); clock = FakeClock({now}); conn = connect(home / 'control.db')
gw = ActionGateway(conn, clock, Keys(conn, clock, FileKeyStore(home / 'root.key')), Pulse(conn, clock, lease_ttl_ms=60000), home)
{body}
"""


@pytest.mark.parametrize("point,done", [("gateway.after_dispatch_commit", False), ("gateway.after_provider_call", True),
                                        ("gateway.result.before_commit", True)])
def test_G03_S4_killed_between_dispatch_and_result_goes_to_reconciliation(env, provider, point, done):
    env.grant()
    tid, tok, aid, w = authorized_send(env)
    script = lambda body: SCRIPT.format(home=str(env.home), now=env.clock.now_ms(), body=body)
    r = run_py(script(f"gw.execute({aid!r}, worker_id={w!r}, token={tok})"), env={**env.proc_env(), "MENTIS_CRASH_AT": point})
    assert r.returncode == KILLED, r.stderr
    assert env.gw.view(aid)["state"] == "DISPATCHED"                      # sonuç kaydı yok
    assert len(effects(provider)) == (1 if done else 0)
    with pytest.raises(PulseError):                                       # bilinmeyen sonuç varken VERIFYING yok
        env.pulse.transition(tid, "VERIFYING", actor="w", worker_id=w, token=tok)
    r = run_py(script("print(gw.recover()); gw.tick()"), env=env.proc_env())   # yeniden başlatma
    assert r.returncode == 0 and aid in r.stdout, r.stderr
    v = env.gw.view(aid)
    assert (v["state"], v["outcome"]) == ("FINALIZED", "SUCCEEDED" if done else "NOT_EXECUTED")
    assert len(effects(provider)) == (1 if done else 0)                   # körlemesine tekrar yok
    kinds = [e for e in env.conn.execute("SELECT type FROM events WHERE json_extract(record_json,'$.refs.action_id')=? ORDER BY seq", (aid,))]
    assert [k[0] for k in kinds][-4:] == ["action.dispatched", "action.unknown", "action.reconciled", "action.finalized"]
    if not done:
        assert attempts(env, tid)[1]["state"] == "WAITING_APPROVAL"


def test_G03_S5_provider_unreachable_stays_unknown(env, provider):
    env.grant()
    tid, tok, aid, w = authorized_send(env)
    set_modes(provider, send=["do_then_drop"])
    set_down(provider, True)
    assert env.gw.execute(aid, worker_id=w, token=tok)["state"] == "UNKNOWN"
    for _ in range(3):
        env.gw.tick()
    v = env.gw.view(aid)
    assert v["state"] == "UNKNOWN" and "mutabakat yapılamadı" in v["reason"]
    assert env.pulse.get_task(tid)["state"] == "RECONCILING"
    assert env.pulse.claim_next(w) is None                                # mutabakat bitmeden görev alınamaz
    for to in ("VERIFYING", "RUNNING"):
        with pytest.raises(PulseError):
            env.pulse.transition(tid, to, actor="x", system=True)
    assert len(attempts(env, tid)) == 1 and effects(provider) == []
    set_down(provider, False)                                             # sağlayıcı döndü: etki yokmuş
    env.gw.tick()
    assert env.gw.view(aid)["outcome"] == "NOT_EXECUTED"
    assert env.pulse.claim_next(w)["task_id"] == tid                      # görev RECONCILING'den sürer


def test_G03_S6_retry_of_irreversible_unkeyed_tool_needs_fresh_approval(env, provider):
    """O-41: mutabakat "yok" dese bile, geri alınamaz ve sağlayıcı anahtarı olmayan araçta yeni deneme taze onay ister."""
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.shred", target="note:1", target_type="note")
    assert (v["risk"], v["state"]) == ("R1", "AUTHORIZED")                # ilk deneme izin kapsamında otomatik
    set_modes(provider, send=["drop"])
    env.gw.execute(v["action_id"], worker_id="w1", token=tok)
    env.gw.tick()
    a1, a2 = attempts(env, tid)
    assert a1["outcome"] == "NOT_EXECUTED" and a2["state"] == "WAITING_APPROVAL"
    assert "taze onay" in env.gw.view(a2["action_id"])["reason"] and effects(provider) == []
    # karşılaştırma: geri alınabilir + sağlayıcı anahtarlı araçta yeni deneme yine otomatik
    tid2, tok2 = env.running_task(worker="w2")
    n = env.propose(tid2, tok2, "fake.note", worker="w2", target="note:2", target_type="note")
    set_modes(provider, send=["drop"])
    env.gw.execute(n["action_id"], worker_id="w2", token=tok2)
    env.gw.tick()
    assert [a["state"] for a in attempts(env, tid2)] == ["FINALIZED", "AUTHORIZED"]


def test_delay_beyond_timeout_is_unknown_then_reconciled(env, provider, monkeypatch):
    monkeypatch.setenv("MENTIS_FAKE_TIMEOUT", "0.2")
    env.grant()
    tid, tok, aid, w = authorized_send(env)
    set_modes(provider, send=["delay:600"])
    assert env.gw.execute(aid, worker_id=w, token=tok)["state"] in ("UNKNOWN", "FINALIZED")
    import time
    time.sleep(0.8)
    env.gw.tick()
    assert env.gw.view(aid)["outcome"] == "SUCCEEDED" and len(effects(provider)) == 1


def test_definitive_rejection_is_failed_not_unknown(env, provider):
    env.grant()
    tid, tok, aid, w = authorized_send(env)
    set_modes(provider, send=["reject"])
    v = env.gw.execute(aid, worker_id=w, token=tok)
    assert (v["state"], v["outcome"]) == ("FINALIZED", "FAILED")
    assert effects(provider) == [] and evidence.for_task(env.conn, tid) == []
    v2 = env.propose(tid, tok, "fake.send", key="k1", worker=w, body="merhaba")       # yeniden deneme yeni kayıttır
    assert v2["action_id"] != aid and v2["attempt"] == 2


def test_max_attempts_bounds_retries(env, provider):
    env.grant()
    tid, tok = env.running_task()
    for i in range(3):
        v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note")
        assert v["attempt"] == i + 1
        set_modes(provider, send=["reject"])
        env.gw.execute(v["action_id"], worker_id="w1", token=tok)
    with pytest.raises(GatewayError, match="deneme tükendi"):
        env.propose(tid, tok, "fake.note", target="note:1", target_type="note")


def test_stale_worker_cannot_propose_or_execute(env, provider, clock):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note")
    clock.advance(61_000)
    env.pulse.sweep()
    new = env.pulse.claim_next("w2")
    assert new["token"] == tok + 1
    for call in (lambda: env.gw.execute(v["action_id"], worker_id="w1", token=tok),
                 lambda: env.propose(tid, tok, "fake.note", key="z", target="note:9", target_type="note")):
        with pytest.raises(PulseError):
            call()
    assert effects(provider) == []
    assert env.gw.execute(v["action_id"], worker_id="w2", token=new["token"])["outcome"] == "SUCCEEDED"
