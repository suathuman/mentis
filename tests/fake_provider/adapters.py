"""Sahte sağlayıcı araçları: bağdaştırıcılar ve manifestler (yalnızca test kipinde yüklenir)."""
from __future__ import annotations

import os

from kernel.capability_factory.tools import BASE_PARAMS, Adapter, ResultUnknown, ToolResult
from kernel.rpc import Client, RpcError
from tests.fake_provider.server import sock_for


def _client() -> Client:
    return Client(sock_for(os.environ["MENTIS_FAKE_PROVIDER_DIR"]), timeout=float(os.environ.get("MENTIS_FAKE_TIMEOUT", "1.5")))


class Fake(Adapter):
    keyed = False
    param_schema = {"type": "object", "additionalProperties": False, "required": ["target", "target_type"],
                    "properties": {**BASE_PARAMS, "body": {"type": "string"}, "recipients": {"type": "array", "items": {"type": "string"}},
                                   "amount_rappen": {"type": "integer"}, "entity_binding": {"type": "boolean"},
                                   "channel": {"type": "string"}, "purpose": {"type": "string"}, "country": {"type": "string"}}}

    def execute(self, ctx, payload, *, action_id, idempotency_key):
        c = _client()
        try:
            r = c.call("send", tool=self.tool_id, action_id=action_id, target=payload.get("target"), payload=payload,
                       provider_key=idempotency_key if self.keyed else None)
        except RpcError as e:
            raise ResultUnknown(str(e)) from e
        finally:
            c.close()
        return ToolResult("SUCCEEDED" if r["status"] == "ok" else "FAILED", r)

    def reconcile(self, ctx, payload, *, action_id, idempotency_key):
        c = _client()
        try:
            r = c.call("query", action_id=action_id)
        except RpcError as e:
            raise ResultUnknown(str(e)) from e
        finally:
            c.close()
        return "SUCCEEDED" if r["found"] else "NOT_EXECUTED"


class FakeLookup(Fake):
    param_schema = {"type": "object", "additionalProperties": False, "required": ["target", "target_type"],
                    "properties": {**BASE_PARAMS, "query": {"type": "string"}, "write_target": {"type": "string"}}}


def _mk(cls, tool_id, keyed=False):
    a = cls()
    a.tool_id, a.keyed = tool_id, keyed
    return a


ADAPTERS = [_mk(Fake, "fake.send"), _mk(Fake, "fake.send_keyed", True), _mk(Fake, "fake.pay"), _mk(Fake, "fake.note", True),
            _mk(FakeLookup, "fake.lookup"), _mk(Fake, "fake.pending_cost"), _mk(Fake, "fake.control"), _mk(Fake, "fake.shred")]


def manifest(tool_id: str, **over) -> dict:
    base = {"schema_version": 2, "tool_id": tool_id, "version": 1, "owner": "tests/fake_provider", "provider": "fake_provider",
            "permission_action": "send_message", "effect_class": "EXTERNAL_COMMUNICATION", "external": True,
            "reversibility": "NON_REVERSIBLE", "max_data_class": "CONFIDENTIAL", "target_types": ["contact"],
            "cost_model": {"unit": "per_call", "estimate_chf": 0}, "idempotency_support": "NONE",
            "reconcile_method": "query_by_action_id", "default_risk_floor": "R3"}
    base.update(over)
    return base


MANIFESTS = [
    manifest("fake.send"),
    manifest("fake.send_keyed", idempotency_support="PROVIDER_KEY"),
    manifest("fake.pay", permission_action="transfer_money", effect_class="FINANCIAL", target_types=["payee"], default_risk_floor="R2"),
    manifest("fake.note", permission_action="write_note", effect_class="INTERNAL_WRITE", external=False, reversibility="REVERSIBLE",
             target_types=["note"], idempotency_support="PROVIDER_KEY", default_risk_floor="R1"),
    manifest("fake.lookup", permission_action="read", effect_class="READ", reversibility="REVERSIBLE", target_types=["company"],
             idempotency_support="NATURAL", default_risk_floor="R1"),
    manifest("fake.pending_cost", cost_model={"unit": "per_call", "estimate_chf": "PENDING_PROVIDER_CHECK"}),
    manifest("fake.shred", permission_action="write_note", effect_class="DESTRUCTIVE", external=False, target_types=["note"],
             default_risk_floor="R1"),          # geri alınamaz + sağlayıcı anahtarı yok, ama iç etkili ve düşük riskli
    manifest("fake.control", permission_action="change_permissions", effect_class="PERMISSION_CHANGE", external=False,
             reversibility="REVERSIBLE", target_types=["guardian"], default_risk_floor="R1"),
]
