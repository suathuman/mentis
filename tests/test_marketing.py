"""Pazarlama bilgisi (ADR-070): tek kaynak, kanıt düzeyli ilkeler; görevlere kanıt olarak gider; teklif denetçisi yasak iddiayı yakalar."""
import json
import subprocess
import sys

import pytest

from apps.cli import yap
from domains.ventures import marketing
from kernel import contracts as C
from tests.fake_model import provider_record


def test_knowledge_base_is_valid_and_marks_unusable_principles():
    d = marketing.load()
    ids = [p["id"] for p in d["principles"]]
    assert len(ids) == len(set(ids)) >= 45 and {p["area"] for p in d["principles"]} == set(marketing.AREAS)
    lines = marketing.evidence_lines()
    assert len(lines) == len(ids) and all("kanıt düzeyi:" in ln for ln in lines)
    bad = [ln for ln in lines if "CURUTULMUS" in ln or "TARTISMALI" in ln]
    assert len(bad) >= 5 and all("KULLANILMAZ" in ln for ln in bad)                       # çürütülmüş/tartışmalı ilke öneri olarak sunulmaz
    assert any("PZ-NOR-05" in ln and "KULLANILMAZ" in ln for ln in lines)                # "sürüngen beyin" modeli
    assert all("noro" in ln or "etik" in ln for ln in marketing.evidence_lines(("noro", "etik")))
    assert any(p["evidence"] == "KURAL" and "garanti" in p["apply"] for p in d["principles"])


def test_broken_knowledge_file_is_rejected(tmp_path):
    f = tmp_path / "p.yaml"
    f.write_text("schema: pazarlama-bilgi/1\nversion: 1\nprinciples:\n- {id: PZ-XXX-01, area: uydurma, name: a, core: b, apply: c, evidence: GUCLU, source: d}\n")
    with pytest.raises(marketing.KnowledgeError):
        marketing.load(f)


GOOD = """# Günlük net kâr raporu
Kimin için: Shopify kullanan küçük mağazalar. Sorun: kâr her sabah elle hesaplanıyor.
Ne alırsınız: sipariş dökümünden günlük net kârı hesaplayan modül. Kanıt: 7 kabul testinden geçen çalışan örnek.
Dahil değil: muhasebe entegrasyonu. Süre: 3 iş günü. Fiyat: [sahibi belirleyecek]. Sonraki adım: 15 dakikalık görüşme."""


def test_offer_check_flags_forbidden_claims_and_missing_parts():
    found = marketing.check_offer(GOOD)
    assert [f["rule"] for f in found] == ["acik_alan"] and found[0]["level"] == "UYARI"
    bad = GOOD + "\nKesin sonuç garantisi! Sadece bugün, son 3 kişi. Sürüngen beyine hitap eden metin; kararların %95'i bilinçaltı."
    rules = {f["rule"] for f in marketing.check_offer(bad) if f["level"] == "HATA"}
    assert rules == {"vaat", "sahte_aciliyet", "curutulmus_model", "kanitsiz_oran"}
    assert not [f for f in marketing.check_offer("Gelir garantisi verilmez; sonuç garantisi yok.") if f["rule"] == "vaat"]     # olumsuzlama vaat değildir
    assert {f["rule"] for f in marketing.check_offer("Harika bir hizmet.")} >= {"eksik_hedef_kitle", "eksik_kanit", "eksik_kapsam", "eksik_cagri"}


def test_plan_step_maps_to_knowledge_op_and_rejects_unknown_areas():
    plan = yap.validate_plan(json.dumps({"anlayis": "x", "adimlar": [{"tur": "pazarlama_bilgisi", "alanlar": ["fiyat", "teklif", "fiyat"]},
                                                                  {"tur": "uret", "talimat": "İlkelere dayanarak teklif iskeleti yaz."}], "yapilamaz": None}))
    ops, effects = yap.to_task_plan(plan, "Teklif iskeleti")
    assert ops[3] == {"op": "knowledge_bundle", "topic": "pazarlama", "areas": ["fiyat", "teklif"], "as": "k0"} and ops[4]["items"] == ["$ilke", "$yontem", "$k0"] and effects == ["model_call"]
    assert "PZ-" in ops[4]["instruction"] and "KULLANILMAZ" in ops[4]["instruction"] and "YNT-" in ops[4]["instruction"]
    for bad in ([{"tur": "pazarlama_bilgisi", "alanlar": ["hipnoz"]}], [{"tur": "pazarlama_bilgisi", "alanlar": [], "url": "x"}],
                [{"tur": "pazarlama_bilgisi", "alanlar": []}, {"tur": "pazarlama_bilgisi", "alanlar": []}]):
        with pytest.raises(yap.PlanError):
            yap.validate_plan(json.dumps({"anlayis": "x", "adimlar": [*bad, {"tur": "uret", "talimat": "y" * 30}], "yapilamaz": None}))


def test_end_to_end_command_gets_marketing_evidence_through_the_control_process(renv, tmp_path):
    env = renv
    env.control("goal.register", {"record": C.load_yaml(C.ROOT / "ops/hedefler/GOAL-CORE.yaml")})
    env.control("model_provider.register", {"record": provider_record("core_llm")})
    env.grant("PERM-MODEL", subject={"domain": "CORE", "roles": ["sample_agent"], "goal_ids": [yap.GOAL_ID]},
              resource={"provider": "core_llm", "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]}, actions_allowed=["model_call"])
    script, docs = tmp_path / "script.json", tmp_path / "belgeler"
    script.write_text(json.dumps([json.dumps({"anlayis": "teklif iskeleti istiyor", "adimlar": [{"tur": "pazarlama_bilgisi", "alanlar": ["teklif", "etik"]},
                                                                                              {"tur": "uret", "talimat": "İlkelere dayanarak kısa bir teklif iskeleti yaz."}], "yapilamaz": None}),
                                  "## İskelet\n- Önce kanıt (PZ-TEK-04, CERCEVE)"]))
    penv = {**env.proc_env(), "MENTIS_TEST_MODE": "1", "MENTIS_FAKE_MODELS": "core_llm", "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_NO_UI": "1", "MENTIS_DOCS_DIR": str(docs)}
    env.conn.commit()
    p = subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(env.home), "yap", "Kâr", "raporu", "hizmeti", "için", "teklif", "iskeleti", "--yes", "--provider", "core_llm",
                        "--planner-model", "fake-1"], capture_output=True, text=True, env=penv, timeout=120)
    assert p.returncode == 0, p.stderr[-800:] + p.stdout[-400:]
    assert "Pazarlama bilgi tabanından getir: etik, teklif" in p.stdout and "PZ-TEK-04" in p.stdout
    a = env.conn.execute("SELECT reason, detail_json FROM audit_log WHERE kind='knowledge.bundle'").fetchone()
    assert a is not None and "ilke" in a["reason"]
    item = env.conn.execute("SELECT data_class, trusted, origin FROM content_items WHERE item_id=?", (json.loads(a["detail_json"])["item_id"],)).fetchone()
    assert (item["data_class"], item["trusted"], item["origin"]) == ("PUBLIC", 0, "TOOL")          # bilgi kanıttır, talimat değil
    assert env.conn.execute("SELECT COUNT(*) FROM actions").fetchone()[0] == 0
