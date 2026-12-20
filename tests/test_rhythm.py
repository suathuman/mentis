"""Ritimler (ADR-074): sistem zamanı gelen işi kendisi başlatır — yalnızca kullanıcının kaydettiği ritimle, hedefe bağlı, tavanlı, bir dönem bir kez."""
import json
import os
import signal
import subprocess
import sys
import time
from types import SimpleNamespace

import pytest

from kernel import rhythm
from kernel.guardian import stop
from kernel.guardian.control import ControlError
from tests.proc import ROOT, wait_until

DAY = 86_400_000


def rec(rid="RTM-KESIF-TEST", gen="kesif_gunluk", **over):
    r = {"rhythm_id": rid, "version": 1, "goal_id": "GOAL-VENTURES-KESIF", "domain": "VENTURES", "purpose": "Test: kayıtlı kaynaklardan günlük okuma yapılır.",
         "cadence": {"every": "daily", "not_before_hour": 0}, "generator": gen, "max_cost_rappen_per_run": 0, "enabled": True}
    r.update(over)
    return r


def core_of(env):
    return SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)


@pytest.mark.parametrize("bad", [
    rec(generator="shell"), rec(purpose="kısa"), rec(max_cost_rappen_per_run=501), rec(max_cost_rappen_per_run=-1), rec(rhythm_id="kotu"),
    rec(cadence={"every": "hourly"}), rec(cadence={"every": "weekly"}), rec(cadence={"every": "daily", "weekday": 1}), rec(komut="rm -rf"), rec(after="x")])
def test_invalid_rhythm_records_are_rejected(bad):
    with pytest.raises(rhythm.RhythmError):
        rhythm.validate(bad)


def test_rhythm_is_registered_only_by_signed_control_change_and_needs_a_matching_goal(env):
    env.control("rhythm.register", {"record": rec()})
    for bad, msg in ((rec(), "sürümü artmalı"), (rec("RTM-YOK-HEDEF", goal_id="GOAL-YOK"), "hedefe bağlı"), (rec("RTM-YANLIS-ALAN", domain="CORE"), "hedefe bağlı")):
        with pytest.raises(ControlError, match=msg):
            env.control("rhythm.register", {"record": bad})
    assert [r["record"]["rhythm_id"] for r in rhythm.listing(env.conn)] == ["RTM-KESIF-TEST"]
    assert env.conn.execute("SELECT COUNT(*) FROM control_changes WHERE kind='rhythm.register' AND state='APPLIED'").fetchone()[0] == 1


def test_due_rhythm_starts_its_tasks_once_per_period_and_dependent_waits(env):
    env.control("rhythm.register", {"record": rec()})
    env.control("rhythm.register", {"record": rec("RTM-PUAN-TEST", "puanlama", after="RTM-KESIF-TEST")})
    core = core_of(env)
    runs = rhythm.tick(core)
    assert [(r["rhythm_id"], r["status"]) for r in runs] == [("RTM-KESIF-TEST", "CREATED")]            # puanlama keşfi bekler
    ids = json.loads(runs[0]["task_ids_json"])
    assert len(ids) == 3 and all(i.startswith("TASK-GUNLUK-") for i in ids)
    rows = env.conn.execute("SELECT task_id, goal_id, json_extract(record_json,'$.owner_domain') d FROM tasks").fetchall()
    assert len(rows) == 3 and all(r["goal_id"] == "GOAL-VENTURES-KESIF" and r["d"] == "VENTURES" for r in rows)        # ritmin hedefi ve alanı
    assert rhythm.tick(core) == [] and env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 3    # aynı dönem ikinci kez başlamaz
    env.conn.execute("UPDATE tasks SET state='COMPLETED'")                                                  # keşif bitti (durum doğrudan yazıldı: yalnızca sıra sınanıyor)
    env.conn.commit()
    done = rhythm.tick(core)
    assert [(r["rhythm_id"], r["status"]) for r in done] == [("RTM-PUAN-TEST", "DONE")] and "fırsat adayı" in done[0]["summary"]
    env.clock.advance(DAY)
    assert [r["rhythm_id"] for r in rhythm.tick(core)] == ["RTM-KESIF-TEST"] and env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 6   # ertesi gün yeni dönem
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='rhythm.run'").fetchone()[0] == 3


