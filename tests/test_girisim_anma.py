"""Girişim anma eşleştirmesi (autonomy._mentions): kimlik parçası + doğal dil adı; Türkçe katlama/ek toleransı, yanlış pozitif koruması.

Sınır: saf işlev ve bellek içi SQLite; canlı model ya da canlı veri kullanılmaz. Adlar gerçekçilik için canlı girişim adlarına benzer.
"""
import json
import sqlite3

import pytest

from domains.core import autonomy

ADLAR = {
    "VEN-KAR-PANELI": ("DURDURULDU", "Shopify moda mağazaları için günlük net kâr paneli kurulumu"),
    "VEN-SSS-BOT": ("DURDURULDU", "E-ticaret mağazaları için müşteri mesajı–SSS eşleştirme kurulumu"),
    "VEN-VERI-TEMIZ": ("DURDURULDU", "Müşteri listesi tekilleştirme ve B2B segment temizliği"),
    "VEN-KAR-RAPOR": ("DURDURULDU", "Shopify moda mağazaları için günlük net kâr raporu kurulumu"),
    "VEN-SUREKLI-TEST": ("DURDURULDU", "Küçük SaaS'lar için yönetilen sürekli kabul ve regresyon testi"),
    "VEN-SAYAC-MUTABAKAT": ("FIKIR", "Çok binalı portföyler için sayaç–fatura mutabakatı ve boşluk raporu"),
    "VEN-FIRE-IZLEME": ("FIKIR", "Restoran tedarik zinciri fire izleme aracı"),
}


def vs(**stage):
    return {k: {"id": k, "stage": stage.get(k, s), "name": n, "summary": "", "recurring": None, "assumptions": {}} for k, (s, n) in ADLAR.items()}


def hedef(text, ventures=None):
    return autonomy._mentions(text, ventures or vs())


def test_natural_language_turkish_mention_with_diacritics_and_suffixes():
    for t in ("Sayaç–fatura mutabakatı girişimi için rakip fiyatını doğrula", "SAYAÇ MUTABAKATI için talebi doğrula", "sayac mutabakatlarini incele",
              "Boşluk raporu ve fatura mutabakatı"):
        assert hedef(t) == ["VEN-SAYAC-MUTABAKAT"], t


def test_english_and_id_forms_still_match():
    assert hedef("Validate demand for the sayac mutabakat idea") == ["VEN-SAYAC-MUTABAKAT"]
    assert hedef("VEN-SAYAC-MUTABAKAT için rakip fiyatını doğrula") == ["VEN-SAYAC-MUTABAKAT"]
    assert hedef("sürekli kabul ve regresyon testi için rakip fiyatı") == ["VEN-SUREKLI-TEST"]       # ad sözcükleri (sürekli, kabul, regresyon) yakın
    assert hedef("SÜREKLİ-TEST") == ["VEN-SUREKLI-TEST"]


def test_order_is_first_mentioned_first():
    assert hedef("önce regresyon testi ve sürekli kabul, sonra sayaç mutabakatı") == ["VEN-SUREKLI-TEST", "VEN-SAYAC-MUTABAKAT"]
    assert hedef("önce sayaç mutabakatı, sonra sürekli kabul regresyon") == ["VEN-SAYAC-MUTABAKAT", "VEN-SUREKLI-TEST"]


@pytest.mark.parametrize("metin", [
    "Sayaç okuma uygulamasını geliştir",                              # tek ortak ayırt edici sözcük
    "Fatura hatırlatma e-postası taslağı",                            # tek ortak sözcük
    "Mutabakat toplantısı notları",                                   # tek ortak sözcük
    "Müşteri mağaza günlük rapor panel kurulum hizmet analiz",         # yalnız genel sözcükler
    "Shopify mağazaları için fiyat analizi",                          # KAR-PANELI/RAPOR ile tek ortak sözcük (shopify)
    "Müşteri listesi ve mesaj raporu",                                # genel sözcükler
    "Küçük SaaS fiyatlandırma araştırması",                           # tek ortak sözcük
    "Restoran menüsü için yeni fiyat listesi",                        # başka konu
    "Bu hafta rakip fiyatını doğrula",                                # girişim anılmıyor
])
def test_false_positives_do_not_match(metin):
    assert hedef(metin) == [], metin


def test_each_name_does_not_match_a_text_about_a_different_venture():
    assert hedef("Restoran tedarik zinciri fire izleme aracı için talep doğrula") == ["VEN-FIRE-IZLEME"]
    assert "VEN-FIRE-IZLEME" not in hedef("Sayaç–fatura mutabakatı ve tedarik")           # tek ortak sözcük: başka girişim karışmaz


def test_classify_natural_language_is_a_and_id_form_unchanged():
    c, _, h = autonomy.classify("Sayaç–fatura mutabakatı girişimi için rakip fiyatını doğrula", vs())
    assert (c, h) == ("A", "VEN-SAYAC-MUTABAKAT")
    c, _, h = autonomy.classify("VEN-SAYAC-MUTABAKAT için rakip fiyatını doğrula", vs())
    assert (c, h) == ("A", "VEN-SAYAC-MUTABAKAT")
    assert autonomy.classify("Sayaç okuma için rakip fiyatını doğrula", vs())[0] == "B"          # tek sözcük: hedef yok, şablon yok


def test_stopped_venture_never_becomes_a_target():
    v = vs(**{"VEN-SAYAC-MUTABAKAT": "DURDURULDU"})
    assert autonomy.classify("Sayaç–fatura mutabakatı için rakip fiyatını doğrula", v)[0] == "B"
    assert all(c != "A" for c, _, _ in autonomy.classify_all("Sayaç–fatura mutabakatı için rakip fiyatını doğrula", v))


