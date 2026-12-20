"""ADR-139 — model payı Gateway'de de denetlenir; uçuştaki çağrı rezervasyonla sayılır; yalıtılmış deney kullanımı onaylı içe aktarılır.

Kanıt (canlı, 17.11.2026, salt-okuma): Claude payı 2.000.000 iken kayan 24 saat 2.037.935'e çıktı — son çağrı pay dolmadan
alınmış, gerçek kullanımı payı aştırmıştı; MBS-001 deneyinin kullanımının ~%73'ü canlı defterde hiç görünmedi.
"""
import json
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from kernel.gateways import model as M
from kernel.guardian.control import ControlError
from tests.fake_model import provider_record

ROOT = Path(__file__).resolve().parents[1]
FAM_PROV = "claude_fake"


def _setup(env, budget=1000):
    fakes = env.model_setup(provider_record(FAM_PROV))
    env.conn.execute("INSERT INTO meta (key, value) VALUES ('claude_budget', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (json.dumps({"input_tokens_per_day": budget}),))
    env.conn.commit()
    return fakes[FAM_PROV]


def _seed(env, tokens, state="SUCCEEDED", provider=FAM_PROV, reserved=None, age_ms=1000, tid=None):
    """Geçmiş çağrı kaydı (görev tablosuna bağlı)."""
    if tid is None:
        tid, _ = env.running_task(worker=f"seed{env.conn.execute('SELECT COUNT(*) FROM model_calls').fetchone()[0]}")
    n = env.conn.execute("SELECT COUNT(*) FROM model_calls").fetchone()[0]
    t = env.clock.now_ms() - age_ms
    env.conn.execute("INSERT INTO model_calls (call_id, task_id, agent_id, project_id, logical_key, provider_id, purpose, data_class, request_sha256,"
                     " request_json, input_items_json, input_tokens, reserved_input_tokens, state, state_version, created_ms, updated_ms)"
                     " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,1,?,?)",
                     (f"ACT-SEED-{n}", tid, "sample_agent", "PRJ-DEMO", f"s{n}", provider, "test", "PUBLIC", "x", "{}", "[]",
                      tokens, reserved, state, t, t))
    env.conn.commit()


def test_full_share_holds_the_call_without_sending_and_task_resumes_with_the_same_call(env):
    fake = _setup(env)
    _seed(env, 1000)                                                     # pay tam dolu
    tid, tok = env.running_task()
    it = env.item("kamu notu", "PUBLIC")
    v = env.ask(tid, tok, it)
    assert v["state"] == "AUTHORIZED"
    out = env.model.execute(v["call_id"], worker_id="w1", token=tok)
    assert out["state"] == "AUTHORIZED" and "payı doldu" in out["deferred"] and fake.calls == []     # gönderilmedi, düşmedi
    assert env.conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] == "PAUSED"
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='model.quota_hold' AND subject=?", (v["call_id"],)).fetchone()[0] == 1
    env.pulse.sweep()                                                    # durdurma yok: sıraya döner
    assert env.conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] == "READY"
    # Bu görevin planında model adımı yok: pulse payı denetlemeden alır (MBS-001'deki atlama yolu). Gateway yine göndermez.
    got = env.pulse.claim_next("w1")
    assert got and got["task_id"] == tid
    assert env.model.execute(v["call_id"], worker_id="w1", token=got["token"])["deferred"] and fake.calls == []
    env.pulse.sweep()
    env.clock.advance(86_400_000)                                        # kayan pencere boşaldı
    env.model.tick()                                                     # bekleyen AUTHORIZED çağrı süre aşımına düşmez
    got = env.pulse.claim_next("w1")
    assert got and got["task_id"] == tid
    tok2 = got["token"]
    again = env.ask(tid, tok2, it)          # aynı mantıksal anahtar: aynı çağrı, ikinci kayıt yok
    assert again["call_id"] == v["call_id"] and again["state"] == "AUTHORIZED"
    done = env.model.execute(v["call_id"], worker_id="w1", token=tok2)
    assert done["state"] == "SUCCEEDED" and len(fake.calls) == 1
    assert env.conn.execute("SELECT COUNT(*) FROM model_calls WHERE task_id=?", (tid,)).fetchone()[0] == 1
    # 24 saatten uzun bekletilip sonra gönderilen çağrı, oluşturulma anına göre değil gönderim anına göre sayılır (MBS-003A.4 bulgusu)
    real = env.conn.execute("SELECT input_tokens FROM model_calls WHERE call_id=?", (v["call_id"],)).fetchone()[0]
    assert real and M.used_24h(env.conn, env.clock.now_ms()) == real


