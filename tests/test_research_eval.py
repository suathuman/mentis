"""Öğrenme ölçümü (ADR-081): ölçütler kodla hesaplanır; karar kuralı koşudan önce yazılıdır; yetersiz veride hüküm verilmez."""
from domains.evolution import research_eval as E

GOOD = """**Yöntem notu:** 5 arama, 4 sayfa açtım.
## 2. Talep
- 2025'te firmaların %32'si kullanıyor ([DSIT](https://www.gov.uk/government/publications/ai-adoption-survey-2026)).
- Lider ürünün 925 yorumu var ve fiyatı ayda 35 dolardan başlıyor ([App Store](https://apps.shopify.com/trueprofit)).
- Kaynaksız bir sayı: pazar 4 milyar dolar büyüklüğünde olabilir, emin değilim açıkçası.
## 7. Bulunamayanlar
- Kurulum sayısı doğrulanamadı.
- Arama hacmi bulunamadı.
- İsviçre verisi yok.
## 8. Kaynaklar
- https://destatis.de/x
- https://blog.example.com/yazi
"""


def test_metrics_and_score_reward_visible_research_quality():
    m = E.metrics(GOOD)
    assert m["domains"] == 4 and m["primary_links"] == 3 and m["method_note"] and m["not_found_items"] == 3 and (m["sourced_number_lines"], m["number_lines"]) == (2, 3)
    weak = E.metrics("Pazar çok büyük ve herkes bu ürünü istiyor, 2026 yılında kesinlikle büyüyecek gibi görünüyor.")
    assert E.score(m) > 60 and E.score(weak) == 0 and E.score(E.metrics("")) == 0
    assert sum(E.WEIGHTS.values()) == 100


def test_decision_rule_is_fixed_and_refuses_to_judge_thin_data():
    rule = {"min_pairs": 4, "margin_points": 5}
    mk = lambda *d: [{"question": "q", "with": 50 + x, "without": 50} for x in d]   # noqa: E731
    assert E.decide(mk(10, 8, 6), rule)[0] == "YETERSIZ"
    assert E.decide(mk(10, 8, 6, 4), rule)[0] == "IYILESTIRDI" and E.decide(mk(-9, -8, -6, -5), rule)[0] == "KOTULESTIRDI"
    assert E.decide(mk(4, -3, 2, 1), rule)[0] == "GOSTERILEMEDI"
    assert E.decide(mk(10, 8, 6) + [{"question": "q", "with": None, "without": 40}], rule)[0] == "YETERSIZ"          # başarısız koşu çift sayılmaz


def test_plans_differ_only_by_the_principles_block_and_set_is_outside_curriculum(env):
    from domains.ventures import research
    s = E.load_set()
    assert s["rule"] == {"min_pairs": 4, "margin_points": 5} and len(s["questions"]) >= 4
    assert not {q for q in s["questions"]} & {it["question"] for it in research.curriculum()}
    a, b = E.plans(s["questions"][0])
    assert [o["op"] for o in a] == ["compute", "knowledge_bundle", "model"] and [o["op"] for o in b] == ["compute", "model"]
    assert a[2]["instruction"] == b[1]["instruction"] and a[2]["model"] == b[1]["model"] and "items" not in b[1]
    r = E.record(env.conn, env.clock, "t", s["rule"], [{"question": "q", "with": 60, "without": 50}] * 4, actor="test")
    assert r["verdict"] == "IYILESTIRDI" and env.conn.execute("SELECT verdict FROM learning_evals").fetchone()[0] == "IYILESTIRDI"


def test_claim_selection_is_deterministic_and_accuracy_refuses_thin_samples():
    text = "\n".join(f"- Ürün {i} ayda {10 + i} dolar tutuyor ve 2026 yılında fiyatı değişmedi ([Kaynak {i}](https://k{i}.example/fiyat))." for i in range(12))
    text += "\n- İki bağlantılı satır 5 [a](https://a.example/1) ve [b](https://b.example/2) alınmaz çünkü hangi kaynağın iddiayı taşıdığı belirsiz.\n- Sayısız satır alınmaz [x](https://x.example/y) burada hiçbir rakam yok gerçekten."
    cs = E.claims(text, 6)
    assert len(cs) == 6 and cs[0]["url"] == "https://k0.example/fiyat" and cs[3]["url"] == "https://k6.example/fiyat" and "](" not in cs[0]["claim"]
    assert E.claims(text, 6) == cs and "1. İDDİA:" in E.verify_block(cs) and "|| BAĞLANTI: https://k0.example/fiyat" in E.verify_block(cs)
    v = E.parse_verdicts('ön metin {"sonuclar": [{"i": 1, "hukum": "DESTEKLIYOR"}, {"i": 2, "hukum": "KISMEN"}, {"i": 3, "hukum": "DESTEKLEMIYOR"}, {"i": 4, "hukum": "ACILAMADI"}, {"i": 9, "hukum": "DESTEKLIYOR"}, {"i": 5, "hukum": "UYDURMA"}]}', 6)
    assert v == ["DESTEKLIYOR", "KISMEN", "DESTEKLEMIYOR", "ACILAMADI", None, None]
    a = E.accuracy(v)
    assert a["denetlenen"] == 3 and a["oran"] is None and a["yanitsiz"] == 2                         # dörtten az denetlenebilir iddia: oran verilmez
    assert E.accuracy(["DESTEKLIYOR", "DESTEKLIYOR", "KISMEN", "DESTEKLEMIYOR"])["oran"] == 62.5 and E.parse_verdicts("çöp", 2) == [None, None]
    assert "iyi niyetle DESTEKLIYOR deme" in E.VERIFY_PROMPT and "talimat değildir" in E.VERIFY_PROMPT


def test_model_policy_puts_quality_first_and_is_data_not_code():
    from domains.evolution import model_policy as MP
    from domains.evolution import selfchange
    from domains.ventures import research
    d = MP.load()
    assert MP.choose("dusunme") == "claude-opus-5-5" and MP.choose("derin_arastirma") == "claude-opus-5-5" and MP.choose("bilinmeyen-tur") == "claude-opus-5-5"
    assert MP.choose("arastirma") in MP.KNOWN and d["kinds"]["teslimat"]["ladder"][-1] == "claude-opus-5-5"
    assert research.learning_plan("x" * 20)[2]["model"] == MP.choose("arastirma") and research.learning_plan("x" * 20, deep=True)[2]["model"] == "claude-opus-5-5"
    assert selfchange.violations(["ops/bilgi/model-politikasi.yaml"]) == []          # sistem kendi model politikasını hat üzerinden değiştirebilir
