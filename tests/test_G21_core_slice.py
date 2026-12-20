"""G21 — CORE dilimi (S1–S3 sahte modelle; S4: kullanıcı kabulü olmadan value_verified yok).
Akış: hedef → geçmiş kararı bul → araştır (kaynaktan oku) → modele özetlet → onayla yerel proje dosyasını değiştir →
bağımsız test (dosya özeti) → tamamlandı. Kontrol süreci ve sandbox'taki işçi gerçek süreçlerdir."""
import http.server
import json
import threading
import time

import pytest

from kernel import reporting
from kernel.clock import Clock
from kernel.guardian import control
from kernel.storage import connect
from tests.fake_model import provider_record
from tests.helpers import task_record
from tests.proc import Procs, wait_until

DOC = {"baslik": "SQLite yedekleme rehberi", "oneri": "VACUUM INTO ile tutarlı anlık kopya alın; kopyayı ayrı diskte saklayın."}


class Docs(http.server.BaseHTTPRequestHandler):
    hits = 0

    def log_message(self, *a):
        pass

    def do_GET(self):
        Docs.hits += 1
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps(DOC, ensure_ascii=False).encode())


@pytest.fixture
def site(renv, tmp_path):
    Docs.hits = 0
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Docs)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    host = f"127.0.0.1:{srv.server_address[1]}"
    project = tmp_path / "proje"
    project.mkdir()
    env = renv
    env.control("project.register", {"project_id": "PRJ-DEMO", "root_path": str(project)})
    env.grant("PERM-FILES", resource={"provider": "local_fs", "account_ref": "local", "resource_types": ["project_file"], "targets": ["file:PRJ-DEMO/*"]},
              actions_allowed=["write_project_file"], data={"external_transfer": False, "maximum_sensitivity": "INTERNAL"},
              limits={"auto_risk_ceiling": "R1"})
    env.source_setup(host, "SRC-DOCS", category="DOCUMENTATION")
    env.control("model_provider.register", {"record": provider_record("core_llm")})
    env.grant("PERM-MODEL", resource={"provider": "core_llm", "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]},
              actions_allowed=["model_call"])
    script, log = tmp_path / "model-script.json", tmp_path / "model-log.jsonl"
    script.write_text("[]")
    penv = {**env.proc_env(), "MENTIS_FAKE_MODELS": "core_llm", "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_FAKE_MODEL_LOG": str(log),
            "MENTIS_NO_UI": "1", "MENTIS_LEASE_TTL_MS": "1500", "MENTIS_CRASH_ONCE_DIR": str(tmp_path)}
    procs = Procs(env.home)
    yield {"env": env, "host": host, "project": project, "penv": penv, "procs": procs, "log": log, "script": script}
    procs.cleanup()
    srv.shutdown()


def core_task(env, host, tid="TASK-CORE-SLICE"):
    rec = task_record(task_id=tid, objective="Proje yedekleme notunu, önceki kararımıza uygun biçimde güncelle",
                      requested_effects=["fetch", "model_call", "write_project_file"], evidence_required=["action_receipt"],
                      success_criteria={"evaluator": "action_receipt_evaluator", "rule": "dosya özeti onaylanan içerikle aynı"},
                      inputs={"plan": [
                          {"op": "memory_query", "subject_key": "proje.karar.yedek", "as": "karar"},
                          {"op": "fetch", "key": "doc", "source_id": "SRC-DOCS", "url": f"http://{host}/v1/sqlite-backup", "as": "belge"},
                          {"op": "model", "key": "ozet", "instruction": "Belgeyi, verilen karara uygun tek cümlelik bir öneri olarak özetle.",
                           "items": ["$karar", "$belge"], "as": "ozet"},
                          {"op": "action", "key": "yaz", "tool": "fs.write_project_file", "target": "file:PRJ-DEMO/notlar/yedek.md",
                           "payload": {"target_type": "project_file", "data_class": "INTERNAL",
                                       "content_template": "# Yedekleme\n\nKarar: {karar}\n\nÖneri: {ozet}\n"}},
                          {"op": "remember", "claim_type": "INFERENCE", "subject_key": "proje.yedek.oneri", "text_from": "$ozet", "source": "$ozet"}]})
    env.pulse.create_task(rec, agent_id="sample_agent", actor="user")
    return tid


def state(env, tid):
    c = connect(env.db)
    try:
        return c.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0]
    finally:
        c.close()


