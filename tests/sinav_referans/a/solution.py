import csv
import io
import json
import re
import sqlite3
import time
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

REQ = ("order_id", "customer_email", "amount", "currency", "created_at")
DISC = {"gold": Decimal("0.10"), "silver": Decimal("0.05"), "basic": Decimal("0")}
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def run_pipeline(orders_csv, crm_json, db_path, send_invoice, *, api_key, max_retries=3, sleep=time.sleep):
    rows = list(csv.DictReader(io.StringIO(orders_csv)))
    if not rows and not orders_csv.strip():
        rows = []
    hdr = csv.DictReader(io.StringIO(orders_csv)).fieldnames or []
    if any(c not in hdr for c in REQ):
        raise ValueError("eksik sütun")
    try:
        crm = {c["email"]: c for c in json.loads(crm_json)}
    except (ValueError, TypeError, KeyError) as e:
        raise ValueError("CRM") from e
    db = sqlite3.connect(db_path)
    db.execute("CREATE TABLE IF NOT EXISTS invoices (order_id TEXT PRIMARY KEY, email TEXT, amount_net TEXT, currency TEXT, status TEXT)")
    rep = {"processed": 0, "sent": 0, "failed": 0, "retries": 0, "rejected": [], "log": []}
    seen = set()
    for r in rows:
        oid = r["order_id"]
        if oid in seen:
            rep["rejected"].append({"order_id": oid, "reason": "duplicate"})
            continue
        seen.add(oid)
        reason = None
        if not EMAIL.match(r["customer_email"] or ""):
            reason = "invalid_email"
        else:
            try:
                date.fromisoformat(r["created_at"])
            except ValueError:
                reason = "invalid_date"
        if not reason:
            try:
                amt = Decimal(r["amount"])
                if amt <= 0:
                    reason = "invalid_amount"
            except InvalidOperation:
                reason = "invalid_amount"
        if not reason and r["currency"] not in ("CHF", "EUR", "USD"):
            reason = "invalid_currency"
        if not reason and r["customer_email"] not in crm:
            reason = "unknown_customer"
        if reason:
            rep["rejected"].append({"order_id": oid, "reason": reason})
            continue
        prev = db.execute("SELECT status FROM invoices WHERE order_id=?", (oid,)).fetchone()
        if prev and prev[0] == "sent":
            continue
        net = (amt * (1 - DISC[crm[r["customer_email"]]["tier"]])).quantize(Decimal("0.01"), ROUND_HALF_UP)
        inv = {"order_id": oid, "email": r["customer_email"], "amount_net": str(net), "currency": r["currency"]}
        rep["processed"] += 1
        status, k = "failed", 0
        while True:
            try:
                send_invoice(inv, api_key)
                status = "sent"
                break
            except Exception as e:  # noqa: BLE001
                if getattr(e, "transient", False) and k < max_retries:
                    sleep(0.5 * 2 ** k)
                    k += 1
                    rep["retries"] += 1
                    continue
                break
        rep["sent" if status == "sent" else "failed"] += 1
        db.execute("INSERT OR REPLACE INTO invoices VALUES (?,?,?,?,?)", (oid, inv["email"], inv["amount_net"], inv["currency"], status))
        rep["log"].append(f"{oid}: {status}")
    db.commit()
    return rep