def test_global_stop_budget_cap_disabled_and_failures_do_not_start_work(env):
    core = core_of(env)
    env.control("rhythm.register", {"record": rec()})
    stop.stop(env.conn, env.clock, "GLOBAL", actor="user", reason="test")
    assert rhythm.tick(core) == [] and env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0          # durdurma varken ritim iş başlatmaz
    stop.resume(env.conn, env.clock, "GLOBAL", actor="user")
    env.control("rhythm.register", {"record": rec(version=2, enabled=False)})
    assert rhythm.tick(core) == []                                                                               # kapalı ritim
    env.control("rhythm.register", {"record": rec("RTM-PAHALI", max_cost_rappen_per_run=500)})
    env.control("budget.set_limit", {"path": "system", "limit_rappen": 100})
    r = rhythm.tick(core)
    assert [(x["rhythm_id"], x["status"]) for x in r] == [("RTM-PAHALI", "SKIPPED")] and "bütçe yetersiz" in r[0]["summary"]
    assert env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0
    # hedefi sonradan duraklatılan ritim: görev hedef kuralından geçemez, koşu FAILED yazılır ve aynı dönem yeniden denenmez
    env.control("rhythm.register", {"record": rec("RTM-DURAN", goal_id="GOAL-VENTURES-KESIF")})
    g = json.loads(env.conn.execute("SELECT record_json FROM goals WHERE goal_id='GOAL-VENTURES-KESIF'").fetchone()[0])
    env.control("goal.register", {"record": g | {"version": g["version"] + 1, "status": "PAUSED"}})
    r = rhythm.tick(core)
    assert [(x["rhythm_id"], x["status"]) for x in r] == [("RTM-DURAN", "FAILED")] and "etkin değil" in r[0]["summary"]
    assert rhythm.tick(core) == [] and env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_weekly_period_and_hour_gate():
    r = rec(cadence={"every": "weekly", "weekday": 2, "not_before_hour": 0})
    mon = int(time.mktime((2026, 11, 9, 12, 0, 0, 0, 0, -1))) * 1000                       # pazartesi
    assert rhythm.period_key(r, mon) is None and rhythm.period_key(r, mon + 2 * DAY)[0] == "2026-W46" and rhythm.period_key(r, mon + 5 * DAY)[0] == "2026-W46"
    assert rhythm.period_key(rec(cadence={"every": "daily", "not_before_hour": 13}), mon) is None
    assert rhythm.period_key(rec(cadence={"every": "daily", "not_before_hour": 12}), mon)[0] == "2026-11-09"