def test_in_flight_call_is_counted_so_a_concurrent_call_cannot_use_the_same_headroom(env):
    fake = _setup(env, budget=1000)
    for _ in range(4):
        _seed(env, 600, age_ms=90_000_000)                               # 24 saatten eski geçmiş: payı doldurmaz, tahmini besler
    assert M.used_24h(env.conn, env.clock.now_ms()) == 0
    t1, k1 = env.running_task(worker="w1")
    t2, k2 = env.running_task(worker="w2")
    c1 = env.ask(t1, k1, env.item("bir", "PUBLIC"), worker="w1")
    c2 = env.ask(t2, k2, env.item("iki", "PUBLIC"), worker="w2")
    db = env.conn.execute("PRAGMA database_list").fetchone()["file"]
    seen = {}

    def during_first(parts):                                             # birinci çağrı sağlayıcıdayken
        other = sqlite3.connect(db)                                      # ayrı bağlantı: kayıt gerçekten yazılmış mı
        seen["used_other_conn"] = M.used_24h(other, env.clock.now_ms())
        other.close()
        seen["second"] = env.model.execute(c2["call_id"], worker_id="w2", token=k2)
        return "tamam"

    fake.script = [during_first]
    first = env.model.execute(c1["call_id"], worker_id="w1", token=k1)
    assert first["state"] == "SUCCEEDED"
    assert seen["used_other_conn"] >= 600                                # rezervasyon görünür (geçmişin üst çeyreği)
    assert seen["second"]["state"] == "AUTHORIZED" and seen["second"]["deferred"]   # ikinci çağrı aynı boşluğu kullanamadı
    assert len(fake.calls) == 1
    row = env.conn.execute("SELECT input_tokens, reserved_input_tokens FROM model_calls WHERE call_id=?", (c1["call_id"],)).fetchone()
    assert row["input_tokens"] is not None and M.used_24h(env.conn, env.clock.now_ms()) == row["input_tokens"]   # yanıtla gerçek değer sayılır
    assert M.blocked(env.conn, env.clock.now_ms()) is None              # gerçek kullanım düşük kapandı: aile bekletmesi kendiliğinden kalktı


def test_family_hold_lifts_when_budget_is_raised_and_repeat_hold_is_audited_once(env):
    _setup(env, budget=1000)
    for _ in range(4):
        _seed(env, 600, age_ms=90_000_000)
    _seed(env, 500)                                                      # 500 kullanıldı; rezervasyon 600 sığmaz
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("kamu", "PUBLIC"))
    out = env.model.execute(v["call_id"], worker_id="w1", token=tok)
    assert "rezervasyonuna" in out["deferred"] and M.hold_until(env.conn, env.clock.now_ms())
    assert "rezervasyon" in M.blocked(env.conn, env.clock.now_ms())   # pulse da almaz
    env.pulse.sweep()
    got = env.pulse.claim_next("w1")                                      # bu görevin planı aileyi bildirmiyor: alınır, yine tutulur
    env.model.execute(v["call_id"], worker_id="w1", token=got["token"])
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='model.quota_hold' AND subject=?", (v["call_id"],)).fetchone()[0] == 1
    env.conn.execute("UPDATE meta SET value=? WHERE key='claude_budget'", (json.dumps({"input_tokens_per_day": 5000}),))
    env.conn.commit()
    assert M.hold_until(env.conn, env.clock.now_ms()) is None and M.blocked(env.conn, env.clock.now_ms()) is None


def test_reservation_uses_provider_history_not_prompt_bytes(env):
    _setup(env)
    assert M.reservation_tokens(env.conn, FAM_PROV, "kısa") == M.estimate_tokens("kısa")            # geçmiş yok: istem tahmini
    for n in (9_000, 60_000, 90_000, 150_000, 210_000, 300_000):
        _seed(env, n, age_ms=90_000_000)
    assert M.reservation_tokens(env.conn, FAM_PROV, "kısa") == 300_000                              # son 20'nin en büyüğü
    assert M.reservation_tokens(env.conn, "baska_saglayici", "kısa") == M.estimate_tokens("kısa")


