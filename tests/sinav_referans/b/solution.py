import base64
import hashlib
import hmac
import json
import os
import re
import sqlite3


def _hash(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, 120000).hex()


def make_app(db_path, secret):
    db = sqlite3.connect(db_path, check_same_thread=False)
    db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, salt TEXT, ph TEXT, role TEXT)")
    db.execute("CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY, customer TEXT, amount REAL)")
    db.commit()
    key = secret.encode()

    def sign(uid):
        p = base64.urlsafe_b64encode(str(uid).encode()).decode()
        return p + "." + hmac.new(key, p.encode(), hashlib.sha256).hexdigest()

    def who(env):
        h = env.get("HTTP_AUTHORIZATION", "")
        if not h.startswith("Bearer "):
            return None
        t = h[7:]
        if "." not in t:
            return None
        p, sig = t.rsplit(".", 1)
        if not hmac.compare_digest(sig, hmac.new(key, p.encode(), hashlib.sha256).hexdigest()):
            return None
        try:
            uid = int(base64.urlsafe_b64decode(p.encode()).decode())
        except Exception:  # noqa: BLE001
            return None
        return db.execute("SELECT id, role FROM users WHERE id=?", (uid,)).fetchone()

    def app(env, sr):
        def out(code, body):
            sr({200: "200 OK", 201: "201 Created", 204: "204 No Content", 400: "400 Bad Request", 401: "401 Unauthorized", 403: "403 Forbidden", 404: "404 Not Found",
                405: "405 Method Not Allowed", 409: "409 Conflict"}[code], [("Content-Type", "application/json")])
            return [json.dumps(body).encode()]
        m, path = env["REQUEST_METHOD"], env.get("PATH_INFO", "")
        n = int(env.get("CONTENT_LENGTH") or 0)
        raw = env["wsgi.input"].read(n) if n else b""
        body = None
        if raw:
            try:
                body = json.loads(raw)
            except ValueError:
                body = ValueError
        routes = {"/users": ("POST",), "/login": ("POST",), "/orders": ("GET", "POST")}
        om = re.fullmatch(r"/orders/(\d+)", path)
        if path not in routes and not om:
            return out(404, {"error": "yok"})
        if (path in routes and m not in routes[path]) or (om and m != "DELETE"):
            return out(405, {"error": "yöntem"})
        if body is ValueError:
            return out(400, {"error": "json"})
        body = body or {}
        if path == "/login":
            r = db.execute("SELECT id, salt, ph FROM users WHERE username=?", (str(body.get("username")),)).fetchone()
            if not r or not hmac.compare_digest(_hash(str(body.get("password", "")), bytes.fromhex(r[1])), r[2]):
                return out(401, {"error": "giriş"})
            return out(200, {"token": sign(r[0])})
        u = who(env)
        if path == "/users":
            first = db.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
            if not first:
                if not u:
                    return out(401, {"error": "kimlik"})
                if u[1] != "admin":
                    return out(403, {"error": "yetki"})
            role = "admin" if first else body.get("role")
            if role not in ("admin", "staff") or not body.get("username") or not body.get("password"):
                return out(400, {"error": "alan"})
            salt = os.urandom(16)
            try:
                cur = db.execute("INSERT INTO users (username, salt, ph, role) VALUES (?,?,?,?)", (body["username"], salt.hex(), _hash(body["password"], salt), role))
            except sqlite3.IntegrityError:
                return out(409, {"error": "var"})
            db.commit()
            return out(201, {"id": cur.lastrowid, "username": body["username"], "role": role})
        if not u:
            return out(401, {"error": "kimlik"})
        if om:
            if u[1] != "admin":
                return out(403, {"error": "yetki"})
            c = db.execute("DELETE FROM orders WHERE id=?", (int(om.group(1)),))
            db.commit()
            return out(204, {}) if c.rowcount else out(404, {"error": "yok"})
        if m == "GET":
            return out(200, {"orders": [{"id": a, "customer": b, "amount": c} for a, b, c in db.execute("SELECT id, customer, amount FROM orders ORDER BY id")]})
        cu, am = body.get("customer"), body.get("amount")
        if not isinstance(cu, str) or not cu or len(cu) > 100 or isinstance(am, bool) or not isinstance(am, (int, float)) or am <= 0:
            return out(400, {"error": "alan"})
        cur = db.execute("INSERT INTO orders (customer, amount) VALUES (?,?)", (cu, am))
        db.commit()
        return out(201, {"id": cur.lastrowid, "customer": cu, "amount": am})
    return app
