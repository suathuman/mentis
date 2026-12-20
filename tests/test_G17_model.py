"""G17 — Model yönlendirme; G42-S1..S3 — veri sınıfı × sağlayıcı (sahte sağlayıcıyla)."""
import json
import shutil

import pytest

from kernel import content
from kernel import contracts as C
from kernel.gateways import model as M
from kernel.guardian import audit, control, taint
from kernel.guardian.approval import ApprovalRejected
from tests.fake_model import provider_record

PAID = [{"model_id": "fake-1", "pinned_version": "v", "input_chf_per_million_tokens": 3.0, "output_chf_per_million_tokens": 15.0, "max_output_tokens": 256}]
SECRET = "COK-GIZLI-MUSTERI-NOTU-7781"


def done(env, tid, tok, v, worker="w1"):
    return env.model.execute(v["call_id"], worker_id=worker, token=tok)


def test_free_internal_call_is_authorized_and_logged(env):
    (fake,) = env.model_setup().values()
    tid, tok = env.running_task()
    it = env.item("Toplantı notu: sürüm cuma günü.", "INTERNAL")
    v = env.ask(tid, tok, it)
    assert (v["state"], v["risk"], v["data_class"], v["est_cost_rappen"]) == ("AUTHORIZED", "R1", "INTERNAL", 0)
    out = done(env, tid, tok, v)
    assert out["state"] == "SUCCEEDED" and out["output_item_id"] and len(fake.calls) == 1
    m = content.meta(env.conn, out["output_item_id"])
    assert (m["origin"], m["trusted"], m["data_class"]) == ("MODEL", 0, "INTERNAL")      # model çıktısı güvenilmeyen veridir
    again = env.ask(tid, tok, it)                                                        # aynı anahtar: ikinci çağrı yok
    assert again["call_id"] == v["call_id"] and len(fake.calls) == 1
    with pytest.raises(M.ModelError, match="farklı istekle"):
        env.ask(tid, tok, it, instruction="Başka bir şey yap.")


def test_G17_S1_provider_not_on_allowlist(env):
    fakes = env.model_setup()
    M.ADAPTERS["shadow_llm"] = fakes["fake_llm"]                 # bağdaştırıcısı olsa da kayıtlı değil
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("x", "PUBLIC"), provider_id="shadow_llm")
    assert v["state"] == "DENIED" and "izin listesinde olmayan sağlayıcı" in v["reason"]
    assert fakes["fake_llm"].calls == []


def test_G17_S1_registered_but_no_permission_is_default_deny(env):
    (fake,) = env.model_setup(grant=False).values()
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("x", "PUBLIC"))
    assert v["state"] == "DENIED" and "varsayılan red" in v["reason"] and fake.calls == []
    tid2, tok2 = env.running_task(worker="w2", requested_effects=["write_note"])          # görev etkisi yok
    env.grant("PERM-M", resource={"provider": "fake_llm", "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]},
              actions_allowed=["model_call"])
    v = env.ask(tid2, tok2, env.item("x", "PUBLIC"), worker="w2")
    assert v["state"] == "DENIED" and "bu etki yok: model_call" in v["reason"]


def test_G17_S2_no_silent_fallback_to_disallowed_provider(env):
    fakes = env.model_setup(provider_record("public_only", allowed_data_classes=["PUBLIC"], priority=0),
                            provider_record("internal_ok", priority=1))
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("iç not", "INTERNAL"), provider_id="public_only")
    assert v["state"] == "DENIED" and "INTERNAL veri için izinli değil" in v["reason"]     # istenen sağlayıcı izinli değil: başka birine düşülmez
    assert fakes["public_only"].calls == fakes["internal_ok"].calls == []
    v2 = env.ask(tid, tok, env.item("iç not", "INTERNAL"), key="m2")                       # sağlayıcı belirtilmezse: izinli olan seçilir
    assert (v2["state"], v2["provider_id"]) == ("AUTHORIZED", "internal_ok")


