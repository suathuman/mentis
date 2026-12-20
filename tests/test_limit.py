"""Hesap kullanım limiti (ADR-098): limit hatası 'gönderilmedi' sayılır (maliyet yok), Claude'a giden işler limit açılana kadar bekler, başka sağlayıcının işi sürer."""
import datetime
import json
from types import SimpleNamespace

import pytest

from kernel import retry
from kernel.gateways import claude_cli
from kernel.gateways import model as M


def test_limit_message_is_recognised_and_reset_time_parsed():
    msg = "You've hit your 5-hour limit · resets 7:10pm (Europe/Zurich)"
    assert claude_cli.LIMIT.search(msg) and not claude_cli.LIMIT.search("model overloaded, try again")
    now = datetime.datetime(2026, 11, 12, 17, 5)
    t = datetime.datetime.fromtimestamp(claude_cli.reset_ms(msg, now) / 1000)
    assert (t.day, t.hour, t.minute) == (12, 19, 11)
    late = datetime.datetime.fromtimestamp(claude_cli.reset_ms("resets 1am", datetime.datetime(2026, 11, 12, 23, 0)) / 1000)
    assert (late.day, late.hour) == (13, 1) and claude_cli.reset_ms("no time here") is None


def test_adapter_raises_quota_exhausted_instead_of_a_lost_response(monkeypatch):
    out = json.dumps({"is_error": True, "result": "You've hit your 5-hour limit · resets 7:10pm (Europe/Zurich)"})
    monkeypatch.setattr(claude_cli.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1, stdout=out, stderr=""))
    with pytest.raises(M.QuotaExhausted) as e:
        claude_cli.ClaudeCli(binary="/bin/echo").complete({}, {"model_id": "claude-sonnet-5-5"}, [{"role": "instruction", "text": "x"}], 100)
    assert e.value.until_ms and isinstance(e.value, M.ProviderDown)                                # 'gönderilmedi': maliyet yazılmaz


def test_claude_tasks_wait_while_paused_and_other_providers_run(env):
    from kernel import rhythm
    def task(tid, provider):
        return rhythm._core_task(tid, "deneme", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10},
                                                                   {"op": "model", "key": "k", "purpose": "x", "instruction": "y", "items": [], "as": "a", **({"provider_id": provider} if provider else {})}])
    env.pulse.create_task(task("TASK-BEKLE-CLAUDE", None), agent_id="sample_agent", actor="user")
    env.pulse.create_task(task("TASK-BEKLE-JEV", "typesafe_jev"), agent_id="sample_agent", actor="user")
    env.conn.execute("UPDATE tasks SET state='READY'")
    env.conn.execute("INSERT INTO meta (key, value) VALUES (?,?)", (M.PAUSE_KEY, json.dumps({"until_ms": env.clock.now_ms() + 3_600_000})))
    env.conn.commit()
    assert M.paused_until(env.conn, env.clock.now_ms())
    got = env.pulse.claim_next("w1")
    assert got and got["task_id"] == "TASK-BEKLE-JEV" and env.pulse.claim_next("w1") is None       # Claude işi bekler, düşmez
    env.clock.advance(3_700_000)
    assert M.paused_until(env.conn, env.clock.now_ms()) is None and env.pulse.claim_next("w1")["task_id"] == "TASK-BEKLE-CLAUDE"


def test_retry_ids_allow_three_attempts(env):
    assert retry.ids("TASK-X") == ["TASK-X", "TASK-X-R1", "TASK-X-R2"] and retry.next_tid(env.conn, "TASK-X") == "TASK-X" and not retry.exhausted(env.conn, "TASK-X")


def test_sub_rappen_costs_accumulate_instead_of_rounding_every_call_up(env):
    """ADR-100: tanesi 0,004 rappen tutan 1.000 karar çağrısı 1.000 rappen değil 4 rappen yazılır; toplam en çok 1 rappen eksik kalır."""
    booked = sum(M.carry_rappen(env.conn, "typesafe_jev", 0.004) for _ in range(1000))
    assert booked in (3, 4) and M.carry_rappen(env.conn, "baska", 0.6) == 0 and M.carry_rappen(env.conn, "baska", 0.6) == 1
    assert abs(float(env.conn.execute("SELECT value FROM meta WHERE key='cost_carry:baska'").fetchone()[0]) - 0.2) < 1e-6


