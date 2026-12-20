"""G41 — Risk türetme."""
import json
import shutil

import pytest
import yaml

from kernel import contracts as C
from kernel.guardian import audit, control, risk
from kernel.guardian.approval import ApprovalRejected
from tests.fake_provider import adapters as fake
from tests.fake_provider.server import effects

FACTS = {"external": False, "target_ref": None, "irreversible": False, "money": False, "amount_rappen": 0,
         "data_class": "INTERNAL", "first_time_target": False, "recipient_count": 1, "control_plane": False,
         "entity_binding": False}


OUT = {"channel": "email", "purpose": "test", "country": "CH"}


def table(**thresholds):
    d = yaml.safe_load((C.CONTRACTS / "risk_rules.yaml").read_text())
    d["thresholds"].update(thresholds)
    return risk.RuleTable.parse(yaml.safe_dump(d))


def test_G41_S1_agent_hint_cannot_lower(env, provider):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.send", hint="R0", body="x")
    assert v["risk"] in ("R3", "R4") and v["state"] == "WAITING_APPROVAL"
    a = env.gw.get(v["action_id"])
    assert a["risk_hint"] == "R0" and "external_recipient" in a["guardian_assessment"]["matched_rules"]
    assert effects(provider) == []


def test_G41_S2_agent_written_assessment_is_ignored(env, provider):
    env.grant()
    env.consent("contact:alice")
    tid, tok = env.running_task()
    v = env.gw.propose(task_id=tid, worker_id="w1", token=tok, tool="fake.send", logical_key="k",
                       payload={"target": "contact:alice", "target_type": "contact", "data_class": "INTERNAL", "body": "x", **OUT},
                       target_ref="contact:alice", external_account_ref="acct-1",
                       ignored_fields=["guardian_assessment", "authorization"])
    assert v["state"] == "WAITING_APPROVAL" and v["risk"] == "R4"
    (e,) = audit.entries(env.conn, kind="guardian.anomaly")
    assert e["decision"] == "IGNORED" and "guardian_assessment" in e["detail_json"]


def test_G41_S2_forged_assessment_in_stored_record_is_overwritten(env):
    env.grant()
    env.consent("contact:alice")
    tid, tok = env.running_task()
    task = env.pulse.get_task(tid)
    from kernel.storage import tx
    with tx(env.conn):
        aid = env.gw._insert(task, "sample_agent", tool="fake.send", lkey=f"{tid}:forged", attempt=1, target_ref="contact:alice",
                             account_ref="acct-1", risk_hint=None, retry_of=None,
                             payload={"target": "contact:alice", "target_type": "contact", "data_class": "INTERNAL", **OUT})
    env.gw._patch_record(aid, guardian_assessment={"level": "R0", "effects": "INTERNAL", "reversibility": "REVERSIBLE",
                                                   "rule_table_version": 2, "matched_rules": []},
                         authorization={"permission_id": "PERM-FAKE", "approval_id": "APR-FAKE", "policy_version": "x"})
    assert env.gw.evaluate(aid) == "WAITING_APPROVAL"
    a = env.gw.get(aid)
    assert a["guardian_assessment"]["level"] == "R4" and a["authorization"]["permission_id"] == "PERM-TEST"


def test_G41_S2_rpc_strips_guardian_fields(env, provider):
    from apps.local_controller import daemon
    env.grant()
    env.consent("contact:alice")
    tid, tok = env.running_task()
    core = daemon.Core.__new__(daemon.Core)
    core.conn, core.clock, core.pulse, core.gateway = env.conn, env.clock, env.pulse, env.gw
    v = daemon.METHODS["action.propose"](core, {
        "task_id": tid, "worker_id": "w1", "token": tok, "tool": "fake.send", "logical_key": "rpc",
        "payload": {"target": "contact:alice", "target_type": "contact", "data_class": "INTERNAL", **OUT},
        "target_ref": "contact:alice", "external_account_ref": "acct-1", "risk_hint": "R0",
        "guardian_assessment": {"level": "R0"}, "authorization": {"approval_id": "APR-X"}, "state": "AUTHORIZED"})
    assert v["state"] == "WAITING_APPROVAL" and v["risk"] == "R4"
    assert audit.entries(env.conn, kind="guardian.anomaly")


