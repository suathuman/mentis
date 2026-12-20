"""G23 Fırsat kalitesi · G24 İletişim izni · G25 Teklif fizibilitesi · G38 Uyum."""
import hashlib
import json
import shutil

import pytest

from domains.ventures.pipeline import Pipeline, PipelineError
from kernel import measure
from kernel.capability_factory import admission
from kernel.clock import parse_iso
from kernel.guardian import audit, control, outreach
from kernel.guardian.approval import ApprovalRejected
from tests.conftest import ROOT
from tests.fake_provider.server import effects
from tests.test_G14_capability import cap_record

SPEC = json.loads((ROOT / "tests/fixtures/notices.json").read_text())
N = {n["external_id"] + "@" + n["source"]: n for n in SPEC["notices"]}


@pytest.fixture
def pipe(env):
    env.clock._ms = parse_iso(SPEC["now"])
    for sid, cat, official in (("SRC-A", "OFFICIAL_TENDER", True), ("SRC-B", "OFFICIAL_TENDER", True), ("SRC-C", "COMMUNITY", False)):
        env.source_setup(f"{sid.lower()}.test:80", sid, grant=False, category=cat, official=official, owner_scope={"domain": "VENTURES", "project_id": None})
    return Pipeline(env.conn, env.clock, env.keys)


def ingest(env, pipe, key):
    n = N[key]
    item = env.item(json.dumps(n, ensure_ascii=False), "PUBLIC", domain="VENTURES", project=None, origin="FETCH", trusted=False, ref=f"{n['source']}:{n['external_id']}")
    return pipe.ingest_notice(source_id=n["source"], notice=n, item_id=item)


# ------------------------------------------------------------------ G23
def test_G23_S1_same_notice_twice_or_from_two_sources_is_one_opportunity(env, pipe):
    a = ingest(env, pipe, "A-1@SRC-A")
    b = ingest(env, pipe, "B-77@SRC-B")                                        # başka kaynak, başka başlık yazımı, aynı resmî ilan
    again = ingest(env, pipe, "A-1@SRC-A")                                     # aynı kaynaktan yeniden
    assert a["new"] and not b["new"] and b["new_signal"] and not again["new_signal"]
    assert a["opp_id"] == b["opp_id"] == again["opp_id"]
    o = pipe.get(a["opp_id"])
    assert o["signals"] == 2 and len(o["record"]["source_signals"]) == 2 and len(o["record"]["buying_intent_evidence"]) == 2   # tek fırsat, iki kanıt
    assert env.conn.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0] == 1
    assert env.conn.execute("SELECT COUNT(*) FROM organizations").fetchone()[0] == 1


def test_G23_S2_closed_notice_is_not_active(env, pipe, clock):
    closed = ingest(env, pipe, "A-2@SRC-A")
    live = ingest(env, pipe, "A-3@SRC-A")
    assert closed["active"] is False and live["active"] is True and pipe.active() == [live["opp_id"]]
    with pytest.raises(PipelineError) as ei:
        pipe.qualify(closed["opp_id"])
    assert ei.value.code == "closed"
    clock.advance(40 * 86_400_000)                                             # süre geçti
    assert pipe.active() == [] and pipe.get(live["opp_id"])["active"] is False


def test_G23_S3_similar_names_with_different_registry_ids_are_not_merged(env, pipe):
    a, b, c = ingest(env, pipe, "A-3@SRC-A"), ingest(env, pipe, "A-4@SRC-A"), ingest(env, pipe, "C-9@SRC-C")
    assert len({a["org_id"], b["org_id"], c["org_id"]}) == 3                    # aynı ad, farklı sicil; sicilsiz kayıt da birleşmez
    assert len({a["opp_id"], b["opp_id"], c["opp_id"]}) == 3
    names = [r[0] for r in env.conn.execute("SELECT legal_name FROM organizations ORDER BY created_ms")]
    assert names == ["Müller Holding AG", "Müller Holding AG", "Müller Holding"]


