"""ADR-153: günlük çalışma disk eşikleri ve salt okuma koruması (boş alan < 1,5 GiB → yeni yazma durur, > 3 GiB → sürer)."""
import socket
import sqlite3
import threading
from types import SimpleNamespace

import pytest

from apps.local_controller import daemon as D
from kernel import disk, rpc
from tests.helpers import task_record

G = disk.GIB


@pytest.fixture
def real_floor(monkeypatch):
    monkeypatch.delenv("MENTIS_READONLY_BELOW_BYTES", raising=False)      # conftest testleri gerçek diskten ayırır; burada gerçek eşikler sınanır
    monkeypatch.delenv("MENTIS_READONLY_RESUME_BYTES", raising=False)


@pytest.fixture
def free(monkeypatch):
    box = {"v": 100 * G}
    monkeypatch.setattr(disk, "free_bytes", lambda _p=None: box["v"])
    return box


def test_thresholds_keep_required_order():
    assert disk.READONLY_BELOW < disk.GUARD_MIN_FREE <= disk.READONLY_RESUME < 6 * G < 10 * G


def test_readonly_hysteresis(real_floor):
    assert disk.readonly_next(False, int(1.4 * G)) is True
    assert disk.readonly_next(False, int(1.6 * G)) is False
    assert disk.readonly_next(True, int(2.9 * G)) is True                 # 1,5–3 arasında gidip gelme durumu değiştirmez
    assert disk.readonly_next(True, int(3.1 * G)) is False
    assert disk.readonly_next(True, None) is True and disk.readonly_next(False, None) is False   # ölçülemeyen değer durumu değiştirmez


def _daemon(env):
    d = D.Daemon(env.home, env.clock)
    core = D.Core.__new__(D.Core)
    core.home, core.clock, core.conn, core.pulse, core.keys, core.gateway = env.home, env.clock, env.conn, env.pulse, env.keys, env.gw
    d.make_core = lambda: core
    return d, core


def _rows(env):
    return env.conn.execute("SELECT decision FROM audit_log WHERE kind='disk.readonly' ORDER BY seq").fetchall()


def test_enter_and_leave_are_recorded_once_even_when_flapping(env, real_floor, free):
    d, core = _daemon(env)
    for v in (5, 1.2, 2.0, 1.0, 2.9, 1.1, 2.5):
        free["v"] = int(v * G)
        d._disk_at = 0
        d.readonly_guard(core)
    assert d._readonly.is_set() and [r[0] for r in _rows(env)] == ["DENY"]
    free["v"] = int(3.5 * G)
    d._disk_at = 0
    assert d.readonly_guard(core) is False and [r[0] for r in _rows(env)] == ["DENY", "RECORDED"]


def test_readonly_takes_effect_even_if_its_record_cannot_be_written(env, real_floor, free):
    d, _ = _daemon(env)

    class FullDisk:
        in_transaction = False

        def execute(self, *a, **k):
            raise sqlite3.OperationalError("database or disk is full")

    free["v"] = int(1.0 * G)
    assert d.readonly_guard(SimpleNamespace(conn=FullDisk(), clock=env.clock)) is True and d._readonly.is_set()


def test_rpc_is_refused_with_transient_code_and_tick_writes_nothing(env, real_floor, free):
    d, core = _daemon(env)
    free["v"] = int(1.0 * G)
    d.tick(core)
    n = env.conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    r = d.handle({"method": "task.claim", "params": {"worker_id": "w1"}})
    assert r == {"ok": False, "error": {"code": "salt_okuma", "message": r["error"]["message"]}}
    for _ in range(3):
        d._disk_at = 0
        d.tick(core)
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == n


def test_client_maps_readonly_to_unreachable_so_worker_waits():
    import shutil
    import tempfile
    from pathlib import Path
    short = Path(tempfile.mkdtemp(prefix="mro", dir="/tmp"))                # AF_UNIX yol sınırı (104 bayt)
    path = short / "s.sock"
    srv = socket.socket(socket.AF_UNIX)
    srv.bind(str(path))
    srv.listen(1)

    def serve():
        c, _ = srv.accept()
        c.recv(4096)
        c.sendall(b'{"ok": false, "error": {"code": "salt_okuma", "message": "disk"}}\n')
        c.close()

    t = threading.Thread(target=serve, daemon=True)
    t.start()
    with pytest.raises(rpc.Unreachable):
        rpc.Client(path).call("task.claim", worker_id="w")
    t.join(5)
    srv.close()
    shutil.rmtree(short, ignore_errors=True)


def test_worker_loop_survives_readonly_and_does_not_fail_the_task(tmp_path, monkeypatch):
    from workers.mac_local import worker as W
    w = W.Worker(tmp_path, "w1")
    seq = iter([rpc.Unreachable("boş disk tabanın altında"), None])
    calls = []

    def call(method, **p):
        calls.append(method)
        v = next(seq)
        if isinstance(v, Exception):
            raise v
        return v

    monkeypatch.setattr(w.rpc, "call", call)
    assert w.loop(idle_exit=True) == 0 and calls == ["task.claim", "task.claim"]      # task.fail yok


