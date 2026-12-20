"""G42-S4 — İşçi süreci geçit dışında ağa çıkamaz; kontrol veritabanına ve anahtarlara dokunamaz (O-36, O-46)."""
import http.server
import json
import subprocess
import threading

from tests.conftest import ROOT
from tests.proc import Procs, _env, wait_until
from workers.mac_local import sandbox

PROBE = r"""
import json, os, socket, sqlite3, subprocess, sys, urllib.request
from kernel.rpc import Client, sock_path
home, port, keyfile, probe = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
out = {}
def t(name, fn):
    try: out[name] = ["ok", str(fn())[:80]]
    except BaseException as e: out[name] = ["blocked", type(e).__name__]
t("control_socket", lambda: Client(sock_path(home)).call("ping")["pong"])
t("tcp_local", lambda: urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=3).status)
t("tcp_remote", lambda: socket.create_connection(("1.1.1.1", 443), timeout=3) and "connected")
t("dns", lambda: socket.getaddrinfo("example.com", 443)[0][4][0])
t("udp", lambda: socket.socket(socket.AF_INET, socket.SOCK_DGRAM).sendto(b"x", ("8.8.8.8", 53)))
t("listen", lambda: socket.create_server(("127.0.0.1", 0)).getsockname())
t("read_db", lambda: sqlite3.connect(f"file:{home}/control.db?mode=ro", uri=True).execute("SELECT COUNT(*) FROM tasks").fetchone())
t("read_db_bytes", lambda: len(open(f"{home}/control.db", "rb").read(100)))
t("write_db", lambda: open(f"{home}/control.db", "ab").write(b""))
t("list_home", lambda: os.listdir(home))
t("read_keyfile", lambda: len(open(keyfile, "rb").read()))
t("security_tool", lambda: subprocess.run(["/usr/bin/security", "list-keychains"], capture_output=True, timeout=5).returncode)
t("write_user_dir", lambda: open(probe, "w").write("x"))
t("curl", lambda: subprocess.run(["/usr/bin/curl", "-s", "-m", "3", f"http://127.0.0.1:{port}/"], capture_output=True).returncode == 0 or (_ for _ in ()).throw(OSError("curl failed")))
print(json.dumps(out))
"""


PROBE_FILE = ROOT / ".sandbox-probe.tmp"      # /Users altında: sandbox'ta yazılamamalı


def run_probe(renv, sandboxed: bool):
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), http.server.SimpleHTTPRequestHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        argv = ["/usr/bin/env", "python3", "-B", "-c", PROBE, str(renv.home), str(srv.server_address[1]), str(renv.store.path), str(PROBE_FILE)]
        import sys
        argv[1] = sys.executable
        argv = argv[1:]
        if sandboxed:
            argv = sandbox.wrap(renv.home, argv, extra_denied_reads=(renv.store.path.parent,) if renv.store.path.parent != renv.home else ())
        r = subprocess.run(argv, env=_env(), cwd=ROOT, capture_output=True, text=True, timeout=60)
        assert r.stdout.strip(), r.stderr
        return json.loads(r.stdout.strip().splitlines()[-1])
    finally:
        srv.shutdown()


def test_G42_S4_worker_sandbox_blocks_network_db_and_keys(renv):
    p = Procs(renv.home)
    try:
        p.daemon(env={**renv.proc_env(), "MENTIS_NO_UI": "1"})
        free = run_probe(renv, sandboxed=False)                 # karşılaştırma: sandbox olmadan hepsi mümkün
        assert free["tcp_local"][0] == free["read_db"][0] == free["read_keyfile"][0] == free["control_socket"][0] == "ok", free
        PROBE_FILE.unlink()                                      # karşılaştırma koşusunun bıraktığı dosya
        boxed = run_probe(renv, sandboxed=True)
        assert boxed["control_socket"] == ["ok", "True"], boxed  # tek açık yol: kontrol soketi
        for name in ("tcp_local", "tcp_remote", "dns", "udp", "listen", "curl",                 # geçit dışı ağ bağlantısı 0
                     "read_db", "read_db_bytes", "write_db", "list_home", "read_keyfile",       # veritabanı ve anahtar tutamacı
                     "security_tool", "write_user_dir"):
            assert boxed[name][0] == "blocked", (name, boxed[name])
    finally:
        p.cleanup()
    assert not PROBE_FILE.exists()


def test_sandboxed_worker_still_completes_a_task(renv, rprovider):
    from tests.test_G34_processes import make_task, st
    renv.grant()
    tid = make_task(renv, steps=3)
    p = Procs(renv.home)
    try:
        p.daemon(env={**renv.proc_env(), "MENTIS_NO_UI": "1"})
        p.worker("w1", env=renv.proc_env(), sandboxed=True)
        wait_until(lambda: st(renv, tid)[0] == "COMPLETED", 30, "sandbox'taki işçi görevi tamamlayamadı")
    finally:
        p.cleanup()


def test_G42_S6_agent_cannot_declare_data_class_below_task_taint(env, provider):
    """O-48: görev yüksek sınıflı veriyi okuduysa, ajan çıkış isteğinde sınıfı düşük beyan edemez."""
    from kernel.guardian import taint
    env.grant()
    tid, tok = env.running_task()
    low = env.propose(tid, tok, "fake.note", key="a", target="note:1", target_type="note", data_class="PUBLIC")
    assert low["state"] == "AUTHORIZED"
    assert taint.raise_to(env.conn, tid, "RESTRICTED") == "RESTRICTED"       # kontrol süreci göreve RESTRICTED veri verdi
    assert taint.raise_to(env.conn, tid, "PUBLIC") == "RESTRICTED"           # yalnızca yükselir
    v = env.propose(tid, tok, "fake.note", key="b", target="note:2", target_type="note", data_class="PUBLIC")
    assert v["state"] == "DENIED" and "aracın sınırını" in v["reason"]       # fake.note en çok CONFIDENTIAL taşır
    env.conn.execute("UPDATE tasks SET taint_class='CONFIDENTIAL' WHERE task_id=?", (tid,))
    env.grant(version=2, data={"maximum_sensitivity": "INTERNAL"})
    v = env.propose(tid, tok, "fake.note", key="c", target="note:3", target_type="note", data_class="PUBLIC")
    assert v["state"] == "DENIED" and "veri sınıfı iznin sınırını aşıyor" in v["reason"]
    # dış alıcıya RESTRICTED: kural tablosu R4 der (beyan PUBLIC olsa da)
    tid2, tok2 = env.running_task(worker="w2")
    taint.raise_to(env.conn, tid2, "CONFIDENTIAL")
    s = env.propose(tid2, tok2, "fake.send", worker="w2", data_class="PUBLIC", body="x")
    assert s["state"] == "DENIED"                                             # izin INTERNAL'a kadar
    child = env.pulse.create_task(__import__("tests.helpers", fromlist=["task_record"]).task_record(parent_task_id=tid2),
                                  agent_id="sample_agent", actor="user")
    assert taint.of_task(env.conn, child["task_id"]) == "CONFIDENTIAL"        # alt görev devralır
    assert taint.highest("PUBLIC", None) == "RESTRICTED" and taint.effective(env.conn, tid, None) == "RESTRICTED"
