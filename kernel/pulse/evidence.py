"""Kanıt kayıtları ve bağımsız değerlendirme. COMPLETED, ajanın "bitti" demesiyle değil kayıtlı kanıtla olur."""
from __future__ import annotations

import hashlib
import json
import sqlite3

from kernel import contracts as C
from kernel.clock import Clock
from kernel.ids import new_id
from kernel.storage import tx


def add(conn: sqlite3.Connection, clock: Clock, *, task_id: str, kind: str, content_hash: str, location: str,
        source_ref: str, verified_by: str | None = None) -> dict:
    now = clock.iso()
    rec = {
        "schema_version": C.current_version("evidence"), "evidence_id": new_id("EVD"), "claim_id": new_id("CLM"),
        "claim_type": "OBSERVATION", "source_ref": source_ref, "retrieved_at": now, "source_published_at": None,
        "valid_from": now, "valid_to": None, "content_hash": content_hash, "extract_location": location,
        "independence_group": f"GROUP-{task_id}", "source_reliability": "PENDING_EVALUATION",
        "confidence_method": "deterministic_recomputation", "privacy_license": {"personal_data": False},
        "contradictions": [], "verified_by": verified_by, "verification_at": now if verified_by else None,
        "supersedes": None, "retention": "OPERATIONAL_DEFAULT",
    }
    C.validate("evidence", rec)
    with tx(conn):
        conn.execute("INSERT INTO evidence (evidence_id, schema_version, task_id, kind, record_json, created_ms) "
                     "VALUES (?,?,?,?,?,?)", (rec["evidence_id"], rec["schema_version"], task_id, kind,
                                              json.dumps(rec, ensure_ascii=False), clock.now_ms()))
    return rec


def for_task(conn: sqlite3.Connection, task_id: str) -> list[dict]:
    return [{"kind": r["kind"], **C.read_record("evidence", json.loads(r["record_json"]))}
            for r in conn.execute("SELECT kind, record_json FROM evidence WHERE task_id=? ORDER BY created_ms", (task_id,))]


def compute_steps(inputs: dict) -> int:
    if "plan" in inputs:
        return sum(int(o.get("steps", 0)) for o in inputs["plan"] if o.get("op") == "compute")
    return int(inputs.get("steps", 0))


def expected_sample_digest(task_id: str, steps: int) -> str:
    d = hashlib.sha256(task_id.encode()).hexdigest()
    for i in range(steps):
        d = hashlib.sha256(f"{d}:{i}".encode()).hexdigest()
    return "sha256:" + d


def evaluate(conn: sqlite3.Connection, clock: Clock, task: dict, action_check=None) -> tuple[bool | None, str]:
    """Bağımsız değerlendirici: işçinin beyanına değil, yeniden hesaplanan/kaydedilmiş gerçeğe bakar.
    Dönen ilk değer None ise doğrulama şu an yapılamıyor demektir (görev VERIFYING'de bekler)."""
    evs = for_task(conn, task["task_id"])
    kinds = {e["kind"] for e in evs}
    missing = [k for k in task["evidence_required"] if k not in kinds]
    if missing:
        return False, f"kanıt eksik: {missing}"
    name = task["success_criteria"]["evaluator"]
    for e in evs:
        if e["kind"] == "action_receipt":                      # eylem kanıtını yalnızca geçit üretir
            if not e["source_ref"].startswith("action:") or action_check is None:
                return False, f"eylem kanıtı geçitten gelmiyor: {e['evidence_id']}"
            ok = action_check(e)
            if ok is None:
                return None, "eylem kanıtı şu an doğrulanamıyor"
            if not ok:
                return False, f"eylem kanıtı yeniden gözlemle tutmuyor: {e['evidence_id']}"
        elif e["kind"] == "result_artifact":
            if e["content_hash"] != expected_sample_digest(task["task_id"], compute_steps(task["inputs"])):
                return False, f"yeniden hesaplanan özet tutmuyor: {e['evidence_id']}"
    for e in evs:
        if e["verified_by"] is None:
            e2 = {k: v for k, v in e.items() if k != "kind"} | {"verified_by": name, "verification_at": clock.iso()}
            conn.execute("UPDATE evidence SET record_json=? WHERE evidence_id=?",
                         (json.dumps(e2, ensure_ascii=False), e["evidence_id"]))
    return True, "kanıt doğrulandı"
