"""Kaynak koruması (MBS-011 §1, ADR-145): makine sıkışınca MENTIS kendi yükünü azaltır; iş düşmez, bekler; seviye değişimi bir kez kaydedilir;
kullanıcı emri bekletilmez; ağır alt süreç sayısı tavanı aşmaz; başka süreç kapatılmaz."""
import json
import os

import pytest

from kernel import resources as R


@pytest.fixture
def olcum(monkeypatch):
    def set_(**m):
        R.reset_cache()
        monkeypatch.setenv("MENTIS_KAYNAK_OLCUM", json.dumps({"disk_free_gib": 500, "swap_used_pct": 0, "mem_level": 90, "mentis_rss_mb": 100, "mentis_heavy": 0, **m}))
    yield set_
    R.reset_cache()


def test_levels_follow_thresholds():
    t = R.thresholds(None)
    assert R.level_of({"disk_free_gib": 100, "swap_used_pct": 10, "mem_level": 80}, t)[0] == "NORMAL"
    assert R.level_of({"disk_free_gib": 8, "swap_used_pct": 10, "mem_level": 80}, t)[0] == "BASKI"     # ADR-153: BASKI < 10
    assert R.level_of({"disk_free_gib": 12, "swap_used_pct": 10, "mem_level": 80}, t)[0] == "NORMAL"   # günlük eşik geçiş eşiğinden (15) bağımsız
    assert R.level_of({"disk_free_gib": 100, "swap_used_pct": 90, "mem_level": 80}, t)[0] == "BASKI"
    assert R.level_of({"disk_free_gib": 100, "mentis_rss_mb": 5000}, t)[0] == "BASKI"
    assert R.level_of({"disk_free_gib": 5, "swap_used_pct": 10, "mem_level": 80}, t)[0] == "KRITIK"    # ADR-153: KRITIK < 6
    assert R.level_of({"disk_free_gib": 100, "mem_level": 5}, t)[0] == "KRITIK"
    assert R.level_of({"disk_free_gib": None, "swap_used_pct": None, "mem_level": None}, t)[0] == "NORMAL"   # ölçülemeyen değer seviye yükseltmez de düşürmez de


def test_user_thresholds_file_overrides_only_known_keys(tmp_path):
    (tmp_path / "kaynak-esikleri.json").write_text(json.dumps({"baski_disk_gib": 50, "bilinmeyen": 1}))
    t = R.thresholds(tmp_path)
    assert t["baski_disk_gib"] == 50 and "bilinmeyen" not in t


def test_user_disk_thresholds_must_keep_order(tmp_path):
    """ADR-153: salt okumadan dönüş (3) < KRITIK < BASKI sırası bozulursa disk eşikleri varsayılana döner."""
    (tmp_path / "kaynak-esikleri.json").write_text(json.dumps({"kritik_disk_gib": 12, "baski_disk_gib": 8}))
    t = R.thresholds(tmp_path)
    assert (t["kritik_disk_gib"], t["baski_disk_gib"]) == (6.0, 10.0)
    (tmp_path / "kaynak-esikleri.json").write_text(json.dumps({"kritik_disk_gib": 2}))
    assert R.thresholds(tmp_path)["kritik_disk_gib"] == 6.0
    (tmp_path / "kaynak-esikleri.json").write_text(json.dumps({"kritik_disk_gib": 5, "baski_disk_gib": 9}))
    t = R.thresholds(tmp_path)
    assert (t["kritik_disk_gib"], t["baski_disk_gib"]) == (5.0, 9.0)


def _rec(owner="CORE", heavy=False):
    plan = [{"op": "compute", "steps": 1, "step_ms": 10}] + ([{"op": "model", "provider_id": "claude_code_research"}] if heavy else [])
    return {"owner_domain": owner, "inputs": {"plan": plan}}


