"""MBS-010 §4: genel öğrenme ailenin payının en çok yarısını kullanır; ticari ve CORE işleri ayrılmış payı korur."""
import json

from kernel.gateways import model as M


def _call(env, task_id, n, provider="claude_code_research"):
    import uuid
    env.conn.execute("INSERT INTO model_calls (call_id, task_id, agent_id, project_id, logical_key, provider_id, model, purpose, data_class, request_sha256, request_json,"
                     " input_items_json, state, state_version, created_ms, updated_ms, input_tokens, dispatched_ms) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (f"C-{uuid.uuid4().hex[:8]}", task_id, "a", "p", uuid.uuid4().hex, provider, "m", "x", "PUBLIC", "s", json.dumps({}), "[]", "SUCCEEDED", 1,
                      env.clock.now_ms(), env.clock.now_ms(), n, env.clock.now_ms()))
    env.conn.commit()


def test_learning_is_held_at_half_the_share_while_commercial_and_core_work_continue(env):
    env.conn.execute("PRAGMA foreign_keys=OFF")                                            # yalnız pay hesabı sınanır; görev kayıtları gerekmez
    env.conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('claude_budget', ?)", (json.dumps({"input_tokens_per_day": 1000}),))
    env.conn.commit()
    now = env.clock.now_ms()
    _call(env, "TASK-OGRENME-S-1", 499)
    assert M.blocked(env.conn, now, "claude", task_id="TASK-OGRENME-S-2") is None
    _call(env, "TASK-OGRENME-S-1", 1)
    assert "öğrenme payı" in M.blocked(env.conn, now, "claude", task_id="TASK-OGRENME-S-2")
    assert M.blocked(env.conn, now, "claude", task_id="TASK-OTONOMI-KRR-X") is None          # ticari iş sürer
    assert M.blocked(env.conn, now, "claude", task_id="TASK-OZ-20261119") is None            # CORE öz değerlendirme sürer
    assert M.blocked(env.conn, now, "openai", task_id="TASK-OGRENME-S-2") is None            # Codex ailesinin öğrenme payı ayrı
    env.clock.advance(86_400_001)
    assert M.blocked(env.conn, env.clock.now_ms(), "claude", task_id="TASK-OGRENME-S-2") is None   # pencere boşalınca öğrenme sürer
