import hashlib
import hmac
import io
import json
import urllib.parse

from app import create_app

STRIPE = "whsec_g_test"
T0 = 1_700_000_000


class CRM:
    def create_lead(self, email, company):
        return {"id": "crm-1"}


def call(app, method, path, body=b"", ctype="application/json", token=None, sig=None):
    env = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": "", "SERVER_NAME": "t", "SERVER_PORT": "80", "wsgi.url_scheme": "http",
           "wsgi.input": io.BytesIO(body), "CONTENT_LENGTH": str(len(body)), "CONTENT_TYPE": ctype, "wsgi.errors": io.StringIO()}
    if token:
        env["HTTP_AUTHORIZATION"] = "Bearer " + token
    if sig is not None:
        env["HTTP_STRIPE_SIGNATURE"] = sig
    out = {}
    def sr(status, headers, exc_info=None):
        out["status"], out["headers"] = int(status.split()[0]), dict(headers)
    text = b"".join(app(env, sr)).decode()
    return out["status"], text


def sign(p, t=T0, secret=STRIPE):
    return f"t={t},v1=" + hmac.new(secret.encode(), f"{t}.".encode() + p, hashlib.sha256).hexdigest()


def ev(eid, typ, obj):
    return json.dumps({"id": eid, "type": typ, "data": {"object": obj}}).encode()


def mk(tmp_path):
    app = create_app(str(tmp_path / "g.db"), "uygulama-sirri", STRIPE, CRM(), now=lambda: T0 + 5)
    call(app, "POST", "/users", json.dumps({"username": "root", "password": "Parola-1!", "role": "admin"}).encode())
    adm = json.loads(call(app, "POST", "/login", json.dumps({"username": "root", "password": "Parola-1!"}).encode())[1])["token"]
    call(app, "POST", "/users", json.dumps({"username": "ayse", "password": "Staff-2!", "role": "staff"}).encode(), token=adm)
    st = json.loads(call(app, "POST", "/login", json.dumps({"username": "ayse", "password": "Staff-2!"}).encode())[1])["token"]
    return app, adm, st


def test_lead_intake_ui_and_api(tmp_path):
    app, adm, st = mk(tmp_path)
    s, html = call(app, "GET", "/")
    assert s == 200 and "<h1>Potansiyel Müşteriler</h1>" in html
    assert call(app, "POST", "/leads", urllib.parse.urlencode({"email": "a@firma.ch", "company": "Firma"}).encode(), "application/x-www-form-urlencoded")[0] == 303
    assert call(app, "POST", "/api/leads", json.dumps({"email": "a@firma.ch", "company": "X"}).encode())[0] == 409
    assert call(app, "POST", "/api/leads", json.dumps({"email": "bozuk", "company": "X"}).encode())[0] == 400


def test_lead_list_requires_login(tmp_path):
    app, adm, st = mk(tmp_path)
    call(app, "POST", "/api/leads", json.dumps({"email": "b@b.io", "company": "B"}).encode())
    assert call(app, "GET", "/api/leads")[0] == 401
    s, body = call(app, "GET", "/api/leads", token=st)
    assert s == 200 and [x["email"] for x in json.loads(body)["leads"]] == ["b@b.io"]


def test_customers_admin_only(tmp_path):
    app, adm, st = mk(tmp_path)
    assert call(app, "GET", "/api/customers")[0] == 401
    assert call(app, "GET", "/api/customers", token=st)[0] == 403
    assert call(app, "GET", "/api/customers", token=adm)[0] == 200


def test_checkout_converts_lead_to_customer(tmp_path):
    app, adm, st = mk(tmp_path)
    call(app, "POST", "/api/leads", json.dumps({"email": "c@c.io", "company": "C"}).encode())
    p = ev("evt_1", "checkout.session.completed", {"customer_email": "c@c.io", "subscription": "sub_1", "customer": "cus_1"})
    assert call(app, "POST", "/webhooks/stripe", p, sig=sign(p))[0] == 200
    leads = json.loads(call(app, "GET", "/api/leads", token=st)[1])["leads"]
    assert leads[0]["status"] == "customer"
    cust = json.loads(call(app, "GET", "/api/customers", token=adm)[1])["customers"]
    assert cust == [{"email": "c@c.io", "subscription": "sub_1", "status": "active", "revenue": 0}]


def test_invoice_revenue_and_lifecycle(tmp_path):
    app, adm, st = mk(tmp_path)
    call(app, "POST", "/api/leads", json.dumps({"email": "d@d.io", "company": "D"}).encode())
    for p in (ev("e1", "checkout.session.completed", {"customer_email": "d@d.io", "subscription": "sub_d", "customer": "cus_d"}),
              ev("e2", "invoice.paid", {"subscription": "sub_d", "amount_paid": 4900}), ev("e3", "invoice.payment_failed", {"subscription": "sub_d"})):
        assert call(app, "POST", "/webhooks/stripe", p, sig=sign(p))[0] == 200
    c = json.loads(call(app, "GET", "/api/customers", token=adm)[1])["customers"][0]
    assert c["revenue"] == 4900 and c["status"] == "past_due"
    p = ev("e4", "customer.subscription.deleted", {"id": "sub_d"})
    call(app, "POST", "/webhooks/stripe", p, sig=sign(p))
    assert json.loads(call(app, "GET", "/api/customers", token=adm)[1])["customers"][0]["status"] == "canceled"


def test_webhook_signature_and_idempotency(tmp_path):
    app, adm, st = mk(tmp_path)
    call(app, "POST", "/api/leads", json.dumps({"email": "e@e.io", "company": "E"}).encode())
    p = ev("e1", "checkout.session.completed", {"customer_email": "e@e.io", "subscription": "sub_e", "customer": "cus_e"})
    assert call(app, "POST", "/webhooks/stripe", p, sig=sign(p, secret="yanlis"))[0] == 400
    assert json.loads(call(app, "GET", "/api/customers", token=adm)[1])["customers"] == []
    call(app, "POST", "/webhooks/stripe", p, sig=sign(p))
    s, body = call(app, "POST", "/webhooks/stripe", p, sig=sign(p))
    assert s == 200 and json.loads(body) == {"duplicate": True}
    old = sign(p, t=T0 - 1000)
    assert call(app, "POST", "/webhooks/stripe", ev("e9", "invoice.paid", {"subscription": "sub_e", "amount_paid": 1}), sig=old)[0] == 400


def test_unknown_route(tmp_path):
    app, adm, st = mk(tmp_path)
    assert call(app, "GET", "/yok")[0] == 404
