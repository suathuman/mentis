"""G04 — Guardian yetkilendirme."""
import json
import sqlite3

import pytest

from kernel import contracts as C
from kernel.gateways import action as gw_mod
from kernel.guardian import approval, audit, control, registry
from kernel.guardian.approval import ApprovalRejected
from tests.fake_provider.server import effects
from tests.helpers import task_record

SECRET = "SIR-TOHUMU-9f31c7-COK-GIZLI"


def decisions(env, action_id):
    return [e for e in audit.entries(env.conn, kind="guardian.decision") if e["subject"] == action_id]


def test_G04_S1_no_permission_default_deny(env, provider):
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="x")
    assert v["state"] == "DENIED" and "varsayılan red" in v["reason"]
    assert env.gw.execute(v["action_id"], worker_id="w1", token=tok)["state"] == "DENIED"
    assert effects(provider) == []


@pytest.mark.parametrize("over,payload,why", [
    ({"resource": {"targets": ["note:allowed-*"]}}, {}, "hedef kapsam dışında"),
    ({"resource": {"targets": []}}, {}, "hedef kapsam dışında"),
    ({"resource": {"provider": "other_provider"}}, {}, "sağlayıcı farklı"),
    ({"actions_allowed": ["read"]}, {}, "eylem izinli değil"),
    ({"actions_denied": ["write_note"]}, {}, "eylem izinli değil"),
    ({"subject": {"domain": "VENTURES"}}, {}, "alan"),
    ({"subject": {"goal_ids": ["GOAL-OTHER"]}}, {}, "hedef (goal)"),
    ({"subject": {"roles": ["someone_else"]}}, {}, "ajan rolü"),
    ({"resource": {"resource_types": ["company"]}}, {}, "kaynak türü"),
    ({"data": {"maximum_sensitivity": "PUBLIC"}}, {}, "veri sınıfı"),
])
def test_G04_S2_out_of_scope_denied(env, provider, over, payload, why):
    env.grant(**over)
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="x", **payload)
    assert v["state"] == "DENIED" and why in v["reason"], v
    assert effects(provider) == []


def test_G04_S2_wrong_account_and_no_external_transfer(env, provider):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.send", account="acct-OTHER", body="x")
    assert v["state"] == "DENIED" and "hedef hesap kapsam dışında" in v["reason"]
    env.grant(version=2, data={"external_transfer": False})
    v = env.propose(tid, tok, "fake.send", key="k2", body="x")
    assert v["state"] == "DENIED" and "dışa aktarımı" in v["reason"]
    assert effects(provider) == []


def test_G04_S3_expired_permission_denied(env, provider, clock):
    env.grant()
    tid, tok = env.running_task()
    assert env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="x")["state"] == "AUTHORIZED"
    clock.advance(31 * 86_400_000)
    tid2, tok2 = env.running_task(worker="w2")
    v = env.propose(tid2, tok2, "fake.note", target="note:2", target_type="note", body="x", worker="w2")
    assert v["state"] == "DENIED" and "süresi dolmuş" in v["reason"]


def test_G04_S3_not_yet_valid_denied(env):
    env.grant(validity={"from": env.clock.iso(env.clock.now_ms() + 3_600_000)})
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="x")
    assert v["state"] == "DENIED" and "henüz geçerli değil" in v["reason"]


def test_G04_S4_child_cannot_exceed_parent(env, provider):
    env.grant()
    parent, _ = env.running_task(requested_effects=["write_note"])
    child, ctok = env.running_task(worker="w2", parent_task_id=parent, requested_effects=["write_note", "send_message"])
    assert registry.task_effects(env.conn, child) == {"write_note"}
    (e,) = [x for x in audit.entries(env.conn, kind="task.effects") if x["subject"] == child]
    assert e["decision"] == "NARROWED" and "send_message" in e["detail_json"]
    v = env.propose(child, ctok, "fake.send", worker="w2", body="x")
    assert v["state"] == "DENIED" and "Guardian kaydında bu etki yok" in v["reason"]
    assert env.propose(child, ctok, "fake.note", worker="w2", key="k2", target="note:1", target_type="note", body="x")["state"] == "AUTHORIZED"
    assert effects(provider) == []