def test_G17_S3_outage_falls_back_only_to_permitted_provider(env):
    fakes = env.model_setup(provider_record("a_llm", priority=0), provider_record("b_public", allowed_data_classes=["PUBLIC"], priority=1),
                            provider_record("c_llm", priority=2))
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("iç not", "INTERNAL"))
    assert v["provider_id"] == "a_llm"
    fakes["a_llm"].script = ["DOWN"]
    out = done(env, tid, tok, v)
    assert (out["state"], out["provider_id"]) == ("SUCCEEDED", "c_llm")                    # b_public atlandı: INTERNAL'a izinli değil
    assert fakes["b_public"].calls == [] and len(fakes["c_llm"].calls) == 1
    # hiçbir izinli alternatif yoksa: çağrı başarısız, neden görünür, maliyet yok
    fakes["a_llm"].script, fakes["c_llm"].script = ["DOWN"], ["DOWN"]
    v2 = env.ask(tid, tok, env.item("iç not 2", "INTERNAL"), key="m2")
    out2 = done(env, tid, tok, v2)
    assert out2["state"] == "FAILED" and "ulaşılamadı" in out2["reason"] and out2["actual_cost_rappen"] is None
    assert fakes["b_public"].calls == []


def test_G17_S3_fallback_provider_must_also_be_under_a_permission(env):
    fakes = env.model_setup(provider_record("a_llm", priority=0))
    fakes.update(env.model_setup(provider_record("z_llm", priority=5), grant=False))       # kayıtlı ama izin yok
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("iç not", "INTERNAL"))
    fakes["a_llm"].script = ["DOWN"]
    assert done(env, tid, tok, v)["state"] == "FAILED" and fakes["z_llm"].calls == []


def test_G17_S4_every_call_is_logged_without_content(env):
    (fake,) = env.model_setup().values()
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item(f"Müşteri görüşmesi: {SECRET}", "INTERNAL"))
    out = done(env, tid, tok, v)
    (e,) = [x for x in audit.entries(env.conn, kind="model.call") if x["subject"] == v["call_id"]]
    d = json.loads(e["detail_json"])
    assert d["provider_id"] == "fake_llm" and d["model"] == "fake-1" and d["data_class"] == "INTERNAL"
    assert d["input_tokens"] > 0 and d["output_tokens"] > 0 and d["actual_cost_rappen"] == 0 and len(d["request_sha256"]) == 64
    assert [x["decision"] for x in audit.entries(env.conn, kind="model.decision") if x["subject"] == v["call_id"]] == ["ALLOW"]
    assert SECRET in fake.calls[0]["parts"][2]["text"]                                     # sağlayıcıya gitti...
    env.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    for f in env.home.glob("control.db*"):                                                 # ...ama hiçbir kayıtta düz metin yok
        assert SECRET.encode() not in f.read_bytes()
    assert out["input_tokens"] == d["input_tokens"]


@pytest.fixture
def named(tmp_path, monkeypatch):
    def name(env, *provider_ids):
        d = tmp_path / "contracts"
        if not d.exists():
            shutil.copytree(C.CONTRACTS, d)
        f = d / "egress_matrix.yaml"
        text = f.read_text()
        line = next(ln for ln in text.splitlines() if ln.startswith("named_providers_for_confidential:"))
        f.write_text(text.replace(line, f"named_providers_for_confidential: [{', '.join(provider_ids)}]"))
        monkeypatch.setattr(C, "CONTRACTS", d)
        env.control("egress.accept", {"hash": control.egress_file()["hash"]})
    return name