def test_pressure_serializes_instead_of_stopping_learning(env, olcum):
    olcum(swap_used_pct=95)
    assert R.defer_reason(env.conn, env.clock, None, "TASK-OGRENME-X", _rec("EVOLUTION"), heavy=False, user=False) is None   # tek başına yürür
    env.running_task()
    assert "en çok bir görev" in R.defer_reason(env.conn, env.clock, None, "TASK-OGRENME-X", _rec("EVOLUTION"), heavy=False, user=False)
    olcum(disk_free_gib=5)
    assert "düşük öncelikli" in R.defer_reason(env.conn, env.clock, None, "TASK-OGRENME-X", _rec("EVOLUTION"), heavy=False, user=False)


def test_pressure_does_not_hold_core_commercial_or_user(env, olcum):
    olcum(swap_used_pct=95)
    assert R.defer_reason(env.conn, env.clock, None, "TASK-OTONOMI-KRR-1", _rec("VENTURES"), heavy=False, user=False) is None
    assert R.defer_reason(env.conn, env.clock, None, "TASK-YAP-1", _rec(), heavy=True, user=True) is None


def test_critical_allows_only_core_and_commercial_without_heavy_subprocess(env, olcum):
    olcum(disk_free_gib=5)
    assert "yalnız CORE" in R.defer_reason(env.conn, env.clock, None, "TASK-DIGER-1", _rec("EVOLUTION"), heavy=False, user=False)
    assert R.defer_reason(env.conn, env.clock, None, "TASK-OTONOMI-1", _rec("VENTURES"), heavy=False, user=False) is None
    assert "ağır" in R.defer_reason(env.conn, env.clock, None, "TASK-OTONOMI-2", _rec("VENTURES", heavy=True), heavy=True, user=False)


def test_heavy_subprocess_cap_counts_mentis_children(env, olcum):
    olcum(mentis_heavy=2)
    assert "tavan 2" in R.defer_reason(env.conn, env.clock, None, "TASK-OTONOMI-1", _rec("VENTURES", True), heavy=True, user=False)
    olcum(mentis_heavy=1)
    assert R.defer_reason(env.conn, env.clock, None, "TASK-OTONOMI-1", _rec("VENTURES", True), heavy=True, user=False) is None
    olcum(mentis_heavy=1, swap_used_pct=95)
    assert "tavan 1" in R.defer_reason(env.conn, env.clock, None, "TASK-OTONOMI-1", _rec("VENTURES", True), heavy=True, user=False)


def test_level_change_is_audited_once(env, olcum):
    n = lambda: env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='resources.level'").fetchone()[0]   # noqa: E731
    olcum(swap_used_pct=95)
    for _ in range(3):
        R.current(env.conn, env.clock, None)
        R.reset_cache()
    assert n() == 1
    olcum()
    R.current(env.conn, env.clock, None)
    assert n() == 2


def test_pulse_defers_learning_task_when_critical_and_releases_it_later(env, olcum):
    from tests.helpers import task_record
    rec = env.pulse.create_task(task_record("TASK-OGRENME-KAYNAK1", owner_domain="EVOLUTION"), agent_id="sample_agent", actor="user")
    tid = rec["task_id"]
    env.pulse.transition(tid, "PLANNED", actor="orchestrator", system=True)
    env.pulse.transition(tid, "READY", actor="orchestrator", system=True)
    olcum(disk_free_gib=5)
    assert env.pulse.claim_next("w1") is None                           # iş düşmez: READY kalır, erteleme nedeni kayıtlı
    assert env.conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] == "READY"
    assert "kaynak KRITIK" in env.conn.execute("SELECT reason FROM deferrals WHERE task_id=?", (tid,)).fetchone()[0]
    olcum()
    assert env.pulse.claim_next("w1")["task_id"] == tid


def test_own_tree_reads_only_and_finds_this_process():
    t = R.own_tree(os.getpid())
    assert t["processes"] >= 1 and t["rss_mb"] > 0 and t["compressed_mb"] is None