def test_failed_call_releases_reservation_unknown_keeps_it_and_old_reservation_ages_out(env):
    _setup(env, budget=10_000_000)
    _seed(env, None, state="FAILED", reserved=500)
    assert M.used_24h(env.conn, env.clock.now_ms()) == 0                 # gönderilemedi: sayılmaz
    _seed(env, None, state="UNKNOWN", reserved=700)
    assert M.used_24h(env.conn, env.clock.now_ms()) == 700               # yanıt kayboldu: gerçekleşmiş sayılır (ADR-098 ile aynı)
    _seed(env, None, state="DISPATCHED", reserved=900, age_ms=90_000_000)
    assert M.used_24h(env.conn, env.clock.now_ms()) == 700               # yanıtsız kalan eski rezervasyon payı kalıcı doldurmaz


def test_lost_response_keeps_reservation_and_counts(env):
    fake = _setup(env, budget=10_000_000)
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("kamu", "PUBLIC"))
    fake.script = ["LOST"]
    out = env.model.execute(v["call_id"], worker_id="w1", token=tok)
    assert out["state"] == "UNKNOWN" and M.used_24h(env.conn, env.clock.now_ms()) >= M.estimate_tokens("kamu")


def test_user_command_passes_a_full_share_but_not_a_real_account_pause(env):
    fake = _setup(env)
    _seed(env, 5000)
    tid, tok = env.running_task(task_id="TASK-YAP-PAY1")
    v = env.ask(tid, tok, env.item("kamu", "PUBLIC"))
    assert env.model.execute(v["call_id"], worker_id="w1", token=tok)["state"] == "SUCCEEDED" and len(fake.calls) == 1
    env.conn.execute("INSERT INTO meta (key, value) VALUES ('model_pause:claude', ?)", (json.dumps({"until_ms": env.clock.now_ms() + 3_600_000}),))
    env.conn.commit()
    t2, k2 = env.running_task(worker="w2", task_id="TASK-YAP-PAY2")
    v2 = env.ask(t2, k2, env.item("kamu2", "PUBLIC"), worker="w2")
    out = env.model.execute(v2["call_id"], worker_id="w2", token=k2)
    assert out["deferred"] == "hesap limiti beklemesi" and len(fake.calls) == 1


def test_non_subscription_provider_is_not_held_by_the_claude_share(env):
    fakes = env.model_setup(provider_record("fake_llm"))
    env.conn.execute("INSERT INTO meta (key, value) VALUES ('claude_budget', ?)", (json.dumps({"input_tokens_per_day": 1}),))
    env.conn.commit()
    _seed(env, 5000)
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("kamu", "PUBLIC"))
    assert env.model.execute(v["call_id"], worker_id="w1", token=tok)["state"] == "SUCCEEDED" and len(fakes["fake_llm"].calls) == 1


def _usage(**over):
    p = {"experiment_id": "MBS-TEST-1", "family": "claude", "input_tokens": 400, "output_tokens": 50, "calls": 3,
         "window_start_ms": 1, "window_end_ms": 2, "summary_sha256": "a" * 64}
    p.update(over)
    return p


def test_imported_experiment_usage_counts_once_and_ages_out(env):
    _setup(env, budget=1000)
    now = env.clock.now_ms()
    env.control("usage.import", _usage(window_start_ms=now - 5000, window_end_ms=now - 1000))
    assert M.used_24h(env.conn, now) == 400 and M.headroom(env.conn, now) == 600
    with pytest.raises(ControlError, match="zaten içe aktarıldı"):
        env.control("usage.import", _usage(window_start_ms=now - 5000, window_end_ms=now - 1000))
    with pytest.raises(ControlError, match="zaten içe aktarıldı"):
        env.control("usage.import", _usage(experiment_id="BASKA", window_start_ms=now - 5000, window_end_ms=now - 1000))   # aynı özet
    with pytest.raises(ControlError, match="tam sayı"):
        env.control("usage.import", _usage(experiment_id="NEG", summary_sha256="b" * 64, input_tokens=-1))
    assert env.conn.execute("SELECT COUNT(*) FROM experiment_usage").fetchone()[0] == 1
    env.clock.advance(86_400_000)
    assert M.used_24h(env.conn, env.clock.now_ms()) == 0


