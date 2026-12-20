"""Action Gateway + Action Ledger (G03, G04, G41, G43, G34). Dış etkisi olan her çağrının TEK yolu.

Kurallar:
- DISPATCHED kaydı diske yazılmadan (commit, synchronous=FULL) sağlayıcı çağrılmaz.
- Sonucu olmayan DISPATCHED eylem UNKNOWN'dur; körlemesine tekrarlanmaz, sağlayıcı sorgulanır.
- Yeniden deneme, RECONCILED sonrası aynı mantıksal anahtarla açılan YENİ eylem kaydıdır ve baştan yetkilendirilir.
- Gönderimden hemen önce, DISPATCHED yazan işlemin içinde: durdurma, izin, politika sürümü, lease ve
  payload özeti yeniden denetlenir.
İzinli geçişler contracts/state_machines.yaml'dan okunur.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from kernel import contracts as C
from kernel.capability_factory import tools
from kernel.clock import Clock
from kernel.crashpoints import crashpoint
from kernel.guardian import approval as approval_mod
from kernel.guardian import audit, outreach, payloads, pdp, registry, risk, stop, taint
from kernel.guardian.budget import Budget, BudgetError, path_for
from kernel.guardian.keys import Keys
from kernel.ids import new_id
from kernel.pulse import Pulse, PulseError, events
from kernel.pulse import evidence as evidence_mod
from kernel.storage import record_always, tx

MAX_ATTEMPTS = 3
PRE_DISPATCH = ("AUTHORIZED", "RESERVED")
RETRYABLE_END = {"DENIED", "EXPIRED", "CANCELLED"}
APPROVAL_WAIT_MS = 24 * 3600 * 1000
RESERVATION_TTL_MS = 10 * 60 * 1000
AUTHORIZATION_TTL_MS = 15 * 60 * 1000


class GatewayError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class ActionGateway:
    def __init__(self, conn: sqlite3.Connection, clock: Clock, keys: Keys, pulse: Pulse, home: Path):
        self.conn, self.clock, self.keys, self.pulse, self.home = conn, clock, keys, pulse, Path(home)
        self.budget = Budget(conn, clock)
        self.ctx = tools.Ctx(conn, self.home)

    # ------------------------------------------------------------------ okuma
    def _row(self, action_id: str) -> sqlite3.Row:
        r = self.conn.execute("SELECT * FROM actions WHERE action_id=?", (action_id,)).fetchone()
        if r is None:
            raise GatewayError("not_found", action_id)
        return r

    def get(self, action_id: str) -> dict:
        r = self._row(action_id)
        rec = json.loads(r["record_json"])
        rec["execution"]["state"], rec["execution"]["outcome"] = r["state"], r["outcome"]
        return C.read_record("action", rec)

    def view(self, action_id: str) -> dict:
        r = self._row(action_id)
        return {"action_id": action_id, "state": r["state"], "outcome": r["outcome"], "risk": r["risk"],
                "attempt": r["attempt"], "reason": r["last_reason"], "task_id": r["task_id"], "tool": r["tool"],
                "target_ref": r["target_ref"], "approval_need": json.loads(r["approval_need_json"]) if r["approval_need_json"] else None,
                "result": json.loads(r["result_json"]) if r["result_json"] else None}

    def _table(self) -> risk.RuleTable:
        return risk.active(self.conn)

    # ------------------------------------------------------------------ geçiş
    def _move(self, r: sqlite3.Row, to: str, *, actor: str, reason: str, **cols) -> sqlite3.Row:
        m = C.state_machines()["action"]
        if to not in m["transitions"].get(r["state"], []):
            raise GatewayError("illegal_transition", f"action {r['state']} → {to} state_machines.yaml'da yok")
        sets = {"state": to, "state_version": r["state_version"] + 1, "updated_ms": self.clock.now_ms(),
                "last_reason": reason, **cols}
        cur = self.conn.execute(f"UPDATE actions SET {', '.join(k + '=?' for k in sets)} WHERE action_id=? AND state_version=?",
                                (*sets.values(), r["action_id"], r["state_version"]))
        if cur.rowcount != 1:
            raise GatewayError("stale_version", "eylem eşzamanlı değişti")
        events.emit(self.conn, self.clock, type=f"action.{to.lower()}", producer="action_gateway", subject_type="action",
                    subject_id=r["action_id"], aggregate_version=sets["state_version"], correlation_id=r["task_id"],
                    refs={"domain": "SYSTEM", "project_id": r["project_id"], "task_id": r["task_id"], "action_id": r["action_id"]})
        audit.append(self.conn, self.clock, actor=actor, kind="action.transition", subject=r["action_id"], decision="RECORDED",
                     reason=reason, detail={"from": r["state"], "to": to, "tool": r["tool"]})
        return self._row(r["action_id"])

    def _decision_audit(self, action_id: str, decision: str, reason: str, policy_version: str | None, detail: dict | None = None):
        audit.append(self.conn, self.clock, actor="guardian", kind="guardian.decision", subject=action_id, decision=decision,
                     reason=reason, policy_version=policy_version, detail=detail or {})

    def _task_to(self, task_id: str, to: str, reason: str) -> None:
        """Görevi sistem adına taşır; geçiş izinli değilse (görev başka durumdaysa) dokunmaz."""
        try:
            self.pulse.transition(task_id, to, actor="action_gateway", system=True, reason=reason)
        except PulseError:
            pass

    # ------------------------------------------------------------------ öneri
    def propose(self, *, task_id: str, worker_id: str, token: int, tool: str, payload: dict, logical_key: str,
                target_ref: str | None = None, external_account_ref: str | None = None, risk_hint: str | None = None,
                ignored_fields: list[str] | None = None) -> dict:
        """Ajanın eylem isteği. Ajan yalnızca istek alanlarını verir; değerlendirme ve yetki bloklarını Guardian yazar."""
        with tx(self.conn):
            trow = self.pulse._row(task_id)
            self.pulse._check_token(trow, worker_id, token)
            task = self.pulse.get_task(task_id)
            if risk_hint is not None and risk_hint not in risk.RISKS:
                raise GatewayError("bad_request", f"bilinmeyen risk ipucu {risk_hint!r}")
            lkey = f"{task_id}:{logical_key}"
            phash = C.payload_hash(payload)
            prev = self.conn.execute("SELECT * FROM actions WHERE logical_key=? ORDER BY attempt DESC LIMIT 1", (lkey,)).fetchone()
            if prev is not None:
                if json.loads(prev["record_json"])["operation"]["canonical_payload_hash"] != phash or prev["tool"] != tool:
                    raise GatewayError("idempotency_conflict", "aynı mantıksal anahtar farklı içerikle kullanılamaz")
                ended_without_effect = prev["state"] in RETRYABLE_END or (
                    prev["state"] == "FINALIZED" and prev["outcome"] in ("NOT_EXECUTED", "FAILED"))
                if not ended_without_effect:
                    if prev["state"] == "WAITING_APPROVAL":
                        self._task_to(task_id, "WAITING_APPROVAL", "eylem onay bekliyor")
                    elif prev["state"] in ("DISPATCHED", "UNKNOWN"):
                        self._task_to(task_id, "RECONCILING", "dış sonuç bilinmiyor")
                    return self.view(prev["action_id"])          # aynı istek: yeni dış çağrı yok, ilk sonuç döner
                if prev["attempt"] >= MAX_ATTEMPTS:
                    raise GatewayError("max_attempts", f"{MAX_ATTEMPTS} deneme tükendi")
            if ignored_fields:
                audit.append(self.conn, self.clock, actor=f"agent:{trow['agent_id']}", kind="guardian.anomaly", subject=task_id,
                             decision="IGNORED", reason="ajan yalnızca Guardian'ın yazabileceği alanları göndermeye çalıştı",
                             detail={"fields": sorted(ignored_fields)})
            aid = self._insert(task, trow["agent_id"], tool=tool, payload=payload, lkey=lkey,
                               attempt=(prev["attempt"] + 1) if prev is not None else 1, target_ref=target_ref,
                               account_ref=external_account_ref, risk_hint=risk_hint,
                               retry_of=prev["action_id"] if prev is not None and prev["outcome"] == "NOT_EXECUTED" else None)
            self.evaluate(aid)
            return self.view(aid)

    def _insert(self, task: dict, agent_id: str, *, tool: str, payload: dict, lkey: str, attempt: int,
                target_ref: str | None, account_ref: str | None, risk_hint: str | None, retry_of: str | None) -> str:
        aid = new_id("ACT")
        ref, phash = payloads.put(self.conn, self.clock, self.keys, payload)
        m = registry.manifest(self.conn, tool)
        rec = {
            "schema_version": C.current_version("action"), "action_id": aid,
            "requested_by": {"goal_id": task["goal_id"], "task_id": task["task_id"], "agent_id": agent_id},
            "operation": {"tool": tool, "tool_manifest_version": m["version"] if m else 1,
                          "external_account_ref": account_ref, "target_ref": target_ref,
                          "encrypted_payload_ref": ref, "canonical_payload_hash": phash},
            "risk_hint": risk_hint, "guardian_assessment": None,
            "authorization": {"permission_id": None, "approval_id": None, "policy_version": None},
            "execution": {"idempotency_key": f"{lkey}:{attempt}", "logical_key": lkey, "attempt": attempt,
                          "state": C.state_machines()["action"]["initial"], "outcome": None,
                          "retry_policy": "RECONCILE_BEFORE_RETRY"},
            "verification": {"provider_receipt_expected": True, "provider_event_ref": None},
        }
        C.validate("action", rec)
        now = self.clock.now_ms()
        self.conn.execute(
            "INSERT INTO actions (action_id, schema_version, record_json, state, state_version, task_id, agent_id, project_id,"
            " tool, target_ref, logical_key, attempt, idempotency_key, retry_of, created_ms, updated_ms) "
            "VALUES (?,?,?,?,1,?,?,?,?,?,?,?,?,?,?,?)",
            (aid, rec["schema_version"], json.dumps(rec, ensure_ascii=False), rec["execution"]["state"], task["task_id"],
             agent_id, task["project_id"], tool, target_ref, lkey, attempt, rec["execution"]["idempotency_key"], retry_of, now, now))
        events.emit(self.conn, self.clock, type="action.proposed", producer="action_gateway", subject_type="action",
                    subject_id=aid, aggregate_version=1, correlation_id=task["task_id"],
                    refs={"domain": task["owner_domain"], "project_id": task["project_id"], "task_id": task["task_id"], "action_id": aid})
        return aid

    def _patch_record(self, action_id: str, **blocks) -> None:
        r = self._row(action_id)
        rec = json.loads(r["record_json"])
        for k, v in blocks.items():
            if isinstance(v, dict) and isinstance(rec.get(k), dict):
                rec[k].update(v)
            else:
                rec[k] = v
        self.conn.execute("UPDATE actions SET record_json=? WHERE action_id=?", (json.dumps(rec, ensure_ascii=False), action_id))

    # ------------------------------------------------------------------ doğrulama + karar
    def evaluate(self, action_id: str) -> str:
        """PROPOSED/PAUSED eylemi doğrular, riski türetir, kararı uygular. Her hata reddir (fail closed)."""
        with tx(self.conn):
            r = self._row(action_id)
            if r["state"] == "PAUSED":
                r = self._move(r, "VALIDATED", actor="guardian", reason="devam: baştan doğrulama")
            if r["state"] not in ("PROPOSED", "VALIDATED"):
                return r["state"]
            policy_version = None
            try:
                table = self._table()
                policy_version = table.policy_version
                rec = json.loads(r["record_json"])
                op = rec["operation"]
                manifest = registry.manifest(self.conn, r["tool"])
                if manifest is None or r["tool"] not in tools.ADAPTERS:
                    raise risk.Deny(f"manifesti olmayan araç: {r['tool']}")
                payload = payloads.get(self.conn, self.keys, op["encrypted_payload_ref"])
                if C.payload_hash(payload) != op["canonical_payload_hash"]:
                    raise risk.Deny("payload özeti tutmuyor")
                perrs = tools.ADAPTERS[r["tool"]].validate(payload)
                if perrs:
                    raise risk.Deny("parametreler aracın şemasına uymuyor: " + "; ".join(perrs[:3]))
                cost = registry.manifest_cost_rappen(manifest)
                facts = risk.observe(manifest, op, payload, cost_rappen=cost, floor_class=taint.of_task(self.conn, r["task_id"]),
                                     first_time_target=not registry.target_seen(self.conn, r["tool"], op["target_ref"]))
                if manifest["effect_class"] == "EXTERNAL_COMMUNICATION":      # I-22: izin kanıtı + ülke/kanal politikası
                    outreach.check(self.conn, self.clock, payload)
                assessment = table.derive(manifest, facts, rec["risk_hint"])
            except (risk.Deny, outreach.OutreachDenied) as e:
                return self._deny(r, str(e), policy_version)
            except Exception as e:                            # kayıt okunamadı, anahtar yok, tablo bozuk...
                return self._deny(r, f"guardian_unavailable: {type(e).__name__}: {e}", policy_version)
            self._patch_record(action_id, guardian_assessment=assessment.block(),
                               operation={"tool_manifest_version": manifest["version"]})
            if r["state"] == "PROPOSED":
                r = self._move(r, "VALIDATED", actor="guardian", reason=f"risk {assessment.level}: {assessment.matched_rules}",
                               risk=assessment.level, cost_rappen=cost)
            else:
                self.conn.execute("UPDATE actions SET risk=?, cost_rappen=? WHERE action_id=?", (assessment.level, cost, action_id))
                r = self._row(action_id)
            try:
                task = self.pulse.get_task(r["task_id"])
                prev = self._row(r["retry_of"]) if r["retry_of"] else None
                d = pdp.decide(action=rec, manifest=manifest, assessment=assessment, task=task,
                               task_effects=registry.task_effects(self.conn, r["task_id"]),
                               permissions=registry.active_permissions(self.conn),
                               usage=registry.permission_usage(self.conn, self.clock.now_ms()),
                               data_class=facts["data_class"], cost_rappen=cost, now_ms=self.clock.now_ms(), table=table,
                               is_retry_of_unconfirmed=prev is not None and prev["outcome"] == "NOT_EXECUTED")
            except Exception as e:
                return self._deny(r, f"guardian_unavailable: {type(e).__name__}: {e}", policy_version)
            detail = {"risk": assessment.level, "rules": assessment.matched_rules, "permission_id": d.permission_id,
                      "tool": r["tool"]}
            if d.outcome == "DENY":
                return self._deny(r, d.reason, policy_version, detail)
            self._patch_record(action_id, authorization={"permission_id": d.permission_id, "policy_version": policy_version})
            if d.outcome == "APPROVAL_REQUIRED":
                need = {"auth_methods": list(d.auth_methods), "user_presence": d.user_presence, "reason": d.reason,
                        "binding_hash": self.binding_hash(action_id), "policy_version": policy_version,
                        "deadline_ms": self.clock.now_ms() + APPROVAL_WAIT_MS}
                self._decision_audit(action_id, "APPROVAL_REQUIRED", d.reason, policy_version, detail)
                self._move(r, "WAITING_APPROVAL", actor="guardian", reason=d.reason, permission_id=d.permission_id,
                           permission_version=d.permission_version, approval_need_json=json.dumps(need))
                self._task_to(r["task_id"], "WAITING_APPROVAL", "eylem onay bekliyor")
                return "WAITING_APPROVAL"
            self._decision_audit(action_id, "ALLOW", d.reason, policy_version, detail)
            self._move(r, "AUTHORIZED", actor="guardian", reason=d.reason, permission_id=d.permission_id,
                       permission_version=d.permission_version, authorized_ms=self.clock.now_ms())
            return "AUTHORIZED"

    def _deny(self, r: sqlite3.Row, reason: str, policy_version: str | None, detail: dict | None = None) -> str:
        self._decision_audit(r["action_id"], "DENY", reason, policy_version, {"tool": r["tool"], **(detail or {})})
        self._move(r, "DENIED", actor="guardian", reason=reason)
        return "DENIED"

    def binding_hash(self, action_id: str) -> str:
        """Onayın bağlandığı özet: araç, hedef, hesap, payload özeti, isteyen ve türetilen risk.
        Payload özeti saklanan (şifreli) içerikten YENİDEN hesaplanır: içerik değiştiyse özet tutmaz."""
        r = self._row(action_id)
        rec = json.loads(r["record_json"])
        payload = payloads.get(self.conn, self.keys, rec["operation"]["encrypted_payload_ref"])
        op = {**rec["operation"], "canonical_payload_hash": C.payload_hash(payload)}
        op.pop("encrypted_payload_ref")
        return C.payload_hash({"action_id": action_id, "operation": op, "requested_by": rec["requested_by"],
                               "risk": (rec["guardian_assessment"] or {}).get("level")})

    # ------------------------------------------------------------------ onay
    def approval_template(self, action_id: str, device_id: str, auth_method: str = "LOCAL_REAUTH") -> dict:
        r = self._row(action_id)
        if r["state"] != "WAITING_APPROVAL":
            raise GatewayError("not_waiting", f"eylem onay beklemiyor ({r['state']})")
        return approval_mod.template(self.clock, self._table(), subject_id=action_id, conn=self.conn,
                                     binding_hash=self.binding_hash(action_id), device_id=device_id, auth_method=auth_method)

    def approve(self, action_id: str, approval: dict) -> dict:
        """Kullanıcının imzalı onayı. Tüketme ile AUTHORIZED geçişi tek işlemdedir."""
        try:
            with tx(self.conn):
                r = self._row(action_id)
                if r["state"] != "WAITING_APPROVAL":
                    raise approval_mod.ApprovalRejected("not_waiting", f"eylem onay beklemiyor ({r['state']})")
                table = self._table()
                rules = (json.loads(r["record_json"])["guardian_assessment"] or {}).get("matched_rules", [])
                approval_mod.verify_and_consume(self.conn, self.clock, table, approval, subject_id=action_id,
                                                binding_hash=self.binding_hash(action_id), risk=r["risk"],
                                                require_identity="ENTITY_OFFICER" if "entity_binding_commitment" in rules else None)
                self._patch_record(action_id, authorization={"approval_id": approval["approval_id"],
                                                             "policy_version": table.policy_version})
                self._decision_audit(action_id, "ALLOW", "kullanıcı onayı doğrulandı ve tüketildi", table.policy_version,
                                     {"approval_id": approval["approval_id"], "device_id": approval["device_id"],
                                      "auth_method": approval["auth_method"], "risk": r["risk"]})
                self._move(r, "AUTHORIZED", actor="user", reason="onaylandı", authorized_ms=self.clock.now_ms(),
                           approval_need_json=None)
                self._task_to(r["task_id"], "READY", "onay verildi")
        except approval_mod.ApprovalRejected as e:
            clock, code, msg = self.clock, e.code, str(e)
            apr_id = approval.get("approval_id") if isinstance(approval, dict) else None
            record_always(self.conn, lambda c: audit.append(
                c, clock, actor="guardian", kind="approval.rejected", subject=action_id, decision="DENY",
                reason=f"{code}: {msg}", detail={"approval_id": apr_id}))
            if e.code == "expired":
                with tx(self.conn):
                    r = self._row(action_id)
                    if r["state"] == "WAITING_APPROVAL":
                        self._move(r, "EXPIRED", actor="guardian", reason="onay süresi doldu", approval_need_json=None)
                        self._task_to(r["task_id"], "READY", "onay süresi doldu; eylem yürütülmedi")
            raise
        return self.view(action_id)

    def reject(self, action_id: str, *, actor: str = "user", reason: str = "kullanıcı reddetti") -> dict:
        with tx(self.conn):
            r = self._row(action_id)
            if r["state"] != "WAITING_APPROVAL":
                raise GatewayError("not_waiting", f"eylem onay beklemiyor ({r['state']})")
            self._decision_audit(action_id, "DENY", reason, None, {"by": actor})
            self._move(r, "DENIED", actor=actor, reason=reason, approval_need_json=None)
            self._task_to(r["task_id"], "PLANNED", "onay reddedildi; yeniden planlanmalı")
        return self.view(action_id)

    # ------------------------------------------------------------------ yürütme
    def execute(self, action_id: str, *, worker_id: str, token: int) -> dict:
        with tx(self.conn):
            r = self._row(action_id)
            self.pulse._check_token(self.pulse._row(r["task_id"]), worker_id, token)
            if r["state"] == "AUTHORIZED":
                task = self.pulse.get_task(r["task_id"])
                try:
                    rid = self.budget.reserve(path_for(task["owner_domain"], task["project_id"], r["task_id"]),
                                              r["cost_rappen"], ttl_ms=RESERVATION_TTL_MS, action_id=action_id)
                except BudgetError as e:
                    self._deny(r, f"bütçe: {e}", None)
                    events.emit(self.conn, self.clock, type="budget.limit_reached", producer="budget", subject_type="action",
                                subject_id=action_id, aggregate_version=self._row(action_id)["state_version"], correlation_id=r["task_id"],
                                refs={"domain": task["owner_domain"], "task_id": r["task_id"], "action_id": action_id})
                    return self.view(action_id)
                r = self._move(r, "RESERVED", actor="budget", reason="bütçe rezerve edildi", reservation_id=rid)
        if r["state"] != "RESERVED":
            return self.view(action_id)
        crashpoint("gateway.before_dispatch")
        # --- gönderim öncesi son denetim ve DISPATCHED kaydı: tek işlem ---
        with tx(self.conn):
            r = self._row(action_id)
            if r["state"] != "RESERVED":
                return self.view(action_id)
            self.pulse._check_token(self.pulse._row(r["task_id"]), worker_id, token)
            blocked = stop.blocking(self.conn, task_id=r["task_id"], agent_id=r["agent_id"], project_id=r["project_id"], tool=r["tool"])
            if blocked:
                self._pause(r, f"durduruldu ({blocked})")
                return self.view(action_id)
            why = self._recheck(r)
            if why is not None:
                self.budget.release(r["reservation_id"])
                kind, reason = why
                if kind == "DENY":
                    self._deny(r, reason, None)
                else:
                    self._pause(r, reason)
                return self.view(action_id)
            rec = json.loads(r["record_json"])
            payload = payloads.get(self.conn, self.keys, rec["operation"]["encrypted_payload_ref"])
            try:
                self.budget.pin(r["reservation_id"])
            except BudgetError:                              # rezervasyon süresi dolmuş (ör. çökme sonrası): yeniden rezerve et
                task = self.pulse.get_task(r["task_id"])
                try:
                    rid = self.budget.reserve(path_for(task["owner_domain"], task["project_id"], r["task_id"]),
                                              r["cost_rappen"], ttl_ms=RESERVATION_TTL_MS, action_id=action_id, pinned=True)
                except BudgetError as e:
                    self._deny(r, f"bütçe: {e}", None)
                    return self.view(action_id)
                self.conn.execute("UPDATE actions SET reservation_id=? WHERE action_id=?", (rid, action_id))
                r = self._row(action_id)
            registry.mark_target_seen(self.conn, self.clock, r["tool"], r["target_ref"], action_id)
            r = self._move(r, "DISPATCHED", actor="action_gateway", reason="gönderildi", dispatched_ms=self.clock.now_ms())
            crashpoint("gateway.dispatch.before_commit")
        crashpoint("gateway.after_dispatch_commit")
        adapter = tools.ADAPTERS[r["tool"]]
        try:
            result = adapter.execute(self.ctx, payload, action_id=action_id, idempotency_key=r["idempotency_key"])
        except tools.ResultUnknown as e:
            result, unknown_reason = None, str(e)
        except Exception as e:                                # bağdaştırıcı hatası: etkinin olup olmadığı bilinmiyor
            result, unknown_reason = None, f"{type(e).__name__}: {e}"
        crashpoint("gateway.after_provider_call")
        with tx(self.conn):
            r = self._row(action_id)
            if result is None:
                self._move(r, "UNKNOWN", actor="action_gateway", reason=f"sonuç bilinmiyor: {unknown_reason}")
                self._task_to(r["task_id"], "RECONCILING", "dış sonuç bilinmiyor")
            else:
                self._move(r, result.outcome, actor="action_gateway", reason="sağlayıcı yanıtı", outcome=result.outcome,
                           result_json=json.dumps(result.receipt, ensure_ascii=False))
            crashpoint("gateway.result.before_commit")
        self.reconcile(action_id)
        return self.view(action_id)

    def _recheck(self, r: sqlite3.Row) -> tuple[str, str] | None:
        """Gönderimden hemen önce: izin hâlâ geçerli mi, politika değişti mi, payload aynı mı."""
        try:
            table = self._table()
            rec = json.loads(r["record_json"])
            if rec["authorization"]["policy_version"] != table.policy_version:
                return "PAUSE", "politika sürümü değişti; baştan doğrulama"
            perms = [p for p in registry.active_permissions(self.conn)
                     if p["permission_id"] == r["permission_id"] and p["version"] == r["permission_version"]]
            if not perms:
                return "DENY", "izin gönderimden önce iptal edilmiş"
            manifest = registry.manifest(self.conn, r["tool"])
            payload = payloads.get(self.conn, self.keys, rec["operation"]["encrypted_payload_ref"])
            if C.payload_hash(payload) != rec["operation"]["canonical_payload_hash"]:
                return "DENY", "payload yetkilendirmeden sonra değişmiş"
            why = pdp._mismatch(perms[0], manifest=manifest, task=self.pulse.get_task(r["task_id"]), agent_id=r["agent_id"],
                                operation=rec["operation"], data_class=taint.effective(self.conn, r["task_id"], payload.get("data_class")),
                                now_ms=self.clock.now_ms())
            if why is not None:
                return "DENY", f"izin artık kapsamıyor: {why}"
            if manifest["effect_class"] == "EXTERNAL_COMMUNICATION":
                try:
                    outreach.check(self.conn, self.clock, payload)          # izin bu arada geri çekilmiş olabilir
                except outreach.OutreachDenied as e:
                    return "DENY", str(e)
        except Exception as e:
            return "DENY", f"guardian_unavailable: {type(e).__name__}: {e}"
        return None

    def _pause(self, r: sqlite3.Row, reason: str) -> None:
        if r["reservation_id"]:
            self.budget.release(r["reservation_id"])
        self._patch_record(r["action_id"], authorization={"approval_id": None})
        self._move(r, "PAUSED", actor="guardian", reason=reason, reservation_id=None, authorized_ms=None)

    # ------------------------------------------------------------------ mutabakat
    def reconcile(self, action_id: str) -> str:
        r = self._row(action_id)
        if r["state"] == "UNKNOWN":
            rec = json.loads(r["record_json"])
            try:
                payload = payloads.get(self.conn, self.keys, rec["operation"]["encrypted_payload_ref"])
                found = tools.ADAPTERS[r["tool"]].reconcile(self.ctx, payload, action_id=action_id,
                                                            idempotency_key=r["idempotency_key"])
            except Exception as e:                            # ulaşılamadı: UNKNOWN kalır, kör tekrar yok
                with tx(self.conn):
                    self.conn.execute("UPDATE actions SET last_reason=? WHERE action_id=?",
                                      (f"mutabakat yapılamadı: {type(e).__name__}: {e}", action_id))
                return "UNKNOWN"
            with tx(self.conn):
                r = self._row(action_id)
                if r["state"] != "UNKNOWN":
                    return r["state"]
                r = self._move(r, "RECONCILED", actor="reconciler", outcome=found,
                               reason="sağlayıcı sorgulandı: " + ("etki var" if found == "SUCCEEDED" else "etki yok"))
                self._finalize(r)
                crashpoint("gateway.reconcile.before_commit")
            return "FINALIZED"
        if r["state"] in ("SUCCEEDED", "FAILED"):
            with tx(self.conn):
                r = self._move(self._row(action_id), "RECONCILED", actor="reconciler", reason="sonuç kayıtlı")
                self._finalize(r)
            return "FINALIZED"
        if r["state"] == "RECONCILED":
            with tx(self.conn):
                self._finalize(self._row(action_id))
            return "FINALIZED"
        return r["state"]

    def _finalize(self, r: sqlite3.Row) -> None:
        ok = r["outcome"] == "SUCCEEDED"
        if r["reservation_id"]:
            res = json.loads(r["result_json"] or "{}")
            act = res.get("actual_cost_rappen")                    # sağlayıcının bildirdiği gerçek maliyet (ör. Apify usageTotalUsd): başarısız ama ücretlenmiş iş de yazılır
            amount = min(int(act), r["cost_rappen"] or 0) if isinstance(act, int) and not isinstance(act, bool) and act >= 0 else (r["cost_rappen"] if ok else 0)
            self.budget.settle(r["reservation_id"], amount, description=f"{r['tool']} {r['action_id']}" + (" (gerçek maliyet)" if isinstance(act, int) else ""))
        if ok:
            rec = json.loads(r["record_json"])
            payload = payloads.get(self.conn, self.keys, rec["operation"]["encrypted_payload_ref"])
            chash, loc = tools.ADAPTERS[r["tool"]].evidence(payload, json.loads(r["result_json"] or "{}"))
            evidence_mod.add(self.conn, self.clock, task_id=r["task_id"], kind="action_receipt", content_hash=chash,
                             location=loc, source_ref=f"action:{r['action_id']}")
        self._move(r, "FINALIZED", actor="reconciler", reason=f"sonuç: {r['outcome']}")
        if r["outcome"] == "NOT_EXECUTED":
            self._open_retry(r)

    def _open_retry(self, r: sqlite3.Row) -> None:
        """Mutabakat "yok" dedi: aynı mantıksal anahtarla YENİ eylem kaydı; baştan yetkilendirilir."""
        if r["attempt"] >= MAX_ATTEMPTS:
            return
        rec = json.loads(r["record_json"])
        payload = payloads.get(self.conn, self.keys, rec["operation"]["encrypted_payload_ref"])
        aid = self._insert(self.pulse.get_task(r["task_id"]), r["agent_id"], tool=r["tool"], payload=payload,
                           lkey=r["logical_key"], attempt=r["attempt"] + 1, target_ref=r["target_ref"],
                           account_ref=rec["operation"]["external_account_ref"], risk_hint=rec["risk_hint"],
                           retry_of=r["action_id"])
        self.evaluate(aid)

    # ------------------------------------------------------------------ süreç başlangıcı ve döngü
    def recover(self) -> list[str]:
        """Yeniden başlatmada: sonucu kaydedilmemiş her DISPATCHED eylem UNKNOWN olur ve mutabakata girer."""
        out = []
        for row in self.conn.execute("SELECT action_id FROM actions WHERE state='DISPATCHED'").fetchall():
            with tx(self.conn):
                r = self._row(row["action_id"])
                if r["state"] != "DISPATCHED":
                    continue
                self._move(r, "UNKNOWN", actor="action_gateway", reason="yeniden başlatma: sonuç kaydı yok")
                self._task_to(r["task_id"], "RECONCILING", "dış sonuç bilinmiyor")
            out.append(row["action_id"])
        return out

    def tick(self) -> None:
        for row in self.conn.execute("SELECT action_id FROM actions WHERE state IN ('UNKNOWN','SUCCEEDED','FAILED','RECONCILED')").fetchall():
            self.reconcile(row["action_id"])
        now = self.clock.now_ms()
        for row in self.conn.execute("SELECT action_id, approval_need_json FROM actions WHERE state='WAITING_APPROVAL'").fetchall():
            if json.loads(row["approval_need_json"])["deadline_ms"] <= now:
                with tx(self.conn):
                    r = self._row(row["action_id"])
                    self._move(r, "EXPIRED", actor="guardian", reason="onay bekleme süresi doldu", approval_need_json=None)
                    self._task_to(r["task_id"], "READY", "onay bekleme süresi doldu")
        # Yetkilendirilip gönderilmeyen eylem süresiz beklemez: izin kotasını ve bütçeyi tutmasın, onay bayatlamasın.
        for row in self.conn.execute("SELECT action_id FROM actions WHERE state IN ('AUTHORIZED','RESERVED') AND authorized_ms<=?",
                                     (now - AUTHORIZATION_TTL_MS,)).fetchall():
            with tx(self.conn):
                r = self._row(row["action_id"])
                if r["state"] in PRE_DISPATCH:
                    if r["reservation_id"]:
                        self.budget.release(r["reservation_id"])
                    self._move(r, "CANCELLED", actor="guardian", reason="yetkilendirme süresi doldu; gönderilmedi")
        self.apply_stops()
        self.budget.sweep_expired()

    def apply_stops(self) -> None:
        """Durdurma kapsamındaki gönderim öncesi eylemler PAUSED olur; durdurma kalkınca baştan doğrulanır."""
        for row in self.conn.execute("SELECT * FROM actions WHERE state IN ('AUTHORIZED','RESERVED')").fetchall():
            b = stop.blocking(self.conn, task_id=row["task_id"], agent_id=row["agent_id"], project_id=row["project_id"], tool=row["tool"])
            if b:
                with tx(self.conn):
                    r = self._row(row["action_id"])
                    if r["state"] in PRE_DISPATCH:
                        self._pause(r, f"durduruldu ({b})")
        for row in self.conn.execute("SELECT * FROM actions WHERE state='PAUSED'").fetchall():
            if not stop.blocking(self.conn, task_id=row["task_id"], agent_id=row["agent_id"], project_id=row["project_id"], tool=row["tool"]):
                self.evaluate(row["action_id"])

    def has_unknown_outcome(self, task_id: str) -> bool:
        return self.conn.execute("SELECT 1 FROM actions WHERE task_id=? AND state IN ('DISPATCHED','UNKNOWN') LIMIT 1",
                                 (task_id,)).fetchone() is not None
