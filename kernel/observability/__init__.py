"""Durum görüntüsü (G31). Ekranın gösterdiği her şey buradan, o anda veritabanından türetilir.
"Çalışıyor" bilgisi saklanan durumdan değil, GEÇERLİ lease'ten hesaplanır."""
from __future__ import annotations

import json
import sqlite3

from kernel.clock import Clock, iso
from kernel.guardian import payloads, risk, stop
from kernel.guardian.budget import Budget
from kernel.guardian.keys import Keys
from kernel.storage.migrate import schema_version

PREVIEW_LIMIT = 20_000      # ekranda tamamı gösterilemeyen içerik ekrandan onaylanamaz


def snapshot(conn: sqlite3.Connection, clock: Clock, keys: Keys | None = None) -> dict:
    now = clock.now_ms()
    tasks = []
    for r in conn.execute("SELECT * FROM tasks ORDER BY created_ms DESC LIMIT 200"):
        rec = json.loads(r["record_json"])
        lease_valid = bool(r["lease_owner"]) and r["lease_expires_ms"] is not None and r["lease_expires_ms"] > now
        cp = json.loads(r["checkpoint_json"]) if r["checkpoint_json"] else {}
        tasks.append({
            "task_id": r["task_id"], "objective": rec["objective"], "state": r["state"], "state_version": r["state_version"],
            "working": r["state"] == "RUNNING" and lease_valid,          # yalnızca geçerli lease varsa "çalışıyor"
            "lease_owner": r["lease_owner"] if lease_valid else None,
            "lease_expires_at": iso(r["lease_expires_ms"]) if lease_valid else None,
            "progress": {"op_index": cp.get("op_index", 0), "steps_done": len(cp.get("log", []))},
            "updated_at": iso(r["updated_ms"]), "agent_id": r["agent_id"], "project_id": r["project_id"]})
    approvals = []
    for r in conn.execute("SELECT * FROM actions WHERE state='WAITING_APPROVAL' ORDER BY created_ms"):
        rec = json.loads(r["record_json"])
        need = json.loads(r["approval_need_json"])
        preview, full_len = None, 0
        if keys is not None:
            try:
                full = json.dumps(payloads.get(conn, keys, rec["operation"]["encrypted_payload_ref"]), ensure_ascii=False, indent=1)
                preview, full_len = full[:PREVIEW_LIMIT], len(full)
            except Exception:
                preview = None
        approvals.append({"action_id": r["action_id"], "task_id": r["task_id"], "tool": r["tool"], "target_ref": r["target_ref"],
                          "risk": r["risk"], "reason": need["reason"], "user_presence": need["user_presence"],
                          "matched_rules": (rec["guardian_assessment"] or {}).get("matched_rules", []),
                          "agent_id": r["agent_id"], "deadline_at": iso(need["deadline_ms"]), "payload_preview": preview, "payload_chars": full_len,
                          "payload_truncated": preview is None or full_len > PREVIEW_LIMIT,
                          "payload_hash": rec["operation"]["canonical_payload_hash"]})
    for r in conn.execute("SELECT * FROM model_calls WHERE state='WAITING_APPROVAL' ORDER BY created_ms"):    # model çağrısı onayları
        need = json.loads(r["approval_need_json"])
        text = f"Model çağrısı · amaç: {r['purpose']} · tahmini maliyet: CHF {r['est_cost_rappen'] / 100:.2f} · veri sınıfı: {r['data_class']}"
        approvals.append({"action_id": r["call_id"], "task_id": r["task_id"], "tool": f"model.{r['provider_id']}", "target_ref": r["model"],
                          "risk": r["risk"], "reason": need["reason"], "user_presence": need["user_presence"], "matched_rules": [],
                          "agent_id": r["agent_id"], "deadline_at": iso(need["deadline_ms"]), "payload_preview": text, "payload_chars": len(text),
                          "payload_truncated": False, "payload_hash": "sha256:" + r["request_sha256"]})
    uncertain = [dict(r) for r in conn.execute(
        "SELECT action_id, task_id, tool, target_ref, state, last_reason FROM actions WHERE state IN ('DISPATCHED','UNKNOWN') ORDER BY created_ms")]
    recent = [dict(r) for r in conn.execute(
        "SELECT action_id, task_id, tool, target_ref, state, outcome, risk, last_reason FROM actions ORDER BY updated_ms DESC LIMIT 20")]
    table = risk.active(conn)
    lb = conn.execute("SELECT value FROM meta WHERE key='last_backup'").fetchone()
    return {
        "server_time_ms": now, "server_time": iso(now),
        "system": {"schema_version": schema_version(conn), "policy_version": table.policy_version,
                   "rules_file_differs": risk.file_differs(conn),
                   "stops": [{"level": s["level"], "target": s["target"], "reason": s["reason"], "since": iso(s["created_ms"])}
                             for s in stop.active(conn)],
                   "budget": Budget(conn, clock).status(), "last_backup": json.loads(lb["value"]) if lb else None},
        "tasks": tasks, "approvals": approvals, "uncertain_actions": uncertain, "recent_actions": recent, "phase2": _phase2(conn, clock)}


def _phase2(conn: sqlite3.Connection, clock: Clock) -> dict:
    """Faz 2 kayıtlarının özeti: özerk kipte sistemin ne yaptığını görmenin yolu. İçerik değil, sayım ve kimlik."""
    from kernel import allocation, archive, notifications
    month_start = clock.now_ms() - 31 * 86_400_000
    mc = conn.execute("SELECT COUNT(*) n, COALESCE(SUM(actual_cost_rappen),0) cost, SUM(state='SUCCEEDED') ok, SUM(state IN ('DENIED','FAILED','UNKNOWN')) bad "
                      "FROM model_calls WHERE created_ms>?", (month_start,)).fetchone()
    notes = [{"severity": n["severity"], "kind": n["kind"], "subject": n["subject"], "summary": n["summary"], "at": iso(n["created_ms"])}
             for n in notifications.pending(conn)[-30:]]
    try:
        arch = archive.status(conn)
        arch = {"sources": len(arch["sources"]), "files": sum(s["files"] for s in arch["sources"]), "unique_bytes": arch["unique_bytes"],
                "secret_skipped": sum(s["secret_skipped"] for s in arch["sources"]), "not_local": sum(s.get("not_local", 0) for s in arch["sources"])}
    except Exception:
        arch = None
    opp = conn.execute("SELECT COUNT(*) n, SUM(json_extract(record_json,'$.demand_status')='QUALIFIED') q FROM opportunities").fetchone()
    return {"profile": risk.profile(conn),
            "model": {"calls": mc["n"], "succeeded": mc["ok"] or 0, "failed": mc["bad"] or 0, "cost_rappen": mc["cost"]},
            "recent_model_calls": [dict(r) for r in conn.execute(
                "SELECT call_id, state, provider_id, model, data_class, actual_cost_rappen, last_reason FROM model_calls ORDER BY created_ms DESC LIMIT 10")],
            "notifications": notes, "critical": sum(1 for n in notes if n["severity"] == "CRITICAL"),
            "deferred": allocation.report(conn, clock), "archive": arch,
            "ventures": {"opportunities": opp["n"], "qualified": opp["q"] or 0,
                         "proposals": conn.execute("SELECT COUNT(*) FROM proposals").fetchone()[0]},
            "memory_records": conn.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0]}
