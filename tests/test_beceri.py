"""Beceri merdiveni (ADR-113): yöntem → sınanmamış taslak → sınanmış beceri. Taslak beceri değildir; yasak adım taslağa giremez."""
import json

from domains.core import playbooks, skills
from tests.test_kullanim import NOTE

GOOD = {"baslik": "Dar sektörde teklif öncesi araştırma", "amac": "Bir sektördeki 200 şirketi listeleyip her biri için tek cümlelik gözlem hazırlamak; teklif kalitesini artırır.",
        "uygun_oldugu": "Hizmet satan küçük ekipler; B2B", "basarisiz_olabilecegi": ["liste kalitesi düşükse"], "gerekli_araclar": [{"ad": "Apollo", "maliyet": "ücretsiz katman, 13.11.2026", "kaynak": "https://apollo.example/pricing"}, {"maliyet": "adsız"}],
        "adimlar": ["Dar bir sektör seç ve gerekçesini yaz", "Herkese açık kaynaklardan 200 şirketlik liste çıkar", "Her şirket için sitesinden tek cümlelik gözlem yaz"],
        "sinama_plani": "Geçmişteki 10 fırsat kaydında gözlemli ve gözlemsiz teklif taslağını eleştirmene kör karşılaştırt.", "basari_olcutu": "10 çiftin en az 7'sinde gözlemli taslak tercih edilir",
        "durma_kosulu": "5 çiftten azında tercih edilirse bırak", "kisit_durumu": "izin_gerekir", "kisit_notu": "gönderim adımı iletişim izni ister (I-22); taslak yalnız hazırlık adımlarını içerir", "guncellik": "Apollo ücretsiz katmanı bugün var (kaynak)."}


def test_draft_needs_purpose_steps_test_plan_criteria_and_constraint_status():
    c = skills.parse("Araştırdım.\n" + json.dumps(GOOD, ensure_ascii=False))
    assert c["constraint"] == "izin_gerekir" and len(c["steps"]) == 3 and [t["name"] for t in c["tools"]] == ["Apollo"]
    for bad in ({**GOOD, "adimlar": GOOD["adimlar"][:2]}, {**GOOD, "sinama_plani": ""}, {**GOOD, "durma_kosulu": None}, {**GOOD, "kisit_durumu": "serbest"},
                {**GOOD, "adimlar": GOOD["adimlar"] + ["Müşteriye sonuç garantisi ver ve sözleşmeye yaz"]}):
        assert skills.parse(json.dumps(bad, ensure_ascii=False)) is None
    assert skills.parse("düz metin") is None and "İÇ ortamda" in skills.PROMPT and "BUGÜN" in skills.PROMPT and len(skills.PROMPT) < 8000


def test_one_relevant_unflagged_method_becomes_a_draft_and_is_never_called_a_skill(env):
    playbooks.store(env.conn, env.clock, "deneme", "TASK-CALISMA-X-0-000", NOTE.replace("(2) 200 şirketlik liste çıkar.", "(2) 200 şirketlik liste çıkar ve doğrula; her adımı kayda geçir, sonuçları ölç."))
    (p,) = skills.pending(env.conn, "ilk müşteriyi soğuk e-posta ile bulmak")
    assert p["task_id"].startswith("TASK-BECERI-") and "Soğuk e-postayla ilk müşteri" in p["text"] and skills.plan("X")[1]["provider_id"] == "claude_code_research"
    assert skills.store(env.conn, env.clock, p["task_id"], "bozuk") is False and skills.counts(env.conn)["draft"] == 0
    assert skills.store(env.conn, env.clock, p["task_id"], json.dumps(GOOD, ensure_ascii=False)) is True
    assert skills.counts(env.conn) == {"draft": 1, "tested": 0, "passed": 0, "needs_permission": 1, "forbidden": 0}
    (line,) = skills.evidence_lines(env.conn)
    assert "SINANMAMIŞ TASLAK" in line and "kısıt: izin_gerekir" in line and "Başarı:" in line
    assert "1 taslak (sınanmamış), 0 sınandı (0 geçti)" in skills.summary_line(env.conn)
    assert all(x["playbook_id"] != p["playbook_id"] for x in skills.pending(env.conn, "ilk müşteriyi soğuk e-posta ile bulmak", 5))       # aynı yöntem ikinci kez taslaklanmaz
    env.conn.execute("UPDATE skills SET card_json=?", (json.dumps({**skills.parse(json.dumps(GOOD, ensure_ascii=False)), "constraint": "yasak"}, ensure_ascii=False),))
    assert skills.evidence_lines(env.conn) == []                                                # kurallarla bağdaşmayan taslak işe verilmez


