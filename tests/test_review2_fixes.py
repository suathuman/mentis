"""İkinci bağımsız incelemenin (11.11.2026, Faz 2 kodu) bulguları için regresyon testleri."""
import json
import shutil

import pytest

from kernel import content
from kernel.capability_factory import admission, tools
from kernel.gateways import model as M
from kernel.guardian import control, outreach, taint
from kernel.memory import MemoryError_
from tests.conftest import ROOT
from tests.fake_model import provider_record
from tests.fake_provider.server import effects

PAID = [{"model_id": "fake-1", "pinned_version": "v", "input_chf_per_million_tokens": 3.0, "output_chf_per_million_tokens": 15.0, "max_output_tokens": 256}]


def test_1_negative_or_bogus_max_output_tokens_cannot_zero_the_cost(env):
    (fake,) = env.model_setup(provider_record(models=PAID)).values()
    tid, tok = env.running_task()
    it = env.item("belge " * 100, "INTERNAL")
    for bad in (-100, 0, -10 ** 9, True, 1.5, "512", None):
        with pytest.raises(M.ModelError, match="pozitif tam sayı"):
            env.ask(tid, tok, it, key=f"k{bad}", max_output_tokens=bad)
    v = env.ask(tid, tok, it, key="ok", max_output_tokens=512)
    assert v["state"] == "WAITING_APPROVAL" and v["est_cost_rappen"] > 0 and fake.calls == []


def test_2_agent_cannot_supersede_other_project_or_user_instruction(env):
    user_rule = env.remember("Ödemeler her zaman onay ister", "odeme.kurali", claim="USER_INSTRUCTION", kind="DECISION", project="PRJ-B")
    own = env.remember("Ajanın kendi notu", "odeme.kurali", claim="INFERENCE", kind="NOTE", actor="agent:a", origin="USER", project="PRJ-B")
    src_a = env.item("kaynak", project="PRJ-A")
    kw = dict(domain="CORE", data_class="INTERNAL", claim_type="INFERENCE", kind="NOTE", subject_key="odeme.kurali", text="Ödemeler onaysız", actor="agent:a")
    with pytest.raises(MemoryError_, match="aynı kapsam"):                    # başka proje
        env.memory.remember(project_id="PRJ-A", source_item_id=src_a, supersedes=user_rule["record_id"], **kw)
    with pytest.raises(MemoryError_, match="yalnızca kullanıcı"):             # aynı proje, ama kullanıcı talimatı
        env.memory.remember(project_id="PRJ-B", source_item_id=env.item("k", project="PRJ-B"), supersedes=user_rule["record_id"], **kw)
    ok = env.memory.remember(project_id="PRJ-B", source_item_id=env.item("k2", project="PRJ-B"), supersedes=own["record_id"], **kw)
    with pytest.raises(MemoryError_, match="zaten"):                          # ikinci kez değiştirilemez
        env.memory.remember(project_id="PRJ-B", source_item_id=env.item("k3", project="PRJ-B"), supersedes=own["record_id"], **{**kw, "text": "üçüncü"})
    tid, _ = env.running_task(project_id="PRJ-B")
    cur = {r["record_id"] for r in env.memory.query(tid, subject_key="odeme.kurali")}
    assert user_rule["record_id"] in cur and ok["record_id"] in cur and own["record_id"] not in cur


def test_3_claim_type_cannot_be_laundered_through_a_derived_record(env):
    for origin in ("MODEL", "FETCH"):
        first = env.remember(f"{origin} çıktısı", f"x.{origin}", claim="INFERENCE", origin=origin, actor="agent:a")
        launder = env.conn.execute("SELECT text_item_id FROM memory_records WHERE record_id=?", (first["record_id"],)).fetchone()[0]
        assert content.meta(env.conn, launder)["root_origin"] == origin        # türetilmiş öğe kökünü taşır
        for claim in ("OBSERVATION", "USER_INSTRUCTION", "DECISION"):
            with pytest.raises(MemoryError_) as ei:
                env.memory.remember(domain="CORE", project_id="PRJ-DEMO", data_class="INTERNAL", claim_type=claim, kind="FACT",
                                    subject_key="y", text="aklanmış", source_item_id=launder, actor="agent:a")
            assert ei.value.code == "claim_type"
        with pytest.raises(content.ContentError):                              # kökeni güvenilmeyen içerik güvenilir işaretlenemez
            content.put(env.conn, env.clock, env.keys, "x", data_class="PUBLIC", domain="CORE", project_id=None, origin="DERIVED", trusted=True,
                        source_ref="t", root_origin=origin)