def _exp_home(tmp_path, rows):
    """Deneyin kendi defteri (yalnız model_calls): canlı kopyadan türetilmiş evi de taklit eder."""
    db = tmp_path / "deney.db"
    c = sqlite3.connect(db)
    c.execute("CREATE TABLE model_calls (call_id TEXT, provider_id TEXT, request_sha256 TEXT, input_tokens INTEGER, reserved_input_tokens INTEGER,"
              " output_tokens INTEGER, state TEXT, created_ms INTEGER, updated_ms INTEGER)")
    c.executemany("INSERT INTO model_calls VALUES (?,?,?,?,NULL,?,?,?,?)", rows)
    c.commit()
    c.close()
    return str(db)


def test_concurrent_experiments_reserve_in_the_live_ledger_and_close_on_the_same_row(env, tmp_path):
    from tools import deney_pay
    _setup(env, budget=1000)
    now = env.clock.now_ms()
    env.control("usage.reserve", deney_pay.reserve_payload("DENEY-A", "claude", 600, 3_600_000))
    assert M.headroom(env.conn, now) == 400                               # ayrılan tavan canlı payda hemen görünür
    with pytest.raises(ControlError, match="yetmiyor"):                   # aynı anda başlayan ikinci deney aynı boşluğu kullanamaz
        env.control("usage.reserve", deney_pay.reserve_payload("DENEY-B", "claude", 600, 3_600_000))
    with pytest.raises(ControlError, match="zaten kayıt"):
        env.control("usage.reserve", deney_pay.reserve_payload("DENEY-A", "claude", 100, 3_600_000))
    with pytest.raises(ControlError, match="24 saat"):
        env.control("usage.reserve", deney_pay.reserve_payload("DENEY-C", "claude", 100, 2 * 86_400_000))
    # Deney evi canlı kopyadan türetilmiş: başlangıçtan önceki 900 belirteç kopyalanmış canlı geçmiştir, sayılmaz.
    db = _exp_home(tmp_path, [("ACT-ESKI", "claude_code_cli", "h0", 900, 10, "SUCCEEDED", now - 50_000, now - 50_000),
                              ("ACT-1", "claude_code_cli", "h1", 150, 20, "SUCCEEDED", now + 10, now + 20),
                              ("ACT-2", "claude_code_cli", "h2", 100, 5, "UNKNOWN", now + 30, now + 40)])
    s = deney_pay.summary(db, "DENEY-A", "claude", since_ms=now)
    assert s["input_tokens"] == 250 and s["calls"] == 2
    env.control("usage.import", s)
    row = env.conn.execute("SELECT state, input_tokens, reserved_tokens FROM experiment_usage WHERE experiment_id='DENEY-A'").fetchone()
    assert tuple(row) == ("FINAL", 250, 600)
    assert M.headroom(env.conn, now) == 750                               # rezervasyon + gerçek iki kez sayılmadı
    with pytest.raises(ControlError, match="zaten içe aktarıldı"):        # aynı çağrılar başka deney kimliğiyle
        env.control("usage.import", deney_pay.summary(db, "DENEY-YENI", "claude", since_ms=now))
    with pytest.raises(ControlError, match="zaten içe aktarıldı"):        # kapanmış deneyin ikinci kapanışı
        env.control("usage.import", deney_pay.summary(db, "DENEY-A", "claude", since_ms=now - 60_000))
    env.control("usage.reserve", deney_pay.reserve_payload("DENEY-B", "claude", 600, 3_600_000))   # pay açıldı: şimdi sığar
    env.clock.advance(3_600_000 + 86_400_000 + 1)                         # kapanmayan rezervasyon süresi + 24 saat sonra düşer
    assert M.headroom(env.conn, env.clock.now_ms()) == 1000