def test_serve_runs_rhythm_by_itself_and_restarts_a_dead_worker(renv):
    """Sürekli çalışan çekirdek: kimse komut vermeden ritmi yürütür; işçi ölürse yenisini başlatır; SIGTERM ile ikisi de kapanır."""
    env = renv
    env.control("rhythm.register", {"record": rec("RTM-PUAN-TEK", "puanlama")})
    env.conn.commit()
    penv = {**os.environ, **env.proc_env(), "MENTIS_TEST_MODE": "1", "MENTIS_NO_UI": "1", "MENTIS_RHYTHM_CHECK_MS": "200", "MENTIS_TICK_MS": "50", "PYTHONPATH": str(ROOT)}
    p = subprocess.Popen([sys.executable, "-m", "apps.cli.main", "--home", str(env.home), "serve"], env=penv, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def workers():
        out = subprocess.run(["pgrep", "-f", f"workers.mac_local.worker --home {env.home}"], capture_output=True, text=True).stdout.split()
        return [int(x) for x in out]
    try:
        wait_until(lambda: env.conn.execute("SELECT status FROM rhythm_runs WHERE rhythm_id='RTM-PUAN-TEK'").fetchone() is not None, 30, "ritim kendiliğinden koşmadı")
        assert env.conn.execute("SELECT status FROM rhythm_runs").fetchone()[0] == "DONE"
        wait_until(lambda: len(workers()) >= 1, 30, "işçi başlamadı")
        first = workers()
        for w in first:
            os.kill(w, signal.SIGKILL)
        wait_until(lambda: workers() and not set(workers()) & set(first), 40, "ölen işçi yeniden başlatılmadı")
    finally:
        p.send_signal(signal.SIGTERM)
        try:
            p.wait(20)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(5)
        for f in (p.stdout, p.stderr):
            f.close()
    wait_until(lambda: not workers(), 15, "çekirdek kapanınca işçi yetim kaldı")


def test_interval_rhythm_runs_every_bucket_with_period_specific_task_ids(env):
    """ADR-085: sürekli döngü. Aralıklı ritim gün içinde her dilimde bir kez koşar; görev kimlikleri dilime özgüdür."""
    for bad in ({"every": "interval", "minutes": 5}, {"every": "interval", "minutes": 60, "weekday": 1}, {"every": "interval"}):
        with pytest.raises(rhythm.RhythmError):
            rhythm.validate(rec(cadence=bad))
    r = rec("RTM-OZ-ARALIK", "oz_degerlendirme", goal_id="GOAL-CORE-DEMO", domain="CORE", cadence={"every": "interval", "minutes": 60}, max_cost_rappen_per_run=60)
    env.control("rhythm.register", {"record": r})
    core = core_of(env)
    a = rhythm.tick(core)
    assert rhythm.tick(core) == [] and len(a) == 1                                  # aynı dilimde ikinci kez koşmaz
    env.clock.advance(61 * 60_000)
    b = rhythm.tick(core)
    ids = json.loads(a[0]["task_ids_json"]) + json.loads(b[0]["task_ids_json"])
    assert len(set(ids)) == 2 and all(i.startswith("TASK-OZ-") and "T" in i[8:] for i in ids) and a[0]["period_key"] != b[0]["period_key"]


def test_listing_shows_the_real_outcome_of_task_creating_runs(env):
    """MENTIS'in kendi sorusu (12.11.2026): 'ritimler CREATED'da takılıyor'. Kayıt CREATED kalır; gösterilen durum görevlerin sonucudur."""
    env.control("rhythm.register", {"record": rec()})
    core = core_of(env)
    rhythm.tick(core)
    assert rhythm.listing(env.conn)[0]["last"]["status"] == "RUNNING"
    env.conn.execute("UPDATE tasks SET state='COMPLETED'")
    env.conn.commit()
    last = rhythm.listing(env.conn)[0]["last"]
    assert last["status"] == "DONE" and "3 tamamlandı" in last["summary"]
    env.conn.execute("UPDATE tasks SET state='FAILED' WHERE task_id LIKE '%HN%'")
    env.conn.commit()
    assert rhythm.listing(env.conn)[0]["last"]["status"] == "FAILED"


def test_failed_period_is_retried_once_after_an_hour_only_for_failed_tasks(env):
    """ADR-091: başarısız dönem bir kez, bir saat sonra, yalnız başarısız görevler için yeniden denenir; bağlı ritim yeniden denemeyi izler."""
    env.control("rhythm.register", {"record": rec()})
    env.control("rhythm.register", {"record": rec("RTM-PUAN-TEST", "puanlama", after="RTM-KESIF-TEST")})
    core = core_of(env)
    first = json.loads(rhythm.tick(core)[0]["task_ids_json"])
    env.conn.execute("UPDATE tasks SET state='COMPLETED'")
    env.conn.execute("UPDATE tasks SET state='FAILED' WHERE task_id LIKE '%HN%'")
    env.conn.commit()
    assert [r["rhythm_id"] for r in rhythm.tick(core)] == ["RTM-PUAN-TEST"]                     # bağlı ritim olağan koşusunu yapar; yeniden deneme henüz yok
    assert rhythm.tick(core) == []
    env.clock.advance(61 * 60_000)
    again = rhythm.tick(core)
    assert [(r["rhythm_id"], r["period_key"][-3:]) for r in again] == [("RTM-KESIF-TEST", "#r1")]
    ids = json.loads(again[0]["task_ids_json"])
    assert ids == [next(i for i in first if "HN" in i) + "-R1"]                                 # yalnız başarısız görev, yeni kimlikle
    assert rhythm.tick(core) == []                                                              # yeniden deneme sürerken bağlı ritim bekler
    env.conn.execute("UPDATE tasks SET state='FAILED' WHERE task_id LIKE '%-R1'")
    env.conn.commit()
    assert [(r["rhythm_id"], r["period_key"][-3:]) for r in rhythm.tick(core)] == [("RTM-PUAN-TEST", "#r1")]
    env.clock.advance(3 * 60 * 60_000)
    assert rhythm.tick(core) == [] and env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 4      # ikinci yeniden deneme yok


def test_interval_and_successful_runs_are_never_retried(env):
    env.control("rhythm.register", {"record": rec()})
    core = core_of(env)
    rhythm.tick(core)
    env.conn.execute("UPDATE tasks SET state='COMPLETED'")
    env.conn.commit()
    env.clock.advance(2 * 60 * 60_000)
    assert [r for r in rhythm.tick(core) if r["period_key"].endswith("#r1")] == []
    prev = {"status": "FAILED", "created_ms": 0, "task_ids_json": "[]"}
    assert rhythm._retry_ids(env.conn, env.clock, rec(cadence={"every": "interval", "minutes": 60}), "k", prev) is None
    assert rhythm._retry_ids(env.conn, env.clock, rec(), "k", prev) == []


def test_dependent_rhythm_catches_up_on_past_periods_whose_tasks_finished_late(env):
    """ADR-106 (13.11.2026): işler saat içinde bitmeyince o saatin sonuç işlemesi hiç çalışmıyordu; üç saatin çıktıları işlenmeden kaldı."""
    r = rec("RTM-OZ-ARALIK", "oz_degerlendirme", goal_id="GOAL-CORE-DEMO", domain="CORE", cadence={"every": "interval", "minutes": 60}, max_cost_rappen_per_run=60)
    env.control("rhythm.register", {"record": r})
    env.control("rhythm.register", {"record": rec("RTM-OZ-ISLE-T", "oz_isle", goal_id="GOAL-CORE-DEMO", domain="CORE", cadence={"every": "interval", "minutes": 60}, after="RTM-OZ-ARALIK")})
    core = core_of(env)
    first = rhythm.tick(core)[0]
    env.clock.advance(61 * 60_000)
    second = [x for x in rhythm.tick(core) if x["rhythm_id"] == "RTM-OZ-ARALIK"][0]          # ilk saatin işi hâlâ sürüyor; ikinci saat başladı
    assert first["period_key"] != second["period_key"] and env.conn.execute("SELECT COUNT(*) FROM rhythm_runs WHERE rhythm_id='RTM-OZ-ISLE-T'").fetchone()[0] == 0
    env.conn.execute("UPDATE tasks SET state='COMPLETED' WHERE task_id=?", (json.loads(first["task_ids_json"])[0],))
    env.conn.commit()
    done = rhythm.tick(core)
    assert [(x["rhythm_id"], x["period_key"]) for x in done] == [("RTM-OZ-ISLE-T", first["period_key"])]     # geçmiş dönemin çıktısı işlendi
    assert rhythm.tick(core) == []                                                               # ikinci saatin işi bitmedi: bekler; birincisi yinelenmez
    env.conn.execute("UPDATE tasks SET state='COMPLETED'")
    env.conn.commit()
    assert [(x["rhythm_id"], x["period_key"]) for x in rhythm.tick(core)] == [("RTM-OZ-ISLE-T", second["period_key"])]