def test_hygiene_reports_without_deleting(tmp_path):
    (tmp_path / "a.bin").write_bytes(b"x" * 1000)
    h = R.hygiene(tmp_path)
    assert h["largest"][0][1] == "a.bin" and (tmp_path / "a.bin").exists()


def test_cli_kaynak_reports_without_side_effects(renv):
    import subprocess
    import sys
    penv = {**os.environ, **renv.proc_env(), "MENTIS_TEST_MODE": "1"}
    renv.conn.commit()
    before = sorted(p.name for p in renv.home.iterdir())
    p = subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(renv.home), "kaynak"], capture_output=True, text=True, env=penv, timeout=60)
    assert p.returncode == 0 and "Seviye: NORMAL" in p.stdout and "yalnız rapor" in p.stdout, p.stderr[-500:]
    assert sorted(x.name for x in renv.home.iterdir()) == before


def test_cli_ventures_devam_and_korunan(renv):
    import subprocess
    import sys

    from domains.ventures import portfolio
    from tests.test_portfolio import ven
    for g in ("GOAL-VENTURES-KESIF",):
        assert renv.conn.execute("SELECT 1 FROM goals WHERE goal_id=?", (g,)).fetchone()
    portfolio.upsert(renv.conn, renv.clock, ven("VEN-SUREKLI-TEST", stage="FIKIR"), actor="agent:test")
    portfolio.stop(renv.conn, renv.clock, "VEN-SUREKLI-TEST", "kullanıcı kararıyla askı; kanıt yok", actor="user:cli", reason_class="kanit_yok")
    renv.conn.commit()
    penv = {**os.environ, **renv.proc_env(), "MENTIS_TEST_MODE": "1"}

    def run(*a):
        return subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(renv.home), "ventures", *a], capture_output=True, text=True, env=penv, timeout=60)
    p = run("korunan")
    assert p.returncode == 0 and p.stdout.startswith("GLADSHEIM"), p.stderr[-500:]
    p = run("devam", "VEN-SUREKLI-TEST", "kullanıcı", "yeni", "kanıtla", "açtı")
    assert p.returncode == 0 and "FIKIR" in p.stdout, p.stderr[-500:]


def test_critical_mode_keeps_model_tasks_queued_across_worker_restart(env, olcum):
    """MBS-012 §6: KRITIK seviyede Claude/Codex adımı olan CORE ve ticari görev kaybolmaz: READY kalır, erteleme nedeni yazılır,
    işçi/Pulse yeniden başlasa da sırada durur, seviye düşünce alınır."""
    from kernel.pulse import Pulse
    from tests.helpers import task_record
    plan = [{"op": "compute", "steps": 1, "step_ms": 10}, {"op": "model", "provider_id": "claude_code_research"}]
    ids = []
    for tid, owner in (("TASK-OTONOMI-KRITIK1", "VENTURES"), ("TASK-CORE-KRITIK2", "CORE")):
        rec = env.pulse.create_task(task_record(tid, owner_domain=owner, inputs={"plan": plan}), agent_id="sample_agent", actor="user")
        env.pulse.transition(rec["task_id"], "PLANNED", actor="orchestrator", system=True)
        env.pulse.transition(rec["task_id"], "READY", actor="orchestrator", system=True)
        ids.append(rec["task_id"])
    olcum(disk_free_gib=5)
    assert env.pulse.claim_next("w1") is None
    restarted = Pulse(env.conn, env.clock)                              # işçi yeniden başladı: bellekte hiçbir durum yok
    R.reset_cache()
    assert restarted.claim_next("w2") is None
    for tid in ids:
        assert env.conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] == "READY"
        assert "kaynak KRITIK" in env.conn.execute("SELECT reason FROM deferrals WHERE task_id=?", (tid,)).fetchone()[0]
    olcum()
    got = {restarted.claim_next("w2")["task_id"]}
    assert got <= set(ids)
