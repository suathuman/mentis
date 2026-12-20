import time

from app.db import connect


def run_pending(app_or_db_path, crm, *, max_retries=3, sleep=time.sleep):
    c = connect(app_or_db_path if isinstance(app_or_db_path, str) else app_or_db_path.db_path)
    rep = {"synced": 0, "failed": 0, "retries": 0}
    for lid, email, company in c.execute("SELECT id, email, company FROM leads WHERE status IN ('queued','retry') ORDER BY id").fetchall():
        k, status, crm_id = 0, "failed", None
        while True:
            try:
                crm_id = crm.create_lead(email, company)["id"]
                status = "synced"
                break
            except Exception as e:  # noqa: BLE001
                if getattr(e, "transient", False) and k < max_retries:
                    sleep(2 ** k)
                    k += 1
                    rep["retries"] += 1
                    continue
                break
        c.execute("UPDATE leads SET status=?, crm_id=? WHERE id=?", (status, crm_id, lid))
        c.commit()
        rep[status if status == "synced" else "failed"] += 1
    return rep