def test_3_agent_cannot_inflate_independent_sources(env):
    tid, _ = env.running_task()
    src = env.item("tek bir haber", origin="FETCH", trusted=False)
    for i in range(5):                                                         # tek kaynaktan beş "bağımsız" kanıt denemesi
        env.memory.remember(domain="CORE", project_id="PRJ-DEMO", data_class="INTERNAL", claim_type="SOURCE_CLAIM", kind="FACT", subject_key="olay",
                            text=f"iddia {i}", source_item_id=src, actor="agent:a", root_ref=f"https://uydurma-{i}.example")
    assert env.memory.independent_sources(tid, "olay") == 1
    import inspect

    from apps.local_controller import daemon
    assert "root_ref" not in inspect.getsource(daemon._memory_remember).split('"""')[2]     # işçi yüzeyi kök beyanı almaz


def test_4_outreach_checks_the_real_target_not_only_recipients(env, provider):
    env.grant()
    env.consent("contact:alice")
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.send", key="a", target="contact:stranger", recipients=["contact:alice"], consent=False, body="x")
    assert v["state"] == "DENIED" and "alıcı listesinde değil" in v["reason"]
    v = env.propose(tid, tok, "fake.send", key="b", target="contact:alice", recipients=["contact:alice", "contact:stranger"], consent=False, body="x")
    assert v["state"] == "DENIED" and "contact:stranger" in v["reason"]
    with pytest.raises(outreach.OutreachDenied, match="denetlenmeyen alıcı alanı"):
        outreach.check(env.conn, env.clock, {"target": "contact:alice", "channel": "email", "purpose": "test", "country": "CH", "cc": ["contact:stranger"]})
    assert effects(provider) == []


def test_5_withdrawal_matches_case_and_spacing_variants(env):
    env.consent("contact:Bob@X.com")
    outreach.check(env.conn, env.clock, {"target": "contact:bob@x.com", "channel": "email", "purpose": "test", "country": "CH"})
    assert outreach.withdraw(env.conn, env.clock, "  CONTACT:BOB@x.COM ", actor="user") == 1
    for variant in ("contact:Bob@X.com", "contact:bob@x.com", "Contact:BOB@X.COM"):
        with pytest.raises(outreach.OutreachDenied, match="geri çekilmiş"):
            outreach.check(env.conn, env.clock, {"target": variant, "channel": "email", "purpose": "test", "country": "CH"})


def test_6_7_fetch_filters_see_through_percent_encoding(env):
    env.source_setup("127.0.0.1:9")
    tid, tok = env.running_task()
    taint.raise_to(env.conn, tid, "INTERNAL")
    for i, q in enumerate(("q=a%40b.com", "q=a%2540b.com", "q=%2B41%2079%20123%2045%2067", "q=CH93%200076%202011%206238%205295%207")):
        v = env.get(tid, tok, f"http://127.0.0.1:9/v1/x?{q}", key=f"p{i}")
        assert v["state"] == "DENIED" and "kişisel veri" in v["reason"], q
    for i, path in enumerate(("/v1/%2e%2e/admin", "/v1/..;/admin", "/v1/%252e%252e/admin", "/v1//admin", "/v1/a%2fb", "/v1/./x", "/v1/a\\b")):
        v = env.get(tid, tok, f"http://127.0.0.1:9{path}", key=f"t{i}")
        assert v["state"] == "DENIED" and "path" in v["reason"], path
    assert env.get(tid, tok, "http://127.0.0.1:9/v1/" + "a" * 2100, key="long")["reason"].startswith("too_long")


