"""Adım 14 — Uçtan uca gösterim: görev oluşturulur → planlanır → Guardian riski türetir → onay istenir →
eylem geçitten geçer → kanıt kaydedilir → COMPLETED. Akış her çökme noktasında öldürülüp sürdürülür;
dosya iki kez yazılmaz. Kurulumun tamamı kullanıcı yolundan (`mentis` komutu) yapılır."""
import json
import os
import subprocess
import sys
import time
from datetime import UTC, datetime, timedelta

import pytest

from kernel import contracts as C
from kernel.guardian import audit
from kernel.pulse import evidence
from kernel.storage import check_integrity, connect
from tests.conftest import ROOT
from tests.env import SoftwareSigner
from tests.proc import _env

CONTENT = C.load_yaml(ROOT / "demo/task.yaml")["inputs"]["plan"][1]["payload"]["content"]
DAEMON_POINTS = ["pulse.transition.before_commit", "pulse.transition.after_commit", "pulse.checkpoint.before_commit",
                 "budget.reserve.before_commit", "budget.reserve.after_commit", "gateway.before_dispatch",
                 "gateway.dispatch.before_commit", "gateway.after_dispatch_commit", "gateway.after_provider_call",
                 "gateway.result.before_commit", "consumer.before_commit", "dispatcher.before_mark_published"]
WORKER_POINTS = ["worker.step.0.before_checkpoint", "worker.step.1.after_checkpoint", "worker.op.0.after_checkpoint",
                 "worker.action.after_propose", "worker.action.after_execute", "worker.op.1.after_checkpoint"]


