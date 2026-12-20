"""G43 — Kimlik doğrulama ve onay bağlama (sahte kimlik sağlayıcıyla; gerçek Touch ID elle tatbikattır)."""
import base64
import json

import pytest

from kernel import contracts as C
from kernel.guardian import audit, payloads, stop
from kernel.guardian.approval import ApprovalRejected
from tests.env import SoftwareSigner
from tests.fake_provider.server import effects


@pytest.fixture
def waiting(env, provider):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.send", body="Sayın Alice, teklifimiz ektedir.")
    assert v["state"] == "WAITING_APPROVAL"
    return tid, v["action_id"]


def rejected(env, aid, approval_record, code):
    with pytest.raises(ApprovalRejected) as ei:
        env.gw.approve(aid, approval_record)
    assert ei.value.code == code, ei.value
    last = [e for e in audit.entries(env.conn, kind="approval.rejected") if e["subject"] == aid][-1]
    assert last["decision"] == "DENY" and code in last["reason"]


def r3_waiting(env):
    """R3 eylem: alıcı daha önce kullanılmış (ilk kullanım yükseltmesi yok)."""
    env.conn.execute("INSERT INTO seen_targets VALUES ('fake.send','contact:carol','ACT-OLD',0)")
    tid, tok = env.running_task(worker="w9")
    v = env.propose(tid, tok, "fake.send", key="r3", target="contact:carol", worker="w9", body="x")
    assert (v["risk"], v["state"]) == ("R3", "WAITING_APPROVAL")
    return v["action_id"]


def test_G43_S1_R3_without_local_reauth_rejected(env, provider):
    env.grant()
    aid = r3_waiting(env)
    session = SoftwareSigner("session-key", presence_bound=False)          # kimlik doğrulama yapmayan anahtar
    env.control("device.enroll", session.device())
    rejected(env, aid, session.sign(env.gw.approval_template(aid, session.device_id)), "no_reauth")
    unsigned = {**env.gw.approval_template(aid, env.signer.device_id), "signature": "yok"}
    rejected(env, aid, unsigned, "bad_signature")
    assert env.gw.view(aid)["state"] == "WAITING_APPROVAL" and effects(provider) == []


def test_G43_S2_payload_changed_after_approval_request(env, provider, waiting):
    tid, aid = waiting
    signed = env.signer.sign(env.gw.approval_template(aid, env.signer.device_id))
    rec = json.loads(env.conn.execute("SELECT record_json FROM actions WHERE action_id=?", (aid,)).fetchone()[0])
    ref = rec["operation"]["encrypted_payload_ref"]
    p = payloads.get(env.conn, env.keys, ref)
    p["body"] = p["body"].replace("teklifimiz", "teklifimiZ")              # tek karakter
    gen, nonce, ct = env.keys.seal(payloads.PURPOSE, C.canonical_bytes(p), ref)
    env.conn.execute("UPDATE payloads SET key_generation=?, nonce=?, ciphertext=? WHERE ref=?", (gen, nonce, ct, ref))
    rejected(env, aid, signed, "payload_mismatch")
    assert env.gw.view(aid)["state"] == "WAITING_APPROVAL" and effects(provider) == []


def test_G43_S2_payload_changed_after_authorization_not_executed(env, provider, waiting):
    tid, aid = waiting
    env.approve(aid)
    tok = env.reclaim(tid)
    rec = json.loads(env.conn.execute("SELECT record_json FROM actions WHERE action_id=?", (aid,)).fetchone()[0])
    ref = rec["operation"]["encrypted_payload_ref"]
    p = payloads.get(env.conn, env.keys, ref)
    gen, nonce, ct = env.keys.seal(payloads.PURPOSE, C.canonical_bytes({**p, "body": p["body"] + "."}), ref)
    env.conn.execute("UPDATE payloads SET key_generation=?, nonce=?, ciphertext=? WHERE ref=?", (gen, nonce, ct, ref))
    out = env.gw.execute(aid, worker_id="w1", token=tok)
    assert out["state"] == "DENIED" and "payload" in out["reason"] and effects(provider) == []