def test_quota_failures_do_not_consume_attempts(env):
    """ADR-103: limiti ilk fark eden görev düşer; bu, işin kusuru değildir ve deneme hakkından sayılmaz."""
    from kernel import rhythm
    for tid in ("TASK-Q", "TASK-Q-R1", "TASK-Q-R2"):
        env.pulse.create_task(rhythm._core_task(tid, "deneme", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10}]), agent_id="sample_agent", actor="user")
    env.conn.execute("UPDATE tasks SET state='FAILED'")
    env.conn.commit()
    assert retry.next_tid(env.conn, "TASK-Q") is None                                            # üç olağan düşüş: hak bitti
    cols = [x[1] for x in env.conn.execute("PRAGMA table_info(model_calls)")]
    vals = {"call_id": "ACT-Q", "task_id": "TASK-Q-R2", "state": "FAILED", "created_ms": 1, "updated_ms": 1, "agent_id": "sample_agent", "project_id": "PRJ-DEMO", "logical_key": "o#1", "purpose": "x",
            "data_class": "PUBLIC", "request_sha256": "x", "request_json": "{}", "est_cost_rappen": 0, "input_items_json": "[]", "state_version": 1,
            "last_reason": "izinli sağlayıcıların hiçbirine ulaşılamadı: claude ulaşılamıyor: You've hit your 5-hour limit"}
    env.conn.execute(f"INSERT INTO model_calls ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
    env.conn.commit()
    assert retry.next_tid(env.conn, "TASK-Q") == "TASK-Q-R3"                                     # limit yüzünden düşen deneme sayılmadı


def test_daily_call_limit_counts_calls_that_were_made_not_ones_the_provider_never_processed(env):
    """ADR-111 (13.11.2026): 400 çağrılık sınırın 212'sini hiç işlenmemiş çağrılar doldurmuş, öğrenme 15 saat duracaktı."""
    from kernel import rhythm
    from kernel.guardian import registry
    env.pulse.create_task(rhythm._core_task("TASK-SAYIM", "deneme", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10}]), agent_id="sample_agent", actor="user")
    cols = [x[1] for x in env.conn.execute("PRAGMA table_info(model_calls)")]
    rows = [("SUCCEEDED", "yanıt alındı"), ("DISPATCHED", "gönderildi"), ("UNKNOWN", "yeniden başlatma: yanıt kaydı yok"),
            ("UNKNOWN", "yanıt alınamadı: RuntimeError: claude hata döndürdü: You've hit your 5-hour limit · resets 7:10pm"),
            ("UNKNOWN", "yanıt alınamadı: OSError: [Errno 28] No space left on device: '/var/x'"), ("FAILED", "izinli sağlayıcıların hiçbirine ulaşılamadı")]
    for i, (state, reason) in enumerate(rows):
        vals = {"call_id": f"ACT-S{i}", "task_id": "TASK-SAYIM", "state": state, "created_ms": env.clock.now_ms(), "updated_ms": 1, "agent_id": "sample_agent", "project_id": "PRJ-DEMO", "logical_key": f"o#{i}",
                "purpose": "x", "data_class": "PUBLIC", "request_sha256": "x", "request_json": "{}", "est_cost_rappen": 0, "input_items_json": "[]", "state_version": 1, "last_reason": reason, "permission_id": "PERM-SAYIM"}
        env.conn.execute(f"INSERT INTO model_calls ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
    env.conn.commit()
    assert registry.permission_usage(env.conn, env.clock.now_ms())["PERM-SAYIM"]["calls_today"] == 3      # başarılı, gönderilmiş ve belirsiz olan sayılır; işlenmediği kesin üçü sayılmaz


def test_daily_claude_budget_is_enforced_at_claim_time_and_generation_stops_when_backlogged(env):
    """ADR-116 (13.11.2026): haftalık limit doldu; 233 bekleyen görev açılan kotayı yeniden tüketecekti. Pay dolunca Claude işi alınmaz; karar modeli işi sürer."""
    from types import SimpleNamespace as NS

    from kernel import rhythm

    def task(tid, provider):
        return rhythm._core_task(tid, "deneme", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10},
                                                                   {"op": "model", "key": "k", "purpose": "x", "instruction": "y", "items": [], "as": "a", **({"provider_id": provider} if provider else {})}])
    for i in range(20):
        env.pulse.create_task(task(f"TASK-PAY-C{i:02d}", None), agent_id="sample_agent", actor="user")
    env.pulse.create_task(task("TASK-PAY-JEV", "typesafe_jev"), agent_id="sample_agent", actor="user")
    env.conn.execute("UPDATE tasks SET state='READY'")
    env.conn.execute("INSERT INTO meta (key, value) VALUES (?,?)", (M.BUDGET_KEY, json.dumps({"input_tokens_per_day": 100_000})))
    cols = [x[1] for x in env.conn.execute("PRAGMA table_info(model_calls)")]

    def used(i, tokens):
        vals = {"call_id": f"ACT-U{i}", "task_id": "TASK-PAY-C00", "state": "SUCCEEDED", "created_ms": env.clock.now_ms(), "updated_ms": 1, "agent_id": "sample_agent", "project_id": "PRJ-DEMO",
                "logical_key": f"u#{i}", "purpose": "x", "data_class": "PUBLIC", "request_sha256": "x", "request_json": "{}", "est_cost_rappen": 0, "input_items_json": "[]", "state_version": 1,
                "provider_id": "claude_code_research", "input_tokens": tokens}
        env.conn.execute(f"INSERT INTO model_calls ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
    used(0, 60_000)
    env.conn.commit()
    assert M.claude_blocked(env.conn, env.clock.now_ms()) is None and env.pulse.claim_next("w")["task_id"] == "TASK-PAY-C00"
    used(1, 50_000)
    env.conn.commit()
    assert M.claude_blocked(env.conn, env.clock.now_ms()) == "MENTIS'in günlük Claude payı doldu"
    claimed = []
    while (c := env.pulse.claim_next("w")) is not None:
        claimed.append(c["task_id"])
    assert claimed == ["TASK-PAY-JEV"]                                                           # pay dolu: 19 Claude işi bekler, karar modeli işi alınır
    assert env.conn.execute("SELECT COUNT(*) FROM tasks WHERE state='READY'").fetchone()[0] == 19     # beklerler, düşmezler
    core = NS(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)
    assert rhythm._claude_backlog(core) >= rhythm.CLAUDE_BACKLOG_MAX
    env.clock.advance(86_400_000 + 1000)
    assert M.claude_blocked(env.conn, env.clock.now_ms()) is None and env.pulse.claim_next("w")["task_id"].startswith("TASK-PAY-C")     # 24 saat sonra pay yenilenir


def test_claim_order_puts_thinking_and_syntheses_before_bulk_learning(env):
    from kernel import rhythm
    for tid in ("TASK-OGRENME-ARA-01", "TASK-CALISMA-AAAAAA-0-001", "TASK-CALISMA-AAAAAA-2-000", "TASK-OZ-20261113T0600"):
        env.pulse.create_task(rhythm._core_task(tid, "deneme", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10}]), agent_id="sample_agent", actor="user")
    env.conn.execute("UPDATE tasks SET state='READY'")
    env.conn.commit()
    got = [env.pulse.claim_next(f"w{i}")["task_id"] for i in range(4)]
    assert got == ["TASK-CALISMA-AAAAAA-2-000", "TASK-OZ-20261113T0600", "TASK-CALISMA-AAAAAA-0-001", "TASK-OGRENME-ARA-01"]


