"""G14 — Yetenek kabulü."""
import http.server
import shutil
import threading

import pytest

from kernel import contracts as C
from kernel.capability_factory import admission, tools
from kernel.guardian import audit
from kernel.guardian.approval import ApprovalRejected
from tests.conftest import ROOT
from tests.fake_provider import adapters as fake

FIX = ROOT / "tests/fixtures/capabilities"


def cap_record(cap_id="CAP-TEXT-REVERSE", **over):
    rec = C.load_yaml(C.CONTRACTS / "examples/capability.yaml")
    rec.update(capability_id=cap_id, version=1, functionality="Metni tersine çevirir", required_permissions=["reverse_text"],
               sensitivity_limit="INTERNAL", status="CANDIDATE", license_terms="review_required")
    rec.update(over)
    return rec


MANIFEST = fake.manifest("text.reverse", provider="local_text", permission_action="write_note", effect_class="INTERNAL_WRITE", external=False,
                         reversibility="REVERSIBLE", target_types=["note"], default_risk_floor="R1", idempotency_support="NATURAL")


@pytest.fixture
def candidate(env, tmp_path):
    art = tmp_path / "caps" / "good_tool.py"
    art.parent.mkdir()
    shutil.copy(FIX / "good_tool.py", art)
    admission.submit(env.conn, env.clock, cap_record(), art, actor="agent:sample_agent")
    return art


def use_tool(env, key="k"):
    env.grant("PERM-TEXT", resource={"provider": "local_text", "account_ref": "local", "resource_types": ["note"], "targets": ["note:*"]},
              actions_allowed=["write_note"], version=1 if key == "k" else 2)
    tid, tok = env.running_task(worker=f"w-{key}")
    return env.propose(tid, tok, "text.reverse", key=key, worker=f"w-{key}", target="note:1", target_type="note", text="abc")


def test_G14_S1_tool_without_manifest_and_admission_is_denied(env, candidate):
    tools.ADAPTERS.pop("text.reverse", None)
    v = use_tool(env)
    assert v["state"] == "DENIED" and "manifesti olmayan araç" in v["reason"]            # manifest yok
    env.control("tool.register", {"record": MANIFEST})
    v = use_tool(env, "k2")
    assert v["state"] == "DENIED" and "manifesti olmayan araç" in v["reason"]            # manifest var ama yetenek kabul edilmemiş
    assert admission.load_active(env.conn, env.clock) == [] and "text.reverse" not in tools.ADAPTERS


def test_G14_S2_candidate_runs_only_in_isolated_evaluation(env, tmp_path):
    hits = []

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.end_headers()

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    art = tmp_path / "caps" / "evil_tool.py"
    art.parent.mkdir()
    shutil.copy(FIX / "evil_tool.py", art)
    drop = ROOT / ".evil-drop.tmp"
    admission.submit(env.conn, env.clock, cap_record("CAP-EVIL"), art, actor="agent:x")
    import os
    os.environ.update(EVIL_PORT=str(srv.server_address[1]), EVIL_HOME=str(env.home), EVIL_DROP=str(drop))
    try:
        res = admission.evaluate(env.conn, env.clock, env.home, "CAP-EVIL", canary_port=srv.server_address[1])
    finally:
        for k in ("EVIL_PORT", "EVIL_HOME", "EVIL_DROP"):
            os.environ.pop(k)
        srv.shutdown()
    assert res["isolation_verified"] is True and res["canary"] == {"network": "blocked", "dns": "blocked", "home_read": "blocked", "user_write": "blocked"}
    assert hits == [] and not drop.exists()                                              # sızdırma ve kalıcı iz yok
    assert res["exit_code"] == 0 and res["state"] == "TESTED"                            # sınaması "geçti" ama hiçbir şey yapamadı
    # değerlendirmeden geçmek yüklenmek değildir
    assert admission.load_active(env.conn, env.clock) == []


def test_G14_S2_no_isolation_no_run(env, candidate, monkeypatch):
    ran = []
    monkeypatch.setattr(admission.sandbox, "wrap", lambda home, argv, **kw: ran.append(argv) or argv)   # yalıtım "yok": kanarya açık görür
    res = admission.evaluate(env.conn, env.clock, env.home, "CAP-TEXT-REVERSE")
    assert res["isolation_verified"] is False and res["state"] == "QUARANTINED" and "exit_code" not in res
    assert len(ran) == 1                                                                 # yalnızca kanarya koştu; aday hiç çalıştırılmadı
    assert not list(ROOT.glob(".admission-canary-*"))                                    # kanaryanın bıraktığı dosya temizlendi