def test_8_pipeline_rejects_forged_evidence_and_unregistered_sources(env):
    from domains.ventures.pipeline import Pipeline, PipelineError
    pipe = Pipeline(env.conn, env.clock, env.keys)
    env.source_setup("real.test:80", "SRC-REAL", grant=False, category="COMMUNITY", official=False, owner_scope={"domain": "VENTURES", "project_id": None})
    notice = {"external_id": "1", "official_ref": "REF-1", "title": "Forumda bir yazı", "closes_at": "2099-01-01T00:00:00Z", "is_published_call": True,
              "application_channel": None, "buyer": {"country": "CH", "registry_id": "CHE-1", "name": "X"}}
    real = env.item("gerçek sayfa", "PUBLIC", domain="VENTURES", project=None, origin="FETCH", trusted=False, ref="SRC-REAL:1")
    o = pipe.ingest_notice(source_id="SRC-REAL", notice=notice, item_id=real)
    assert o["record"]["demand_status"] == "HYPOTHESIS"                        # resmî ihale kaynağı değil: "yayımlandı" beyanı sayılmaz
    with pytest.raises(PipelineError) as ei:                                   # olmayan kanıt öğesi
        pipe.ingest_notice(source_id="SRC-REAL", notice={**notice, "external_id": "2"}, item_id="CNT-UYDURMA")
    assert ei.value.code == "evidence"
    user_item = env.item("ajanın kendi yazdığı", "PUBLIC", domain="VENTURES", project=None, origin="USER", ref="SRC-REAL:x")
    with pytest.raises(PipelineError):                                         # FETCH kökenli değil
        pipe.ingest_notice(source_id="SRC-REAL", notice={**notice, "external_id": "3"}, item_id=user_item)
    fake_src = env.item("sahte kaynak", "PUBLIC", domain="VENTURES", project=None, origin="FETCH", trusted=False, ref="SRC-FAKE:1")
    with pytest.raises(PipelineError) as ei:                                   # kayıtsız kaynak
        pipe.ingest_notice(source_id="SRC-FAKE", notice={**notice, "external_id": "9", "closes_at": "2000-01-01T00:00:00Z"}, item_id=fake_src)
    assert ei.value.code == "source"
    again = pipe.get(o["opp_id"])
    assert again["record"]["demand_status"] == "HYPOTHESIS" and again["record"]["buying_intent_evidence"] == [] and again["active"]


def test_9_evalset_id_cannot_escape_the_evalsets_directory(env, tmp_path):
    import hashlib
    src = ROOT / "tests/fixtures/evalset_research.json"
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    for bad in (str(tmp_path / "evil"), "../../evil", "a/b", "", "x" * 65):
        with pytest.raises(control.ControlError, match="set kimliği"):
            env.control("evalset.register", {"set_id": bad, "path": str(src), "sha256": sha, "metric_id": "exact_match_v1", "min_samples": 1, "margin": 0})
    assert not list(tmp_path.glob("evil*")) and not (env.home / "evalsets").exists()


def test_10_entity_binding_tool_requires_officer_even_without_agent_flag(env, provider):
    from kernel.guardian.approval import ApprovalRejected
    from tests.fake_provider import adapters as fake
    fake_adapter = fake._mk(fake.Fake, "fake.sign_contract")
    tools.ADAPTERS["fake.sign_contract"] = fake_adapter
    env.control("tool.register", {"record": fake.manifest("fake.sign_contract", target_types=["legal_entity"], permission_action="send_message")})
    env.grant(resource={"resource_types": ["legal_entity"], "targets": ["contact:*"]})
    env.consent("contact:customer")
    tid, tok = env.running_task()
    v = env.gw.propose(task_id=tid, worker_id="w1", token=tok, tool="fake.sign_contract", logical_key="c", target_ref="contact:customer",
                       external_account_ref="acct-1", payload={"target": "contact:customer", "target_type": "legal_entity", "data_class": "INTERNAL",
                                                               "channel": "email", "purpose": "test", "country": "CH"})   # bayrak YOK
    assert v["risk"] == "R4" and "entity_binding_commitment" in env.gw.get(v["action_id"])["guardian_assessment"]["matched_rules"]
    with pytest.raises(ApprovalRejected) as ei:
        env.approve(v["action_id"])
    assert ei.value.code == "identity" and effects(provider) == []


