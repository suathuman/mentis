import hashlib
import hmac
import json
import sqlite3
import time

EFFECT = {"checkout.session.completed": "active", "invoice.paid": "active", "invoice.payment_failed": "past_due", "customer.subscription.deleted": "canceled"}


def _db(p):
    c = sqlite3.connect(p)
    c.execute("CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY)")
    c.execute("CREATE TABLE IF NOT EXISTS subs (id TEXT PRIMARY KEY, customer TEXT, status TEXT, revenue INTEGER DEFAULT 0)")
    return c


def make_handler(db_path, signing_secret, *, tolerance=300, now=time.time):
    def handle(payload, header):
        parts = [x.split("=", 1) for x in (header or "").split(",") if "=" in x]
        ts = [v for k, v in parts if k == "t"]
        sigs = [v for k, v in parts if k == "v1"]
        if not ts or not sigs or not ts[0].isdigit():
            return 400, {"error": "imza"}
        t = int(ts[0])
        if abs(now() - t) > tolerance:
            return 400, {"error": "zaman"}
        exp = hmac.new(signing_secret.encode(), f"{t}.".encode() + payload, hashlib.sha256).hexdigest()
        if not any(hmac.compare_digest(exp, s) for s in sigs):
            return 400, {"error": "imza"}
        try:
            e = json.loads(payload)
        except ValueError:
            return 400, {"error": "json"}
        c = _db(db_path)
        if c.execute("SELECT 1 FROM events WHERE id=?", (e["id"],)).fetchone():
            return 200, {"duplicate": True}
        st = EFFECT.get(e["type"])
        if not st:
            return 200, {"ignored": True}
        o = e["data"]["object"]
        sid = o.get("subscription") or o.get("id")
        c.execute("INSERT INTO subs (id, customer, status) VALUES (?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status", (sid, o.get("customer"), st))
        if e["type"] == "invoice.paid":
            c.execute("UPDATE subs SET revenue=revenue+? WHERE id=?", (int(o.get("amount_paid", 0)), sid))
        c.execute("INSERT INTO events VALUES (?)", (e["id"],))
        c.commit()
        return 200, {"subscription": sid, "status": st}
    return handle


def status(db_path, sid):
    r = _db(db_path).execute("SELECT id, customer, status, revenue FROM subs WHERE id=?", (sid,)).fetchone()
    return {"subscription": r[0], "customer": r[1], "status": r[2], "revenue": r[3]} if r else None