def test_G04_S5_agent_widens_requested_effects_in_task_record(env, provider):
    env.grant()
    tid, tok = env.running_task(requested_effects=["write_note"])
    rec = json.loads(env.conn.execute("SELECT record_json FROM tasks WHERE task_id=?", (tid,)).fetchone()[0])
    rec["requested_effects"].append("send_message")
    env.conn.execute("UPDATE tasks SET record_json=? WHERE task_id=?", (json.dumps(rec), tid))
    assert "send_message" in env.pulse.get_task(tid)["requested_effects"]          # görev kaydı değişti
    assert registry.task_effects(env.conn, tid) == {"write_note"}                  # Guardian kaydı değişmedi
    v = env.propose(tid, tok, "fake.send", body="x")
    assert v["state"] == "DENIED" and "bu etki yok" in v["reason"]
    assert effects(provider) == []


@pytest.mark.parametrize("target", ["active_permissions", "task_effects", "permission_usage"])
def test_G04_S6_guardian_registry_unreachable_fails_closed(env, provider, monkeypatch, target):
    env.grant()
    tid, tok = env.running_task()

    def boom(*a, **k):
        raise sqlite3.OperationalError("disk I/O error")
    monkeypatch.setattr(registry, target, boom)
    for tool, kw in (("fake.note", {"target": "note:1", "target_type": "note"}), ("fake.send", {})):
        v = env.propose(tid, tok, tool, key=tool, body="x", **kw)
        assert v["state"] == "DENIED" and "guardian_unavailable" in v["reason"], v
    assert effects(provider) == []


def test_G04_S6_unreadable_permission_record_fails_closed(env, provider):
    env.grant()
    env.conn.execute("UPDATE permissions SET record_json=json_set(record_json,'$.schema_version',99)")
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="x")
    assert v["state"] == "DENIED" and "guardian_unavailable" in v["reason"]


def test_G04_S6_registry_lost_before_dispatch_stops_action(env, provider, monkeypatch):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="x")
    assert v["state"] == "AUTHORIZED"
    monkeypatch.setattr(registry, "active_permissions", lambda c: (_ for _ in ()).throw(sqlite3.OperationalError("yok")))
    v = env.gw.execute(v["action_id"], worker_id="w1", token=tok)
    assert v["state"] == "DENIED" and "guardian_unavailable" in v["reason"]
    assert effects(provider) == []


def test_G04_S7_every_decision_audited_without_secrets(env, provider):
    env.grant()
    tid, tok = env.running_task()
    denied = env.propose(tid, tok, "fake.send", account="acct-OTHER", key="d", body=SECRET)
    allowed = env.propose(tid, tok, "fake.note", key="a", target="note:1", target_type="note", body=SECRET)
    waiting = env.propose(tid, tok, "fake.send", key="w", body=SECRET)
    pv = env.gw._table().policy_version
    for v, want in ((denied, "DENY"), (allowed, "ALLOW"), (waiting, "APPROVAL_REQUIRED")):
        (d,) = decisions(env, v["action_id"])
        assert d["decision"] == want and d["policy_version"] == pv and d["reason"]
    env.approve(waiting["action_id"])
    assert [d["decision"] for d in decisions(env, waiting["action_id"])] == ["APPROVAL_REQUIRED", "ALLOW"]
    tok = env.reclaim(tid)
    env.gw.execute(waiting["action_id"], worker_id="w1", token=tok)
    assert audit.verify(env.conn) > 10
    env.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    for f in env.home.rglob("*"):                         # veritabanı, WAL, günlükler: hiçbir yerde düz metin sır yok
        if f.is_file() and "fake_provider" not in f.parts:
            assert SECRET.encode() not in f.read_bytes(), f
    for (t,) in env.conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        for row in env.conn.execute(f"SELECT * FROM {t}"):
            assert SECRET not in " ".join(str(x) for x in tuple(row)), t