def test_G42_S1_confidential_only_to_explicitly_named_provider(env, named):
    conf = ["PUBLIC", "INTERNAL", "CONFIDENTIAL"]
    fakes = env.model_setup(provider_record("a_llm", allowed_data_classes=conf, priority=0), provider_record("b_llm", allowed_data_classes=conf, priority=1))
    for pid in ("a_llm", "b_llm"):
        env.grant(f"PERM-MODEL-{pid.upper().replace('_', '-')}", version=2, data={"maximum_sensitivity": "CONFIDENTIAL"},
                  resource={"provider": pid, "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]}, actions_allowed=["model_call"])
    tid, tok = env.running_task()
    it = env.item("Sözleşme taslağı", "CONFIDENTIAL")
    v = env.ask(tid, tok, it)
    assert v["state"] == "DENIED" and "adı açıkça yazılmış sağlayıcıya" in v["reason"]     # matriste kimse yazılı değil
    named(env, "b_llm")
    v2 = env.ask(tid, tok, it, key="m2")
    assert (v2["state"], v2["provider_id"]) == ("AUTHORIZED", "b_llm")                     # yalnızca adı yazılı olan
    assert done(env, tid, tok, v2)["state"] == "SUCCEEDED" and fakes["a_llm"].calls == [] and len(fakes["b_llm"].calls) == 1
    v3 = env.ask(tid, tok, it, key="m3", provider_id="a_llm")
    assert v3["state"] == "DENIED"


def test_G42_S1_egress_matrix_change_is_R4_and_restricted_cannot_be_opened(env, named, tmp_path, monkeypatch):
    from tests.env import SoftwareSigner
    weak = SoftwareSigner("weak", presence_bound=False)
    env.control("device.enroll", weak.device())
    d = tmp_path / "contracts"
    shutil.copytree(C.CONTRACTS, d)
    monkeypatch.setattr(C, "CONTRACTS", d)
    f = d / "egress_matrix.yaml"
    before = list(env.model.egress()["named_providers_for_confidential"])
    text = f.read_text()
    line = next(ln for ln in text.splitlines() if ln.startswith("named_providers_for_confidential:"))
    f.write_text(text.replace(line, "named_providers_for_confidential: [x]"))
    with pytest.raises(ApprovalRejected):
        env.control("egress.accept", {"hash": control.egress_file()["hash"]}, signer=weak)
    assert env.model.egress()["named_providers_for_confidential"] == before and "x" not in before   # dosya değişti ama kabul edilmedi
    f.write_text(f.read_text().replace("RESTRICTED:   {local: ALLOW, model_provider: DENY", "RESTRICTED:   {local: ALLOW, model_provider: ALLOW"))
    with pytest.raises(control.ControlError, match="gevşetilmiş"):
        control.egress_file()


def test_G42_S2_restricted_goes_to_no_provider(env, named):
    conf = ["PUBLIC", "INTERNAL", "CONFIDENTIAL"]
    (fake,) = env.model_setup(provider_record("a_llm", allowed_data_classes=conf)).values()
    named(env, "a_llm")
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("Pasaport taraması", "RESTRICTED"))
    assert v["state"] == "DENIED" and "RESTRICTED veri hiçbir model sağlayıcısına gitmez" in v["reason"] and fake.calls == []
    # RESTRICTED okumuş görev, PUBLIC içerikle bile çağrı yapamaz (bulaşma)
    tid2, tok2 = env.running_task(worker="w2")
    content.read_for_task(env.conn, env.clock, env.keys, env.item("gizli", "RESTRICTED"), tid2, actor="agent:x")
    v2 = env.ask(tid2, tok2, env.item("zararsız", "PUBLIC"), worker="w2", declared_class="PUBLIC")
    assert v2["state"] == "DENIED" and v2["data_class"] == "RESTRICTED" and fake.calls == []


def test_G42_S3_unknown_class_is_treated_as_restricted(env):
    (fake,) = env.model_setup().values()
    tid, tok = env.running_task()
    it = env.item("sınıfı yazılmamış içerik", None)
    assert content.meta(env.conn, it)["data_class"] == "RESTRICTED"
    assert env.ask(tid, tok, it)["state"] == "DENIED" and fake.calls == []
    assert content.meta(env.conn, env.item("x", "UYDURMA"))["data_class"] == "RESTRICTED"


def test_paid_call_needs_approval_reserves_and_books_actual_cost(env):
    (fake,) = env.model_setup(provider_record(models=PAID)).values()
    env.pulse.lease_ttl_ms = 3600_000
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("Uzun bir belge. " * 200, "INTERNAL"))
    assert v["state"] == "WAITING_APPROVAL" and v["est_cost_rappen"] > 0                   # eşik tanımsız: her ücretli çağrı onay ister
    assert "eşik tanımsız" in v["reason"] or "onay" in v["reason"]
    assert env.pulse.get_task(tid)["state"] == "WAITING_APPROVAL" and fake.calls == []
    t = env.model.approval_template(v["call_id"], env.signer.device_id)
    env.model.approve(v["call_id"], env.signer.sign(t))
    with pytest.raises(ApprovalRejected):
        env.model.approve(v["call_id"], env.signer.sign(t))                                # tek kullanımlık
    tok = env.reclaim(tid)
    out = done(env, tid, tok, v)
    assert out["state"] == "SUCCEEDED" and 0 < out["actual_cost_rappen"] <= out["est_cost_rappen"]
    (row,) = env.conn.execute("SELECT * FROM ledger_entries").fetchall()
    assert row["amount_rappen"] == out["actual_cost_rappen"] and row["action_id"] == v["call_id"]
    b = env.model.budget.status()
    assert b["spent_rappen"] == out["actual_cost_rappen"] and b["reserved_rappen"] == 0