def test_desk_test_applies_the_draft_and_an_independent_model_judges_it(env):
    """ADR-118: uygulayıcı (Codex) taslağı örnek vakaya uygular; hakem (karar modeli, başka aile) ölçüte göre değerlendirir; geçen 'beceri' olur."""
    playbooks.store(env.conn, env.clock, "deneme", "TASK-CALISMA-X-0-000", NOTE.replace("(2) 200 şirketlik liste çıkar.", "(2) 200 şirketlik liste çıkar ve doğrula; her adımı kayda geçir, sonuçları ölç."))
    (p,) = skills.pending(env.conn, "ilk müşteriyi soğuk e-posta ile bulmak")
    skills.store(env.conn, env.clock, p["task_id"], json.dumps(GOOD, ensure_ascii=False))
    (t,) = skills.test_pending(env.conn)
    plan = skills.test_plan("ITEM")
    assert [o.get("provider_id") for o in plan if o["op"] == "model"] == ["openai_codex_cli", "typesafe_jev"] and plan[2]["items"] == ["ITEM", "$u"]
    assert "izin gerekir" in skills.APPLY and len(skills.case_text(env.conn)) > 20

    def verdict(p_, q_, inv):
        return json.dumps({"olcut": {"noul": p_}, "somut": {"score": q_}, "uydurma": {"noul": inv}})
    assert skills.test_store(env.conn, env.clock, t["task_id"], "bozuk", "x") is False
    assert skills.test_store(env.conn, env.clock, t["task_id"], verdict(0.9, 2.6, 0.8), "x" * 500) is True       # uydurma şüphesi: geçmez
    assert skills.listing(env.conn)[0]["status"] == "SINANDI" and "GEÇEMEDİ" in skills.evidence_lines(env.conn)[0]
    env.conn.execute("UPDATE skills SET status='TASLAK'")
    assert skills.test_store(env.conn, env.clock, t["task_id"] + "-R1", verdict(0.88, 2.4, 0.1), "x" * 500) is True
    assert skills.listing(env.conn)[0]["status"] == "SINANDI" and "tam ölçek sınamasından henüz geçmedi" in skills.evidence_lines(env.conn)[0]   # tek vaka beceri yapmaz (14.11)
    assert skills.counts(env.conn)["passed"] == 0 and skills.test_pending(env.conn)[0]["full"] is True


def test_judge_v2_names_fields_that_exist_and_old_failures_are_retested_once():
    from domains.core import skills
    q = json.dumps(skills.JUDGE, ensure_ascii=False)
    assert "basari_olcutu" not in q and "'uygulama'" not in q and "beceri_taslagi.success" in q      # v1 olmayan alanları anıyordu
    assert skills.test_tid("SKL-ABC") == f"TASK-SINAMA-V{skills.JUDGE_VERSION}-ABC" and skills.JUDGE_VERSION >= 3
    import re as _re
    tid = skills.test_tid("SKL-ABC") + "-R1"
    assert "SKL-" + _re.sub(r"^V\d+-", "", _re.sub(r"-R\d+$", "", tid.removeprefix("TASK-SINAMA-"))) == "SKL-ABC"


def test_one_case_pass_never_makes_a_skill_and_full_scale_uses_the_original_criterion(env):
    from domains.core import skills
    env.conn.execute("INSERT INTO skills (skill_id, playbook_id, title, card_json, status, task_id, created_ms, updated_ms) VALUES ('SKL-XYZ','YNT-XYZ','t',?,'TASLAK','T',1,1)",
                     (json.dumps({"constraint": "serbest", "title": "t", "purpose": "p", "applies": "a", "steps": ["s"], "test_plan": "12 senaryo", "success": "12 senaryonun tamamı", "stop": "x"}),))
    env.conn.commit()
    good = json.dumps({"olcut": {"noul": 0.9}, "somut": {"score": 2.5}, "uydurma": {"noul": 0.05}})
    assert skills.test_store(env.conn, env.clock, skills.test_tid("SKL-XYZ"), good, "x" * 500)
    assert env.conn.execute("SELECT status FROM skills WHERE skill_id='SKL-XYZ'").fetchone()[0] == "SINANDI"      # tek vaka beceri yapmaz
    assert skills.case_passed(env.conn, "SKL-XYZ")
    pend = skills.test_pending(env.conn)
    assert pend and pend[0]["full"] and pend[0]["task_id"].startswith("TASK-SINAMA-TAM-")
    plan = skills.test_plan("ITEM", full=True)
    q = json.loads(plan[-1]["instruction"])["questions"]["olcut"]["instructions"]
    assert "EXACTLY as written" in q and "no scaling down" in q and skills.PASS_P == 0.7 and skills.PASS_Q == 2.0     # eşikler değişmedi
    bad = json.dumps({"olcut": {"noul": 0.69}, "somut": {"score": 3}, "uydurma": {"noul": 0.0}})
    skills.test_store(env.conn, env.clock, skills.test_tid("SKL-XYZ", full=True), bad, "x" * 500)
    assert env.conn.execute("SELECT status FROM skills WHERE skill_id='SKL-XYZ'").fetchone()[0] == "SINANDI"
    skills.test_store(env.conn, env.clock, skills.test_tid("SKL-XYZ", full=True) + "-R1", good, "x" * 500)
    assert env.conn.execute("SELECT status FROM skills WHERE skill_id='SKL-XYZ'").fetchone()[0] == "BECERI"       # yalnız tam ölçek geçince


def test_skill_selection_follows_the_capability_chain_not_old_ventures(env):
    from domains.core import skills
    q = skills.chain_query(env.conn)
    assert "fiyatlandırma" in q and "müşteri edinme" in q and "ürünleştirme" in q
    cov = skills.chain_coverage(env.conn)
    assert set(cov) == set(skills.CHAIN) and all(v == {"taslak": 0, "beceri": 0} for v in cov.values())
    import pathlib
    assert "FROM ventures WHERE stage" not in pathlib.Path("kernel/rhythm.py").read_text().split("def gen_ogrenme_gunluk")[1].split("def _gap_first")[0]
