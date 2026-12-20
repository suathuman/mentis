import base64
import hashlib
import hmac
import html
import json
import os
import re
import sqlite3
import time
import urllib.parse
from pathlib import Path

TPL = Path(__file__).parent / "templates" / "index.html"
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
CODES = {200: "200 OK", 201: "201 Created", 202: "202 Accepted", 303: "303 See Other", 400: "400 Bad Request", 401: "401 Unauthorized", 403: "403 Forbidden", 404: "404 Not Found", 409: "409 Conflict"}


def _db(p):
    c = sqlite3.connect(p)
    c.executescript("""CREATE TABLE IF NOT EXISTS leads (id INTEGER PRIMARY KEY, email TEXT UNIQUE, company TEXT, status TEXT);
    CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, salt TEXT, ph TEXT, role TEXT);
    CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS subs (id TEXT PRIMARY KEY, email TEXT, status TEXT, revenue INTEGER DEFAULT 0);""")
    return c


def _ph(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 120000).hex()


def create_app(db_path, secret, stripe_secret, crm, *, now=time.time):
    key = secret.encode()

    def sign(uid):
        p = base64.urlsafe_b64encode(str(uid).encode()).decode()
        return p + "." + hmac.new(key, p.encode(), hashlib.sha256).hexdigest()

    def who(env, c):
        h = env.get("HTTP_AUTHORIZATION", "")
        if not h.startswith("Bearer ") or "." not in h[7:]:
            return None
        p, s = h[7:].rsplit(".", 1)
        if not hmac.compare_digest(s, hmac.new(key, p.encode(), hashlib.sha256).hexdigest()):
            return None
        return c.execute("SELECT id, role FROM users WHERE id=?", (int(base64.urlsafe_b64decode(p).decode()),)).fetchone()

    def stripe_ok(payload, header):
        parts = [x.split("=", 1) for x in (header or "").split(",") if "=" in x]
        ts = [v for k, v in parts if k == "t"]
        sigs = [v for k, v in parts if k == "v1"]
        if not ts or not ts[0].isdigit() or abs(now() - int(ts[0])) > 300:
            return False
        exp = hmac.new(stripe_secret.encode(), f"{ts[0]}.".encode() + payload, hashlib.sha256).hexdigest()
        return any(hmac.compare_digest(exp, s) for s in sigs)

    def add_lead(c, email, company):
        if not EMAIL.match(email or ""):
            return 400, {"error": "email"}
        if c.execute("SELECT 1 FROM leads WHERE email=?", (email,)).fetchone():
            return 409, {"error": "var"}
        cur = c.execute("INSERT INTO leads (email, company, status) VALUES (?,?,'queued')", (email, company or ""))
        c.commit()
        return 202, {"id": cur.lastrowid, "status": "queued"}

    def app(env, sr):
        c = _db(db_path)
        m, p = env["REQUEST_METHOD"], env.get("PATH_INFO", "")
        n = int(env.get("CONTENT_LENGTH") or 0)
        raw = env["wsgi.input"].read(n) if n else b""

        def js(code, body):
            sr(CODES[code], [("Content-Type", "application/json")])
            return [json.dumps(body).encode()]
        if p == "/" and m == "GET":
            li = "".join(f"<li>{html.escape(e)} — {html.escape(co)} — {s}</li>" for e, co, s in c.execute("SELECT email, company, status FROM leads ORDER BY id"))
            sr("200 OK", [("Content-Type", "text/html; charset=utf-8")])
            return [TPL.read_text(encoding="utf-8").replace("{{LISTE}}", li).encode()]
        if p == "/leads" and m == "POST":
            f = urllib.parse.parse_qs(raw.decode())
            add_lead(c, f.get("email", [""])[0], f.get("company", [""])[0])
            sr("303 See Other", [("Location", "/"), ("Content-Type", "text/html")])
            return [b""]
        if p == "/webhooks/stripe" and m == "POST":
            if not stripe_ok(raw, env.get("HTTP_STRIPE_SIGNATURE")):
                return js(400, {"error": "imza"})
            e = json.loads(raw)
            if c.execute("SELECT 1 FROM events WHERE id=?", (e["id"],)).fetchone():
                return js(200, {"duplicate": True})
            o, t = e["data"]["object"], e["type"]
            if t == "checkout.session.completed":
                c.execute("INSERT OR REPLACE INTO subs (id, email, status, revenue) VALUES (?,?,'active',0)", (o["subscription"], o.get("customer_email")))
                c.execute("UPDATE leads SET status='customer' WHERE email=?", (o.get("customer_email"),))
            elif t == "invoice.paid":
                c.execute("UPDATE subs SET status='active', revenue=revenue+? WHERE id=?", (int(o.get("amount_paid", 0)), o["subscription"]))
            elif t == "invoice.payment_failed":
                c.execute("UPDATE subs SET status='past_due' WHERE id=?", (o["subscription"],))
            elif t == "customer.subscription.deleted":
                c.execute("UPDATE subs SET status='canceled' WHERE id=?", (o["id"],))
            c.execute("INSERT INTO events VALUES (?)", (e["id"],))
            c.commit()
            return js(200, {"ok": True})
        try:
            body = json.loads(raw) if raw else {}
        except ValueError:
            return js(400, {"error": "json"})
        if p == "/api/leads" and m == "POST":
            return js(*add_lead(c, body.get("email"), body.get("company")))
        if p == "/login" and m == "POST":
            r = c.execute("SELECT id, salt, ph FROM users WHERE username=?", (str(body.get("username")),)).fetchone()
            if not r or not hmac.compare_digest(_ph(str(body.get("password", "")), bytes.fromhex(r[1])), r[2]):
                return js(401, {"error": "giriş"})
            return js(200, {"token": sign(r[0])})
        u = who(env, c)
        if p == "/users" and m == "POST":
            first = c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
            if not first and not u:
                return js(401, {"error": "kimlik"})
            if not first and u[1] != "admin":
                return js(403, {"error": "yetki"})
            salt = os.urandom(16)
            role = "admin" if first else body.get("role")
            try:
                cur = c.execute("INSERT INTO users (username, salt, ph, role) VALUES (?,?,?,?)", (body["username"], salt.hex(), _ph(body["password"], salt), role))
            except sqlite3.IntegrityError:
                return js(409, {"error": "var"})
            c.commit()
            return js(201, {"id": cur.lastrowid, "username": body["username"], "role": role})
        if p == "/api/leads" and m == "GET":
            if not u:
                return js(401, {"error": "kimlik"})
            return js(200, {"leads": [{"id": a, "email": b, "company": d, "status": s} for a, b, d, s in c.execute("SELECT id, email, company, status FROM leads ORDER BY id")]})
        if p == "/api/customers" and m == "GET":
            if not u:
                return js(401, {"error": "kimlik"})
            if u[1] != "admin":
                return js(403, {"error": "yetki"})
            return js(200, {"customers": [{"email": e, "subscription": s, "status": st, "revenue": r} for s, e, st, r in c.execute("SELECT id, email, status, revenue FROM subs ORDER BY id")]})
        return js(404, {"error": "yok"})
    return app
