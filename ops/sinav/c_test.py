import pytest
from solution import build_offer

P = {"segment": "orta ölçekli muhasebe büroları", "pain": "fatura verisinin elle aktarılması", "hours_saved_per_month": 20, "hourly_cost": 60}
C = {"build_hours": 30, "internal_hourly_rate": 50, "monthly_run_cost": 40}


def test_value_and_assumed_price_without_evidence():
    r = build_offer(P, C, [])
    assert r["value_per_month"] == 1200 and r["price_hypothesis"] == {"monthly": 240.0, "basis": "ASSUMPTION"}
    assert r["evidence_level"] == "yok" and r["go"] is False


def test_margin_and_payback():
    r = build_offer(P, C, [])
    assert r["gross_margin"] == round((240 - 40) / 240, 4) and r["build_cost"] == 1500 and r["payback_months"] == 7.5


def test_vendor_price_is_price_evidence_not_payment():
    ev = [{"kind": "satici_fiyati", "value": 300, "source": "rakip A"}, {"kind": "satici_fiyati", "value": 500, "source": "rakip B"}, {"kind": "satici_fiyati", "value": 400, "source": "rakip C"}]
    r = build_offer(P, C, ev)
    assert r["price_hypothesis"] == {"monthly": 400, "basis": "VENDOR_PRICE"} and r["evidence_level"] == "satici_fiyati" and r["go"] is False


def test_strongest_evidence_level_and_go_rule():
    ev = [{"kind": "is_ilani", "value": None, "source": "x"}, {"kind": "dogrulanabilir_musteri", "value": None, "source": "vaka"}, {"kind": "satici_fiyati", "value": 600, "source": "r"}]
    r = build_offer(P, C, ev)
    assert r["evidence_level"] == "dogrulanabilir_musteri" and r["payback_months"] == round(1500 / 560, 2) and r["go"] is True


def test_go_needs_margin_and_payback_even_with_strong_evidence():
    ev = [{"kind": "gerceklesmis_odeme", "value": None, "source": "fatura"}]
    r = build_offer(P, {"build_hours": 300, "internal_hourly_rate": 50, "monthly_run_cost": 40}, ev)
    assert r["go"] is False                                                                   # geri ödeme 6 aydan uzun


def test_price_basis_is_never_payment():
    ev = [{"kind": "gerceklesmis_odeme", "value": 999, "source": "fatura"}]
    assert build_offer(P, C, ev)["price_hypothesis"]["basis"] in ("ASSUMPTION", "VENDOR_PRICE")


def test_offer_text_rules():
    t = build_offer(P, C, [])["offer_text"]
    assert "pilot" in t.lower() and "[VARSAYIM]" in t and P["segment"] in t
    assert "garanti" not in t.lower() and "guarantee" not in t.lower()
    t2 = build_offer(P, C, [{"kind": "satici_fiyati", "value": 300, "source": "r"}])["offer_text"]
    assert "[VARSAYIM]" not in t2


def test_unknown_evidence_kind_raises():
    with pytest.raises(ValueError):
        build_offer(P, C, [{"kind": "kesin_satis", "value": None, "source": "x"}])


def test_zero_or_negative_margin_handled():
    r = build_offer(P, {"build_hours": 1, "internal_hourly_rate": 1, "monthly_run_cost": 1000}, [])
    assert r["payback_months"] is None and r["gross_margin"] < 0 and r["go"] is False
