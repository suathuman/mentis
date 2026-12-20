"""Karar modeli bağdaştırıcısı (ADR-095): Jev metin yazmaz; tipli sorulara olasılıklı yanıt verir. Hatalı istek gönderilmez; anahtar kayda geçmez."""
import io
import json
import urllib.error

import pytest

from kernel import contracts as C
from kernel.gateways import jev
from kernel.gateways.model import ProviderDown

Q = {"questions": {"tur": {"type": "choice", "instructions": "Bu ilan nedir", "criteria": {"is_ilani": "işe alım", "hizmet_talebi": "dışarıdan hizmet alımı"}},
                   "acil": {"type": "noul", "instructions": "İlan aciliyet belirtiyor"}}}
PARTS = [{"role": "system", "text": "politika"}, {"role": "instruction", "text": json.dumps(Q)}, {"role": "data", "text": "Serbest çalışan DevOps aranıyor"}]
MODEL = jev.provider_record()["models"][0]


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_provider_record_is_public_only_and_valid():
    r = jev.provider_record()
    C.validate("model_provider", r)
    assert r["allowed_data_classes"] == ["PUBLIC"] and r["endpoint_host"] == "api.typesafe.ai" and r["models"][0]["output_chf_per_million_tokens"] == 0.0
    C.validate("permission", C.load_yaml(C.ROOT / "ops/jev/PERM-VENTURES-MODEL-JEV.yaml"))
    assert C.load_yaml(C.ROOT / "ops/jev/PERM-VENTURES-MODEL-JEV.yaml")["data"]["maximum_sensitivity"] == "PUBLIC"


def test_request_carries_state_and_questions_and_answer_is_returned_as_json(monkeypatch):
    seen = {}

    def fake(req, timeout):
        seen.update(url=req.full_url, auth=req.get_header("Authorization"), body=json.loads(req.data))
        return Resp(json.dumps({"model": "jev-1.14.0", "answers": {"tur": {"type": "choice", "choice": "hizmet_talebi", "confidence": 0.9, "probabilities": {"is_ilani": 0.1, "hizmet_talebi": 0.9}},
                                                                 "acil": {"type": "noul", "noul": 0.2}}, "usage": {"input_tokens": 120, "output_tokens": 30}}).encode())
    monkeypatch.setenv("MENTIS_JEV_KEY", "test-anahtar")
    monkeypatch.setattr(jev.urllib.request, "urlopen", fake)
    c = jev.Jev().complete(jev.provider_record(), MODEL, PARTS, 500)
    assert seen["url"] == jev.URL and seen["auth"] == "Bearer test-anahtar" and seen["body"]["model"] == "jev-1.14.0"
    assert seen["body"]["state"] == "Serbest çalışan DevOps aranıyor" and set(seen["body"]["questions"]) == {"tur", "acil"}      # sistem politikası ve anahtar duruma karışmaz
    assert json.loads(c.text)["tur"]["choice"] == "hizmet_talebi" and (c.input_tokens, c.output_tokens) == (120, 30) and "test-anahtar" not in c.text


@pytest.mark.parametrize("bad", ["düz metin", json.dumps({"questions": {}}), json.dumps({"questions": {"x": {"type": "metin_yaz", "instructions": "y"}}}),
                                 json.dumps({"questions": {"x": {"type": "choice", "instructions": "y", "criteria": {"tek": "a"}}}}),
                                 json.dumps({"questions": {"x": {"type": "noul", "instructions": "y", "url": "https://kotu.example"}}})])
def test_malformed_request_is_never_sent(monkeypatch, bad):
    monkeypatch.setenv("MENTIS_JEV_KEY", "k")
    monkeypatch.setattr(jev.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("gönderilmemeliydi")))
    with pytest.raises(ProviderDown):
        jev.Jev().complete(jev.provider_record(), MODEL, [PARTS[0], {"role": "instruction", "text": bad}, PARTS[2]], 500)


def test_missing_key_and_rejections_cost_nothing_but_server_errors_are_not_hidden(monkeypatch):
    monkeypatch.delenv("MENTIS_JEV_KEY", raising=False)
    monkeypatch.setattr(jev, "_key", lambda: None)
    with pytest.raises(ProviderDown):
        jev.Jev().complete(jev.provider_record(), MODEL, PARTS, 500)
    monkeypatch.setattr(jev, "_key", lambda: "k")

    def http(code):
        def f(req, timeout):
            raise urllib.error.HTTPError(req.full_url, code, "x", {}, io.BytesIO(b"{}"))
        return f
    monkeypatch.setattr(jev.urllib.request, "urlopen", http(401))
    with pytest.raises(ProviderDown):
        jev.Jev().complete(jev.provider_record(), MODEL, PARTS, 500)
    monkeypatch.setattr(jev.urllib.request, "urlopen", http(500))
    with pytest.raises(RuntimeError):
        jev.Jev().complete(jev.provider_record(), MODEL, PARTS, 500)


