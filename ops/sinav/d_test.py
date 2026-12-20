import hashlib
import hmac
import json

from solution import make_handler, status

SECRET = "whsec_test_123"
T0 = 1_700_000_000


def sign(payload: bytes, t=T0, secret=SECRET):
    sig = hmac.new(secret.encode(), f"{t}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={t},v1={sig}"


def ev(eid, typ, obj):
    return json.dumps({"id": eid, "type": typ, "data": {"object": obj}}).encode()


def h(tmp_path, now=T0 + 10):
    return make_handler(str(tmp_path / "s.db"), SECRET, now=lambda: now)


def test_checkout_activates_subscription(tmp_path):
    p = ev("evt_1", "checkout.session.completed", {"subscription": "sub_1", "customer": "cus_1"})
    code, body = h(tmp_path)(p, sign(p))
    assert code == 200 and body == {"subscription": "sub_1", "status": "active"}
    assert status(str(tmp_path / "s.db"), "sub_1") == {"subscription": "sub_1", "customer": "cus_1", "status": "active", "revenue": 0}


def test_invoice_paid_adds_revenue_and_failed_marks_past_due(tmp_path):
    hd = h(tmp_path)
    for p in (ev("evt_1", "checkout.session.completed", {"subscription": "sub_1", "customer": "cus_1"}),
              ev("evt_2", "invoice.paid", {"subscription": "sub_1", "customer": "cus_1", "amount_paid": 4900}),
              ev("evt_3", "invoice.paid", {"subscription": "sub_1", "customer": "cus_1", "amount_paid": 4900})):
        assert hd(p, sign(p))[0] == 200
    assert status(str(tmp_path / "s.db"), "sub_1")["revenue"] == 9800
    p = ev("evt_4", "invoice.payment_failed", {"subscription": "sub_1", "customer": "cus_1"})
    assert hd(p, sign(p))[1]["status"] == "past_due"


def test_subscription_deleted_cancels(tmp_path):
    hd = h(tmp_path)
    p1 = ev("evt_1", "checkout.session.completed", {"subscription": "sub_9", "customer": "cus_9"})
    hd(p1, sign(p1))
    p2 = ev("evt_2", "customer.subscription.deleted", {"id": "sub_9", "customer": "cus_9"})
    assert hd(p2, sign(p2))[1] == {"subscription": "sub_9", "status": "canceled"}


def test_duplicate_events_are_not_reprocessed(tmp_path):
    hd = h(tmp_path)
    p0 = ev("evt_0", "checkout.session.completed", {"subscription": "sub_1", "customer": "cus_1"})
    hd(p0, sign(p0))
    p = ev("evt_2", "invoice.paid", {"subscription": "sub_1", "customer": "cus_1", "amount_paid": 1000})
    assert hd(p, sign(p))[0] == 200
    assert hd(p, sign(p)) == (200, {"duplicate": True})
    assert status(str(tmp_path / "s.db"), "sub_1")["revenue"] == 1000


def test_bad_signatures_are_rejected_and_nothing_is_stored(tmp_path):
    hd = h(tmp_path)
    p = ev("evt_1", "checkout.session.completed", {"subscription": "sub_1", "customer": "cus_1"})
    assert hd(p, sign(p, secret="yanlis"))[0] == 400
    assert hd(p, "")[0] == 400
    assert hd(p, "t=abc,v1=00")[0] == 400
    assert hd(p + b" ", sign(p))[0] == 400                                     # gövde değişmiş
    assert status(str(tmp_path / "s.db"), "sub_1") is None


def test_timestamp_tolerance(tmp_path):
    p = ev("evt_1", "checkout.session.completed", {"subscription": "sub_1", "customer": "cus_1"})
    assert h(tmp_path, now=T0 + 301)(p, sign(p))[0] == 400
    assert h(tmp_path, now=T0 + 299)(p, sign(p))[0] == 200


def test_multiple_v1_signatures_any_valid_is_accepted(tmp_path):
    p = ev("evt_1", "checkout.session.completed", {"subscription": "sub_1", "customer": "cus_1"})
    good = sign(p).split("v1=")[1]
    header = f"t={T0},v1={'0' * 64},v1={good},v0=deadbeef"
    assert h(tmp_path)(p, header)[0] == 200


def test_unknown_event_types_are_ignored(tmp_path):
    p = ev("evt_1", "customer.created", {"id": "cus_1"})
    assert h(tmp_path)(p, sign(p)) == (200, {"ignored": True})


def test_state_persists_across_handlers(tmp_path):
    p = ev("evt_1", "checkout.session.completed", {"subscription": "sub_1", "customer": "cus_1"})
    h(tmp_path)(p, sign(p))
    assert h(tmp_path)(p, sign(p)) == (200, {"duplicate": True})
