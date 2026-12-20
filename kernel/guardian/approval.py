"""Onay kaydı doğrulama ve tüketme (ADR-038, G43).

Onay; eylem kimliğine, payload özetine ve politika sürümüne bağlıdır, sürelidir, tek kullanımlıktır ve
cihaz anahtarıyla imzalıdır. İmza anahtarı bu süreçte YOKTUR: imzayı kimlik doğrulama yardımcısı atar,
burada yalnızca kayıtlı açık anahtarla doğrulanır.
"""
from __future__ import annotations

import base64
import json
import sqlite3

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from kernel import contracts as C
from kernel.clock import Clock, iso, parse_iso
from kernel.guardian import registry
from kernel.guardian.risk import RuleTable
from kernel.ids import new_id

LOCAL_KINDS = ("LOCAL_SECURE_ENCLAVE", "LOCAL_SOFTWARE")
CLOCK_SKEW_MS = 5_000


class ApprovalRejected(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def signing_bytes(approval: dict) -> bytes:
    return C.canonical_bytes({k: v for k, v in approval.items() if k != "signature"})


def template(clock: Clock, table: RuleTable, *, subject_id: str, binding_hash: str, device_id: str,
             auth_method: str = "LOCAL_REAUTH", approver: str | None = None, conn: sqlite3.Connection | None = None) -> dict:
    """İmzalanacak onay kaydı (imzasız). Kullanıcıya gösterilen şey bu özetin bağlandığı içeriktir."""
    now = clock.now_ms()
    if approver is None:                                     # onaylayan kimlik cihazın kayıtlı kimliğidir
        dev = registry.device(conn, device_id) if conn is not None else None
        approver = dev["identity"] if dev else "USER"
    return {"schema_version": C.current_version("approval"), "approval_id": new_id("APR"), "approver_identity": approver,
            "auth_method": auth_method, "device_id": device_id, "action_id": subject_id,
            "canonical_payload_hash": binding_hash, "policy_version": table.policy_version, "issued_at": iso(now),
            "expires_at": iso(now + table.approval["approval_ttl_seconds"] * 1000), "single_use": True}


def verify_and_consume(conn: sqlite3.Connection, clock: Clock, table: RuleTable, approval: dict, *, subject_id: str,
                       binding_hash: str, risk: str, require_identity: str | None = None) -> dict:
    """Çağıranın işlemi içinde çalışır: tüketme ile yetkilendirme aynı commit'tedir.
    Sıra: biçim → cihaz → imza → eylem kimliği → payload özeti → süre → politika sürümü → yöntem → tek kullanım."""
    if not conn.in_transaction:
        raise RuntimeError("onay yalnızca yetkilendirme işleminin içinde tüketilir")
    try:
        C.validate("approval", approval)
    except C.ContractError as e:
        raise ApprovalRejected("malformed", str(e)) from e
    dev = registry.device(conn, approval["device_id"])
    if dev is None or dev["revoked_ms"] is not None:
        raise ApprovalRejected("unknown_device", "onay kayıtlı ve geçerli bir cihazdan gelmiyor")
    try:
        pub = serialization.load_pem_public_key(dev["public_key_pem"].encode())
        pub.verify(base64.b64decode(approval["signature"], validate=True), signing_bytes(approval), ec.ECDSA(hashes.SHA256()))
    except (InvalidSignature, ValueError, TypeError) as e:
        raise ApprovalRejected("bad_signature", "imza geçersiz") from e
    if approval["action_id"] != subject_id:
        raise ApprovalRejected("wrong_action", "onay başka bir eylem kimliğine ait")
    if approval["canonical_payload_hash"] != binding_hash:
        raise ApprovalRejected("payload_mismatch", "onaylanan içerik ile yürütülecek içerik aynı değil")
    now, issued, expires = clock.now_ms(), parse_iso(approval["issued_at"]), parse_iso(approval["expires_at"])
    if expires <= now:
        raise ApprovalRejected("expired", "onay süresi dolmuş")
    if approval["policy_version"] != table.policy_version:
        raise ApprovalRejected("policy_changed", "onay eski politika sürümüyle verilmiş")
    if issued > now + CLOCK_SKEW_MS or expires - issued > table.approval["approval_ttl_seconds"] * 1000:
        raise ApprovalRejected("bad_validity", "onay geçerlilik aralığı politika dışı")
    cls = table.approval["classes"][risk]
    if approval["auth_method"] not in cls["auth_methods"]:
        raise ApprovalRejected("auth_method", f"{risk} için {approval['auth_method']} kabul edilmez")
    is_local = dev["kind"] in LOCAL_KINDS
    if (approval["auth_method"] == "LOCAL_REAUTH") != is_local:
        raise ApprovalRejected("auth_method", "onay yöntemi cihaz türüyle uyuşmuyor")
    if approval["approver_identity"] != dev["identity"]:
        raise ApprovalRejected("identity", "onaylayan kimlik cihazın kayıtlı kimliğiyle aynı değil")
    if require_identity is not None and approval["approver_identity"] != require_identity:
        raise ApprovalRejected("identity", f"bu işlem {require_identity} onayı ister (tüzel kişi adına bağlayıcı taahhüt)")
    if cls["user_presence"] and not dev["presence_bound"]:
        raise ApprovalRejected("no_reauth", f"{risk} onayı yeniden kimlik doğrulama ister")
    try:
        conn.execute("INSERT INTO approvals (approval_id, subject_id, record_json, consumed_ms) VALUES (?,?,?,?)",
                     (approval["approval_id"], subject_id, json.dumps(approval, ensure_ascii=False), now))
    except sqlite3.IntegrityError as e:
        raise ApprovalRejected("already_used", "onay daha önce kullanılmış") from e
    return approval