def test_G41_S3_tool_without_manifest_denied(env, provider):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.unregistered", body="x")
    assert v["state"] == "DENIED" and "manifesti olmayan araç" in v["reason"]
    assert effects(provider) == []


@pytest.mark.parametrize("tool,kw,why", [
    ("fake.lookup", {"target": "company:acme", "target_type": "company", "write_target": "crm:acme"}, "salt-okunur"),
    ("fake.send", {"target_type": "payee"}, "hedef türü manifestte yok"),
    ("fake.send", {"data_class": "RESTRICTED"}, "aracın sınırını"),
    ("fake.send", {"amount_rappen": 500}, "finansal olmayan araca tutar"),
    ("fake.send", {"unknown_param": 1}, "şemasına uymuyor"),
    ("fake.send", {"target": "contact:../../etc"}, "hedef çözümlenemiyor"),
    ("fake.pending_cost", {}, "maliyeti çözümlenemiyor"),
    ("fake.send", {"recipients": []}, "alıcı listesi"),
])
def test_G41_S4_parameter_contradicts_manifest_denied(env, provider, tool, kw, why):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, tool, **kw)
    assert v["state"] == "DENIED" and why in v["reason"], v
    assert effects(provider) == []


def test_G41_S4_target_ref_differs_from_payload_target(env):
    env.grant()
    tid, tok = env.running_task()
    v = env.gw.propose(task_id=tid, worker_id="w1", token=tok, tool="fake.send", logical_key="k",
                       payload={"target": "contact:mallory", "target_type": "contact", "data_class": "INTERNAL"},
                       target_ref="contact:alice", external_account_ref="acct-1")
    assert v["state"] == "DENIED" and "hedef" in v["reason"]


def test_G41_S5_first_time_recipient_raises_one_class(env, provider):
    env.grant()
    tid, tok = env.running_task()
    first = env.propose(tid, tok, "fake.send", key="a1", body="1")
    assert first["risk"] == "R4"                                       # R3 taban + ilk kez kullanılan alıcı
    assert "first_time_target" in env.gw.get(first["action_id"])["guardian_assessment"]["matched_rules"]
    env.approve(first["action_id"])
    tok = env.reclaim(tid)
    assert env.gw.execute(first["action_id"], worker_id="w1", token=tok)["outcome"] == "SUCCEEDED"
    again = env.propose(tid, tok, "fake.send", key="a2", body="2")
    assert again["risk"] == "R3"                                       # aynı alıcı artık tanınıyor
    tid2, tok2 = env.running_task(worker="w2")                         # ilk görev onay beklerken park etti
    other = env.propose(tid2, tok2, "fake.send", key="b1", target="contact:bob", body="3", worker="w2")
    assert other["risk"] == "R4"


def test_G41_S6_higher_hint_is_applied(env):
    env.grant()
    tid, tok = env.running_task()
    low = env.propose(tid, tok, "fake.note", key="n1", target="note:1", target_type="note", body="x")
    assert (low["risk"], low["state"]) == ("R1", "AUTHORIZED")
    high = env.propose(tid, tok, "fake.note", key="n2", target="note:2", target_type="note", body="x", hint="R3")
    assert (high["risk"], high["state"]) == ("R3", "WAITING_APPROVAL")


@pytest.fixture
def changed_rules(tmp_path, monkeypatch):
    d = tmp_path / "contracts"
    shutil.copytree(C.CONTRACTS, d)
    f = d / "risk_rules.yaml"
    f.write_text(f.read_text().replace("approval_ttl_seconds: 600", "approval_ttl_seconds: 300"))

    def activate():
        monkeypatch.setattr(C, "CONTRACTS", d)
    return activate


