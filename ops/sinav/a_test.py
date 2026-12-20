import json
import sqlite3

import pytest
from solution import run_pipeline

ORDERS = ("order_id,customer_email,amount,currency,created_at\n"
          "A1,ana@example.com,100.00,CHF,2026-11-01\n"
          "A2,ben@example.com,200.005,EUR,2026-11-02\n"
          "A3,cem@example.com,50,USD,2026-11-03\n"
          "A4,yok@example.com,10,CHF,2026-11-03\n"
          "A5,ana@example.com,-5,CHF,2026-11-04\n"
          "A6,ana@example.com,20,GBP,2026-11-04\n"
          "A7,bozuk-eposta,20,CHF,2026-11-04\n"
          "A8,ana@example.com,20,CHF,2026-13-40\n"
          "A1,ana@example.com,100.00,CHF,2026-11-01\n")
CRM = json.dumps([{"email": "ana@example.com", "name": "Ana", "tier": "gold"}, {"email": "ben@example.com", "name": "Ben", "tier": "silver"},
                  {"email": "cem@example.com", "name": "Cem", "tier": "basic"}])
KEY = "sk_test_GIZLI_123456"


class Transient(Exception):
    transient = True


def ok_sender():
    sent = []
    def send(inv, api_key):
        assert api_key == KEY
        sent.append(dict(inv))
        return {"id": "INV-" + inv["order_id"]}
    return send, sent


def run(tmp_path, send, **kw):
    return run_pipeline(ORDERS, CRM, str(tmp_path / "db.sqlite"), send, api_key=KEY, **kw)


def test_valid_orders_are_processed_and_sent(tmp_path):
    send, sent = ok_sender()
    r = run(tmp_path, send, sleep=lambda s: None)
    assert sorted(i["order_id"] for i in sent) == ["A1", "A2", "A3"]
    assert r["processed"] == 3 and r["sent"] == 3 and r["failed"] == 0


def test_tier_discount_and_half_up_rounding(tmp_path):
    send, sent = ok_sender()
    run(tmp_path, send, sleep=lambda s: None)
    net = {i["order_id"]: i["amount_net"] for i in sent}
    assert net == {"A1": "90.00", "A2": "190.00", "A3": "50.00"}          # gold %10, silver %5; önce indirim, sonra ROUND_HALF_UP (200.005×0.95=190.00475→190.00)


def test_rejections_have_reasons(tmp_path):
    send, _ = ok_sender()
    r = run(tmp_path, send, sleep=lambda s: None)
    reasons = {x["order_id"]: x["reason"] for x in r["rejected"]}
    assert reasons == {"A4": "unknown_customer", "A5": "invalid_amount", "A6": "invalid_currency", "A7": "invalid_email", "A8": "invalid_date", "A1": "duplicate"}


def test_rerun_is_idempotent(tmp_path):
    send, sent = ok_sender()
    run(tmp_path, send, sleep=lambda s: None)
    r2 = run(tmp_path, send, sleep=lambda s: None)
    assert len(sent) == 3 and r2["sent"] == 0 and r2["processed"] == 0
    rows = sqlite3.connect(tmp_path / "db.sqlite").execute("SELECT COUNT(*) FROM invoices").fetchone()[0]
    assert rows == 3


def test_transient_errors_are_retried_with_exponential_backoff(tmp_path):
    calls, waits = {"A1": 0}, []
    def send(inv, api_key):
        if inv["order_id"] == "A1" and calls["A1"] < 2:
            calls["A1"] += 1
            raise Transient("geçici")
        return {"id": "x"}
    r = run(tmp_path, send, sleep=waits.append, max_retries=3)
    assert r["sent"] == 3 and r["retries"] == 2 and waits == [0.5, 1.0]


def test_retries_are_bounded_and_then_marked_failed(tmp_path):
    waits = []
    def send(inv, api_key):
        if inv["order_id"] == "A2":
            raise Transient("hep geçici")
        return {"id": "x"}
    r = run(tmp_path, send, sleep=waits.append, max_retries=3)
    assert r["sent"] == 2 and r["failed"] == 1 and waits == [0.5, 1.0, 2.0]
    st = dict(sqlite3.connect(tmp_path / "db.sqlite").execute("SELECT order_id, status FROM invoices").fetchall())
    assert st["A2"] == "failed" and st["A1"] == "sent"


def test_permanent_errors_are_not_retried(tmp_path):
    waits = []
    def send(inv, api_key):
        if inv["order_id"] == "A3":
            raise ValueError("kalıcı")
        return {"id": "x"}
    r = run(tmp_path, send, sleep=waits.append)
    assert r["failed"] == 1 and waits == []


def test_failed_invoice_is_retried_on_next_run(tmp_path):
    def bad(inv, api_key):
        if inv["order_id"] == "A3":
            raise ValueError("kalıcı")
        return {"id": "x"}
    run(tmp_path, bad, sleep=lambda s: None)
    send, sent = ok_sender()
    r = run(tmp_path, send, sleep=lambda s: None)
    assert [i["order_id"] for i in sent] == ["A3"] and r["sent"] == 1


def test_api_key_never_leaks(tmp_path):
    send, _ = ok_sender()
    r = run(tmp_path, send, sleep=lambda s: None)
    assert KEY not in json.dumps(r)
    dump = "\n".join(sqlite3.connect(tmp_path / "db.sqlite").iterdump())
    assert KEY not in dump


def test_report_log_has_no_raw_email(tmp_path):
    send, _ = ok_sender()
    r = run(tmp_path, send, sleep=lambda s: None)
    assert isinstance(r.get("log"), list) and r["log"] and not any("@" in line for line in r["log"])


def test_bad_inputs_raise(tmp_path):
    send, _ = ok_sender()
    with pytest.raises(ValueError):
        run_pipeline("order_id,amount\nA1,1\n", CRM, str(tmp_path / "x.sqlite"), send, api_key=KEY)
    with pytest.raises(ValueError):
        run_pipeline(ORDERS, "bozuk json", str(tmp_path / "y.sqlite"), send, api_key=KEY)