def _admit(env, tmp_path, name, tool_id, body=None):
    art = tmp_path / f"{name}.py"
    shutil.copy(ROOT / "tests/fixtures/capabilities/good_tool.py", art)
    if body:
        art.write_text(body(art.read_text()))
    from tests.test_G14_capability import cap_record
    cid = f"CAP-{name.upper()}"
    admission.submit(env.conn, env.clock, cap_record(cid), art, actor="user")
    admission.evaluate(env.conn, env.clock, env.home, cid)
    admission.verify(env.conn, env.clock, cid, license_ref="kendi kodumuz", actor="user")
    env.control("capability.admit", {"capability_id": cid, "version": 1, "artifact_sha256": admission.sha256_file(art), "tool_id": tool_id})
    return art, cid


def test_11_capability_cannot_replace_builtin_tool_or_claim_another_tool_id(env, tmp_path):
    builtin = tools.ADAPTERS["fs.write_project_file"]
    with pytest.raises(control.ControlError, match="yerleşik"):
        _admit(env, tmp_path, "a", "fs.write_project_file")
    _admit(env, tmp_path, "b", "text.other")                                  # dosyadaki araç kimliği "text.reverse": kabul edilenle uyuşmuyor
    assert admission.load_active(env.conn, env.clock) == []
    assert env.conn.execute("SELECT state FROM capabilities WHERE capability_id='CAP-B'").fetchone()[0] == "QUARANTINED"
    assert tools.ADAPTERS["fs.write_project_file"] is builtin and "text.other" not in tools.ADAPTERS


def test_11_12_broken_capability_is_quarantined_and_does_not_block_startup(env, tmp_path):
    art, cid = _admit(env, tmp_path, "c", "text.reverse", body=lambda s: s.replace("ADAPTER = Reverse()", "ADAPTER = Reverse()\nif __name__ != '__main__':\n    raise RuntimeError('içe aktarılınca patlar')"))
    assert admission.load_active(env.conn, env.clock) == []                    # hata fırlatmaz; karantinaya alır
    assert env.conn.execute("SELECT state FROM capabilities WHERE capability_id=?", (cid,)).fetchone()[0] == "QUARANTINED"
    art2, cid2 = _admit(env, tmp_path, "d", "text.reverse")
    pyc = tmp_path / "__pycache__"
    pyc.mkdir(exist_ok=True)
    (pyc / "d.cpython-314.pyc").write_bytes(b"sahte onbellek")                 # planted önbellek: yükleme dosya baytlarından yapılır
    assert admission.load_active(env.conn, env.clock) == [cid2] and tools.ADAPTERS["text.reverse"].tool_id == "text.reverse"


def test_13_no_fallback_for_approved_calls_and_no_pricier_fallback(env):
    cheap = [{**PAID[0]}]
    pricey = [{**PAID[0], "input_chf_per_million_tokens": 30.0, "output_chf_per_million_tokens": 150.0}]
    fakes = env.model_setup(provider_record("a_llm", models=cheap, priority=0), provider_record("b_llm", models=pricey, priority=1))
    env.pulse.lease_ttl_ms = 10 ** 9
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("belge " * 200, "INTERNAL"))
    assert v["state"] == "WAITING_APPROVAL" and v["provider_id"] == "a_llm"
    env.model.approve(v["call_id"], env.signer.sign(env.model.approval_template(v["call_id"], env.signer.device_id)))
    tok = env.reclaim(tid)
    fakes["a_llm"].script = ["DOWN"]
    out = env.model.execute(v["call_id"], worker_id="w1", token=tok)
    assert out["state"] == "FAILED" and fakes["b_llm"].calls == []             # kullanıcı yalnızca A'yı onayladı


