"""G06 — Bütçe yarışı."""
import threading

import pytest

from kernel import finance_ledger
from kernel.guardian import audit
from kernel.guardian.approval import ApprovalRejected
from kernel.guardian.budget import ROOT, Budget, BudgetExceeded, ReservationState, path_for, period_of
from kernel.storage import connect
from tests.conftest import KILLED, run_py
from tests.fake_provider import adapters as fake
from tests.fake_provider.server import effects

P = "system/domain:CORE/project:PRJ-DEMO/task:T1"


@pytest.fixture
def budget(env):
    return Budget(env.conn, env.clock)


def race(env, n, amount, path=P):
    ok, errs = [], []
    barrier = threading.Barrier(n)

    def one(i):
        c = connect(env.db)
        b = Budget(c, env.clock)
        barrier.wait()
        try:
            ok.append(b.reserve(f"{path}-{i}", amount, ttl_ms=60_000))
        except BudgetExceeded:
            errs.append(i)
        finally:
            c.close()

    th = [threading.Thread(target=one, args=(i,)) for i in range(n)]
    [t.start() for t in th]
    [t.join() for t in th]
    return ok, errs


def test_root_limit_comes_from_goal_record(budget):
    assert budget.limit(ROOT) == 30_000                                   # CHF 300 (ADR-032), hedef kaydından
    s = budget.status()
    assert s["available_rappen"] == 30_000 and s["fixed_rappen"] == 0


def test_G06_S1_two_jobs_race_for_last_slot(env, budget):
    budget.reserve(P, 29_000, ttl_ms=60_000)                              # kalan: 1000
    ok, errs = race(env, 2, 800)
    assert len(ok) == 1 and len(errs) == 1
    assert budget.used(ROOT, period_of(env.clock.now_ms())) == 29_800


def test_G06_S2_hundred_parallel_reservations_never_exceed_root(env, budget):
    budget.reserve(P, 29_500, ttl_ms=60_000)                              # kök sınıra çok yakın: kalan 500
    ok, errs = race(env, 100, 70)
    assert len(ok) == 7 and len(errs) == 93                               # 7 × 70 = 490 ≤ 500
    used = budget.used(ROOT, period_of(env.clock.now_ms()))
    assert used == 29_990 and used <= budget.limit(ROOT)


def test_G06_S2_parallel_processes(env, budget):
    budget.reserve(P, 29_500, ttl_ms=60_000)
    code = f"""
import sys, threading
from pathlib import Path
from kernel.clock import FakeClock
from kernel.guardian.budget import Budget, BudgetExceeded
from kernel.storage import connect
ok = 0
lock = threading.Lock()
def one(i):
    global ok
    c = connect(Path({str(env.db)!r}))
    try:
        Budget(c, FakeClock({env.clock.now_ms()})).reserve("{P}-p" + sys.argv[1] + "-" + str(i), 70, ttl_ms=60000)
        with lock: ok += 1
    except BudgetExceeded: pass
th = [threading.Thread(target=one, args=(i,)) for i in range(25)]
[t.start() for t in th]; [t.join() for t in th]
print(ok)
"""
    import subprocess
    import sys

    from tests.conftest import ROOT as REPO
    procs = [subprocess.Popen([sys.executable, "-c", code, str(i)], cwd=REPO, stdout=subprocess.PIPE, text=True,
                              env={**__import__("os").environ, "PYTHONPATH": str(REPO)}) for i in range(4)]
    total = sum(int(p.communicate(timeout=120)[0].strip()) for p in procs)
    assert total == 7 and budget.used(ROOT, period_of(env.clock.now_ms())) == 29_990


def test_G06_S3_underspend_released_overspend_stopped(env, budget):
    rid = budget.reserve(P, 1_000, ttl_ms=60_000)
    assert budget.status()["available_rappen"] == 29_000
    assert budget.charge(rid, 600) == 600
    with pytest.raises(BudgetExceeded):
        budget.charge(rid, 401)                                           # rezervasyonu aşan harcama durdurulur
    (e,) = audit.entries(env.conn, kind="budget.charge")
    assert e["decision"] == "DENY"
    assert budget.settle(rid) == 400                                      # fark serbest
    s = budget.status()
    assert s["available_rappen"] == 29_400 and s["spent_rappen"] == 600 and s["reserved_rappen"] == 0
    assert finance_ledger.spent(env.conn, s["period"]) == 600             # gerçekleşen gider Finance Ledger'da, bir kez
    with pytest.raises(ReservationState):
        budget.settle(rid)
    rid2 = budget.reserve(P, 100, ttl_ms=60_000)
    with pytest.raises(BudgetExceeded):
        budget.settle(rid2, 101)
    assert finance_ledger.spent(env.conn, s["period"]) == 600


