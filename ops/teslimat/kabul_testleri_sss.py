import pytest
from solution import FaqMatcher

FAQS = [
    {"id": "kargo", "question": "Kargo kaç günde gelir?", "answer": "Siparişler 2-4 iş günü içinde teslim edilir.", "keywords": ["kargo", "teslimat", "kaç günde"]},
    {"id": "iade", "question": "İade nasıl yapılır?", "answer": "14 gün içinde ücretsiz iade edebilirsiniz.", "keywords": ["iade", "geri gönder", "değişim"]},
    {"id": "odeme", "question": "Hangi ödeme yöntemleri var?", "answer": "Kredi kartı ve kapıda ödeme.", "keywords": ["ödeme", "kredi kartı", "kapıda ödeme", "taksit"]},
]


def test_exact_keyword_match():
    r = FaqMatcher(FAQS).match("Kargo ne zaman gelir?")
    assert r["id"] == "kargo" and r["answer"].startswith("Siparişler") and 0 < r["score"] <= 1


def test_turkish_characters_and_case_are_normalised():
    m = FaqMatcher(FAQS)
    assert m.match("IADE etmek istiyorum")["id"] == "iade"
    assert m.match("odeme secenekleri neler")["id"] == "odeme"          # ö→o, ç→c eşdeğer sayılır
    assert m.match("KAPIDA ÖDEME var mı")["id"] == "odeme"


def test_multiword_keyword_scores_higher_than_single_word():
    m = FaqMatcher(FAQS)
    multi, single = m.match("kapıda ödeme olur mu"), m.match("ödeme")
    assert multi["id"] == single["id"] == "odeme" and multi["score"] > single["score"]


def test_no_match_returns_none_fields_and_fallback():
    r = FaqMatcher(FAQS, fallback="Sizi bir temsilciye aktarıyorum.").match("Mağazanız nerede?")
    assert r == {"id": None, "answer": "Sizi bir temsilciye aktarıyorum.", "score": 0.0}
    assert FaqMatcher(FAQS).match("")["id"] is None


def test_best_of_several_matches_wins_and_ties_keep_input_order():
    m = FaqMatcher(FAQS)
    assert m.match("iade ve değişim için geri gönder")["id"] == "iade"   # üç anahtar sözcük birden
    tie = FaqMatcher([{"id": "a", "question": "q", "answer": "A", "keywords": ["fiyat"]}, {"id": "b", "question": "q", "answer": "B", "keywords": ["fiyat"]}])
    assert tie.match("fiyat nedir")["id"] == "a"


def test_word_boundaries_prevent_partial_hits():
    m = FaqMatcher([{"id": "x", "question": "q", "answer": "A", "keywords": ["iade"]}])
    assert m.match("iadesiz ürün")["id"] is None                         # 'iade' ayrı sözcük değil
    assert m.match("iade, lütfen!")["id"] == "x"                         # noktalama sözcüğü ayırır


def test_min_score_threshold_and_validation():
    m = FaqMatcher(FAQS, min_score=0.9)
    assert m.match("kargo")["id"] is None                                # tek sözcük eşiği geçmez
    with pytest.raises(ValueError):
        FaqMatcher([{"id": "eksik", "answer": "A"}])                     # keywords yok
    with pytest.raises(ValueError):
        FaqMatcher([{"id": "a", "question": "q", "answer": "A", "keywords": ["x"]}, {"id": "a", "question": "q", "answer": "B", "keywords": ["y"]}])   # yinelenen kimlik


def test_batch_and_stats():
    m = FaqMatcher(FAQS)
    out = m.match_many(["kargo", "bilinmeyen soru", "taksit var mı"])
    assert [r["id"] for r in out] == ["kargo", None, "odeme"]
    assert m.stats() == {"queries": 3, "matched": 2, "unmatched": 1, "by_id": {"kargo": 1, "odeme": 1}}