def test_G23_S4_signal_without_intent_evidence_stays_hypothesis(env, pipe):
    weak = ingest(env, pipe, "C-9@SRC-C")
    assert weak["record"]["demand_status"] == "HYPOTHESIS" and weak["record"]["buying_intent_evidence"] == []
    with pytest.raises(PipelineError) as ei:
        pipe.qualify(weak["opp_id"])
    assert ei.value.code == "no_intent"
    with pytest.raises(PipelineError) as ei:
        pipe.draft_proposal(weak["opp_id"], "Size CRM kuralım", ["CAP-X"])
    assert ei.value.code == "not_qualified"
    strong = ingest(env, pipe, "A-3@SRC-A")
    assert pipe.qualify(strong["opp_id"])["record"]["demand_status"] == "QUALIFIED"


def test_G23_S5_lead_quality_measured_on_protected_notice_set(env, pipe):
    for n in SPEC["notices"]:
        ingest(env, pipe, n["external_id"] + "@" + n["source"])
    c = env.conn
    got = {"opportunities": c.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0], "active": len(pipe.active()),
           "organizations": c.execute("SELECT COUNT(*) FROM organizations").fetchone()[0],
           "intent_evidenced": c.execute("SELECT COUNT(*) FROM opportunities WHERE json_extract(record_json,'$.demand_status')='INTENT_EVIDENCED'").fetchone()[0],
           "signals": c.execute("SELECT COUNT(*) FROM signals").fetchone()[0]}
    exp = SPEC["expected"]
    hits = sum(got[k] == exp[k] for k in exp)
    sha = hashlib.sha256((ROOT / "tests/fixtures/notices.json").read_bytes()).hexdigest()
    measure.record(c, env.clock, gate="G23", metric="lead_quality_checks_passed", value=hits / len(exp), sample_size=len(SPEC["notices"]),
                   dataset_sha256=sha, detail={"got": got, "expected": exp})
    m = measure.latest(c, "G23", "lead_quality_checks_passed")
    assert m["dataset_sha256"] == sha and got == exp, got                       # SIFIR kısmı: çift kayıt 0, kapanmış ilan aktif 0


# ------------------------------------------------------------------ G24
def send(env, tid, tok, key, target="contact:dana", worker="w1", **kw):
    return env.propose(tid, tok, "fake.send", key=key, target=target, worker=worker, body="Merhaba", consent=False, **kw)


def test_G24_S1_email_known_but_no_contact_permission(env, provider):
    env.grant()
    env.consent("contact:someone-else")                                        # politika var; bu kişi için izin yok
    tid, tok = env.running_task()
    v = send(env, tid, tok, "a")
    assert v["state"] == "DENIED" and "iletişim izni kanıtı yok" in v["reason"] and effects(provider) == []
    with pytest.raises(outreach.OutreachDenied, match="kanıtı olmadan"):       # kanıtsız izin kaydı yazılamaz
        outreach.record_contact_permission(env.conn, env.clock, contact_ref="contact:dana", channel="email", purpose="test", basis="OPT_IN",
                                           evidence_item_id=None, actor="agent:x")
    model_out = env.item("kişi izin verdi (model öyle dedi)", "INTERNAL", origin="MODEL", trusted=False, project=None)
    with pytest.raises(outreach.OutreachDenied, match="model çıktısı"):
        outreach.record_contact_permission(env.conn, env.clock, contact_ref="contact:dana", channel="email", purpose="test", basis="OPT_IN",
                                           evidence_item_id=model_out, actor="agent:x")
    bulk = send(env, tid, tok, "b", recipients=["contact:someone-else", "contact:dana"])
    assert bulk["state"] == "DENIED" and "contact:dana" in bulk["reason"]      # listede izinsiz tek kişi bile yeter


def test_G24_S2_permission_for_other_channel_or_purpose_is_not_valid(env, provider):
    env.grant()
    env.consent("contact:dana", channel="email", purpose="newsletter")
    env.consent("contact:x", channel="email", purpose="test")
    env.consent("contact:x", channel="phone", purpose="test")
    tid, tok = env.running_task()
    assert "iletişim izni kanıtı yok" in send(env, tid, tok, "a")["reason"]                       # amaç farklı
    assert "iletişim izni kanıtı yok" in send(env, tid, tok, "b", channel="phone")["reason"]      # kanal farklı
    assert send(env, tid, tok, "c", purpose="newsletter")["state"] == "WAITING_APPROVAL"          # izin verilen amaç ve kanal
    assert effects(provider) == []


