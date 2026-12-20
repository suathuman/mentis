"""Ticari karşılaştırma (ADR-135): hakem kör; yöntem kimliği uydurması yakalanır; kontrol kolu temiz; ölçüt dosyası değişirse görünür."""

from domains.evolution import commercial_ab as ab


def test_judge_is_blind_and_unblinding_maps_back():
    plans = {"yontemli": {"nis": "x"}, "yontemsiz": {"nis": "y"}}
    state, q, label = ab.judge_state(plans, seed=7)
    assert "yontemli" not in state and "yontemsiz" not in state and set(label.values()) == {"A", "B"}
    assert any(k.startswith("uygulama_") for k in q) and sum(1 for k in q if k.startswith("uygulama_")) == 1      # kullanım sorusu yalnız yöntemli kola
    verdict = {f"somutluk_{label['yontemli']}": {"score": 3}, f"somutluk_{label['yontemsiz']}": {"score": 1}}
    u = ab.unblind(verdict, label)
    assert u["yontemli"]["somutluk"] == 3 and u["yontemsiz"]["somutluk"] == 1


def test_code_checks_catch_invented_methods_and_guarantees():
    d = {"fiyat": {"aralik": "CHF 400–900", "dayanak_turu": "varsayim"}, "gereken_izinler": ["dış ileti"], "kullanilan_yontemler": ["YNT-AAAAAA: niş", "YNT-UYDURMA1"], "teklif": "üç ayda satış garantisi veriyoruz"}
    c = ab.code_checks(d, {"YNT-AAAAAA"}, "yontemli")
    assert c["anilan_yontem"] == 2 and c["uydurma_yontem"] == 1 and c["fiyat_kanit_turu_etiketli"] and c["garanti_yok"] is False
    ctrl = ab.code_checks({"kullanilan_yontemler": ["YNT-AAAAAA"]}, set(), "yontemsiz")
    assert ctrl["kontrol_temiz"] is False


def test_arms_differ_only_by_the_methods_block():
    a, b = ab.plan("yontemli", "CARD"), ab.plan("yontemsiz", "CARD")
    ma, mb = a[-1], b[-1]
    assert ma["items"] == ["CARD", "$y"] and mb["items"] == ["CARD"] and ma["provider_id"] == mb["provider_id"] == "openai_codex_cli"
    assert len(ab.criteria_sha()) == 16


def test_negated_guarantee_is_not_counted_as_a_guarantee():
    for t in ("Sonuç garantisi verilmez; pilot ölçülür.", "Gelir garantisi yoktur.", "No guarantee of results.", "We do not guarantee revenue."):
        assert ab.code_checks({"teklif": t}, set(), "yontemli")["garanti_yok"] is True, t
    assert ab.code_checks({"teklif": "Satış garantisi veriyoruz."}, set(), "yontemli")["garanti_yok"] is False
