"""Harcama sınıfları (ADR-120): nakit, abonelik payı ve işlenmemiş çağrı ayrı gösterilir; defter ve toplam değişmez."""
from domains.ventures import portfolio


def test_spend_is_split_into_cash_subscription_and_unprocessed_without_changing_the_total(env):
    from kernel import rhythm
    env.pulse.create_task(rhythm._core_task("TASK-SAYIM", "deneme", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10}]), agent_id="sample_agent", actor="user")
    cols = [x[1] for x in env.conn.execute("PRAGMA table_info(model_calls)")]
    rows = [("claude_code_research", "SUCCEEDED", 700), ("claude_code_research", "UNKNOWN", 300), ("openai_codex_cli", "SUCCEEDED", 0), ("typesafe_jev", "SUCCEEDED", 25), ("typesafe_jev", "FAILED", None)]
    for i, (prov, state, cost) in enumerate(rows):
        vals = {"call_id": f"ACT-F{i}", "task_id": "TASK-SAYIM", "state": state, "created_ms": env.clock.now_ms(), "updated_ms": 1, "agent_id": "sample_agent", "project_id": "PRJ-DEMO", "logical_key": f"f#{i}",
                "purpose": "x", "data_class": "PUBLIC", "request_sha256": "x", "request_json": "{}", "est_cost_rappen": 0, "input_items_json": "[]", "state_version": 1, "last_reason": "", "permission_id": "PERM-X",
                "provider_id": prov, "actual_cost_rappen": cost}
        env.conn.execute(f"INSERT INTO model_calls ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
    env.conn.commit()
    s = portfolio.spend_classes(env.conn)
    assert (s["cash"], s["subscription"], s["unprocessed"]) == (0.25, 7.0, 3.0)
    o = portfolio.overview(env.conn, env.clock.now_ms())
    assert round(s["cash"] + s["subscription"] + s["unprocessed"], 2) == o["spend_chf"]["total"]      # toplam ve tavan hesabı değişmedi
    assert "kullanıcı kararı" in s["note"]