def test_long_readonly_then_resume_requeues_task_not_failed(env, real_floor, free):
    env.grant()
    env.pulse.create_task(task_record(requested_effects=["write_note"]), agent_id="sample_agent", actor="user")
    tid = env.conn.execute("SELECT task_id FROM tasks").fetchone()[0]
    env.pulse.transition(tid, "PLANNED", actor="o", system=True)
    env.pulse.transition(tid, "READY", actor="o", system=True)
    d, core = _daemon(env)
    assert d.handle({"method": "task.claim", "params": {"worker_id": "w1"}})["ok"]
    free["v"] = int(1.0 * G)
    d.tick(core)
    env.clock.advance(6 * 3_600_000)                                       # saatlerce salt okuma: lease dolar ama süpürülmez
    d._disk_at = 0
    d.tick(core)
    assert env.conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] == "RUNNING"
    free["v"] = int(4.0 * G)
    d._disk_at = 0
    assert d.readonly_guard(core) is False
    import time
    assert d._sweep_after > time.monotonic()                               # dönüşte süpürme bir lease süresi bekler
    core.pulse.sweep()                                                     # işçi hiç dönmezse: ilk süpürme görevi sıraya alır, FAILED değil
    assert env.conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] == "READY"


def test_live_worker_renews_after_resume_before_any_sweep(env, real_floor, free):
    env.grant()
    env.pulse.create_task(task_record(requested_effects=["write_note"]), agent_id="sample_agent", actor="user")
    tid = env.conn.execute("SELECT task_id FROM tasks").fetchone()[0]
    env.pulse.transition(tid, "PLANNED", actor="o", system=True)
    env.pulse.transition(tid, "READY", actor="o", system=True)
    d, core = _daemon(env)
    c = d.handle({"method": "task.claim", "params": {"worker_id": "w1"}})["result"]
    free["v"] = int(1.0 * G)
    d.tick(core)
    env.clock.advance(6 * 3_600_000)
    base = {"task_id": tid, "worker_id": "w1", "token": c["token"], "lease_secret": c["lease_secret"]}
    assert d.handle({"method": "lease.renew", "params": dict(base)})["error"]["code"] == "salt_okuma"
    free["v"] = int(4.0 * G)
    d._disk_at = 0
    d.readonly_guard(core)
    assert d.handle({"method": "lease.renew", "params": dict(base)})["ok"]                 # geç yenileme kabul (süpürülmediği için)
    core.pulse.sweep()
    assert env.conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] == "RUNNING"


def test_ping_still_answers_in_readonly(env, real_floor, free):
    d, core = _daemon(env)
    free["v"] = int(1.0 * G)
    d.readonly_guard(core)
    assert d.handle({"method": "ping", "params": {}})["ok"]


def test_startup_keeps_hysteresis_from_previous_process(env, real_floor, monkeypatch):
    import json
    with env.conn:
        env.conn.execute("INSERT INTO meta (key, value) VALUES ('disk_readonly', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                         (json.dumps({"readonly": True}),))
    d, _ = _daemon(env)
    seq = iter([int(2.0 * G), int(2.5 * G), int(3.5 * G)])                 # 1,5–3 arası: önceki süreç salt okumadaydı → bekler
    reads = []
    monkeypatch.setattr(disk, "free_bytes", lambda _p=None: reads.append(1) or next(seq))
    d.wait_for_disk(poll_s=0)
    assert len(reads) == 3


def test_startup_waits_below_floor_without_writing(env, real_floor, monkeypatch, capsys):
    d, _ = _daemon(env)
    seq = iter([int(1.0 * G), int(2.0 * G), int(3.5 * G)])
    monkeypatch.setattr(disk, "free_bytes", lambda _p=None: next(seq))
    n = env.conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    d.wait_for_disk(poll_s=0)
    assert "salt okuma tabanının altında" in capsys.readouterr().err
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == n
    monkeypatch.setattr(disk, "free_bytes", lambda _p=None: 50 * G)
    d.wait_for_disk(poll_s=0)
    assert capsys.readouterr().err == ""


def test_auto_backup_is_deferred_when_room_is_short(env, tmp_path, monkeypatch, real_floor):
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, home=env.home)
    target = tmp_path / "yedek"
    target.mkdir()
    env.control("backup.set_target", {"path": str(target)})
    monkeypatch.setattr(disk, "free_bytes", lambda _p=None: disk.readonly_below() + 1)       # yedekten sonra taban altına inerdi
    assert D.auto_backup(core) is None and not list(target.iterdir())
    r = env.conn.execute("SELECT decision, subject FROM audit_log WHERE kind='backup.auto' ORDER BY seq DESC").fetchone()
    assert tuple(r) == ("DENY", "disk") and core._backup_block_until > env.clock.now_ms()
    assert disk.backup_room(int(1.6 * G) + 3 * 10_000, 10_000) and not disk.backup_room(None, 0)
    env.clock.advance(3_700_000)
    monkeypatch.setattr(disk, "free_bytes", lambda _p=None: 100 * G)
    assert D.auto_backup(core)


def test_disk_guard_default_is_two_and_a_half_gib(monkeypatch):
    monkeypatch.delenv("MENTIS_MIN_FREE_BYTES", raising=False)
    assert disk.guard_min_free() == int(2.5 * G) == D.MIN_FREE_BYTES