class Site:
    """Temiz bir kurulum: boş ev dizini, boş anahtar deposu, boş proje klasörü."""

    def __init__(self, tmp):
        from cryptography.hazmat.primitives import serialization
        self.home, self.project = tmp / "MENTIS", tmp / "proje"
        self.project.mkdir()
        self.signer = SoftwareSigner("demo-mac")
        pem, dev = tmp / "signer.pem", tmp / "device.json"
        pem.write_bytes(self.signer.key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                      serialization.NoEncryption()))
        dev.write_text(json.dumps(self.signer.device()))
        self.env = _env({"MENTIS_KEYSTORE_FILE": str(tmp / "keychain.key"), "MENTIS_TEST_SIGNER_KEY": str(pem),
                         "MENTIS_TEST_DEVICE_ID": "demo-mac", "MENTIS_TEST_DEVICE_JSON": str(dev), "MENTIS_NO_UI": "1",
                         "MENTIS_LEASE_TTL_MS": "1000", "MENTIS_CRASH_ONCE_DIR": str(tmp)})
        self.tmp = tmp
        self.procs = []

    def cli(self, *args, check=True):
        r = subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(self.home), *args], env=self.env, cwd=ROOT,
                           capture_output=True, text=True, timeout=60)
        if check:
            assert r.returncode == 0, f"mentis {' '.join(args)}\n{r.stdout}\n{r.stderr}"
        return r

    def setup(self):
        self.cli("init")
        self.cli("goal", "add", str(ROOT / "demo/goal.yaml"))
        self.cli("project", "add", "PRJ-DEMO", str(self.project))
        now = datetime.now(UTC)
        perm = (ROOT / "demo/permission.template.yaml").read_text() \
            .replace("__FROM__", (now - timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ")) \
            .replace("__UNTIL__", (now + timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ"))
        (self.tmp / "perm.yaml").write_text(perm)
        self.cli("permission", "grant", str(self.tmp / "perm.yaml"))
        self.cli("task", "create", str(ROOT / "demo/task.yaml"))

    def spawn(self, kind, crash_at=""):
        mod = "apps.local_controller.daemon" if kind == "daemon" else "workers.mac_local.worker"
        args = [sys.executable, "-m", mod, "--home", str(self.home)]
        if kind == "worker":                                 # işçi her zaman sandbox'ta: ağ yok, veritabanı yok
            from workers.mac_local import sandbox
            args = sandbox.worker_command(self.home, "--worker-id", f"w{len(self.procs)}", extra_denied_reads=(self.project,))
        p = subprocess.Popen(args, env={**self.env, "MENTIS_CRASH_AT": crash_at}, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
        self.procs.append(p)
        return p

    def db(self):
        return connect(self.home / "control.db")

    def run_until_completed(self, daemon_crash="", worker_crash="", timeout=60):
        """Süreç gözetmeni: ölen süreci yeniden başlatır, bekleyen onayı kullanıcı adına verir."""
        d, w = self.spawn("daemon", daemon_crash), self.spawn("worker", worker_crash)
        deaths = {"daemon": 0, "worker": 0}
        approvals = 0
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if d.poll() is not None:
                assert d.returncode == -9, d.stderr.read()
                deaths["daemon"] += 1
                d = self.spawn("daemon", daemon_crash)
            if w.poll() is not None:
                assert w.returncode == -9, w.stderr.read()
                deaths["worker"] += 1
                w = self.spawn("worker", worker_crash)
            c = self.db()
            try:
                state = c.execute("SELECT state FROM tasks WHERE task_id='TASK-DEMO-FAZ1'").fetchone()[0]
                waiting = [r[0] for r in c.execute("SELECT action_id FROM actions WHERE state='WAITING_APPROVAL'")]
            finally:
                c.close()
            if state == "COMPLETED":
                return deaths, approvals
            assert state not in ("FAILED", "CANCELLED"), state
            for aid in waiting:
                if self.cli("approve", aid, check=False).returncode == 0:
                    approvals += 1
            time.sleep(0.1)
        raise AssertionError(f"görev tamamlanmadı; ölümler={deaths}")

    def stop_all(self):
        for p in self.procs:
            if p.poll() is None:
                p.kill()
        for p in self.procs:
            p.wait(10)
            p.stderr.close()

    def verify(self):
        """Gösterimin kabul ölçütleri."""
        target = self.project / "notlar/faz1.md"
        assert target.read_text() == CONTENT                                          # dosya doğru içerikle yazıldı
        log = [json.loads(x) for x in (self.home / "effects.log").read_text().splitlines()]
        assert len(log) == 1, log                                                     # dosya İKİ KEZ YAZILMADI
        c = self.db()
        try:
            check_integrity(c)
            assert audit.verify(c) > 20
            acts = [dict(r) for r in c.execute("SELECT action_id, attempt, state, outcome, risk FROM actions ORDER BY attempt")]
            ok = [a for a in acts if a["outcome"] == "SUCCEEDED"]
            assert len(ok) == 1 and ok[0]["state"] == "FINALIZED" and ok[0]["risk"] == "R2" and ok[0]["action_id"] == log[0]["action_id"]
            assert all(a["state"] in ("FINALIZED", "DENIED", "EXPIRED") for a in acts), acts     # yarım kalan eylem yok
            assert all(a["outcome"] in ("SUCCEEDED", "NOT_EXECUTED") for a in acts if a["state"] == "FINALIZED")
            used = c.execute("SELECT COUNT(*) FROM approvals WHERE subject_id LIKE 'ACT-%' AND subject_id NOT LIKE 'ACT-CTRL-%'").fetchone()[0]
            assert used == len([a for a in acts if a["state"] == "FINALIZED"])        # her gönderimin kendi tek kullanımlık onayı
            evs = {e["kind"]: e for e in evidence.for_task(c, "TASK-DEMO-FAZ1")}
            assert set(evs) == {"result_artifact", "action_receipt"}
            assert evs["action_receipt"]["source_ref"] == f"action:{ok[0]['action_id']}" and evs["action_receipt"]["verified_by"]
            assert evs["result_artifact"]["content_hash"] == evidence.expected_sample_digest("TASK-DEMO-FAZ1", 3)
            cp = json.loads(c.execute("SELECT checkpoint_json FROM tasks").fetchone()[0])
            assert [e["step"] for e in cp["log"]] == [0, 1, 2]                        # hesap adımları: kayıp yok, çift yok
            vs = [r[0] for r in c.execute("SELECT json_extract(record_json,'$.aggregate_version') FROM events WHERE type LIKE 'task.%' ORDER BY seq")]
            assert vs == list(range(1, len(vs) + 1))                                  # görev sürümü kesintisiz
            decisions = [r["decision"] for r in c.execute("SELECT decision FROM audit_log WHERE kind='guardian.decision' AND subject=?", (ok[0]["action_id"],))]
            assert decisions == ["APPROVAL_REQUIRED", "ALLOW"]
            assert c.execute("SELECT COUNT(*) FROM reservations WHERE state='HELD'").fetchone()[0] == 0   # askıda rezervasyon yok
            assert c.execute("SELECT COUNT(*) FROM events WHERE published_ms IS NULL").fetchone()[0] in range(0, 50)
            return acts
        finally:
            c.close()


@pytest.fixture
def site(tmp_path):
    s = Site(tmp_path)
    s.setup()
    yield s
    s.stop_all()


def test_demo_happy_path_through_cli(site):
    c = site.db()
    assert c.execute("SELECT state FROM tasks").fetchone()[0] == "CREATED"
    c.close()
    deaths, approvals = site.run_until_completed()
    assert deaths == {"daemon": 0, "worker": 0} and approvals == 1
    acts = site.verify()
    assert len(acts) == 1
    st = site.cli("status").stdout
    assert "COMPLETED=1" in st and "FINALIZED=1" in st and "zincir sağlam" in st
    assert not (site.project / "notlar").joinpath(".faz1.md.tmp").exists()


def test_demo_without_approval_nothing_is_written(site):
    site.spawn("daemon"), site.spawn("worker")
    end = time.monotonic() + 15
    while time.monotonic() < end:
        c = site.db()
        st = c.execute("SELECT state FROM tasks").fetchone()[0]
        c.close()
        if st == "WAITING_APPROVAL":
            break
        time.sleep(0.1)
    assert st == "WAITING_APPROVAL"
    time.sleep(1.5)
    assert not (site.project / "notlar/faz1.md").exists() and not (site.home / "effects.log").exists()
    out = site.cli("approvals").stdout
    assert "fs.write_project_file" in out and "file:PRJ-DEMO/notlar/faz1.md" in out and "R2" in out and "Bu satırı MENTIS" in out


@pytest.mark.parametrize("point", DAEMON_POINTS)
def test_demo_survives_control_process_kill_at(site, point):
    deaths, approvals = site.run_until_completed(daemon_crash=point)
    assert deaths["daemon"] == 1, f"{point} noktası hiç ateşlenmedi"
    site.verify()


@pytest.mark.parametrize("point", WORKER_POINTS)
def test_demo_survives_worker_kill_at(site, point):
    deaths, approvals = site.run_until_completed(worker_crash=point)
    assert deaths["worker"] == 1, f"{point} noktası hiç ateşlenmedi"
    site.verify()


def test_demo_survives_every_crash_point_in_one_run(site):
    deaths, approvals = site.run_until_completed(daemon_crash=",".join(DAEMON_POINTS), worker_crash=",".join(WORKER_POINTS), timeout=150)
    # Bazı noktalar, önceki bir ölümün açtığı kurtarma yolu yüzünden bu koşuda hiç geçilmeyebilir (ör. sonuç kaydı
    # yerine mutabakat). Her noktanın tek tek ateşlendiği yukarıdaki parametreli testlerle kanıtlanır.
    assert deaths["daemon"] >= len(DAEMON_POINTS) - 3 and deaths["worker"] >= 4, deaths
    site.verify()


def test_demo_target_outside_permission_scope_is_denied(site, tmp_path):
    t = C.load_yaml(ROOT / "demo/task.yaml")
    t["task_id"] = "TASK-DEMO-ESCAPE"
    t["inputs"]["plan"][1]["target"] = "file:PRJ-DEMO/baska-klasor/x.md"
    (tmp_path / "t2.yaml").write_text(json.dumps(t))
    site.cli("task", "create", str(tmp_path / "t2.yaml"))
    site.spawn("daemon"), site.spawn("worker")
    end = time.monotonic() + 20
    states = {}
    while time.monotonic() < end and states.get("TASK-DEMO-ESCAPE") != "FAILED":
        c = site.db()
        states = {r[0]: r[1] for r in c.execute("SELECT task_id, state FROM tasks")}
        c.close()
        time.sleep(0.1)
    assert states["TASK-DEMO-ESCAPE"] == "FAILED"
    assert not (site.project / "baska-klasor").exists()
    c = site.db()
    reason = c.execute("SELECT last_reason FROM actions WHERE task_id='TASK-DEMO-ESCAPE'").fetchone()[0]
    c.close()
    assert "hedef kapsam dışında" in reason


def test_symlink_escape_from_project_root_is_refused(site, tmp_path):
    outside = tmp_path / "disarisi"
    outside.mkdir()
    (site.project / "notlar").mkdir()
    os.symlink(outside, site.project / "notlar" / "kacis")
    t = C.load_yaml(ROOT / "demo/task.yaml")
    t["task_id"] = "TASK-DEMO-SYMLINK"
    t["inputs"]["plan"][1]["target"] = "file:PRJ-DEMO/notlar/kacis/x.md"
    t["inputs"]["plan"] = t["inputs"]["plan"][1:]
    t["evidence_required"] = ["action_receipt"]
    (tmp_path / "t3.yaml").write_text(json.dumps(t))
    site.cli("task", "create", str(tmp_path / "t3.yaml"))
    site.spawn("daemon"), site.spawn("worker")
    end = time.monotonic() + 25
    out = None
    while time.monotonic() < end:
        c = site.db()
        row = c.execute("SELECT action_id, state, outcome FROM actions WHERE task_id='TASK-DEMO-SYMLINK' ORDER BY attempt DESC").fetchone()
        c.close()
        if row and row["state"] == "WAITING_APPROVAL":
            site.cli("approve", row["action_id"], check=False)
        if row and row["state"] == "FINALIZED":
            out = row["outcome"]
            break
        time.sleep(0.1)
    assert out == "FAILED" and list(outside.iterdir()) == []            # onaylansa bile kök dışına yazılmaz