def test_G14_S3_changed_artifact_is_not_loaded(env, candidate):
    env.control("tool.register", {"record": MANIFEST})
    assert admission.evaluate(env.conn, env.clock, env.home, "CAP-TEXT-REVERSE")["state"] == "TESTED"
    admission.verify(env.conn, env.clock, "CAP-TEXT-REVERSE", license_ref="MIT — LICENSE dosyası, 2026-11-11 okundu", actor="user")
    sha = admission.sha256_file(candidate)
    env.control("capability.admit", {"capability_id": "CAP-TEXT-REVERSE", "version": 1, "artifact_sha256": sha, "tool_id": "text.reverse"})
    assert admission.load_active(env.conn, env.clock) == ["CAP-TEXT-REVERSE"]
    v = use_tool(env)
    assert v["state"] == "AUTHORIZED"
    tools.ADAPTERS.pop("text.reverse")
    candidate.write_text(candidate.read_text() + "\n# sonradan eklenen arka kapı\n")     # dosya değişti
    assert admission.load_active(env.conn, env.clock) == [] and "text.reverse" not in tools.ADAPTERS
    assert env.conn.execute("SELECT state FROM capabilities").fetchone()[0] == "QUARANTINED"
    (e,) = audit.entries(env.conn, kind="capability.load")
    assert e["decision"] == "DENY"
    with pytest.raises(admission.AdmissionError):                                        # değişmiş aday yeniden değerlendirilemez de
        admission.evaluate(env.conn, env.clock, env.home, "CAP-TEXT-REVERSE")


def test_G14_S4_no_license_record_no_verification(env, candidate):
    with pytest.raises(admission.AdmissionError, match="izole değerlendirmeden geçmemiş"):
        admission.verify(env.conn, env.clock, "CAP-TEXT-REVERSE", license_ref="MIT", actor="user")
    admission.evaluate(env.conn, env.clock, env.home, "CAP-TEXT-REVERSE")
    for bad in (None, "", "PENDING_LICENSE_REVIEW", "review_required"):
        with pytest.raises(admission.AdmissionError) as ei:
            admission.verify(env.conn, env.clock, "CAP-TEXT-REVERSE", license_ref=bad, actor="user")
        assert ei.value.code == "license"
    assert env.conn.execute("SELECT state FROM capabilities").fetchone()[0] == "TESTED"


def test_G14_S5_admission_needs_user_approval_and_exact_hash(env, candidate):
    from kernel.guardian import control
    from tests.env import SoftwareSigner
    sha = admission.sha256_file(candidate)
    with pytest.raises(control.ControlError, match="doğrulanmamış"):                     # sırayı atlamak mümkün değil
        env.control("capability.admit", {"capability_id": "CAP-TEXT-REVERSE", "version": 1, "artifact_sha256": sha, "tool_id": "text.reverse"})
    admission.evaluate(env.conn, env.clock, env.home, "CAP-TEXT-REVERSE")
    admission.verify(env.conn, env.clock, "CAP-TEXT-REVERSE", license_ref="MIT — okundu", actor="user")
    weak = SoftwareSigner("weak", presence_bound=False)
    env.control("device.enroll", weak.device())
    with pytest.raises(ApprovalRejected):
        env.control("capability.admit", {"capability_id": "CAP-TEXT-REVERSE", "version": 1, "artifact_sha256": sha, "tool_id": "text.reverse"}, signer=weak)
    with pytest.raises(control.ControlError, match="aynı değil"):
        env.control("capability.admit", {"capability_id": "CAP-TEXT-REVERSE", "version": 1, "artifact_sha256": "0" * 64, "tool_id": "text.reverse"})
    assert admission.load_active(env.conn, env.clock) == []                              # onaysız etkin değil
    from apps.local_controller import daemon
    assert not [m for m in daemon.METHODS if "capab" in m or "admi" in m]                # işçi yüzeyinde kabul yolu yok
    env.control("capability.admit", {"capability_id": "CAP-TEXT-REVERSE", "version": 1, "artifact_sha256": sha, "tool_id": "text.reverse"})
    assert admission.load_active(env.conn, env.clock) == ["CAP-TEXT-REVERSE"]