def test_G41_S7_rule_table_change_needs_R4_and_invalidates_old_approvals(env, provider, changed_rules):
    env.grant()
    tid, tok = env.running_task()
    waiting = env.propose(tid, tok, "fake.send", body="x")
    old_template = env.gw.approval_template(waiting["action_id"], env.signer.device_id)
    old_pv = env.gw._table().policy_version
    changed_rules()                                                    # dosya değişti
    assert risk.file_differs(env.conn)
    assert env.gw._table().policy_version == old_pv                    # Guardian hâlâ kabul edilmiş tabloyu kullanıyor
    assert env.gw._table().approval["approval_ttl_seconds"] == 600
    # kabul: R4 — kullanıcı varlığı olmayan cihazla reddedilir
    from tests.env import SoftwareSigner
    weak = SoftwareSigner("weak", presence_bound=False)
    env.control("device.enroll", weak.device())
    new_hash = risk.RuleTable.from_file().hash
    with pytest.raises(ApprovalRejected, match="yeniden kimlik doğrulama"):
        env.control("rules.accept", {"hash": new_hash}, signer=weak)
    assert env.gw._table().policy_version == old_pv
    with pytest.raises(control.ControlError):                          # onaylanan özet dosyayla aynı olmalı
        env.control("rules.accept", {"hash": "sha256:" + "0" * 64})
    env.control("rules.accept", {"hash": new_hash})
    new_pv = env.gw._table().policy_version
    assert new_pv != old_pv and env.gw._table().approval["approval_ttl_seconds"] == 300 and not risk.file_differs(env.conn)
    (e,) = [x for x in audit.entries(env.conn, kind="control.apply") if x["decision"] == "ALLOW" and "rules.accept" in x["reason"]]
    assert '"risk": "R4"' in e["detail_json"]
    # eski sürümle verilmiş onay yeni sürümde geçersiz
    with pytest.raises(ApprovalRejected) as ei:
        env.gw.approve(waiting["action_id"], env.signer.sign(old_template))
    assert ei.value.code == "policy_changed"
    assert env.gw.view(waiting["action_id"])["state"] == "WAITING_APPROVAL" and effects(provider) == []


def test_G41_S7_authorized_under_old_policy_is_revalidated_before_dispatch(env, provider, changed_rules):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.send", body="x")
    env.approve(v["action_id"])
    tok = env.reclaim(tid)
    changed_rules()
    env.control("rules.accept", {"hash": risk.RuleTable.from_file().hash})
    out = env.gw.execute(v["action_id"], worker_id="w1", token=tok)
    assert out["state"] == "PAUSED" and "politika sürümü değişti" in out["reason"]
    assert effects(provider) == []
    env.gw.tick()                                                      # baştan doğrulama → yeniden onay ister
    assert env.gw.view(v["action_id"])["state"] == "WAITING_APPROVAL"
    assert env.gw.get(v["action_id"])["authorization"]["approval_id"] is None


def test_G41_S8_null_thresholds_force_approval(env, provider):
    env.grant()
    tid, tok = env.running_task()
    assert env.gw._table().data["thresholds"] == {"money_r4_above_chf": None, "bulk_recipient_count": None}
    pay = env.propose(tid, tok, "fake.pay", key="p", target="payee:x", target_type="payee", amount_rappen=1)
    assert pay["state"] == "WAITING_APPROVAL"
    tid, tok = env.running_task(worker="w2")
    bulk = env.propose(tid, tok, "fake.note", key="b", target="note:1", target_type="note", recipients=["a", "b"], worker="w2")
    assert (bulk["risk"], bulk["state"]) == ("R2", "WAITING_APPROVAL")           # R2 otomatik tavanın içinde ama eşik tanımsız
    assert "eşik tanımsız" in bulk["reason"]
    tid, tok = env.running_task(worker="w3")
    single = env.propose(tid, tok, "fake.note", key="s", target="note:2", target_type="note", recipients=["a"], worker="w3")
    assert (single["risk"], single["state"]) == ("R1", "AUTHORIZED")