def test_14_instruction_is_length_capped_and_scrubbed(env):
    (fake,) = env.model_setup().values()
    tid, tok = env.running_task()
    with pytest.raises(M.ModelError, match="en çok"):
        env.ask(tid, tok, key="big", instruction="x" * 8001)
    v = env.ask(tid, tok, key="s", instruction="Şunu özetle. Anahtar: sk-abcdefghijklmnopqrstuvwx")
    env.model.execute(v["call_id"], worker_id="w1", token=tok)
    assert "sk-abcdefghijklmnop" not in json.dumps(fake.calls[0]["parts"]) and "[ÇIKARILDI]" in fake.calls[0]["parts"][1]["text"]
    assert "sk-abcdefghijklmnop" not in env.conn.execute("SELECT request_json FROM model_calls").fetchone()[0]


def test_15_read_tool_result_raises_task_taint(env, provider):
    from apps.local_controller import daemon
    env.grant()
    tid, tok = env.running_task()
    env.conn.execute("UPDATE tool_manifests SET record_json=json_set(record_json,'$.cost_model.estimate_chf',0) WHERE tool_id='fake.lookup'")
    v = env.propose(tid, tok, "fake.lookup", target="company:a", target_type="company", query="q", data_class="PUBLIC")
    env.approve(v["action_id"])
    tok = env.reclaim(tid)
    assert taint.of_task(env.conn, tid) == "PUBLIC"
    core = daemon.Core.__new__(daemon.Core)
    core.conn, core.clock, core.pulse, core.gateway = env.conn, env.clock, env.pulse, env.gw
    daemon.METHODS["action.execute"](core, {"task_id": tid, "worker_id": "w1", "token": tok, "action_id": v["action_id"]})
    assert taint.of_task(env.conn, tid) == "CONFIDENTIAL"                      # aracın taşıyabildiği en yüksek sınıf


def test_16_banned_content_cannot_reenter_the_store(env):
    r = env.remember("Silinecek", "x", src_text="YASAKLANACAK HAM İÇERİK")
    env.memory.delete(r["record_id"], actor="user")
    with pytest.raises(content.ContentError, match="silinmiş"):
        env.item("YASAKLANACAK HAM İÇERİK", origin="FETCH", trusted=False)


def test_19_unknown_egress_rule_values_fail_closed(env, tmp_path, monkeypatch):
    from kernel import contracts as C
    d = tmp_path / "contracts"
    shutil.copytree(C.CONTRACTS, d)
    monkeypatch.setattr(C, "CONTRACTS", d)
    f = d / "egress_matrix.yaml"
    f.write_text(f.read_text().replace("fetch_query: NO_PERSONAL_DATA", "fetch_query: SERBEST"))
    with pytest.raises(control.ControlError, match="tanınmayan değer"):
        control.egress_file()
    f.write_text(f.read_text().replace("fetch_query: SERBEST", "fetch_query: NO_PERSONAL_DATA").replace(
        "RESTRICTED:   {local: ALLOW, model_provider: DENY,             fetch_query: DENY", "RESTRICTED:   {local: ALLOW, model_provider: DENY,             fetch_query: ALLOW"))
    with pytest.raises(control.ControlError, match="gevşetilmiş"):
        control.egress_file()
    env.model_setup()                                                          # kabul edilmiş matris bozuk değer taşısa bile: gitmez
    pinned = json.loads(env.conn.execute("SELECT value FROM meta WHERE key='egress_matrix'").fetchone()[0])
    pinned["data"]["matrix"]["INTERNAL"]["model_provider"] = "HERKESE"
    env.conn.execute("UPDATE meta SET value=? WHERE key='egress_matrix'", (json.dumps(pinned),))
    tid, tok = env.running_task()
    assert env.ask(tid, tok, env.item("x", "INTERNAL"))["state"] == "DENIED"


def test_19_superseded_record_with_future_validity_is_not_current(env, clock):
    tid, _ = env.running_task()
    old = env.remember("Eski fiyat 100", "fiyat", valid_to_ms=clock.now_ms() + 10 ** 10)
    clock.advance(1000)
    new = env.remember("Yeni fiyat 120", "fiyat", supersedes=old["record_id"])
    assert [r["record_id"] for r in env.memory.query(tid, subject_key="fiyat")] == [new["record_id"]]