def drive(site, tid, daemon_crash="", worker_crash="", timeout=150):   # yük altında (arka plan işleri) süre tanı; başarı ölçütü değişmez
    """Süreç gözetmeni: ölen süreci yeniden başlatır; bekleyen onayı kullanıcı adına imzalar."""
    env, procs = site["env"], site["procs"]
    d = procs.daemon(env={**site["penv"], "MENTIS_CRASH_AT": daemon_crash})
    w = procs.worker("w1", env={**site["penv"], "MENTIS_CRASH_AT": worker_crash})
    deaths, approvals, end = {"daemon": 0, "worker": 0}, 0, time.monotonic() + timeout
    while time.monotonic() < end:
        if d.poll() is not None:
            deaths["daemon"] += 1
            d = procs.daemon(env={**site["penv"], "MENTIS_CRASH_AT": daemon_crash})
        if w.poll() is not None:
            deaths["worker"] += 1
            w = procs.worker(f"w{deaths['worker'] + 1}", env={**site["penv"], "MENTIS_CRASH_AT": worker_crash})
        st = state(env, tid)
        if st == "COMPLETED":
            return deaths, approvals
        assert st not in ("FAILED", "CANCELLED"), (st, env.conn.execute("SELECT reason FROM audit_log WHERE subject=? ORDER BY seq DESC LIMIT 3", (tid,)).fetchall()[0][0])
        for (aid,) in env.conn.execute("SELECT action_id FROM actions WHERE state='WAITING_APPROVAL'").fetchall():
            try:
                env.approve(aid)
                approvals += 1
            except Exception:  # noqa: S110 — yarış: eylem bu arada durum değiştirmiş olabilir
                pass
        time.sleep(0.1)
    raise AssertionError(f"görev tamamlanmadı ({state(env, tid)}); ölümler={deaths}")