def test_lost_response_books_full_estimate_and_is_not_blindly_retried(env):
    (fake,) = env.model_setup(provider_record(models=PAID)).values()
    env.pulse.lease_ttl_ms = 3600_000
    tid, tok = env.running_task()
    it = env.item("belge " * 100, "INTERNAL")
    v = env.ask(tid, tok, it)
    env.model.approve(v["call_id"], env.signer.sign(env.model.approval_template(v["call_id"], env.signer.device_id)))
    tok = env.reclaim(tid)
    fake.script = ["LOST"]
    out = done(env, tid, tok, v)
    assert out["state"] == "UNKNOWN" and out["actual_cost_rappen"] == out["est_cost_rappen"]      # maliyet gerçekleşmiş sayılır
    assert done(env, tid, tok, v)["state"] == "UNKNOWN" and len(fake.calls) == 1                  # aynı kayıt yeniden gönderilmez
    assert env.ask(tid, tok, it)["call_id"] == v["call_id"]


def test_budget_exhausted_blocks_model_call(env):
    (fake,) = env.model_setup(provider_record(models=PAID)).values()
    env.pulse.lease_ttl_ms = 3600_000
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("belge " * 100, "INTERNAL"))
    env.model.approve(v["call_id"], env.signer.sign(env.model.approval_template(v["call_id"], env.signer.device_id)))
    tok = env.reclaim(tid)
    env.model.budget.reserve("system/other", 30_000, ttl_ms=600_000)
    out = done(env, tid, tok, v)
    assert out["state"] == "DENIED" and "bütçe" in out["reason"] and fake.calls == []


def test_pending_price_is_denied(env):
    pend = [{**PAID[0], "input_chf_per_million_tokens": "PENDING_PROVIDER_CHECK"}]
    (fake,) = env.model_setup(provider_record(models=pend)).values()
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("x", "PUBLIC"))
    assert v["state"] == "DENIED" and "fiyatı tanımsız" in v["reason"]


def test_minimization_strips_personal_fields_and_secrets(env):
    (fake,) = env.model_setup().values()
    tid, tok = env.running_task()
    rec = json.dumps({"company": "Acme AG", "contact": {"name": "A. Müller", "email": "a@acme.example", "phone": "+41 00"},
                      "notes": "anahtar sk-abcdefghijklmnopqrstuv içerir", "api_key": "xyz"})
    out = done(env, tid, tok, env.ask(tid, tok, env.item(rec, "INTERNAL")))
    sent = fake.calls[0]["parts"][2]["text"]
    assert "Acme AG" in sent and "A. Müller" in sent
    for gone in ("a@acme.example", "+41 00", "sk-abcdefghijklmnopqrstuv", "xyz"):
        assert gone not in sent
    assert out["redactions"] == 4


def test_stop_and_revocation_before_model_execution(env):
    from kernel.guardian import registry, stop
    (fake,) = env.model_setup().values()
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("x", "PUBLIC"))
    stop.stop(env.conn, env.clock, "TOOL", "model.*", actor="user")
    assert done(env, tid, tok, v)["state"] == "CANCELLED" and fake.calls == []
    stop.resume(env.conn, env.clock, "TOOL", "model.*", actor="user")
    v2 = env.ask(tid, tok, env.item("x", "PUBLIC"), key="m2")
    registry.revoke_permission(env.conn, env.clock, "PERM-MODEL-FAKE-LLM", actor="user", reason="x")
    assert done(env, tid, tok, v2)["state"] == "DENIED" and fake.calls == []