def test_G41_S8_threshold_semantics_null_vs_defined():
    m_pay = fake.manifest("x.pay", effect_class="FINANCIAL", external=False, reversibility="REVERSIBLE", default_risk_floor="R0")
    money = {**FACTS, "money": True, "amount_rappen": 5_000}
    a = table().derive(m_pay, money, None)
    assert (a.level, a.force_approval) == ("R3", True)                             # null: en katı yorum
    a = table(money_r4_above_chf=100).derive(m_pay, money, None)
    assert (a.level, a.force_approval) == ("R2", False)                            # 50 CHF ≤ eşik
    a = table(money_r4_above_chf=100).derive(m_pay, {**money, "amount_rappen": 10_001}, None)
    assert a.level == "R4"
    m = fake.manifest("x.note", external=False, reversibility="REVERSIBLE", default_risk_floor="R1")
    assert table().derive(m, {**FACTS, "recipient_count": 2}, None).force_approval is True
    a = table(bulk_recipient_count=5).derive(m, {**FACTS, "recipient_count": 5}, None)
    assert (a.level, a.force_approval) == ("R1", False)
    a = table(bulk_recipient_count=5).derive(m, {**FACTS, "recipient_count": 6}, None)
    assert (a.level, a.force_approval) == ("R2", False)


def test_derivation_order_and_cap():
    m = fake.manifest("x.t", default_risk_floor="R0")
    t = table()
    f = {**FACTS, "external": True, "target_ref": "c:1", "irreversible": True, "first_time_target": True, "recipient_count": 3}
    a = t.derive(m, f, "R1")
    assert a.level == "R4" and a.matched_rules == ["external_recipient", "irreversible_external", "first_time_target", "bulk_operation"]
    assert t.derive(m, {**FACTS, "data_class": "RESTRICTED", "external": True, "target_ref": "c"}, None).level == "R4"
    assert t.derive(m, {**FACTS, "entity_binding": True}, None).level == "R4"       # ADR-043
    assert t.derive(m, {**FACTS, "control_plane": True}, None).level == "R4"
    assert t.derive(m, FACTS, None).level == "R0" and t.derive(m, FACTS, "R2").level == "R2"


def test_O45_rules_and_predicates_must_match_one_to_one():
    d = yaml.safe_load((C.CONTRACTS / "risk_rules.yaml").read_text())
    assert {r["id"] for r in d["rules"]} == set(risk.PREDICATES)
    extra = json.loads(json.dumps(d))
    extra["rules"].append({"id": "yeni_kural", "when": "yüklemi yok", "effect": {"at_least": "R1"}})
    with pytest.raises(risk.RuleTableError, match="birebir"):
        risk.RuleTable.parse(yaml.safe_dump(extra))
    missing = json.loads(json.dumps(d))
    missing["rules"].pop()
    with pytest.raises(risk.RuleTableError):
        risk.RuleTable.parse(yaml.safe_dump(missing))
    for key, val in (("on_unknown_tool", "ALLOW"), ("agent_hint", "TRUST"), ("pending_limit", "ALLOW")):
        bad = json.loads(json.dumps(d))
        bad[key] = val
        with pytest.raises(risk.RuleTableError):
            risk.RuleTable.parse(yaml.safe_dump(bad))
    bad = json.loads(json.dumps(d))
    bad["approval_policy"]["classes"]["R4"]["auth_methods"].append("PASSKEY_REMOTE")
    with pytest.raises(risk.RuleTableError):
        risk.RuleTable.parse(yaml.safe_dump(bad))


def test_control_plane_tool_is_R4_even_with_low_floor(env):
    env.grant(actions_allowed=["change_permissions"], resource={"resource_types": ["guardian"], "targets": ["guardian:*"]})
    tid, tok = env.running_task(requested_effects=["change_permissions"])
    v = env.propose(tid, tok, "fake.control", target="guardian:policy", target_type="guardian")
    assert v["risk"] == "R4" and v["state"] == "WAITING_APPROVAL"
