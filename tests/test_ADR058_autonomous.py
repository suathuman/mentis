"""ADR-058 — Özerk onay kipi (kullanıcı kararı, 11.11.2026): kimlik doğrulama istenmez; izin kapsamındaki R0–R3 kendiliğinden
yürür. Değişmeyenler: R4 açık onay ister; tüzel kişi taahhüdü temsilci onayı ister; iletişim izni, ülke/kanal politikası,
veri çıkış matrisi ve aylık CHF 300 sınırı aynen geçerlidir. Katı kip (STRICT) depo varsayılanıdır ve G43 senaryoları onunla koşar."""
import pytest

from kernel.guardian import risk
from kernel.guardian.approval import ApprovalRejected
from kernel.guardian.budget import BudgetExceeded
from tests.env import Env, SoftwareSigner
from tests.fake_model import provider_record
from tests.fake_provider.server import effects

PAID = [{"model_id": "fake-1", "pinned_version": "v", "input_chf_per_million_tokens": 3.0, "output_chf_per_million_tokens": 15.0, "max_output_tokens": 256}]


@pytest.fixture
def auto(tmp_path, clock):
    from kernel.capability_factory import tools
    from kernel.gateways import model as model_gw
    saved, saved_m = dict(tools.ADAPTERS), dict(model_gw.ADAPTERS)
    e = Env(tmp_path / "auto-home", clock, profile="AUTONOMOUS")
    e.pulse.lease_ttl_ms = 10 ** 9
    yield e
    e.conn.close()
    tools.ADAPTERS.clear()
    tools.ADAPTERS.update(saved)
    model_gw.ADAPTERS.clear()
    model_gw.ADAPTERS.update(saved_m)