def test_G43_S2_ciphertext_bitflip_fails_closed(env, provider, waiting):
    tid, aid = waiting
    env.approve(aid)
    tok = env.reclaim(tid)
    ct = bytearray(env.conn.execute("SELECT ciphertext FROM payloads").fetchone()[0])
    ct[5] ^= 0x01
    env.conn.execute("UPDATE payloads SET ciphertext=?", (bytes(ct),))
    out = env.gw.execute(aid, worker_id="w1", token=tok)
    assert out["state"] == "DENIED" and effects(provider) == []


def test_G43_S3_expired_approval(env, provider, waiting, clock):
    tid, aid = waiting
    signed = env.signer.sign(env.gw.approval_template(aid, env.signer.device_id))
    clock.advance(600_001)
    rejected(env, aid, signed, "expired")
    assert env.gw.view(aid)["state"] == "EXPIRED"
    assert env.pulse.get_task(tid)["state"] == "READY" and effects(provider) == []
    assert env.conn.execute("SELECT COUNT(*) FROM approvals WHERE subject_id=?", (aid,)).fetchone()[0] == 0


def test_G43_S3_validity_longer_than_policy_rejected(env, waiting):
    tid, aid = waiting
    t = env.gw.approval_template(aid, env.signer.device_id)
    t["expires_at"] = env.clock.iso(env.clock.now_ms() + 365 * 86_400_000)
    rejected(env, aid, env.signer.sign(t), "bad_validity")


def test_G43_S4_approval_cannot_be_used_twice(env, provider, waiting):
    tid, aid = waiting
    signed = env.signer.sign(env.gw.approval_template(aid, env.signer.device_id))
    env.gw.approve(aid, signed)
    rejected(env, aid, signed, "not_waiting")
    # Eylem durdurma nedeniyle yeniden onay beklemeye dönse bile eski onay yeniden kullanılamaz.
    stop.stop(env.conn, env.clock, "TASK", tid, actor="user")
    env.gw.tick()
    assert env.gw.view(aid)["state"] == "PAUSED"
    stop.resume(env.conn, env.clock, "TASK", tid, actor="user")
    env.gw.tick()
    assert env.gw.view(aid)["state"] == "WAITING_APPROVAL"
    rejected(env, aid, signed, "already_used")
    assert env.gw.view(aid)["state"] == "WAITING_APPROVAL" and effects(provider) == []


def test_G43_S5_approval_moved_to_other_action(env, provider, waiting):
    tid, aid = waiting
    tid2, tok2 = env.running_task(worker="w2")
    other = env.propose(tid2, tok2, "fake.send", worker="w2", key="k2", body="Sayın Alice, teklifimiz ektedir.")["action_id"]
    signed_for_first = env.signer.sign(env.gw.approval_template(aid, env.signer.device_id))
    rejected(env, other, signed_for_first, "wrong_action")
    rejected(env, other, {**signed_for_first, "action_id": other}, "bad_signature")     # kimliği değiştirmek imzayı bozar
    assert env.gw.view(other)["state"] == "WAITING_APPROVAL" and effects(provider) == []


def test_G43_S6_invalid_signature(env, provider, waiting):
    tid, aid = waiting
    t = env.gw.approval_template(aid, env.signer.device_id)
    good = env.signer.sign(t)
    sig = bytearray(base64.b64decode(good["signature"]))
    sig[-1] ^= 1
    rejected(env, aid, {**good, "signature": base64.b64encode(bytes(sig)).decode()}, "bad_signature")
    rejected(env, aid, SoftwareSigner(env.signer.device_id).sign(t), "bad_signature")   # başka anahtar, aynı cihaz adı
    rejected(env, aid, SoftwareSigner("kayitsiz-cihaz").sign({**t, "device_id": "kayitsiz-cihaz"}), "unknown_device")
    rejected(env, aid, {**good, "expires_at": env.clock.iso(env.clock.now_ms() + 599_000)}, "bad_signature")
    rejected(env, aid, {k: v for k, v in good.items() if k != "single_use"}, "malformed")
    assert effects(provider) == []