@pytest.mark.parametrize("point,held", [("budget.reserve.after_commit", True), ("budget.reserve.before_commit", False)])
def test_G06_S4_reservation_does_not_hang_after_kill(env, budget, clock, point, held):
    code = f"""
from pathlib import Path
from kernel.clock import FakeClock
from kernel.guardian.budget import Budget
from kernel.storage import connect
Budget(connect(Path({str(env.db)!r})), FakeClock({clock.now_ms()})).reserve("{P}", 5000, ttl_ms=30000)
"""
    r = run_py(code, env={"MENTIS_CRASH_AT": point})
    assert r.returncode == KILLED, r.stderr
    assert budget.status()["reserved_rappen"] == (5_000 if held else 0)
    clock.advance(30_001)                                                 # süre doldu: kimse serbest bırakmadı
    assert budget.status()["available_rappen"] == 30_000                  # sayımdan kendiliğinden düşer
    assert budget.sweep_expired() == (1 if held else 0)
    assert [r["state"] for r in env.conn.execute("SELECT state FROM reservations")] == (["EXPIRED"] if held else [])


def test_G06_S4_dispatched_reservation_is_not_silently_expired(env, budget, clock):
    rid = budget.reserve(P, 5_000, ttl_ms=30_000)
    budget.pin(rid)                                                       # gönderim başladı: harcama gerçekleşmiş olabilir
    clock.advance(10 * 86_400_000 // 1000)
    clock.advance(31_000)
    assert budget.sweep_expired() == 0 and budget.status()["reserved_rappen"] == 5_000
    assert budget.settle(rid, 5_000) == 0


def test_G06_S5_fixed_costs_reserved_at_period_start(env, budget, clock):
    assert budget.open_period()["variable_budget_rappen"] == 30_000       # liste boşken (O-29) değişken = 300
    env.control("fixed_costs.set", {"costs": {"yedek_depolama": 1_500, "abonelik_x": 4_000}})
    s = budget.open_period()
    assert s["fixed_rappen"] == 5_500 and s["variable_budget_rappen"] == 24_500 and s["available_rappen"] == 24_500
    assert budget.open_period() == s                                      # yinelemek ikinci kez rezerve etmez
    with pytest.raises(BudgetExceeded):
        budget.reserve(P, 24_501, ttl_ms=1000)
    budget.reserve(P, 24_500, ttl_ms=1000)
    clock.advance(40 * 86_400_000)                                        # sonraki ay
    assert budget.status()["fixed_rappen"] == 0
    s2 = budget.open_period()
    assert s2["period"] != s["period"] and s2["available_rappen"] == 24_500


def test_fixed_costs_and_root_limit_are_R4_control_changes(env, budget):
    from tests.env import SoftwareSigner
    weak = SoftwareSigner("weak", presence_bound=False)
    env.control("device.enroll", weak.device())
    for kind, payload in (("budget.set_limit", {"path": ROOT, "limit_rappen": 99_999_900}), ("fixed_costs.set", {"costs": {}})):
        with pytest.raises(ApprovalRejected):
            env.control(kind, payload, signer=weak)
    assert budget.limit(ROOT) == 30_000


def test_hierarchy_every_ancestor_checked(env, budget):
    env.control("budget.set_limit", {"path": "system/domain:CORE/project:PRJ-DEMO", "limit_rappen": 1_000})
    env.control("budget.set_limit", {"path": "system/domain:CORE", "limit_rappen": 1_500})
    budget.reserve("system/domain:CORE/project:PRJ-DEMO/task:A", 800, ttl_ms=60_000)
    with pytest.raises(BudgetExceeded, match="project:PRJ-DEMO"):
        budget.reserve("system/domain:CORE/project:PRJ-DEMO/task:B", 300, ttl_ms=60_000)
    budget.reserve("system/domain:CORE/project:OTHER/task:C", 600, ttl_ms=60_000)
    with pytest.raises(BudgetExceeded, match="domain:CORE:"):
        budget.reserve("system/domain:CORE/project:OTHER/task:D", 200, ttl_ms=60_000)
    budget.reserve("system/domain:VENTURES/project:V/task:E", 28_000, ttl_ms=60_000)
    with pytest.raises(BudgetExceeded, match="system:"):
        budget.reserve("system/domain:VENTURES/project:V/task:F", 700, ttl_ms=60_000)


def test_amounts_are_integer_rappen_only(budget):
    from kernel.guardian.budget import BudgetError
    for bad in (1.5, -1, True, "100"):
        with pytest.raises(BudgetError):
            budget.reserve(P, bad, ttl_ms=1000)


def test_budget_month_is_europe_zurich(budget):
    from kernel.clock import parse_iso
    assert period_of(parse_iso("2026-11-30T22:59:59Z")) == "2026-11"
    assert period_of(parse_iso("2026-11-30T23:00:00Z")) == "2026-12"      # Zürih'te 1 Aralık 00:00
    assert period_of(parse_iso("2026-06-30T22:00:00Z")) == "2026-07"      # yaz saati


def test_no_root_limit_fails_closed(env, budget):
    env.conn.execute("DELETE FROM budget_nodes")
    from kernel.guardian.budget import BudgetError
    with pytest.raises(BudgetError, match="fail closed"):
        budget.reserve(P, 1, ttl_ms=1000)


def paid_lookup(env, key, worker):
    tid, tok = env.running_task(worker=worker)
    v = env.propose(tid, tok, "fake.lookup", key=key, worker=worker, target="company:acme", target_type="company", query="q")
    assert v["state"] == "WAITING_APPROVAL", v                            # ücretli çağrı + tanımsız eşik → onay
    env.approve(v["action_id"])
    return tid, env.reclaim(tid, worker), v["action_id"]


def test_gateway_reserves_settles_and_books_real_cost(env, provider, budget):
    env.grant()
    env.control("tool.register", {"record": fake.manifest(
        "fake.lookup", version=2, permission_action="read", effect_class="READ", reversibility="REVERSIBLE",
        target_types=["company"], idempotency_support="NATURAL", default_risk_floor="R1",
        cost_model={"unit": "per_call", "estimate_chf": 0.25})})
    tid, tok, aid = paid_lookup(env, "a", "w1")
    assert env.gw.execute(aid, worker_id="w1", token=tok)["outcome"] == "SUCCEEDED"
    s = budget.status()
    assert s["spent_rappen"] == 25 and s["reserved_rappen"] == 0
    (row,) = env.conn.execute("SELECT * FROM ledger_entries").fetchall()
    assert row["amount_rappen"] == 25 and row["action_id"] == aid
    assert row["path"] == path_for("CORE", "PRJ-DEMO", tid)
    # bütçe tükenince: eylem gönderilmez
    budget.reserve("system/other", 30_000 - 25 - 10, ttl_ms=600_000)
    tid2, tok2, aid2 = paid_lookup(env, "b", "w2")
    out = env.gw.execute(aid2, worker_id="w2", token=tok2)
    assert out["state"] == "DENIED" and "bütçe" in out["reason"]
    assert len(effects(provider)) == 1


def test_failed_action_releases_reservation_without_ledger_entry(env, provider, budget):
    from tests.fake_provider.server import set_modes
    env.grant()
    env.control("tool.register", {"record": fake.manifest(
        "fake.lookup", version=2, permission_action="read", effect_class="READ", reversibility="REVERSIBLE",
        target_types=["company"], idempotency_support="NATURAL", default_risk_floor="R1",
        cost_model={"unit": "per_call", "estimate_chf": 0.25})})
    tid, tok, aid = paid_lookup(env, "a", "w1")
    set_modes(provider, send=["reject"])
    assert env.gw.execute(aid, worker_id="w1", token=tok)["outcome"] == "FAILED"
    s = budget.status()
    assert s["spent_rappen"] == 0 and s["reserved_rappen"] == 0
    assert env.conn.execute("SELECT COUNT(*) FROM ledger_entries").fetchone()[0] == 0
