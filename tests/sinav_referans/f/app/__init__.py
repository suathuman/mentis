import html
import json
import re
import urllib.parse
from pathlib import Path

from app.db import connect

TPL = Path(__file__).parent / "templates" / "index.html"
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def create_app(db_path, crm):
    def add(email, company):
        if not EMAIL.match(email or ""):
            return 400, {"error": "email"}
        c = connect(db_path)
        if c.execute("SELECT 1 FROM leads WHERE email=?", (email,)).fetchone():
            return 409, {"error": "var"}
        cur = c.execute("INSERT INTO leads (email, company, status) VALUES (?,?,'queued')", (email, company or ""))
        c.commit()
        return 202, {"id": cur.lastrowid, "status": "queued"}

    def app(env, sr):
        m, p = env["REQUEST_METHOD"], env.get("PATH_INFO", "")
        n = int(env.get("CONTENT_LENGTH") or 0)
        raw = env["wsgi.input"].read(n) if n else b""
        def js(code, body):
            sr(f"{code} X", [("Content-Type", "application/json")])
            return [json.dumps(body).encode()]
        if p == "/" and m == "GET":
            rows = connect(db_path).execute("SELECT email, company, status FROM leads ORDER BY id").fetchall()
            li = "".join(f"<li>{html.escape(e)} — {html.escape(c)} — {s}</li>" for e, c, s in rows)
            sr("200 OK", [("Content-Type", "text/html; charset=utf-8")])
            return [TPL.read_text(encoding="utf-8").replace("{{LISTE}}", li).encode()]
        if p == "/leads" and m == "POST":
            f = urllib.parse.parse_qs(raw.decode())
            add(f.get("email", [""])[0], f.get("company", [""])[0])
            sr("303 See Other", [("Location", "/"), ("Content-Type", "text/html")])
            return [b""]
        if p == "/api/leads" and m == "POST":
            try:
                b = json.loads(raw or b"{}")
            except ValueError:
                return js(400, {"error": "json"})
            return js(*add(b.get("email"), b.get("company")))
        if p == "/api/leads" and m == "GET":
            rows = connect(db_path).execute("SELECT id, email, company, status, crm_id FROM leads ORDER BY id").fetchall()
            return js(200, {"leads": [dict(zip(("id", "email", "company", "status", "crm_id"), r, strict=True)) for r in rows]})
        return js(404, {"error": "yok"})
    return app