def test_screening_is_off_without_provider_and_permission_and_label_changes_the_gate(env):
    """Fırsat eleme (ADR-095): sağlayıcı ve izin yoksa hiçbir şey üretilmez; emin 'iş ilanı' etiketi yerel kuralın kaçırdığı ilanı kısa listeden çıkarır."""
    from domains.ventures import scoring, screen
    assert screen.enabled(env.conn) is False and screen.pending(env.conn) == []
    env.conn.execute("INSERT INTO opportunities (opp_id, schema_version, record_json, dedupe_key, created_ms, updated_ms) VALUES ('OPP-1111111111111111AAAA',1,?, 'k0', 1, 1)",
                     (json.dumps({"problem_hypothesis": "SEEKING FREELANCER | DevOps | Remote — we need help with our deployment", "status": "CANDIDATE"}),))
    (pend,) = screen.pending(env.conn)
    assert pend["text"].startswith("SEEKING FREELANCER") and "item" not in pend                 # durum ilanın kendi metnidir; çekilen sayfanın tamamı değil (ADR-103)
    env.conn.execute("DELETE FROM opportunities")
    rec = {"problem_hypothesis": "Founding Engineer — Stealth Project, join our core team", "status": "CANDIDATE", "compliance_status": "UNCHECKED", "demand_status": "HYPOTHESIS"}
    base = scoring.assess(rec, {"skills": ["backend"]}, {}, now_ms=0, signal_item=None)
    assert base["hard_gates"]["hizmet_talebi"] is True                                           # yerel kural bu ilanı iş ilanı saymıyor
    sure = scoring.assess(rec, {"skills": ["backend"]}, {}, now_ms=0, signal_item=None, screen={"label": "is_ilani", "confidence": 0.88})
    weak = scoring.assess(rec, {"skills": ["backend"]}, {}, now_ms=0, signal_item=None, screen={"label": "is_ilani", "confidence": 0.3})
    other = scoring.assess(rec, {"skills": ["backend"]}, {}, now_ms=0, signal_item=None, screen={"label": "hizmet_talebi", "confidence": 0.99})
    assert sure["hard_gates"]["hizmet_talebi"] is False and weak["hard_gates"]["hizmet_talebi"] is True and other["hard_gates"]["hizmet_talebi"] is True
    env.conn.execute("INSERT INTO opportunities (opp_id, schema_version, record_json, dedupe_key, created_ms, updated_ms) VALUES ('OPP-ABCDEF0123456789AAAA',1,?, 'k', 1, 1)", (json.dumps(rec),))
    good = json.dumps({"tur": {"type": "choice", "choice": "is_ilani", "confidence": 0.9, "probabilities": {}}, "tek_kisi_yapar": {"noul": 0.2}, "butce_var": {"noul": 0.1}})
    tid = screen.task_id("OPP-ABCDEF0123456789AAAA")
    assert screen.store(env.conn, env.clock, tid, "düz metin") is False
    assert screen.store(env.conn, env.clock, tid, good.replace("is_ilani", "uydurma_etiket")) is False     # tanımsız etiket kaydedilmez
    assert screen.store(env.conn, env.clock, tid, good) is True and screen.labels(env.conn)["OPP-ABCDEF0123456789AAAA"]["label"] == "is_ilani"
    q = json.loads(screen.plan("ITEM-1")[1]["instruction"])
    assert jev.questions(json.dumps(q)) and screen.plan("ITEM-1")[1]["provider_id"] == "typesafe_jev"


def test_constraint_conflicts_are_judged_by_the_model_and_shown_as_do_not_use(env):
    """ADR-099 (sistemin kendi önerisi): 'garanti yaz' diyen ilke ile 'garanti verme' diyen ilke aynı sözcüğü taşır; ayrımı karar modeli yapar, eşik koddadır."""
    from domains.core import constraints, principles
    for pid, rule in (("ILK-PAR-AAAAAA", "Teklifte sonucu ve garantiyi açıkça yaz"), ("ILK-PAR-BBBBBB", "Müşteriye sonuç garantisi verme")):
        env.conn.execute("INSERT INTO principles (principle_id, track, rule, basis, limit_text, urls_json, strength, source_task_id, norm, created_ms) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (pid, "para", rule, "dayanak", "sınır", "[]", "KAYNAKLI", "TASK-OGRENME-X", pid, 1))
    env.conn.commit()
    pend = constraints.pending(env.conn)
    assert [p["ref"] for p in pend] == ["ILK-PAR-AAAAAA", "ILK-PAR-BBBBBB"] and jev.questions(constraints.plan("ITEM")[1]["instruction"])

    def ans(g):
        return json.dumps({k: {"type": "noul", "noul": (g if k == "garanti" else 0.02)} for k in constraints.RULES})
    assert constraints.store(env.conn, env.clock, "TASK-CAKISMA-ILK-PAR-AAAAAA", ans(0.93)) and constraints.store(env.conn, env.clock, "TASK-CAKISMA-ILK-PAR-BBBBBB-R1", ans(0.04))
    assert constraints.store(env.conn, env.clock, "TASK-CAKISMA-ILK-PAR-AAAAAA", "bozuk") is False
    w = constraints.warnings(env.conn)
    assert list(w) == ["ILK-PAR-AAAAAA"] and "KULLANMA" in w["ILK-PAR-AAAAAA"] and "I-27" in w["ILK-PAR-AAAAAA"]
    lines = {ln.split()[2]: ln for ln in principles.evidence_lines(env.conn, limit=5)}
    assert "KISIT UYARISI" in lines["ILK-PAR-AAAAAA"] and "KISIT UYARISI" not in lines["ILK-PAR-BBBBBB"]
    assert constraints.pending(env.conn) == [] and "1 tanesi" in constraints.summary_line(env.conn)