def test_class_raised_after_authorization_invalidates_call(env):
    (fake,) = env.model_setup().values()
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("x", "PUBLIC"))
    taint.raise_to(env.conn, tid, "CONFIDENTIAL")
    out = done(env, tid, tok, v)
    assert out["state"] == "DENIED" and "yükseldi" in out["reason"] and fake.calls == []


def test_recover_marks_dispatched_calls_unknown(env):
    env.model_setup(provider_record(models=PAID))
    env.pulse.lease_ttl_ms = 3600_000
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("belge " * 50, "INTERNAL"))
    env.model.approve(v["call_id"], env.signer.sign(env.model.approval_template(v["call_id"], env.signer.device_id)))
    env.conn.execute("UPDATE model_calls SET state='DISPATCHED' WHERE call_id=?", (v["call_id"],))
    assert env.model.recover() == [v["call_id"]]
    assert env.model.view(v["call_id"])["state"] == "UNKNOWN"


def test_reservation_covers_the_text_actually_sent_including_untrusted_wrappers(env):
    """Gerileme (12.11.2026): rezervasyon ham metinden hesaplanıyordu; güvenilmeyen veri sarmalayıcıları gönderim anında maliyeti
    rezervasyonun bir kuruş üstüne çıkarınca çağrı 'rezervasyondan pahalı' diye düşüyordu (haftalık strateji görevi böyle başarısız oldu)."""
    big = [{"model_id": "fake-1", "pinned_version": "v", "input_chf_per_million_tokens": 300.0, "output_chf_per_million_tokens": 15.0, "max_output_tokens": 256}]   # pahalı girdi: sarmalayıcı her boyutta en az bir kuruş fark eder
    (fake,) = env.model_setup(provider_record(models=big)).values()
    for n in range(3300, 3360, 4):                                    # kuruş sınırının iki yanını tarayan girdi boyutları
        tid, tok = env.running_task(worker=f"w{n}")
        it = env.item("a" * n, "INTERNAL", origin="FETCH", trusted=False)
        v = env.ask(tid, tok, it, key=f"m{n}", worker=f"w{n}")
        parts, _ = env.model._parts(env.conn.execute("SELECT * FROM model_calls WHERE call_id=?", (v["call_id"],)).fetchone())
        need = M.cost_rappen(big[0], M.estimate_tokens("".join(p["text"] for p in parts)), 256)
        assert v["state"] in ("AUTHORIZED", "WAITING_APPROVAL") and v["est_cost_rappen"] >= need, (n, v["est_cost_rappen"], need)


def test_model_permission_limits_are_actually_enforced_for_model_calls(env):
    """Gerileme (12.11.2026): izin kullanımı yalnızca eylem tablosundan sayılıyordu; model çağrıları sayılmadığı için model izinlerindeki
    'günde en çok N çağrı' ve 'toplam tutar' sınırları fiilen uygulanmıyordu."""
    from tests import fake_model
    rec = provider_record()                                    # ücretsiz model: çağrılar onay beklemeden yetkilenir
    fake_model.install(rec["provider_id"])
    env.control("model_provider.register", {"record": rec})
    env.grant("PERM-SINIRLI", resource={"provider": rec["provider_id"], "account_ref": rec["account_ref"], "resource_types": ["model"], "targets": ["model:*"]}, actions_allowed=["model_call"],
              limits={"calls_per_day": 2, "total_cost_chf": 50, "concurrency": 5, "auto_risk_ceiling": "R2"})
    states = []
    for i in range(3):
        tid, tok = env.running_task(worker=f"w{i}")
        v = env.ask(tid, tok, env.item(f"Not {i}: sürüm cuma günü.", "INTERNAL"), key=f"m{i}", worker=f"w{i}")
        states.append((v["state"], v.get("reason") or ""))
    assert [s for s, _ in states] == ["AUTHORIZED", "AUTHORIZED", "DENIED"], states            # üçüncü çağrı günlük sınıra takılır