def verify(site, tid, decision_text):
    env = site["env"]
    text = (site["project"] / "notlar/yedek.md").read_text()
    assert f"Karar: {decision_text}" in text and "Öneri: ÖZET(" in text            # geçmiş karar + modelin özeti dosyada
    eff = [json.loads(x) for x in (env.home / "effects.log").read_text().splitlines()]
    assert len(eff) == 1                                                           # dosya bir kez yazıldı
    calls = [json.loads(x) for x in site["log"].read_text().splitlines()]
    data = [p for p in calls[-1]["parts"] if p["role"] == "data"]
    assert decision_text in data[0]["text"] and "VACUUM INTO" in data[1]["text"]
    assert data[1]["trusted"] is False and data[1]["text"].startswith("<<<GUVENILMEYEN_VERI")   # web içeriği veri bloğunda
    c = connect(env.db)
    try:
        assert c.execute("SELECT COUNT(*) FROM memory_records WHERE subject_key='proje.yedek.oneri' AND claim_type='INFERENCE'").fetchone()[0] == 1
        assert c.execute("SELECT taint_class FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] == "INTERNAL"
        acts = c.execute("SELECT state, outcome, risk FROM actions WHERE task_id=? AND outcome='SUCCEEDED'", (tid,)).fetchall()
        assert [tuple(a) for a in acts] == [("FINALIZED", "SUCCEEDED", "R2")]
        assert c.execute("SELECT COUNT(*) FROM model_calls WHERE task_id=? AND state='SUCCEEDED'", (tid,)).fetchone()[0] == 1
    finally:
        c.close()
    return calls


def test_G21_S1_core_slice_end_to_end(site):
    env = site["env"]
    env.remember("Yedekler şifreli olacak ve MENTIS SSD'de tutulacak", "proje.karar.yedek", kind="DECISION", claim="DECISION")
    tid = core_task(env, site["host"])
    deaths, approvals = drive(site, tid)
    assert deaths == {"daemon": 0, "worker": 0} and approvals == 1 and Docs.hits == 1
    calls = verify(site, tid, "Yedekler şifreli olacak ve MENTIS SSD'de tutulacak")
    assert len(calls) == 1


@pytest.mark.parametrize("daemon_crash,worker_crash", [
    ("", "worker.op.0.after_checkpoint"), ("", "worker.op.1.after_checkpoint"), ("", "worker.model.after_request"),
    ("model.after_dispatch_commit", ""), ("gateway.after_provider_call", ""), ("pulse.checkpoint.before_commit", "worker.op.2.after_checkpoint")])
def test_G21_S2_interrupted_slice_recovers_context_and_continues(site, daemon_crash, worker_crash):
    env = site["env"]
    env.remember("Yedekler şifreli olacak ve MENTIS SSD'de tutulacak", "proje.karar.yedek", kind="DECISION", claim="DECISION")
    tid = core_task(env, site["host"])
    deaths, approvals = drive(site, tid, daemon_crash, worker_crash, timeout=90)
    assert deaths["daemon"] + deaths["worker"] >= 1, "çökme noktası hiç ateşlenmedi"
    verify(site, tid, "Yedekler şifreli olacak ve MENTIS SSD'de tutulacak")        # doğru bağlamla sürdü; dosya bir kez yazıldı
    assert Docs.hits == 1                                                          # kaynak yeniden okunmadı (aynı mantıksal anahtar)


def test_G21_S3_slice_uses_current_decision_not_superseded_one(site):
    env = site["env"]
    old = env.remember("Yedekler haftalık alınacak", "proje.karar.yedek", kind="DECISION", claim="DECISION")
    time.sleep(0.01)
    env.remember("Yedekler günlük alınacak", "proje.karar.yedek", kind="DECISION", claim="DECISION", supersedes=old["record_id"])
    tid = core_task(env, site["host"])
    drive(site, tid)
    verify(site, tid, "Yedekler günlük alınacak")
    assert "haftalık" not in (site["project"] / "notlar/yedek.md").read_text()


def test_G21_S3_missing_decision_fails_instead_of_inventing(site):
    env = site["env"]
    tid = core_task(env, site["host"])
    procs = site["procs"]
    procs.daemon(env=site["penv"])
    procs.worker("w1", env=site["penv"])
    wait_until(lambda: state(env, tid) == "FAILED", 20, "karar yokken görev başarısız olmalıydı")
    assert not (site["project"] / "notlar").exists() and Docs.hits == 0


def test_G21_S4_value_verified_requires_user_acceptance_record(site):
    env = site["env"]
    env.remember("Yedekler şifreli olacak", "proje.karar.yedek", kind="DECISION", claim="DECISION")
    tid = core_task(env, site["host"])
    other = core_task(env, site["host"], "TASK-NOT-DONE")
    c = connect(env.db)
    assert reporting.task_level(c, tid)["level"] == "built"
    drive(site, tid)
    site["procs"].cleanup()
    lvl = reporting.task_level(c, tid)
    assert lvl["level"] == "functional" and "kullanıcı kabul kaydı yok" in lvl["reason"]       # tamamlandı ama değer doğrulanmadı
    from apps.local_controller import daemon
    from kernel.guardian.approval import ApprovalRejected
    from tests.env import SoftwareSigner
    assert not [m for m in daemon.METHODS if "accept" in m]                                    # ajan kabul yazamaz
    weak = SoftwareSigner("weak", presence_bound=False)
    env.control("device.enroll", weak.device())
    with pytest.raises(ApprovalRejected):
        env.control("task.accept", {"task_id": tid, "note": "x"}, signer=weak)
    with pytest.raises(control.ControlError, match="tamamlanmış görev"):
        env.control("task.accept", {"task_id": other, "note": "x"})
    env.control("task.accept", {"task_id": tid, "note": "Not doğru güncellendi; kullanacağım."})
    lvl = reporting.task_level(c, tid)
    assert lvl["level"] == "value_verified" and lvl["approval_id"].startswith("APR-")
    assert Clock().now_ms() > 0
    c.close()