def test_experiment_preflight_reads_live_ledger_read_only_and_refuses_over_cap(env, tmp_path):
    _setup(env, budget=1000)
    _seed(env, 700)
    db = env.conn.execute("PRAGMA database_list").fetchone()["file"]
    from tools import deney_pay
    ok = deney_pay.preflight(db, "claude", 200, now_ms=env.clock.now_ms())
    bad = deney_pay.preflight(db, "claude", 400, now_ms=env.clock.now_ms())
    assert ok["ok"] and ok["kalan"] == 300 and not bad["ok"] and "küçük" in bad["neden"]
    old = tmp_path / "eski.db"                                           # göç öncesi canlı defter: rezervasyon sütunu yok
    c = sqlite3.connect(old)
    c.executescript("CREATE TABLE meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);"
                    "CREATE TABLE model_calls (provider_id TEXT, created_ms INTEGER, state TEXT, input_tokens INTEGER);")
    c.execute("INSERT INTO model_calls VALUES ('claude_code_cli', ?, 'SUCCEEDED', 1500000)", (env.clock.now_ms(),))
    c.commit()
    c.close()
    before = old.read_bytes()
    r = subprocess.run([sys.executable, "tools/deney_pay.py", "on-denetim", "--canli", str(old), "--aile", "claude", "--tavan", "600000"],
                       cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 3 and json.loads(r.stdout)["kalan"] < 600000                              # 1M varsayılan pay − 1,5M
    assert old.read_bytes() == before                                                                 # canlıya yazılmadı


def test_worker_parks_on_deferred_call_without_spending_the_second_attempt():
    from workers.mac_local import worker as W
    calls = []

    class Stub(W.Worker):
        def __init__(self):
            pass

        def call(self, method, **p):
            calls.append((method, p.get("logical_key")))
            return {"call_id": "ACT-1", "state": "AUTHORIZED"}

        def call_long(self, method, **p):
            calls.append((method, None))
            return {"call_id": "ACT-1", "state": "AUTHORIZED", "deferred": "MENTIS'in günlük Claude payı doldu"}

    with pytest.raises(W.Parked):
        Stub().model("TASK-X", 1, {"key": "k", "instruction": "i", "as": "a"}, {})
    assert [c for c in calls if c[0] == "model.request"] == [("model.request", "k#1")]               # 'k#2' açılmadı
    assert not any(c[0] == "task.fail" for c in calls)


def test_end_to_end_share_filling_after_claim_holds_in_gateway_and_task_resumes_with_one_call(renv, tmp_path):
    """Ayrı süreçler (mentisd + işçi): görev pay boşken alınır, çalışırken pay dolar. Gateway göndermez, görev düşmez ve deneme
    harcamaz; pay açılınca aynı çağrıyla tamamlanır. MBS-001'deki 'alınmış görev pay denetimini atlar' yolu böyle kapanır."""
    import os
    import time

    from kernel import rhythm
    from tests.proc import wait_until
    env = renv
    env.control("model_provider.register", {"record": provider_record(FAM_PROV)})
    env.grant("PERM-MODEL", resource={"provider": FAM_PROV, "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]},
              actions_allowed=["model_call"])
    env.conn.execute("INSERT INTO meta (key, value) VALUES ('claude_budget', ?)", (json.dumps({"input_tokens_per_day": 1000}),))
    plan = [{"op": "model", "key": "k1", "purpose": "x", "instruction": "İlk taslak.", "items": [], "as": "a", "provider_id": FAM_PROV, "max_output_tokens": 64},
            {"op": "compute", "steps": 4, "step_ms": 700},
            {"op": "model", "key": "k2", "purpose": "x", "instruction": "Taslağı kısalt.", "items": ["$a"], "as": "b", "provider_id": FAM_PROV, "max_output_tokens": 64}]
    env.pulse.create_task(rhythm._core_task("TASK-PAY-E2E", "pay denemesi", "GOAL-CORE-DEMO", plan), agent_id="sample_agent", actor="user")
    env.conn.execute("UPDATE tasks SET state='READY' WHERE task_id='TASK-PAY-E2E'")
    env.conn.commit()
    script, log = tmp_path / "script.json", tmp_path / "log.jsonl"
    script.write_text(json.dumps(["bir", "iki"]))
    penv = {**os.environ, **env.proc_env(), "MENTIS_TEST_MODE": "1", "MENTIS_NO_UI": "1", "MENTIS_TICK_MS": "50",
            "MENTIS_FAKE_MODELS": FAM_PROV, "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_FAKE_MODEL_LOG": str(log), "PYTHONPATH": str(ROOT)}
    p = subprocess.Popen([sys.executable, "-m", "apps.cli.main", "--home", str(env.home), "serve"], env=penv, cwd=ROOT,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    state = lambda: (env.conn.rollback(), env.conn.execute("SELECT state FROM tasks WHERE task_id='TASK-PAY-E2E'").fetchone()[0])[1]  # noqa: E731
    try:
        wait_until(lambda: env.conn.execute("SELECT 1 FROM model_calls WHERE logical_key='k1#1' AND state='SUCCEEDED'").fetchone() is not None, 30, "ilk çağrı yapılmadı")
        _seed(env, 1000, tid="TASK-PAY-E2E")                             # çalışırken pay doldu (başka bir işin kullanımı)
        wait_until(lambda: env.conn.execute("SELECT 1 FROM audit_log WHERE kind='model.quota_hold'").fetchone() is not None, 30, "Gateway tutmadı")
        time.sleep(1.5)
        assert state() in ("PAUSED", "READY") and sum(1 for _ in open(log)) == 1                     # ikinci çağrı gönderilmedi, görev düşmedi
        env.conn.execute("UPDATE meta SET value=? WHERE key='claude_budget'", (json.dumps({"input_tokens_per_day": 10_000}),))
        env.conn.commit()                                                # pay açıldı (testte pencere beklemek yerine)
        wait_until(lambda: state() == "COMPLETED", 60, "görev pay açılınca tamamlanmadı")
    finally:
        p.terminate()
        try:
            p.wait(20)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(5)
        err = p.stderr.read()
        for f in (p.stdout, p.stderr):
            f.close()
    env.conn.rollback()
    calls = env.conn.execute("SELECT logical_key, state FROM model_calls WHERE task_id='TASK-PAY-E2E' AND call_id NOT LIKE 'ACT-SEED-%'").fetchall()
    assert sorted(tuple(c) for c in calls) == [("k1#1", "SUCCEEDED"), ("k2#1", "SUCCEEDED")], (calls, err[-1500:])   # ikinci deneme açılmadı
    assert sum(1 for _ in open(log)) == 2
    k2 = env.conn.execute("SELECT input_items_json FROM model_calls WHERE logical_key='k2#1'").fetchone()[0]
    k1_out = env.conn.execute("SELECT output_item_id FROM model_calls WHERE logical_key='k1#1'").fetchone()[0]
    assert json.loads(k2) == [k1_out]                                    # sürdürülen çağrı önceki adımın çıktısını aynı kimlikle taşıdı


def test_rhythm_cannot_create_a_task_under_the_user_command_prefix(env, monkeypatch):
    """Kullanıcı komutu MENTIS payına takılmaz; bu istisnayı MENTIS'in kendi ritmi kimlik vererek kullanamaz (ADR-139 savunma)."""
    from types import SimpleNamespace

    from kernel import rhythm
    from tests.test_rhythm import rec
    kind, fn = rhythm.GENERATORS["kesif_gunluk"]

    def forged(r, day, core):
        out = fn(r, day, core)
        out[0]["task_id"] = "TASK-YAP-SAHTE"
        return out
    monkeypatch.setitem(rhythm.GENERATORS, "kesif_gunluk", (kind, forged))
    env.control("rhythm.register", {"record": rec()})
    runs = rhythm.tick(SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse))
    assert runs and runs[0]["status"] != "CREATED"
    assert env.conn.execute("SELECT COUNT(*) FROM tasks WHERE task_id LIKE 'TASK-YAP-%'").fetchone()[0] == 0


def test_cross_family_fallback_is_skipped_when_its_share_cannot_fit_its_reservation(env):
    """MBS-004: birincil sağlayıcı (Codex ailesi) ulaşılamaz olunca yedek Claude'a düşülür ancak Claude'da kalan pay, yedeğin
    kendi geçmişinden hesaplanan rezervasyona yetiyorsa. Önceki kod yalnız 'pay tamamen dolu mu' diye bakıyordu."""
    fakes = env.model_setup(provider_record("openai_fake", priority=0), provider_record(FAM_PROV, priority=5))
    env.conn.execute("INSERT INTO meta (key, value) VALUES ('claude_budget', ?)", (json.dumps({"input_tokens_per_day": 1000}),))
    env.conn.commit()
    for _ in range(4):
        _seed(env, 600, age_ms=90_000_000)                              # Claude yedeğinin rezervasyonu 600
    _seed(env, 500)                                                     # Claude payı dolu değil (500/1000) ama 600 sığmaz
    assert M.blocked(env.conn, env.clock.now_ms()) is None
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("kamu", "PUBLIC"))
    fakes["openai_fake"].script = ["DOWN"]
    out = env.model.execute(v["call_id"], worker_id="w1", token=tok)
    assert out["state"] == "FAILED" and fakes[FAM_PROV].calls == []     # yedek payı aşacaktı: gönderilmedi
    env.conn.execute("UPDATE meta SET value=? WHERE key='claude_budget'", (json.dumps({"input_tokens_per_day": 5000}),))
    env.conn.commit()
    t2, k2 = env.running_task(worker="w2")
    v2 = env.ask(t2, k2, env.item("kamu iki", "PUBLIC"), worker="w2")
    fakes["openai_fake"].script = ["DOWN"]
    assert env.model.execute(v2["call_id"], worker_id="w2", token=k2)["state"] == "SUCCEEDED" and len(fakes[FAM_PROV].calls) == 1


def test_process_crash_after_dispatch_keeps_the_reservation_counted_until_it_ages_out(env):
    """Süreç gönderimden sonra ölürse: yeniden başlatmada çağrı UNKNOWN olur, rezervasyonu sayılmaya devam eder (çifte sayım yok),
    24 saat sonra pencereden düşer. Zaman aşımı da aynı yoldan (UNKNOWN) geçer; FAILED ve CANCELLED sayılmaz (gönderilmedi)."""
    _setup(env, budget=10_000_000)
    for _ in range(4):
        _seed(env, 600, age_ms=90_000_000)
    _seed(env, None, state="DISPATCHED", reserved=600)                  # çöken sürecin uçuştaki çağrısı
    assert M.used_24h(env.conn, env.clock.now_ms()) == 600
    (crashed,) = env.conn.execute("SELECT call_id FROM model_calls WHERE state='DISPATCHED'").fetchone()
    assert env.model.recover() == [crashed]
    assert env.conn.execute("SELECT state FROM model_calls WHERE call_id=?", (crashed,)).fetchone()[0] == "UNKNOWN"
    assert M.used_24h(env.conn, env.clock.now_ms()) == 600              # UNKNOWN: bir kez sayılır
    assert env.model.recover() == []                                    # ikinci kurtarma çifte işlem yapmaz
    _seed(env, None, state="CANCELLED", reserved=900)
    assert M.used_24h(env.conn, env.clock.now_ms()) == 600
    env.clock.advance(86_400_001)
    assert M.used_24h(env.conn, env.clock.now_ms()) == 0


def test_fallback_counts_concurrent_in_flight_reservations_and_experiments_together(env):
    """MBS-005 §2: yedeğe düşüş kararı yalnız tamamlanmış çağrılara değil, aynı ailede eşzamanlı uçuştaki (DISPATCHED)
    rezervasyonlara ve deney rezervasyonlarına birlikte bakar. Geçmiş en büyük aşım (127 bin) tavan sayılmaz: karar her
    çağrıda o anki pencereden verilir. Bütçe değiştirilmez; yalnız test kurgusunda iki farklı pay denenir."""
    from tools import deney_pay
    fakes = env.model_setup(provider_record("openai_fake", priority=0), provider_record(FAM_PROV, priority=5))
    env.conn.execute("INSERT INTO meta (key, value) VALUES ('claude_budget', ?)", (json.dumps({"input_tokens_per_day": 1300}),))
    env.conn.commit()
    for _ in range(4):
        _seed(env, 600, age_ms=90_000_000)                              # yedeğin rezervasyonu 600 (pencere dışı geçmiş)
    _seed(env, None, state="DISPATCHED", reserved=300)                  # iki eşzamanlı uçuştaki çağrı
    _seed(env, None, state="DISPATCHED", reserved=300)
    env.control("usage.reserve", deney_pay.reserve_payload("DENEY-ES", "claude", 200, 3_600_000))
    assert M.used_24h(env.conn, env.clock.now_ms(), "claude") == 800   # 300 + 300 + 200, her biri bir kez
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("kamu", "PUBLIC"))
    fakes["openai_fake"].script = ["DOWN"]
    out = env.model.execute(v["call_id"], worker_id="w1", token=tok)
    assert out["state"] == "FAILED" and fakes[FAM_PROV].calls == []     # 800 + 600 > 1300: uçuştakiler hesaba katıldı
    env.conn.execute("UPDATE meta SET value=? WHERE key='claude_budget'", (json.dumps({"input_tokens_per_day": 1400}),))
    env.conn.commit()
    t2, k2 = env.running_task(worker="w2")
    v2 = env.ask(t2, k2, env.item("kamu iki", "PUBLIC"), worker="w2")
    fakes["openai_fake"].script = ["DOWN"]
    assert env.model.execute(v2["call_id"], worker_id="w2", token=k2)["state"] == "SUCCEEDED" and len(fakes[FAM_PROV].calls) == 1