def test_user_commands_skip_mentis_daily_share_but_not_a_real_account_pause(env):
    from kernel import rhythm
    def task(tid):
        return rhythm._core_task(tid, "deneme", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10},
                                                                   {"op": "model", "key": "k", "purpose": "x", "instruction": "y", "items": [], "as": "a"}])
    env.pulse.create_task(task("TASK-OGRENME-ARKA"), agent_id="sample_agent", actor="user")
    env.pulse.create_task(task("TASK-YAP-1-ISLEM"), agent_id="sample_agent", actor="user")
    env.conn.execute("UPDATE tasks SET state='READY'")
    env.conn.execute("INSERT OR REPLACE INTO meta (key, value) VALUES ('claude_budget', ?)", (json.dumps({"input_tokens_per_day": 0}),))
    env.conn.execute("INSERT INTO meta (key, value) VALUES (?,?)", (M.PAUSE_KEY, json.dumps({"until_ms": env.clock.now_ms() + 3_600_000})))
    env.conn.commit()
    assert env.pulse.claim_next("w1") is None                        # gerçek hesap limiti: kullanıcı komutu da bekler
    env.clock.advance(3_700_000)
    got = env.pulse.claim_next("w1")
    assert got and got["task_id"] == "TASK-YAP-1-ISLEM"               # MENTIS'in payı dolu ama kullanıcının komutu alınır
    assert env.pulse.claim_next("w1") is None                        # arka plan işi payın dolmasını bekler