def test_G43_S6_revoked_device(env, waiting):
    tid, aid = waiting
    signed = env.signer.sign(env.gw.approval_template(aid, env.signer.device_id))
    env.conn.execute("UPDATE devices SET revoked_ms=1")
    rejected(env, aid, signed, "unknown_device")


def test_G43_S7_valid_approval_executes_once_and_is_consumed(env, provider, waiting):
    tid, aid = waiting
    v = env.approve(aid)
    assert v["state"] == "AUTHORIZED"
    (row,) = env.conn.execute("SELECT * FROM approvals WHERE subject_id=?", (aid,)).fetchall()
    a = env.gw.get(aid)
    assert a["authorization"]["approval_id"] == row["approval_id"] and row["consumed_ms"] == env.clock.now_ms()
    C.validate("approval", json.loads(row["record_json"]))
    tok = env.reclaim(tid)
    assert env.gw.execute(aid, worker_id="w1", token=tok)["outcome"] == "SUCCEEDED"
    assert env.gw.execute(aid, worker_id="w1", token=tok)["state"] == "FINALIZED"       # ikinci çağrı yeniden göndermez
    assert len(effects(provider)) == 1


def test_G43_S8_R4_with_remote_passkey_rejected(env, provider, waiting):
    tid, aid = waiting
    assert env.gw.view(aid)["risk"] == "R4"
    remote = SoftwareSigner("iphone-companion", presence_bound=True, kind="REMOTE_PASSKEY")
    env.control("device.enroll", remote.device())
    t = env.gw.approval_template(aid, remote.device_id, auth_method="PASSKEY_REMOTE")
    rejected(env, aid, remote.sign(t), "auth_method")
    # uzak cihaz kendini LOCAL_REAUTH diye sunamaz
    rejected(env, aid, remote.sign({**t, "auth_method": "LOCAL_REAUTH"}), "auth_method")
    # yerel cihaz PASSKEY_REMOTE diye sunulamaz
    rejected(env, aid, env.signer.sign({**env.gw.approval_template(aid, env.signer.device_id), "auth_method": "PASSKEY_REMOTE"}), "auth_method")
    assert env.gw.view(aid)["state"] == "WAITING_APPROVAL" and effects(provider) == []
    # aynı uzak cihaz R3'ü onaylayabilir: kural sınıfa bağlıdır
    r3 = r3_waiting(env)
    assert env.gw.approve(r3, remote.sign(env.gw.approval_template(r3, remote.device_id, auth_method="PASSKEY_REMOTE")))["state"] == "AUTHORIZED"


def test_user_can_reject(env, provider, waiting):
    tid, aid = waiting
    assert env.gw.reject(aid)["state"] == "DENIED"
    assert env.pulse.get_task(tid)["state"] == "PLANNED" and effects(provider) == []


def test_approval_binds_tool_target_account_and_risk(env, waiting):
    tid, aid = waiting
    h = env.gw.binding_hash(aid)
    for patch in ({"operation": {"target_ref": "contact:mallory"}}, {"operation": {"external_account_ref": "acct-2"}},
                  {"operation": {"tool": "fake.pay"}}, {"guardian_assessment": {"level": "R3"}},
                  {"requested_by": {"agent_id": "other"}}):
        saved = env.conn.execute("SELECT record_json FROM actions WHERE action_id=?", (aid,)).fetchone()[0]
        env.gw._patch_record(aid, **patch)
        assert env.gw.binding_hash(aid) != h, patch
        env.conn.execute("UPDATE actions SET record_json=? WHERE action_id=?", (saved, aid))
    assert env.gw.binding_hash(aid) == h
