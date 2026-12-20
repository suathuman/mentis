"""Gerçek süreç düzeneği: kontrol süreci ve işçi ayrı süreçlerde başlatılır, SIGKILL ile öldürülür."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

from kernel.rpc import Client, RpcError, sock_path

ROOT = Path(__file__).resolve().parents[1]


def _env(extra=None):
    return {**os.environ, "MENTIS_TEST_MODE": "1", "PYTHONPATH": str(ROOT), "MENTIS_TICK_MS": "50",
            "MENTIS_LEASE_TTL_MS": "1200", **(extra or {})}


class Procs:
    def __init__(self, home: Path):
        self.home = Path(home)
        self.all: list[subprocess.Popen] = []

    def daemon(self, env=None, wait=True) -> subprocess.Popen:
        p = subprocess.Popen([sys.executable, "-m", "apps.local_controller.daemon", "--home", str(self.home)],
                             env=_env(env), cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.all.append(p)
        if wait:
            wait_until(lambda: self.ping() or p.poll() is not None, 15, "mentisd açılmadı")
            if p.poll() is not None and p.returncode != -signal.SIGKILL:
                raise AssertionError(f"mentisd çıktı: {p.stderr.read()}")
        return p

    def worker(self, worker_id="w1", env=None, args=(), sandboxed=True) -> subprocess.Popen:
        argv = [sys.executable, "-m", "workers.mac_local.worker", "--home", str(self.home), "--worker-id", worker_id, *args]
        if sandboxed:
            from workers.mac_local import sandbox
            argv = sandbox.worker_command(self.home, "--worker-id", worker_id, *args)
        p = subprocess.Popen(argv, env=_env(env), cwd=ROOT,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.all.append(p)
        return p

    def ping(self) -> bool:
        try:
            c = Client(sock_path(self.home), timeout=2)
            c.call("ping")
            c.close()
            return True
        except RpcError:
            return False

    def client(self) -> Client:
        return Client(sock_path(self.home), timeout=10)

    def kill(self, p: subprocess.Popen):
        if p.poll() is None:
            p.send_signal(signal.SIGKILL)
        p.wait(10)

    def cleanup(self):
        for p in self.all:
            if p.poll() is None:
                p.send_signal(signal.SIGKILL)
        for p in self.all:
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                pass
            for f in (p.stdout, p.stderr):
                if f:
                    f.close()


def wait_until(fn, timeout=15.0, msg="koşul sağlanmadı", interval=0.03):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        v = fn()
        if v:
            return v
        time.sleep(interval)
    raise AssertionError(msg)
