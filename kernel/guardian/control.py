"""Kontrol düzlemi değişiklikleri: izin verme, kural tablosu kabulü, kök bütçe, sabit giderler, araç ve proje
kaydı, ek cihaz. Hepsi kural tablosundaki `control_plane_change` kuralıyla R4'tür: yalnızca Mac'te, yerel
yeniden kimlik doğrulamayla imzalanmış, tek kullanımlık onayla uygulanır. İstek oluşturmak yetki vermez.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sqlite3

from kernel import contracts as C
from kernel.clock import Clock
from kernel.guardian import approval as approval_mod
from kernel.guardian import audit, registry, risk
from kernel.guardian.budget import ROOT, Budget
from kernel.ids import new_id
from kernel.storage import record_always, tx

_PSEUDO_MANIFEST = {"default_risk_floor": "R0", "external": False, "reversibility": "REVERSIBLE"}
_FACTS = {"external": False, "target_ref": None, "irreversible": False, "money": False, "amount_rappen": 0,
          "data_class": "INTERNAL", "first_time_target": False, "recipient_count": 1, "control_plane": True,
          "entity_binding": False}


class ControlError(Exception):
    pass


def _grant_permission(conn, clock, p, auth):
    registry.grant_permission(conn, clock, p["record"], auth)


def _accept_rules(conn, clock, p, auth):
    table = risk.RuleTable.from_file()
    if table.hash != p["hash"]:
        raise ControlError("dosyadaki kural tablosu onaylanan özetle aynı değil")
    risk.pin(conn, table, clock.now_ms(), auth.ref)


def _set_limit(conn, clock, p, auth):
    if p["path"] != ROOT and not p["path"].startswith(ROOT + "/"):
        raise ControlError("bütçe yolu kökün altında olmalı")
    Budget(conn, clock).set_limit(p["path"], p["limit_rappen"])


def _set_fixed_costs(conn, clock, p, auth):
    conn.execute("DELETE FROM fixed_costs")
    for name, amount in sorted(p["costs"].items()):
        conn.execute("INSERT INTO fixed_costs (name, amount_rappen) VALUES (?,?)", (name, amount))


def _register_tool(conn, clock, p, auth):
    registry.register_manifest(conn, clock, p["record"], auth)


def _register_project(conn, clock, p, auth):
    conn.execute("INSERT INTO projects (project_id, root_path, registered_ms, registered_by) VALUES (?,?,?,?) "
                 "ON CONFLICT(project_id) DO UPDATE SET root_path=excluded.root_path, registered_ms=excluded.registered_ms, "
                 "registered_by=excluded.registered_by", (p["project_id"], p["root_path"], clock.now_ms(), auth.ref))


def _register_goal(conn, clock, p, auth):
    """Hedef kaydı (§4.1, I-01): hedef kullanıcınındır; yalnızca imzalı kontrol değişikliğiyle yazılır. Sürüm geriye gidemez, alan değişemez."""
    rec = p["record"]
    try:
        C.validate("goal", rec)
    except Exception as e:
        raise ControlError(f"hedef kaydı sözleşmeye uymuyor: {e}") from e
    old = conn.execute("SELECT record_json FROM goals WHERE goal_id=?", (rec["goal_id"],)).fetchone()
    if old:
        o = json.loads(old["record_json"])
        if rec["version"] <= o["version"]:
            raise ControlError(f"hedef sürümü artmalı: {rec['goal_id']} v{o['version']} kayıtlı")
        if rec["domain"] != o["domain"]:
            raise ControlError("kayıtlı hedefin alanı değiştirilemez; yeni hedef kaydedilmeli")
        conn.execute("UPDATE goals SET record_json=?, schema_version=? WHERE goal_id=?", (json.dumps(rec, ensure_ascii=False), rec["schema_version"], rec["goal_id"]))
    else:
        conn.execute("INSERT INTO goals (goal_id, schema_version, record_json, created_ms) VALUES (?,?,?,?)",
                     (rec["goal_id"], rec["schema_version"], json.dumps(rec, ensure_ascii=False), clock.now_ms()))


def _register_rhythm(conn, clock, p, auth):
    from kernel import rhythm
    try:
        rhythm.register(conn, clock, p["record"], auth.ref)
    except rhythm.RhythmError as e:
        raise ControlError(str(e)) from e


def _enroll_device(conn, clock, p, auth):
    registry.enroll_device(conn, clock, device_id=p["device_id"], kind=p["kind"], public_key_pem=p["public_key_pem"],
                           presence_bound=p["presence_bound"], authority=auth, identity=p.get("identity", "USER"))


def _set_backup_target(conn, clock, p, auth):
    conn.execute("INSERT INTO meta (key, value) VALUES ('backup_target', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 (p["path"],))


def _register_model_provider(conn, clock, p, auth):
    rec = p["record"]
    C.validate("model_provider", rec)
    conn.execute("INSERT INTO model_providers (provider_id, schema_version, record_json, registered_ms, registered_by) VALUES (?,?,?,?,?) "
                 "ON CONFLICT(provider_id) DO UPDATE SET record_json=excluded.record_json, registered_ms=excluded.registered_ms, "
                 "registered_by=excluded.registered_by", (rec["provider_id"], rec["schema_version"], json.dumps(rec, ensure_ascii=False),
                                                           clock.now_ms(), auth.ref))


def egress_file() -> dict:
    text = (C.CONTRACTS / "egress_matrix.yaml").read_text(encoding="utf-8")
    data = C.load_yaml(C.CONTRACTS / "egress_matrix.yaml")
    if data["matrix"]["RESTRICTED"]["model_provider"] != "DENY" or data["matrix"]["RESTRICTED"]["fetch_query"] != "DENY" \
            or data["unknown_class_treated_as"] != "RESTRICTED":
        raise ControlError("egress_matrix: RESTRICTED varsayılanları gevşetilmiş")
    allowed = {"local": {"ALLOW"}, "model_provider": {"ALLOW", "ALLOWLISTED", "NAMED_ONLY", "DENY"}, "fetch_query": {"ALLOW", "NO_PERSONAL_DATA", "DENY"},
               "external_action": {"PERMISSION", "EXPLICIT_PERMISSION", "PER_ACTION_APPROVAL_R4", "DENY"}}
    for cls_, row in data["matrix"].items():
        for col, val in row.items():
            if val not in allowed.get(col, set()):
                raise ControlError(f"egress_matrix: tanınmayan değer {cls_}.{col}={val}")
    return {"hash": "sha256:" + hashlib.sha256(text.encode()).hexdigest(), "data": data}


def pin_egress(conn, value: dict) -> None:
    conn.execute("INSERT INTO meta (key, value) VALUES ('egress_matrix', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 (json.dumps(value, ensure_ascii=False),))


def _accept_egress(conn, clock, p, auth):
    cur = egress_file()
    if cur["hash"] != p["hash"]:
        raise ControlError("dosyadaki çıkış matrisi onaylanan özetle aynı değil")
    pin_egress(conn, cur)


def _register_source(conn, clock, p, auth):
    rec = p["record"]
    C.validate("source", rec)
    conn.execute("INSERT INTO sources (source_id, schema_version, record_json, status, registered_ms, registered_by) VALUES (?,?,?,?,?,?) "
                 "ON CONFLICT(source_id) DO UPDATE SET record_json=excluded.record_json, status=excluded.status, status_reason=NULL, "
                 "registered_ms=excluded.registered_ms, registered_by=excluded.registered_by",
                 (rec["source_id"], rec["schema_version"], json.dumps(rec, ensure_ascii=False), rec["status"], clock.now_ms(), auth.ref))


def _set_allocation(conn, clock, p, auth):
    conn.execute("INSERT INTO meta (key, value) VALUES ('capacity_total', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 (str(int(p["capacity_total"])),))
    conn.execute("DELETE FROM allocations")
    for dom, a in sorted(p["domains"].items()):
        conn.execute("INSERT INTO allocations (domain, reserved_slots, reserved_budget_rappen) VALUES (?,?,?)",
                     (dom, int(a.get("reserved_slots", 0)), int(a.get("reserved_budget_rappen", 0))))


def _set_protected(conn, clock, p, auth):
    # ADR-145: korunan kullanıcı projeleri yalnız imzalı değişiklikle
    from domains.ventures import protected
    try:
        protected.apply_signed(conn, p)
    except ValueError as e:
        raise ControlError(str(e)) from e


def _admit_capability(conn, clock, p, auth):
    from kernel.capability_factory import admission
    try:
        admission.admit(conn, clock, p, auth)
    except admission.AdmissionError as e:
        raise ControlError(str(e)) from e


def _record_policy(conn, clock, p, auth):
    from kernel.guardian import outreach
    try:
        outreach.record_policy(conn, clock, p, auth)
    except outreach.OutreachDenied as e:
        raise ControlError(str(e)) from e


def _set_service_area(conn, clock, p, auth):
    conn.execute("INSERT INTO meta (key, value) VALUES ('service_area', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 (json.dumps({"description": p["description"], "capabilities": sorted(p["capabilities"])}, ensure_ascii=False),))


def _register_evalset(conn, clock, p, auth):
    from domains.evolution import bench
    home = pathlib.Path(conn.execute("PRAGMA database_list").fetchone()["file"]).parent
    try:
        bench.register_set(conn, clock, home, p, auth)
    except bench.EvalError as e:
        raise ControlError(str(e)) from e


def _accept_task(conn, clock, p, auth):
    t = conn.execute("SELECT state FROM tasks WHERE task_id=?", (p["task_id"],)).fetchone()
    if t is None or t["state"] != "COMPLETED":
        raise ControlError("yalnızca kanıtla tamamlanmış görev kabul edilebilir")
    conn.execute("INSERT INTO acceptances (task_id, note, approval_id, accepted_ms) VALUES (?,?,?,?)", (p["task_id"], p.get("note", ""), auth.ref, clock.now_ms()))


def _set_profile(conn, clock, p, auth):
    if p["profile"] not in risk.PROFILES:
        raise ControlError(f"bilinmeyen onay kipi: {p['profile']}")
    conn.execute("INSERT INTO meta (key, value) VALUES ('approval_profile', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (p["profile"],))


def _archive_root(conn, clock, p, auth):
    conn.execute("INSERT INTO meta (key, value) VALUES ('archive_root', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (p["path"],))


def _archive_source(conn, clock, p, auth):
    from kernel import archive
    try:
        archive.register_source(conn, clock, p, auth)
    except archive.ArchiveError as e:
        raise ControlError(str(e)) from e


def _archive_tier(conn, clock, p, auth):
    from kernel import archive, archive_index
    try:
        archive_index.set_tier(conn, p, auth)
    except archive.ArchiveError as e:
        raise ControlError(str(e)) from e


def _int_fields(p, keys) -> bool:
    return all(isinstance(p.get(k), int) and not isinstance(p.get(k), bool) and p[k] >= 0 for k in keys)


MAX_EXPERIMENT_MS = 86_400_000      # bir deney rezervasyonu en çok 24 saat açık kalır; kapanmazsa pencereden kendiliğinden çıkar


def _reserve_usage(conn, clock, p, auth):
    """ADR-139: yalıtılmış deney başlamadan önce canlı defterde payından tavanı kadar ayırır. Ayırma, onaylı kontrol değişikliğinin
    tek yazma işleminde kalan paya bakılarak yapılır: aynı anda başlayan iki deney aynı boşluğu kullanamaz."""
    from kernel.gateways import model as M
    if not isinstance(p.get("experiment_id"), str) or not p["experiment_id"] or p.get("family") not in ("claude", "openai") \
            or not _int_fields(p, ("cap_tokens", "duration_ms")) or not 0 < p["duration_ms"] <= MAX_EXPERIMENT_MS or p["cap_tokens"] == 0:
        raise ControlError("deney rezervasyonu eksik: experiment_id, family (claude|openai), cap_tokens > 0, 0 < duration_ms ≤ 24 saat")
    if conn.execute("SELECT 1 FROM experiment_usage WHERE experiment_id=?", (p["experiment_id"],)).fetchone():
        raise ControlError("bu deney için zaten kayıt var")
    now = clock.now_ms()
    room = M.headroom(conn, now, p["family"])
    if room < p["cap_tokens"]:
        raise ControlError(f"kalan pay ({room}) deney tavanına ({p['cap_tokens']}) yetmiyor")
    conn.execute("INSERT INTO experiment_usage (experiment_id, family, state, input_tokens, output_tokens, calls, window_start_ms, window_end_ms,"
                 " reserved_tokens, reserve_ref) VALUES (?,?,'RESERVED',?,0,0,?,?,?,?)",
                 (p["experiment_id"], p["family"], p["cap_tokens"], now, now + p["duration_ms"], p["cap_tokens"], auth.ref))


def _import_usage(conn, clock, p, auth):
    """ADR-139: yalıtılmış deneyin kullanım özeti canlı deftere bir kez girer. Rezervasyonu varsa aynı satır gerçek kullanımla kapanır
    (rezervasyon + gerçek iki kez sayılmaz). Aynı deney kimliği ikinci kez, aynı çağrılar (özet karması) başka kimlikle de girmez."""
    need = ("experiment_id", "family", "input_tokens", "output_tokens", "calls", "window_start_ms", "window_end_ms", "summary_sha256")
    if any(k not in p for k in need) or p["family"] not in ("claude", "openai"):
        raise ControlError("kullanım özeti eksik ya da aile bilinmiyor")
    if not _int_fields(p, need[2:7]) or p["window_end_ms"] < p["window_start_ms"]:
        raise ControlError("kullanım değerleri negatif olmayan tam sayı olmalı")
    if conn.execute("SELECT 1 FROM experiment_usage WHERE summary_sha256=?", (p["summary_sha256"],)).fetchone():
        raise ControlError("bu deneyin kullanımı zaten içe aktarıldı (aynı çağrılar)")
    row = conn.execute("SELECT state, family FROM experiment_usage WHERE experiment_id=?", (p["experiment_id"],)).fetchone()
    vals = (p["input_tokens"], p["output_tokens"], p["calls"], p["window_start_ms"], p["window_end_ms"], p["summary_sha256"], auth.ref, clock.now_ms())
    if row is None:
        conn.execute("INSERT INTO experiment_usage (experiment_id, family, state, input_tokens, output_tokens, calls, window_start_ms, window_end_ms,"
                     " summary_sha256, approval_ref, imported_ms) VALUES (?,?,'FINAL',?,?,?,?,?,?,?,?)", (p["experiment_id"], p["family"], *vals))
    elif row["state"] != "RESERVED" or row["family"] != p["family"]:
        raise ControlError("bu deneyin kullanımı zaten içe aktarıldı")
    else:
        conn.execute("UPDATE experiment_usage SET state='FINAL', input_tokens=?, output_tokens=?, calls=?, window_start_ms=?, window_end_ms=?,"
                     " summary_sha256=?, approval_ref=?, imported_ms=? WHERE experiment_id=? AND state='RESERVED'", (*vals, p["experiment_id"]))


KINDS = {"backup.set_target": _set_backup_target, "archive.set_root": _archive_root, "archive.source": _archive_source, "archive.source_tier": _archive_tier, "profile.set": _set_profile, "task.accept": _accept_task, "evalset.register": _register_evalset, "compliance.record": _record_policy, "service_area.set": _set_service_area, "capability.admit": _admit_capability, "allocation.set": _set_allocation, "source.register": _register_source, "model_provider.register": _register_model_provider, "egress.accept": _accept_egress, "permission.grant": _grant_permission, "rules.accept": _accept_rules, "budget.set_limit": _set_limit,
         "fixed_costs.set": _set_fixed_costs, "tool.register": _register_tool, "project.register": _register_project,
         "device.enroll": _enroll_device, "goal.register": _register_goal, "rhythm.register": _register_rhythm, "ventures.protected.set": _set_protected, "usage.reserve": _reserve_usage, "usage.import": _import_usage}


def request(conn: sqlite3.Connection, clock: Clock, kind: str, payload: dict, *, requested_by: str) -> dict:
    if kind not in KINDS:
        raise ControlError(f"bilinmeyen değişiklik türü: {kind}")
    cid = new_id("ACT-CTRL")
    h = C.payload_hash({"change_id": cid, "kind": kind, "payload": payload})
    with tx(conn):
        conn.execute("INSERT INTO control_changes (change_id, kind, payload_json, payload_hash, state, requested_by, created_ms) "
                     "VALUES (?,?,?,?,'PENDING',?,?)", (cid, kind, json.dumps(payload, ensure_ascii=False), h, requested_by, clock.now_ms()))
        audit.append(conn, clock, actor=requested_by, kind="control.request", subject=cid, decision="APPROVAL_REQUIRED",
                     reason=f"kontrol düzlemi değişikliği istendi: {kind}", policy_version=risk.active(conn).policy_version,
                     detail={"kind": kind, "payload_hash": h})
    return {"change_id": cid, "kind": kind, "binding_hash": h}


def get(conn: sqlite3.Connection, change_id: str) -> dict:
    r = conn.execute("SELECT * FROM control_changes WHERE change_id=?", (change_id,)).fetchone()
    if r is None:
        raise ControlError(f"değişiklik isteği yok: {change_id}")
    return dict(r)


def binding_hash(conn: sqlite3.Connection, change_id: str) -> str:
    """Saklanan içerikten yeniden hesaplanır: istek onaydan sonra değiştirildiyse özet tutmaz."""
    r = get(conn, change_id)
    return C.payload_hash({"change_id": change_id, "kind": r["kind"], "payload": json.loads(r["payload_json"])})


def template(conn: sqlite3.Connection, clock: Clock, change_id: str, device_id: str) -> dict:
    return approval_mod.template(clock, risk.active(conn), subject_id=change_id, binding_hash=binding_hash(conn, change_id),
                                 device_id=device_id)


def apply(conn: sqlite3.Connection, clock: Clock, change_id: str, approval: dict) -> None:
    try:
        with tx(conn):
            r = get(conn, change_id)
            if r["state"] != "PENDING":
                raise approval_mod.ApprovalRejected("not_pending", f"istek beklemiyor ({r['state']})")
            table = risk.active(conn)
            level = table.derive(_PSEUDO_MANIFEST, _FACTS, None).level       # kural tablosundan: R4
            approval_mod.verify_and_consume(conn, clock, table, approval, subject_id=change_id,
                                            binding_hash=binding_hash(conn, change_id), risk=level)
            KINDS[r["kind"]](conn, clock, json.loads(r["payload_json"]), registry._authority(approval["approval_id"]))
            conn.execute("UPDATE control_changes SET state='APPLIED', decided_ms=?, approval_id=? WHERE change_id=?",
                         (clock.now_ms(), approval["approval_id"], change_id))
            audit.append(conn, clock, actor="user", kind="control.apply", subject=change_id, decision="ALLOW",
                         reason=f"{r['kind']} uygulandı", policy_version=table.policy_version,
                         detail={"approval_id": approval["approval_id"], "risk": level})
    except approval_mod.ApprovalRejected as e:
        code, msg = e.code, str(e)
        record_always(conn, lambda c: audit.append(c, clock, actor="guardian", kind="control.apply", subject=change_id,
                                                   decision="DENY", reason=f"{code}: {msg}"))
        raise
