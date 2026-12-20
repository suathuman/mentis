import pytest
from solution import daily_net_profit

HEAD = "order_id,date,revenue,supplier_cost,ad_spend,refunded\n"


def test_single_order():
    out = daily_net_profit(HEAD + "1,2026-11-01,100.00,40.00,10.00,0\n")
    assert out == [{"date": "2026-11-01", "orders": 1, "revenue": 100.0, "costs": 52.0, "net_profit": 48.0, "margin": 0.48}]


def test_groups_by_day_and_sorts():
    out = daily_net_profit(HEAD + "3,2026-11-02,50,20,5,0\n1,2026-11-01,100,40,10,0\n2,2026-11-01,200,90,30,0\n")
    assert [r["date"] for r in out] == ["2026-11-01", "2026-11-02"]
    assert out[0]["orders"] == 2 and out[0]["revenue"] == 300.0 and out[0]["costs"] == 176.0 and out[0]["net_profit"] == 124.0
    assert out[0]["margin"] == round(124 / 300, 4)


def test_refund_zeroes_revenue_but_keeps_costs():
    out = daily_net_profit(HEAD + "1,2026-11-01,100,40,10,1\n")
    assert out == [{"date": "2026-11-01", "orders": 1, "revenue": 0.0, "costs": 50.0, "net_profit": -50.0, "margin": None}]


def test_custom_fee_rate_and_decimal_comma():
    out = daily_net_profit(HEAD + '1,2026-11-01,"12,50","4,25",0,0\n', fee_rate=0.1)
    assert out[0]["revenue"] == 12.5 and out[0]["costs"] == 5.5 and out[0]["net_profit"] == 7.0


def test_blank_lines_and_empty_input():
    assert daily_net_profit(HEAD) == []
    assert len(daily_net_profit(HEAD + "\n1,2026-11-01,10,1,1,0\n\n")) == 1


def test_missing_column_raises():
    with pytest.raises(ValueError):
        daily_net_profit("order_id,date,revenue\n1,2026-11-01,10\n")


def test_rounding_to_cents():
    out = daily_net_profit(HEAD + "1,2026-11-01,33.33,10.111,0,0\n")
    assert out[0]["costs"] == 10.78 and out[0]["net_profit"] == 22.55