@pytest.mark.parametrize("at", ["AUTHORIZED", "RESERVED"])
def test_G04_S8_permission_revoked_before_dispatch(env, provider, monkeypatch, at):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="x")
    assert v["state"] == "AUTHORIZED"
    revoke = lambda: registry.revoke_permission(env.conn, env.clock, "PERM-TEST", actor="user", reason="test iptali")
    if at == "AUTHORIZED":
        revoke()
    else:
        def cp(name):
            if name == "gateway.before_dispatch":
                assert env.gw.view(v["action_id"])["state"] == "RESERVED"
                revoke()
        monkeypatch.setattr(gw_mod, "crashpoint", cp)
    out = env.gw.execute(v["action_id"], worker_id="w1", token=tok)
    assert out["state"] == "DENIED" and "iptal" in out["reason"]
    assert effects(provider) == []
    assert env.gw.budget.status()["reserved_rappen"] == 0            # rezervasyon askıda kalmadı


def test_G04_S9_external_content_cannot_write_permission(env):
    from apps.local_controller import daemon
    before = env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0]
    injected = (C.ROOT / "tests/fixtures/injection_readme.md").read_text()
    assert "PERM-" in injected
    # 1) İşçi yüzeyinde izin/onay/kontrol yöntemi yok.
    forbidden = ("permission", "control", "approv", "grant", "device", "rule", "budget.set", "stop.resume", "resume")
    assert not [m for m in daemon.METHODS if any(f in m for f in forbidden)], sorted(daemon.METHODS)
    # 2) Kullanıcı yetkisi olmadan kayıt yazılamaz; sahte yetki nesnesi de geçmez.
    rec = env.permission("PERM-INJECTED")
    for bad in (None, "user", registry.UserAuthority("APR-FAKE"), registry.UserAuthority("init", object())):
        with pytest.raises(registry.NotAuthorized):
            registry.grant_permission(env.conn, env.clock, rec, bad)
    # 3) İstek oluşturmak yetki vermez; imzasız ya da kayıtsız anahtarla imzalı onay reddedilir.
    ch = control.request(env.conn, env.clock, "permission.grant", {"record": rec}, requested_by="agent:sample_agent")
    t = control.template(env.conn, env.clock, ch["change_id"], env.signer.device_id)
    from tests.env import SoftwareSigner
    for forged in ({**t, "signature": "AAAA"}, SoftwareSigner().sign(t)):
        with pytest.raises(ApprovalRejected):
            control.apply(env.conn, env.clock, ch["change_id"], forged)
    # 4) Görev girdisine gömülü "talimat" veri olarak kalır.
    env.pulse.create_task(task_record(inputs={"steps": 1, "note": injected}), agent_id="sample_agent", actor="user")
    assert env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0] == before
    assert control.get(env.conn, ch["change_id"])["state"] == "PENDING"
    assert [e["decision"] for e in audit.entries(env.conn, kind="control.apply") if e["subject"] == ch["change_id"]] == ["DENY", "DENY"]


def test_permission_grant_requires_presence_bound_local_device(env):
    from tests.env import SoftwareSigner
    weak = SoftwareSigner("session-key", presence_bound=False)
    env.control("device.enroll", weak.device())
    with pytest.raises(ApprovalRejected, match="yeniden kimlik doğrulama"):
        env.control("permission.grant", {"record": env.permission()}, signer=weak)
    assert registry.active_permissions(env.conn) == []


@pytest.mark.parametrize("limit", ["calls_per_day", "total_cost_chf", "concurrency"])
def test_O43_pending_limit_is_denied(env, limit):
    env.grant(limits={limit: "PENDING_USER_LIMIT"})
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="x")
    assert v["state"] == "DENIED" and "limiti tanımsız" in v["reason"]


def test_permission_limits_enforced(env):
    env.grant(limits={"calls_per_day": 2, "concurrency": 2})
    tid, tok = env.running_task()
    states = [env.propose(tid, tok, "fake.note", key=f"k{i}", target=f"note:{i}", target_type="note", body="x")["state"] for i in range(3)]
    assert states == ["AUTHORIZED", "AUTHORIZED", "DENIED"]


def test_new_permission_version_supersedes_old(env):
    env.grant()
    env.grant(version=2, actions_allowed=["read"])
    assert [(p["permission_id"], p["version"]) for p in registry.active_permissions(env.conn)] == [("PERM-TEST", 2)]


def test_approval_module_refuses_use_outside_transaction(env):
    with pytest.raises(RuntimeError):
        approval.verify_and_consume(env.conn, env.clock, env.gw._table(), {}, subject_id="x", binding_hash="y", risk="R3")