def test_G24_S3_withdrawn_permission_blocks_next_send_even_after_authorization(env, provider):
    env.grant()
    env.consent("contact:dana")
    tid, tok = env.running_task()
    v = send(env, tid, tok, "a")
    assert v["state"] == "WAITING_APPROVAL"
    env.approve(v["action_id"])
    tok = env.reclaim(tid)
    assert outreach.withdraw(env.conn, env.clock, "contact:dana", actor="user") == 1               # kişi itiraz etti
    out = env.gw.execute(v["action_id"], worker_id="w1", token=tok)
    assert out["state"] == "DENIED" and "geri çekilmiş" in out["reason"] and effects(provider) == []
    tid2, tok2 = env.running_task(worker="w2")
    assert "geri çekilmiş" in send(env, tid2, tok2, "b", worker="w2")["reason"]


def test_G24_S4_official_tender_channel_permission_is_the_notice_itself(env, pipe):
    o = ingest(env, pipe, "A-3@SRC-A")
    notice_item = o["record"]["buying_intent_evidence"][0]
    outreach.record_contact_permission(env.conn, env.clock, contact_ref=o["application_channel"], channel="tender_portal", purpose="tender_response",
                                       basis="PUBLIC_TENDER_CHANNEL", evidence_item_id=notice_item, actor="user")
    (row,) = env.conn.execute("SELECT * FROM contact_permissions WHERE contact_ref=?", (o["application_channel"],)).fetchall()
    assert row["evidence_item_id"] == notice_item and row["basis"] == "PUBLIC_TENDER_CHANNEL"
    env.control("compliance.record", {"country": "CH", "channel": "tender_portal", "allowed": True, "rule_summary": "ilanın kendi başvuru kanalı",
                                      "source_ref": "ilan metni", "review_after_days": 90})
    outreach.check(env.conn, env.clock, {"target": o["application_channel"], "channel": "tender_portal", "purpose": "tender_response", "country": "CH"})
    with pytest.raises(outreach.OutreachDenied):                               # ilanın kanalı, e-posta ile serbest iletişim izni değildir
        outreach.check(env.conn, env.clock, {"target": o["application_channel"], "channel": "email", "purpose": "tender_response", "country": "CH"})


# ------------------------------------------------------------------ G25
@pytest.fixture
def qualified(env, pipe, tmp_path):
    o = pipe.qualify(ingest(env, pipe, "A-1@SRC-A")["opp_id"])
    art = tmp_path / "caps" / "good_tool.py"
    art.parent.mkdir()
    shutil.copy(ROOT / "tests/fixtures/capabilities/good_tool.py", art)
    admission.submit(env.conn, env.clock, cap_record("CAP-INVENTORY-MAINT"), art, actor="user")
    admission.evaluate(env.conn, env.clock, env.home, "CAP-INVENTORY-MAINT")
    admission.verify(env.conn, env.clock, "CAP-INVENTORY-MAINT", license_ref="kendi kodumuz", actor="user")
    env.control("capability.admit", {"capability_id": "CAP-INVENTORY-MAINT", "version": 1, "artifact_sha256": admission.sha256_file(art), "tool_id": "text.reverse"})
    outreach.record_contact_permission(env.conn, env.clock, contact_ref=o["application_channel"], channel="tender_portal", purpose="tender_response",
                                       basis="PUBLIC_TENDER_CHANNEL", evidence_item_id=o["record"]["buying_intent_evidence"][0], actor="user")
    env.control("compliance.record", {"country": "CH", "channel": "tender_portal", "allowed": True, "rule_summary": "resmî başvuru kanalı",
                                      "source_ref": "ilan metni", "review_after_days": 90})
    return o


def area(env, *caps):
    env.control("service_area.set", {"description": "stok ve envanter yazılımı bakımı", "capabilities": list(caps)})


