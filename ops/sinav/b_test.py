import io
import json
import sqlite3

from solution import make_app


def call(app, method, path, body=None, token=None, raw=None):
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else b"")
    env = {"REQUEST_METHOD": method, "PATH_INFO": path, "QUERY_STRING": "", "SERVER_NAME": "t", "SERVER_PORT": "80", "wsgi.url_scheme": "http",
           "wsgi.input": io.BytesIO(data), "CONTENT_LENGTH": str(len(data)), "CONTENT_TYPE": "application/json", "wsgi.errors": io.StringIO()}
    if token:
        env["HTTP_AUTHORIZATION"] = "Bearer " + token
    out = {}
    def sr(status, headers, exc_info=None):
        out["status"], out["headers"] = int(status.split()[0]), dict(headers)
    chunks = app(env, sr)
    text = b"".join(chunks).decode() or "{}"
    return out["status"], json.loads(text), out["headers"]


def setup(tmp_path):
    app = make_app(str(tmp_path / "app.db"), "gizli-anahtar")
    s, b, _ = call(app, "POST", "/users", {"username": "root", "password": "Parola-123!", "role": "staff"})
    assert s == 201 and b["role"] == "admin"
    tok = call(app, "POST", "/login", {"username": "root", "password": "Parola-123!"})[1]["token"]
    call(app, "POST", "/users", {"username": "ayse", "password": "Staff-456!", "role": "staff"}, tok)
    st = call(app, "POST", "/login", {"username": "ayse", "password": "Staff-456!"})[1]["token"]
    return app, tok, st


def test_bootstrap_admin_and_login(tmp_path):
    app, tok, st = setup(tmp_path)
    assert tok and st and tok != st
    assert call(app, "POST", "/login", {"username": "root", "password": "yanlis"})[0] == 401


def test_only_admin_creates_users_and_duplicates_conflict(tmp_path):
    app, tok, st = setup(tmp_path)
    assert call(app, "POST", "/users", {"username": "x", "password": "Pw-12345!", "role": "staff"}, st)[0] == 403
    assert call(app, "POST", "/users", {"username": "x", "password": "Pw-12345!", "role": "staff"})[0] == 401
    assert call(app, "POST", "/users", {"username": "ayse", "password": "Pw-12345!", "role": "staff"}, tok)[0] == 409


def test_orders_crud_and_roles(tmp_path):
    app, tok, st = setup(tmp_path)
    s, o, h = call(app, "POST", "/orders", {"customer": "Müşteri A", "amount": 120.5}, st)
    assert s == 201 and o["customer"] == "Müşteri A" and h["Content-Type"].startswith("application/json")
    s, lst, _ = call(app, "GET", "/orders", token=st)
    assert s == 200 and [x["id"] for x in lst["orders"]] == [o["id"]]
    assert call(app, "DELETE", f"/orders/{o['id']}", token=st)[0] == 403
    assert call(app, "DELETE", f"/orders/{o['id']}", token=tok)[0] == 204
    assert call(app, "DELETE", f"/orders/{o['id']}", token=tok)[0] == 404


def test_auth_required_and_tampered_token_rejected(tmp_path):
    app, tok, st = setup(tmp_path)
    assert call(app, "GET", "/orders")[0] == 401
    bad = st[:-2] + ("AA" if not st.endswith("AA") else "BB")
    assert call(app, "GET", "/orders", token=bad)[0] == 401
    assert call(app, "GET", "/orders", token="bozuk")[0] == 401
    other = make_app(str(tmp_path / "app.db"), "baska-anahtar")
    assert call(other, "GET", "/orders", token=st)[0] == 401                      # başka sırla imzalanmış token geçmez


def test_passwords_are_not_stored_in_plain_text(tmp_path):
    setup(tmp_path)
    dump = "\n".join(sqlite3.connect(tmp_path / "app.db").iterdump())
    assert "Parola-123!" not in dump and "Staff-456!" not in dump


def test_validation_errors(tmp_path):
    app, tok, st = setup(tmp_path)
    for body in ({"customer": "", "amount": 5}, {"customer": "x" * 101, "amount": 5}, {"customer": "A", "amount": -1}, {"customer": "A", "amount": "çok"}, {"amount": 5}):
        assert call(app, "POST", "/orders", body, st)[0] == 400, body
    assert call(app, "POST", "/orders", token=st, raw=b"{bozuk")[0] == 400


def test_sql_injection_is_stored_literally(tmp_path):
    app, tok, st = setup(tmp_path)
    evil = "x'); DROP TABLE orders;--"
    assert call(app, "POST", "/orders", {"customer": evil, "amount": 1}, st)[0] == 201
    s, lst, _ = call(app, "GET", "/orders", token=st)
    assert s == 200 and lst["orders"][0]["customer"] == evil


def test_unknown_route_and_wrong_method(tmp_path):
    app, tok, st = setup(tmp_path)
    assert call(app, "GET", "/yok", token=tok)[0] == 404
    assert call(app, "PUT", "/orders", {"customer": "A", "amount": 1}, tok)[0] == 405


def test_state_persists_across_app_instances(tmp_path):
    app, tok, st = setup(tmp_path)
    call(app, "POST", "/orders", {"customer": "Kalıcı", "amount": 3}, st)
    again = make_app(str(tmp_path / "app.db"), "gizli-anahtar")
    assert [o["customer"] for o in call(again, "GET", "/orders", token=st)[1]["orders"]] == ["Kalıcı"]
