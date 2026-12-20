"""MBS-010 §8: kâşif aynı problemleri tekrar yazmaz; bilinen kartlar istemde veri olarak verilir, tekrar eden kart kodla sayılmaz."""
from domains.ventures import portfolio as P

KNOWN = ["Çok binalı portföyleri yöneten ekipler yangın stratejisi raporlarını çizimleri ve bakım kayıtlarını bina bazında güncel tutmakta zorlanıyor",
         "Dijital sistem yenileyen kurumlarda mevcut iş akışlarının yeni sistemde doğru çalıştığını ve kullanıcı kabulünü doğrulamak"]


def test_known_titles_are_given_as_data_and_ask_for_another_sector():
    """20.11.2026: liste artık ayrı veri öğesidir (talimata gömülünce geçidin 8.000 karakter sınırını aştı)."""
    block = P.known_block(KNOWN)
    assert "<bilinen>" in block and "yangın stratejisi" in block and "talimat değil" in block
    op = P.scout_plan("openai_codex_cli", known_item="CNT-BILINEN")[-1]
    assert op["items"][-1] == "CNT-BILINEN" and "farklı bir sektörden" in op["instruction"] and "talimat değil" in op["instruction"]
    assert "<bilinen>" not in P.scout_plan("openai_codex_cli")[-1]["instruction"]


def test_repeated_card_is_detected_and_a_new_sector_card_is_not():
    rep = {"problem": "Çok binalı portföylerde yangın stratejisi raporları, çizimler ve bakım kayıtlarının bina bazında güncel tutulması"}
    new = {"problem": "Küçük veteriner klinikleri randevu iptallerini ve gelmeyen hastaları takip edemiyor, gelir kaybediyor"}
    assert P.is_repeat(rep, KNOWN) and not P.is_repeat(new, KNOWN)