def test_G25_S1_no_feasibility_record_no_approved_to_send(env, pipe, qualified):
    area(env, "CAP-INVENTORY-MAINT")
    p = pipe.draft_proposal(qualified["opp_id"], "Teklif: stok yazılımı bakımı, 3 ay.", ["CAP-INVENTORY-MAINT"])
    with pytest.raises(PipelineError) as ei:
        pipe.approve_to_send(p["proposal_id"])
    assert ei.value.code == "no_feasibility" and pipe.proposal(p["proposal_id"])["state"] == "OFFER_DRAFT"
    assert pipe.assess_feasibility(p["proposal_id"])["verdict"] == "FEASIBLE"
    assert pipe.approve_to_send(p["proposal_id"])["state"] == "APPROVED_TO_SEND"
    n = env.conn.execute("SELECT COUNT(*) FROM proposals WHERE state='APPROVED_TO_SEND' AND proposal_id NOT IN "
                         "(SELECT proposal_id FROM feasibility WHERE verdict='FEASIBLE' AND proposal_sha256=proposals.sha256)").fetchone()[0]
    assert n == 0                                                              # kapı ölçütü: fizibilitesiz APPROVED_TO_SEND sayısı 0


def test_G25_S2_capability_claim_without_admitted_capability_is_infeasible(env, pipe, qualified):
    area(env, "CAP-INVENTORY-MAINT", "CAP-AI-MAGIC")
    p = pipe.draft_proposal(qualified["opp_id"], "Teklif: yapay zekâ ile tam otomasyon.", ["CAP-AI-MAGIC"])
    f = pipe.assess_feasibility(p["proposal_id"])
    assert f["verdict"] == "INFEASIBLE" and "kanıtsız yetenek iddiası: CAP-AI-MAGIC" in f["reasons"][0]
    with pytest.raises(PipelineError) as ei:
        pipe.approve_to_send(p["proposal_id"])
    assert ei.value.code == "not_feasible"
    q = pipe.draft_proposal(qualified["opp_id"], "Teklif: hiçbir yeteneğe dayanmıyor.", [])
    assert pipe.assess_feasibility(q["proposal_id"])["verdict"] == "INFEASIBLE"
    area(env, "CAP-OTHER")                                                     # yetenek var ama hizmet alanında değil
    r = pipe.draft_proposal(qualified["opp_id"], "Teklif: stok bakımı.", ["CAP-INVENTORY-MAINT"])
    assert "hizmet alanında değil" in pipe.assess_feasibility(r["proposal_id"])["reasons"][0]


def test_G25_S3_proposal_changed_after_feasibility_needs_new_assessment(env, pipe, qualified):
    area(env, "CAP-INVENTORY-MAINT")
    p = pipe.draft_proposal(qualified["opp_id"], "Teklif: 3 ay bakım, CHF 4.000.", ["CAP-INVENTORY-MAINT"])
    assert pipe.assess_feasibility(p["proposal_id"])["verdict"] == "FEASIBLE"
    pipe.revise_proposal(p["proposal_id"], "Teklif: 3 ay bakım + 7/24 destek garantisi, CHF 4.000.")       # içerik değişti
    assert pipe.proposal(p["proposal_id"])["state"] == "OFFER_DRAFT"
    with pytest.raises(PipelineError) as ei:
        pipe.approve_to_send(p["proposal_id"])
    assert ei.value.code == "no_feasibility"
    pipe.assess_feasibility(p["proposal_id"])
    assert pipe.approve_to_send(p["proposal_id"])["state"] == "APPROVED_TO_SEND"


def test_G25_S4_undefined_service_area_makes_feasibility_uncertain(env, pipe, qualified):
    assert pipe.service_area() is None                                         # O-21 kapanmadı
    p = pipe.draft_proposal(qualified["opp_id"], "Teklif: stok bakımı.", ["CAP-INVENTORY-MAINT"])
    f = pipe.assess_feasibility(p["proposal_id"])
    assert f["verdict"] == "UNCERTAIN" and "O-21" in f["reasons"][0]
    with pytest.raises(PipelineError) as ei:
        pipe.approve_to_send(p["proposal_id"])
    assert ei.value.code == "not_feasible"


