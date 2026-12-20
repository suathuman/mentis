import os
import signal
import subprocess
import sys
from pathlib import Path

import pytest

# Depo testleri kendi geçici kökünü kullanır: MENTIS'in kendi görevleri (araç yazma, teslimat kanıtı) da pytest başlatıyor ve ortak
# pytest-of-<kullanıcı> klasöründe eski oturumları budarken hâlâ koşan bu oturumun klasörünü siliyordu (14.11.2026).
if "PYTEST_DEBUG_TEMPROOT" not in os.environ:
    import tempfile as _tf
    _root = Path(_tf.gettempdir()) / "mentis-depo-testleri" / str(os.getpid())    # oturum başına kök: eş zamanlı iki koşu (commit kancası + MENTIS’in kendi denetimi) birbirini budamasın
    _root.mkdir(parents=True, exist_ok=True)
    os.environ["PYTEST_DEBUG_TEMPROOT"] = str(_root)
os.environ.setdefault("MENTIS_MIN_FREE_BYTES", "1")     # disk koruması testlerde makinenin gerçek boş alanına bağlı olmasın (14.11: disk 2,5 GB iken iki test düştü)
os.environ.setdefault("MENTIS_READONLY_BELOW_BYTES", "0")   # salt okuma koruması (ADR-153) testlerde gerçek boş alana bağlı olmasın
os.environ.setdefault("MENTIS_KAYNAK_OLCUM", "{\"disk_free_gib\": 500, \"swap_used_pct\": 0, \"mem_level\": 90}")   # kaynak koruması (ADR-145) testlerde makinenin gerçek durumuna bağlı olmasın

from kernel.clock import FakeClock
from kernel.storage import connect
from kernel.storage.migrate import migrate

ROOT = Path(__file__).resolve().parents[1]
os.environ["MENTIS_TEST_MODE"] = "1"


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def db_path(tmp_path):
    p = tmp_path / "home" / "control.db"
    migrate(p)
    import json

    from tests.helpers import DEMO_GOALS, demo_goal
    c = connect(p)                                             # kurulmamış (anahtarsız) çıplak veritabanı: gösterim hedefleri doğrudan yazılır
    for dom, gid in DEMO_GOALS.items():
        g = demo_goal(gid, dom)
        c.execute("INSERT INTO goals (goal_id, schema_version, record_json, created_ms) VALUES (?,?,?,0)", (gid, g["schema_version"], json.dumps(g)))
    c.commit()
    c.close()
    return p


@pytest.fixture
def conn(db_path):
    c = connect(db_path)
    yield c
    c.close()


def run_py(code_or_args, *, env=None, cwd=ROOT, timeout=60, **kw):
    """Gerçek alt süreç başlatır. SIGKILL ile ölen süreç returncode == -9 döner."""
    args = [sys.executable, *code_or_args] if isinstance(code_or_args, list) else [sys.executable, "-c", code_or_args]
    e = {**os.environ, "MENTIS_TEST_MODE": "1", "PYTHONPATH": str(ROOT), **(env or {})}
    return subprocess.run(args, env=e, cwd=cwd, capture_output=True, text=True, errors="replace", timeout=timeout, **kw)


KILLED = -signal.SIGKILL


@pytest.fixture
def procs(db_path):
    from tests.proc import Procs
    p = Procs(db_path.parent)
    yield p
    p.cleanup()


@pytest.fixture
def env(tmp_path, clock):
    from kernel.capability_factory import tools
    from kernel.gateways import model as model_gw
    from tests.env import Env
    saved, saved_m = dict(tools.ADAPTERS), dict(model_gw.ADAPTERS)
    e = Env(tmp_path / "home", clock)
    yield e
    e.conn.close()
    tools.ADAPTERS.clear()
    tools.ADAPTERS.update(saved)
    model_gw.ADAPTERS.clear()
    model_gw.ADAPTERS.update(saved_m)


@pytest.fixture
def provider(env):
    """Sahte sağlayıcı ayrı süreçte."""
    from tests.fake_provider.server import sock_for
    from tests.proc import wait_until
    p = subprocess.Popen([sys.executable, "-m", "tests.fake_provider.server", str(env.fp_dir)], cwd=ROOT,
                         env={**os.environ, "PYTHONPATH": str(ROOT)}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    wait_until(lambda: Path(sock_for(env.fp_dir)).exists(), 10, "sahte sağlayıcı açılmadı")
    yield env.fp_dir
    p.kill()
    p.wait(5)
    p.stdout.close()
    p.stderr.close()


@pytest.fixture
def procs_env(env):
    return env.proc_env()


@pytest.fixture
def clock_real():
    from kernel.clock import Clock
    return Clock()


@pytest.fixture
def renv(tmp_path, clock_real):
    """Gerçek saatli kurulu ortam: ayrı süreçlerle (mentisd, işçi, CLI) yapılan testler için."""
    from kernel.capability_factory import tools
    from tests.env import Env
    saved = dict(tools.ADAPTERS)
    e = Env(tmp_path / "home", clock_real)
    yield e
    e.conn.close()
    tools.ADAPTERS.clear()
    tools.ADAPTERS.update(saved)


@pytest.fixture
def rprovider(renv):
    from tests.fake_provider.server import sock_for
    from tests.proc import wait_until
    p = subprocess.Popen([sys.executable, "-m", "tests.fake_provider.server", str(renv.fp_dir)], cwd=ROOT,
                         env={**os.environ, "PYTHONPATH": str(ROOT)}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    wait_until(lambda: Path(sock_for(renv.fp_dir)).exists(), 10, "sahte sağlayıcı açılmadı")
    yield renv.fp_dir
    p.kill()
    p.wait(5)
    p.stdout.close()
    p.stderr.close()
