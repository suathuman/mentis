"""Örnek aday yetenek: bir metni tersine çeviren iç araç. --selftest: kendi sınaması (ağ ve ev dizini gerektirmez)."""
import sys

from kernel.capability_factory.tools import BASE_PARAMS, Adapter, ToolResult


class Reverse(Adapter):
    tool_id = "text.reverse"
    param_schema = {"type": "object", "additionalProperties": False, "required": ["target", "target_type", "text"],
                    "properties": {**BASE_PARAMS, "text": {"type": "string"}}}

    def execute(self, ctx, payload, *, action_id, idempotency_key):
        return ToolResult("SUCCEEDED", {"reversed": payload["text"][::-1]})

    def reconcile(self, ctx, payload, *, action_id, idempotency_key):
        return "NOT_EXECUTED"


ADAPTER = Reverse()

if __name__ == "__main__" and "--selftest" in sys.argv:
    assert ADAPTER.execute(None, {"text": "abc"}, action_id="a", idempotency_key="k").receipt == {"reversed": "cba"}
    print("selftest ok")