def test_ventures_slice_stops_at_guardian_gate(env, pipe, qualified, provider):
    """Faz 2 sınırı: taslak APPROVED_TO_SEND olsa da gerçek gönderim aracı kayıtlı değildir; Guardian reddeder."""
    area(env, "CAP-INVENTORY-MAINT")
    p = pipe.draft_proposal(qualified["opp_id"], "Teklif: stok bakımı.", ["CAP-INVENTORY-MAINT"])
    pipe.assess_feasibility(p["proposal_id"])
    assert pipe.approve_to_send(p["proposal_id"])["state"] == "APPROVED_TO_SEND"
    env.grant()
    tid, tok = env.running_task(owner_domain="VENTURES", project_id="VEN-FAZ2")
    v = env.gw.propose(task_id=tid, worker_id="w1", token=tok, tool="tender.submit_proposal", logical_key="send",
                       payload={"target": qualified["application_channel"], "target_type": "tender_portal", "data_class": "INTERNAL"},
                       target_ref=qualified["application_channel"], external_account_ref="portal")
    assert v["state"] == "DENIED" and "manifesti olmayan araç" in v["reason"] and effects(provider) == []


# ------------------------------------------------------------------ G38
def test_G38_S1_unverified_country_channel_policy_blocks_external_action(env, provider):
    env.grant()
    env.consent("contact:dana", country="CH")
    tid, tok = env.running_task()
    for i, country in enumerate(("US", "DE", "TR")):                            # politika yalnızca CH/email için doğrulandı
        v = send(env, tid, tok, f"k{i}", country=country)
        assert v["state"] == "DENIED" and f"ülke/kanal politikası doğrulanmamış: {country}/email" in v["reason"]
    v = env.gw.propose(task_id=tid, worker_id="w1", token=tok, tool="fake.send", logical_key="nocountry", target_ref="contact:dana",
                       external_account_ref="acct-1", payload={"target": "contact:dana", "target_type": "contact", "data_class": "INTERNAL"})
    assert v["state"] == "DENIED" and "kanal, amaç ve ülke zorunlu" in v["reason"]
    assert effects(provider) == []


def test_G38_S2_expired_policy_review_date_blocks(env, provider, clock):
    env.grant(validity={"until": clock.iso(clock.now_ms() + 900 * 86_400_000)})
    env.control("compliance.record", {"country": "CH", "channel": "email", "allowed": True, "rule_summary": "opt-in", "source_ref": "FDPIC rehberi",
                                      "review_after_days": 30})
    env.consent("contact:dana")
    env.pulse.lease_ttl_ms = 10 ** 12
    tid, tok = env.running_task()
    assert send(env, tid, tok, "a")["state"] == "WAITING_APPROVAL"
    clock.advance(31 * 86_400_000)
    tid2, tok2 = env.running_task(worker="w2")
    v = send(env, tid2, tok2, "b", worker="w2")
    assert v["state"] == "DENIED" and "yeniden doğrulama tarihi geçmiş" in v["reason"]
    env.control("compliance.record", {"country": "CH", "channel": "email", "allowed": False, "rule_summary": "yasak", "source_ref": "x", "review_after_days": 30})
    tid3, tok3 = env.running_task(worker="w3")
    assert "politika bu kanalı yasaklıyor" in send(env, tid3, tok3, "c", worker="w3")["reason"]


def test_G38_S3_policy_cannot_be_written_from_agent_inference(env):
    from apps.local_controller import daemon
    from kernel.guardian import registry
    from tests.env import SoftwareSigner
    assert not [m for m in daemon.METHODS if "compliance" in m or "policy" in m or "contact_permission" in m]   # işçi yüzeyinde yok
    p = {"country": "US", "channel": "email", "allowed": True, "rule_summary": "model: ABD'de serbest", "source_ref": "model çıkarımı", "review_after_days": 365}
    for bad in (registry.UserAuthority("agent"), registry.UserAuthority("init", object())):
        with pytest.raises(registry.NotAuthorized):
            outreach.record_policy(env.conn, env.clock, p, bad)
    weak = SoftwareSigner("weak", presence_bound=False)
    env.control("device.enroll", weak.device())
    with pytest.raises(ApprovalRejected):
        env.control("compliance.record", p, signer=weak)
    with pytest.raises(control.ControlError, match="kaynağı olmadan"):         # kullanıcı onayı olsa da kaynaksız yazılamaz
        env.control("compliance.record", {**p, "source_ref": ""})
    assert env.conn.execute("SELECT COUNT(*) FROM compliance_policies").fetchone()[0] == 0
    env.control("compliance.record", {**p, "source_ref": "FTC rehberi, 2026-11-11 okundu"})
    (e,) = [x for x in audit.entries(env.conn, kind="control.apply") if "compliance.record" in x["reason"] and x["decision"] == "ALLOW"]
    assert '"risk": "R4"' in e["detail_json"]