@pytest.fixture
def aprov(auto):
    import os
    import subprocess
    import sys
    from pathlib import Path

    from tests.conftest import ROOT
    from tests.fake_provider.server import sock_for
    from tests.proc import wait_until
    p = subprocess.Popen([sys.executable, "-m", "tests.fake_provider.server", str(auto.fp_dir)], cwd=ROOT, env={**os.environ, "PYTHONPATH": str(ROOT)},
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    wait_until(lambda: Path(sock_for(auto.fp_dir)).exists(), 10)
    yield auto.fp_dir
    p.kill()
    p.wait(5)
    p.stdout.close()
    p.stderr.close()


def test_profile_is_recorded_and_changes_policy_version(auto, env):
    assert risk.profile(auto.conn) == "AUTONOMOUS" and risk.profile(env.conn) == "STRICT"
    ta, ts = risk.active(auto.conn), risk.active(env.conn)
    assert ta.policy_version == ts.policy_version + "-autonomous"
    assert all(c["user_presence"] is False for c in ta.approval["classes"].values())
    assert [c["approval"] for c in ta.approval["classes"].values()] == ["ABOVE_PERMISSION_CEILING"] * 4 + ["ALWAYS"]
    assert ts.approval["classes"]["R3"] == {"approval": "ALWAYS", "user_presence": True, "auth_methods": ["LOCAL_REAUTH", "PASSKEY_REMOTE"]}


def test_no_identity_check_needed_for_control_changes_and_approvals(auto):
    assert auto.signer.presence_bound is False
    auto.grant()                                                    # R4 kontrol değişikliği: cihaz anahtarı yeter, kimlik doğrulama yok
    assert [p["permission_id"] for p in __import__("kernel.guardian.registry", fromlist=["x"]).active_permissions(auto.conn)] == ["PERM-TEST"]
    stranger = SoftwareSigner("kayitsiz")                           # ama kayıtlı cihaz anahtarı ŞART: rastgele anahtar geçmez
    with pytest.raises(ApprovalRejected):
        auto.control("fixed_costs.set", {"costs": {}}, signer=stranger)


def test_in_scope_R3_runs_without_any_approval(auto, aprov):
    auto.grant()
    auto.conn.execute("INSERT INTO seen_targets VALUES ('fake.send','contact:carol','ACT-OLD',0)")
    tid, tok = auto.running_task()
    v = auto.propose(tid, tok, "fake.send", target="contact:carol", body="Merhaba")
    assert (v["risk"], v["state"]) == ("R3", "AUTHORIZED")          # katı kipte bu WAITING_APPROVAL olurdu
    assert auto.gw.execute(v["action_id"], worker_id="w1", token=tok)["outcome"] == "SUCCEEDED" and len(effects(aprov)) == 1
    assert auto.conn.execute("SELECT COUNT(*) FROM approvals WHERE subject_id=?", (v["action_id"],)).fetchone()[0] == 0


def test_R4_still_needs_explicit_approval_but_no_presence(auto, aprov):
    auto.grant()
    tid, tok = auto.running_task()
    v = auto.propose(tid, tok, "fake.send", target="contact:yeni", body="İlk kez yazılan alıcı")
    assert (v["risk"], v["state"]) == ("R4", "WAITING_APPROVAL")    # R4 hiçbir kipte kendiliğinden yürümez
    assert effects(aprov) == []
    assert auto.approve(v["action_id"])["state"] == "AUTHORIZED"    # onay: cihaz anahtarıyla, kimlik doğrulamasız


def test_guards_that_do_not_change_in_autonomous_mode(auto, aprov):
    auto.grant()
    tid, tok = auto.running_task()
    # 1) iletişim izni ve ülke/kanal politikası (I-22)
    v = auto.propose(tid, tok, "fake.send", key="a", target="contact:izinsiz", body="x", consent=False)
    assert v["state"] == "DENIED"
    # 2) izin kapsamı dışı (I-02): özerk kip yetki icat etmez
    v = auto.propose(tid, tok, "fake.send", key="b", account="acct-BASKA", body="x")
    assert v["state"] == "DENIED" and "hedef hesap kapsam dışında" in v["reason"]
    # 3) tüzel kişi adına bağlayıcı taahhüt: yetkili temsilci (I-25)
    v = auto.propose(tid, tok, "fake.send", key="c", target="contact:musteri", body="the operating company adına kabul", entity_binding=True)
    assert v["state"] == "WAITING_APPROVAL"
    with pytest.raises(ApprovalRejected) as ei:
        auto.approve(v["action_id"])
    assert ei.value.code == "identity"
    # 4) toplu alıcı (eşik tanımsız): açık onay sürer
    t2, k2 = auto.running_task(worker="w2")
    v = auto.propose(t2, k2, "fake.note", key="d", worker="w2", target="note:1", target_type="note", recipients=["a", "b"])
    assert (v["risk"], v["state"]) == ("R2", "WAITING_APPROVAL") and "eşik tanımsız" in v["reason"]
    # 5) kök bütçe sınırı (I-26)
    with pytest.raises(BudgetExceeded):
        auto.gw.budget.reserve("system/domain:CORE/project:P/task:T", 30_001, ttl_ms=1000)
    assert effects(aprov) == []


def test_paid_model_call_runs_within_budget_without_approval(auto):
    (fake,) = auto.model_setup(provider_record(models=PAID)).values()
    tid, tok = auto.running_task()
    v = auto.ask(tid, tok, auto.item("belge " * 200, "INTERNAL"))
    assert (v["state"], v["risk"]) == ("AUTHORIZED", "R3") and v["est_cost_rappen"] > 0      # katı kipte her ücretli çağrı onay isterdi
    out = auto.model.execute(v["call_id"], worker_id="w1", token=tok)
    assert out["state"] == "SUCCEEDED" and auto.model.budget.status()["spent_rappen"] == out["actual_cost_rappen"] > 0
    # veri çıkış matrisi aynen: RESTRICTED hiçbir sağlayıcıya gitmez (I-24)
    assert auto.ask(tid, tok, auto.item("pasaport", "RESTRICTED"), key="r")["state"] == "DENIED" and len(fake.calls) == 1


def test_switching_profile_is_a_control_change_and_invalidates_old_approvals(env, provider):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.send", body="x")
    old = env.signer.sign(env.gw.approval_template(v["action_id"], env.signer.device_id))
    weak = SoftwareSigner("weak", presence_bound=False)
    env.control("device.enroll", weak.device())
    with pytest.raises(ApprovalRejected):                           # katı kipten çıkış: kimliği doğrulanmış kullanıcının kararı
        env.control("profile.set", {"profile": "AUTONOMOUS"}, signer=weak)
    assert risk.profile(env.conn) == "STRICT"
    env.control("profile.set", {"profile": "AUTONOMOUS"})
    assert risk.profile(env.conn) == "AUTONOMOUS"
    with pytest.raises(ApprovalRejected) as ei:
        env.gw.approve(v["action_id"], old)
    assert ei.value.code == "policy_changed"
    env.control("fixed_costs.set", {"costs": {}}, signer=weak)       # artık kimlik doğrulamasız cihaz da imzalayabilir