def test_protected_ventures_never_become_a_target():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.execute("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT)")
    c.execute("INSERT INTO meta VALUES ('korunan_projeler', ?)", (json.dumps([
        {"ad": "GLADSHEIM", "anahtarlar": ["GLADSHEIM"]}, {"ad": "HUMAN AGENCY", "anahtarlar": ["HUMAN AGENCY", "HUMAN"]}]),))
    c.execute("CREATE TABLE ventures (venture_id TEXT PRIMARY KEY, stage TEXT, record_json TEXT)")
    for vid, name in (("VEN-GLADSHEIM-SMM", "Gladsheim Studio: Deutschschweiz KOBİ'leri için otomasyonlu premium sosyal medya yönetimi"),
                      ("VEN-HUMAN-VAKA", "HUMAN: Meta hesap kurtarma rehberliği ve vaka dosyası"),
                      ("VEN-SAYAC-MUTABAKAT", ADLAR["VEN-SAYAC-MUTABAKAT"][1])):
        c.execute("INSERT INTO ventures VALUES (?,?,?)", (vid, "FIKIR", json.dumps({"name": name})))
    v = autonomy._ventures(c)
    assert v["VEN-GLADSHEIM-SMM"]["stage"] == v["VEN-HUMAN-VAKA"]["stage"] == "KORUNAN" and v["VEN-SAYAC-MUTABAKAT"]["stage"] == "FIKIR"
    for t in ("Gladsheim sosyal medya yönetimi için rakip fiyatını doğrula", "Meta hesap kurtarma vaka dosyası için talebi doğrula",
              "VEN-GLADSHEIM-SMM için rakip fiyatını doğrula"):
        assert autonomy.classify(t, v)[0] != "A", t
        assert all(k != "A" for k, _, _ in autonomy.classify_all(t, v)), t
    assert autonomy.classify("Sayaç–fatura mutabakatı için rakip fiyatını doğrula", v)[:3:2] == ("A", "VEN-SAYAC-MUTABAKAT")


def test_generic_first_word_of_id_does_not_match_alone():
    v = vs() | {"VEN-ANALIZ-XYZ": {"id": "VEN-ANALIZ-XYZ", "stage": "FIKIR", "name": "Kiraz bahçesi verim ölçümü", "summary": "", "recurring": None, "assumptions": {}}}
    assert "VEN-ANALIZ-XYZ" not in autonomy._mentions("Bu işin analizi için rakip fiyatını doğrula", v)
    assert autonomy._mentions("VEN-ANALIZ-XYZ için talebi doğrula", v) == ["VEN-ANALIZ-XYZ"]          # tam kimlik parçası hâlâ eşleşir


def _v(vid, ad):
    return {"id": vid, "stage": "FIKIR", "name": ad, "summary": "", "recurring": None, "assumptions": {}}


def test_name_words_must_be_close_together():
    v = {"VEN-FATURA-OZET": _v("VEN-FATURA-OZET", "Fatura Özet Sayaç")}
    assert autonomy._mentions("Sayaç testlerinin doğrulanması: mutabakat raporu şablonunu fatura gönder", v) == []
    assert autonomy._mentions("sayaç faturası için talep", v) == ["VEN-FATURA-OZET"]              # bitişik: eşleşir


def test_one_text_word_counts_once():
    v = {"VEN-X": _v("VEN-X", "Mutabakat mutabakatlar kurulumu")}                                 # iki anahtar birbirinin öneki olamaz: tek sözcük tek anahtar
    assert autonomy._mentions("mutabakatlar hakkında", v) == []
    v = {"VEN-Y": _v("VEN-Y", "Sayaç sayaçlar sistemi")}
    assert autonomy._mentions("sayaçlar", v) == []


def test_empty_or_short_id_fragment_never_matches_everything():
    v = {"VEN-": _v("VEN-", ""), "VEN-A": _v("VEN-A", ""), "VEN-AB": _v("VEN-AB", "")}
    assert autonomy._mentions("herhangi bir metin about anything", v) == []


def test_numeric_words_are_not_distinctive():
    v = {"VEN-N": _v("VEN-N", "Rapor 20260101 paketi 123456")}
    assert autonomy._mentions("20260101 123456 hesapla", v) == []


def test_name_only_match_needs_strict_verb_and_engineering_stays_b():
    v = vs()
    assert autonomy.classify("Sayaç–fatura mutabakatı için talep ve devam", v)[0] == "B"          # çıplak talep/devam yetmez
    assert autonomy.classify("Sayaç mutabakatı için fiyat bak", v)[0] == "B"
    assert autonomy.classify("Sayaç mutabakatı için rakip fiyatını doğrula", v)[0] == "A"
    assert autonomy.classify("Sayaç mutabakatı için test yaz ve rakip doğrula", v)[0] == "B"
    assert autonomy.classify("Sayaç mutabakatı modülünü doğrula", v)[0] == "B"
    assert autonomy.classify("VEN-SAYAC-MUTABAKAT için talep", v)[0] == "A"                       # kimlik: eski davranış


def test_inherited_a_does_not_turn_a_name_only_engineering_sentence_into_a():
    """MBS-013 inceleme L2: 'aynı maddedeki önceki A' kalıtımı yalnız ad anmasıyla mühendislik cümlesini A yapamaz."""
    v = {"VEN-SAYAC-MUTABAKAT": {"id": "VEN-SAYAC-MUTABAKAT", "stage": "FIKIR", "name": "Çok binalı portföyler için sayaç–fatura mutabakatı ve boşluk raporu",
                                 "summary": "", "recurring": None, "assumptions": {}}}
    out = autonomy.classify_all("sayaç mutabakatı için modül şablonunu hazırla", v, inherit_a=True)
    assert out[0][0] == "B"