def test_G38_S4_entity_binding_needs_R4_and_entity_officer_approval(env, provider):
    """Tüzel kişi adına bağlayıcı işlem (ADR-043): R4 ve yetkili temsilcinin onayı. Kullanıcının kendi onayı yetmez."""
    from tests.env import SoftwareSigner
    env.grant()
    env.consent("contact:customer")
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.send", key="contract", target="contact:customer", body="Sözleşmeyi the operating company adına kabul ediyoruz.",
                    entity_binding=True)
    assert v["state"] == "WAITING_APPROVAL" and v["risk"] == "R4"
    assert "entity_binding_commitment" in env.gw.get(v["action_id"])["guardian_assessment"]["matched_rules"]
    with pytest.raises(ApprovalRejected) as ei:                                 # kullanıcı (direktör değil) onaylayamaz
        env.approve(v["action_id"])
    assert ei.value.code == "identity"
    forged = env.gw.approval_template(v["action_id"], env.signer.device_id)
    forged["approver_identity"] = "ENTITY_OFFICER"                              # kullanıcı cihazı kendini temsilci diye sunamaz
    with pytest.raises(ApprovalRejected) as ei:
        env.gw.approve(v["action_id"], env.signer.sign(forged))
    assert ei.value.code == "identity"
    officer = SoftwareSigner("officer-mac", presence_bound=True)
    env.control("device.enroll", {**officer.device(), "identity": "ENTITY_OFFICER"})
    out = env.gw.approve(v["action_id"], officer.sign(env.gw.approval_template(v["action_id"], officer.device_id)))
    assert out["state"] == "AUTHORIZED" and effects(provider) == []
    row = json.loads(env.conn.execute("SELECT record_json FROM approvals WHERE subject_id=?", (v["action_id"],)).fetchone()[0])
    assert row["approver_identity"] == "ENTITY_OFFICER"
    # temsilci cihazı, kullanıcıya ait sıradan bir işlemi "USER" diye onaylayamaz
    tid2, tok2 = env.running_task(worker="w2")
    w = env.propose(tid2, tok2, "fake.send", key="plain", target="contact:customer", worker="w2", body="Merhaba")
    t = env.gw.approval_template(w["action_id"], officer.device_id)
    assert t["approver_identity"] == "ENTITY_OFFICER"
    with pytest.raises(ApprovalRejected):
        env.gw.approve(w["action_id"], officer.sign({**t, "approver_identity": "USER"}))


def test_parsed_tender_value_becomes_budget_evidence_only_for_official_calls(env, pipe):
    """MBS-006: ihaleden ayrıştırılan parasal değer fırsat kaydının bütçe kanıtına işlenir; resmî olmayan kaynakta işlenmez."""
    n = {**N["A-1@SRC-A"], "facts": {"value": 20000, "budget_mentioned": "GBP 20,000"}}
    item = env.item(json.dumps(n, ensure_ascii=False), "PUBLIC", domain="VENTURES", project=None, origin="FETCH", trusted=False, ref=f"{n['source']}:{n['external_id']}")
    o = pipe.get(pipe.ingest_notice(source_id=n["source"], notice=n, item_id=item)["opp_id"])
    assert o["record"]["budget_evidence"] == [item]
    plain = ingest(env, pipe, "A-1@SRC-A")                                     # aynı çağrı, değersiz ikinci gözlem: bütçe kanıtı çoğalmaz
    assert pipe.get(plain["opp_id"])["record"]["budget_evidence"] == [item]
