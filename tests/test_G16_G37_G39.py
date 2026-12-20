"""G16 Araştırmanın durması · G37 Bildirim · G39 Kaynak açlığı."""
import http.server
import json
import threading

import pytest

from kernel import allocation, measure, notifications, research
from kernel.guardian import stop
from kernel.guardian.budget import BudgetExceeded
from kernel.pulse import events
from tests.conftest import KILLED, run_py
from tests.fake_model import provider_record
from tests.fake_provider.server import set_modes

PAID = [{"model_id": "fake-1", "pinned_version": "v", "input_chf_per_million_tokens": 3.0, "output_chf_per_million_tokens": 15.0, "max_output_tokens": 64}]


class Ok(http.server.BaseHTTPRequestHandler):
    hits = 0

    def log_message(self, *a):
        pass

    def do_GET(self):
        Ok.hits += 1
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"n": Ok.hits}).encode())


@pytest.fixture
def web():
    Ok.hits = 0
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Ok)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"127.0.0.1:{s.server_address[1]}"
    s.shutdown()


def research_task(env, worker="w1", **spec):
    spec = {"budget_chf": 1.0, "max_seconds": 600, "max_steps": 5, "max_no_gain_rounds": 2, **spec}
    env.pulse.lease_ttl_ms = 10 ** 9
    return env.running_task(worker=worker, inputs={"research": spec})


# ------------------------------------------------------------------ G16
def test_G16_S1_budget_limit_stops_research(env, web):
    (fake,) = env.model_setup(provider_record(models=PAID)).values()
    tid, tok = research_task(env, budget_chf=0.02, max_steps=50)             # 2 rappen
    states = []
    for i in range(4):
        v = env.ask(tid, tok, env.item("belge " * 300, "PUBLIC"), key=f"m{i}")
        states.append((v["state"], v["reason"]))
        if v["state"] == "WAITING_APPROVAL":
            env.model.approve(v["call_id"], env.signer.sign(env.model.approval_template(v["call_id"], env.signer.device_id)))
            tok = env.reclaim(tid)
            env.model.execute(v["call_id"], worker_id="w1", token=tok)
    denied = [s for s in states if s[0] == "DENIED"]
    assert denied and all("araştırma bütçesi doldu" in s[1] or "araştırma durdu" in s[1] for s in denied)
    st = research.status(env.conn, tid)
    assert st["state"] == "STOPPED" and st["spent_rappen"] <= st["budget_rappen"] == 2
    assert len(fake.calls) == st["steps_used"] < 4                           # sınırı aşan çağrı yapılmadı


def test_G16_S2_time_limit_stops_and_keeps_findings(env, web, clock):
    env.source_setup(web)
    tid, tok = research_task(env, max_seconds=60)
    v = env.get(tid, tok, f"http://{web}/v1/a", key="a")
    assert v["state"] == "DONE"
    env.memory.remember(domain="CORE", project_id="PRJ-DEMO", data_class="PUBLIC", claim_type="SOURCE_CLAIM", kind="FACT", subject_key="bulgu.1",
                        text="Kaynak A şunu söylüyor", source_item_id=v["item_id"], actor="agent:sample_agent", task_id=tid)
    clock.advance(61_000)
    late = env.get(tid, tok, f"http://{web}/v1/b", key="b")
    assert late["state"] == "DENIED" and "süre sınırı doldu" in late["reason"] and Ok.hits == 1
    assert research.status(env.conn, tid)["stop_reason"] == "süre sınırı doldu"
    assert len(env.memory.query(tid, subject_key="bulgu.1")) == 1            # o ana kadarki bulgular duruyor


def test_G16_S3_step_limit(env, web):
    env.source_setup(web)
    tid, tok = research_task(env, max_steps=3)
    states = [env.get(tid, tok, f"http://{web}/v1/p{i}", key=f"k{i}")["state"] for i in range(6)]
    assert states == ["DONE"] * 3 + ["DENIED"] * 3 and Ok.hits == 3
    assert "adım/derinlik sınırı" in research.status(env.conn, tid)["stop_reason"]


def test_G16_S4_no_new_information_triggers_stopping_rule(env, web):
    env.source_setup(web)
    tid, tok = research_task(env, max_steps=50, max_no_gain_rounds=2)

    def round_(text):
        v = env.get(tid, tok, f"http://{web}/v1/r{Ok.hits}", key=f"k{Ok.hits}")
        if text:
            env.memory.remember(domain="CORE", project_id="PRJ-DEMO", data_class="PUBLIC", claim_type="SOURCE_CLAIM", kind="FACT",
                                subject_key="bulgu", text=text, source_item_id=v["item_id"], actor="agent:sample_agent", task_id=tid)
        return research.round_done(env.conn, env.clock, tid)

    assert round_("Bulgu bir")["new_findings"] == 1
    assert round_("Bulgu bir")["new_findings"] == 0                          # aynı bilgi: yeni bulgu değil
    r = round_(None)
    assert r["state"] == "STOPPED" and "yeterli kanıt toplandı" in r["stop_reason"]
    assert env.get(tid, tok, f"http://{web}/v1/more", key="more")["state"] == "DENIED"
    tid2, tok2 = research_task(env, worker="w2", max_no_gain_rounds=2)       # hiç bulgu yok: "kanıt yetersiz"
    for i in range(2):
        env.get(tid2, tok2, f"http://{web}/v1/x{i}", key=f"x{i}", worker="w2")
        r2 = research.round_done(env.conn, env.clock, tid2)
    assert r2["state"] == "STOPPED" and "kanıt yetersiz" in r2["stop_reason"]


def test_G16_S5_counters_survive_process_kill(env, web):
    env.source_setup(web)
    tid, tok = research_task(env, max_steps=3)
    code = f"""
from pathlib import Path
from kernel.clock import FakeClock
from kernel.gateways.fetch import FetchGateway
from kernel.guardian.keys import FileKeyStore, Keys
from kernel.pulse import Pulse
from kernel.storage import connect
home = Path({str(env.home)!r}); clock = FakeClock({env.clock.now_ms()}); conn = connect(home / 'control.db')
g = FetchGateway(conn, clock, Keys(conn, clock, FileKeyStore(home / 'root.key')), Pulse(conn, clock, lease_ttl_ms=10**9), home)
import sys
for i in range(int(sys.argv[1]), int(sys.argv[1]) + 2):
    print(g.get(task_id={tid!r}, worker_id='w1', token={tok}, logical_key=f'k{{i}}', source_id='SRC-TEST', url=f'http://{web}/v1/p{{i}}')['state'], flush=True)
import os, signal; os.kill(os.getpid(), signal.SIGKILL)
"""
    a = run_py(["-c", code, "0"])
    assert a.returncode == KILLED and a.stdout.split() == ["DONE", "DONE"]
    b = run_py(["-c", code, "2"])                                            # yeni süreç: sayaç sıfırlanmadı
    assert b.stdout.split() == ["DONE", "DENIED"] and Ok.hits == 3
    assert research.status(env.conn, tid)["steps_used"] == 3


def test_non_research_task_is_not_limited(env, web):
    env.source_setup(web)
    tid, tok = env.running_task()
    assert [env.get(tid, tok, f"http://{web}/v1/p{i}", key=f"k{i}")["state"] for i in range(8)] == ["DONE"] * 8
    assert research.status(env.conn, tid) == {"state": "NONE"}


# ------------------------------------------------------------------ G37
def dispatch(env):
    cons = {**events.DEFAULT_CONSUMERS, "notifier": notifications.make_consumer(env.clock)}
    while events.dispatch_once(env.conn, env.clock, cons):
        pass
    return cons


def test_G37_S1_same_event_delivered_twice_yields_one_notification(env, provider):
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note")
    set_modes(provider, send=["do_then_drop"], query=["drop"])
    env.gw.execute(v["action_id"], worker_id="w1", token=tok)
    cons = dispatch(env)
    n1 = [n for n in notifications.pending(env.conn) if n["kind"] == "action.unknown"]
    assert len(n1) == 1
    row = env.conn.execute("SELECT * FROM events WHERE type='action.unknown'").fetchone()
    ev = events.read_event(row)
    assert events.deliver(env.conn, env.clock, "notifier", cons["notifier"], ev) is False            # inbox: tekrar teslim etkisiz
    cons["notifier"](env.conn, ev)                                                                   # inbox atlansa bile: dedupe anahtarı
    cons["notifier"](env.conn, {**ev, "event_id": "EVT-KOPYA"})
    assert len([n for n in notifications.pending(env.conn) if n["kind"] == "action.unknown"]) == 1


def test_G37_S2_critical_events_are_separate_from_info(env, provider):
    env.grant()
    tid, tok = env.running_task()
    ok = env.propose(tid, tok, "fake.note", key="a", target="note:1", target_type="note")
    env.gw.execute(ok["action_id"], worker_id="w1", token=tok)                                       # bilgi: eylem sonuçlandı
    unk = env.propose(tid, tok, "fake.note", key="b", target="note:2", target_type="note")
    set_modes(provider, send=["do_then_drop"], query=["drop"])
    env.gw.execute(unk["action_id"], worker_id="w1", token=tok)                                      # kritik: sonucu belirsiz
    stop.stop(env.conn, env.clock, "GLOBAL", actor="user")                                           # kritik: durdurma
    tid2, tok2 = env.running_task(worker="w2")
    stop.resume(env.conn, env.clock, "GLOBAL", actor="user")
    env.gw.budget.reserve("system/x", 30_000, ttl_ms=10 ** 9)
    env.conn.execute("UPDATE tool_manifests SET record_json=json_set(record_json,'$.cost_model.estimate_chf',0.5) WHERE tool_id='fake.lookup'")
    paid = env.propose(tid2, tok2, "fake.lookup", worker="w2", target="company:a", target_type="company", query="q")
    env.approve(paid["action_id"])
    tok2 = env.reclaim(tid2, "w2")
    assert env.gw.execute(paid["action_id"], worker_id="w2", token=tok2)["state"] == "DENIED"        # kritik: bütçe sınırı
    dispatch(env)
    crit = {n["kind"] for n in notifications.pending(env.conn, "CRITICAL")}
    info = {n["kind"] for n in notifications.pending(env.conn, "INFO")}
    assert {"action.unknown", "system.stopped", "budget.limit_reached"} <= crit
    assert "action.finalized" in info and not crit & info
    assert all(n["severity"] == "INFO" for n in notifications.pending(env.conn) if n["kind"] in ("action.finalized", "task.completed", "system.resumed"))


def test_G37_S3_critical_delay_is_measured_and_recorded(env, clock):
    for i in range(5):
        stop.stop(env.conn, clock, "TASK", f"T{i}", actor="user")
        clock.advance(120 * (i + 1))                                                                 # dağıtıcı gecikmesi
        dispatch(env)
    s = notifications.delay_stats(env.conn)
    assert s["n"] == 5 and s["max_ms"] == 600 and s["median_ms"] == 360
    measure.record(env.conn, clock, gate="G37", metric="critical_delay_max_ms", value=s["max_ms"], sample_size=s["n"], dataset_sha256="-" * 64, detail=s)
    m = measure.latest(env.conn, "G37", "critical_delay_max_ms")
    assert m["value"] == 600 and m["sample_size"] == 5                                              # eşik yazılmaz; ölçüm kaydedilir


def test_G37_S4_notifications_carry_no_secret_content(env, provider):
    secret = "COK-GIZLI-ICERIK-55120"
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.send", body=secret)
    stop.stop(env.conn, env.clock, "TASK", tid, actor="user", reason=f"içinde {secret} geçen neden")
    dispatch(env)
    rows = [dict(r) for r in env.conn.execute("SELECT * FROM notifications")]
    assert rows and all(secret not in json.dumps(r, ensure_ascii=False) for r in rows)
    assert all(set(r) == {"notification_id", "dedupe_key", "severity", "kind", "subject", "summary", "event_occurred_ms", "created_ms", "delay_ms", "read_ms"} for r in rows)
    assert v["action_id"] in {r["subject"] for r in rows}


# ------------------------------------------------------------------ G39
def ready(env, domain, n, prefix):
    from tests.helpers import task_record
    ids = []
    for i in range(n):
        rec = env.pulse.create_task(task_record(task_id=f"TASK-{prefix}-{i}", owner_domain=domain, project_id=f"P-{domain}"), agent_id="sample_agent", actor="user")
        env.pulse.transition(rec["task_id"], "PLANNED", actor="o", system=True)
        env.pulse.transition(rec["task_id"], "READY", actor="o", system=True)
        env.clock.advance(1)
        ids.append(rec["task_id"])
    return ids


def test_G39_S1_reserved_capacity_for_protected_core_is_not_given_away(env):
    env.pulse.lease_ttl_ms = 10 ** 9
    env.control("allocation.set", {"capacity_total": 3, "domains": {"CORE": {"reserved_slots": 1}}})
    ready(env, "VENTURES", 6, "V")                                                                   # VENTURES kuyruğu dolduruyor
    claimed = [env.pulse.claim_next(f"w{i}") for i in range(4)]
    got = [c["task_id"] for c in claimed if c]
    assert len(got) == 2 and all(t.startswith("TASK-V") for t in got)                                # 3 yerin 1'i CORE'a ayrılı
    (core,) = ready(env, "CORE", 1, "C")                                                             # sonradan gelen CORE işi ayrılan payı alır
    c = env.pulse.claim_next("w9")
    assert c["task_id"] == core
    assert env.pulse.claim_next("w10") is None                                                       # kapasite dolu
    # tahsis değişikliği R4'tür
    from kernel.guardian.approval import ApprovalRejected
    from tests.env import SoftwareSigner
    weak = SoftwareSigner("weak", presence_bound=False)
    env.control("device.enroll", weak.device())
    with pytest.raises(ApprovalRejected):
        env.control("allocation.set", {"capacity_total": 99, "domains": {}}, signer=weak)


def test_G39_S2_reserved_budget_share_cannot_be_reserved_by_other_domain(env):
    env.control("allocation.set", {"capacity_total": 4, "domains": {"CORE": {"reserved_slots": 0, "reserved_budget_rappen": 10_000}}})
    b = env.gw.budget
    b.reserve("system/domain:VENTURES/project:V/task:1", 20_000, ttl_ms=10 ** 9)                     # 300 − 100 (CORE payı) = 200 kullanılabilir
    with pytest.raises(BudgetExceeded, match="CORE alanına ayrılmış pay"):
        b.reserve("system/domain:VENTURES/project:V/task:2", 1, ttl_ms=10 ** 9)
    with pytest.raises(BudgetExceeded, match="CORE alanına ayrılmış pay"):
        b.reserve("system/domain:EVOLUTION/project:E/task:1", 1, ttl_ms=10 ** 9)
    b.reserve("system/domain:CORE/project:C/task:1", 6_000, ttl_ms=10 ** 9)                          # CORE kendi payını kullanır
    with pytest.raises(BudgetExceeded):
        b.reserve("system/domain:VENTURES/project:V/task:3", 1, ttl_ms=10 ** 9)                      # kalan 40 hâlâ CORE'un
    b.reserve("system/domain:CORE/project:C/task:2", 4_000, ttl_ms=10 ** 9)
    assert b.used("system", b.status()["period"]) == 30_000


def test_G39_S3_deferred_work_is_reported_with_reason_and_duration(env, clock):
    env.pulse.lease_ttl_ms = 10 ** 9
    env.control("allocation.set", {"capacity_total": 2, "domains": {"CORE": {"reserved_slots": 1}}})
    v = ready(env, "VENTURES", 3, "V")
    assert env.pulse.claim_next("w1")["task_id"] == v[0]
    assert env.pulse.claim_next("w2") is None
    clock.advance(90_000)
    assert env.pulse.claim_next("w2") is None
    rep = allocation.report(env.conn, clock)
    assert [r["task_id"] for r in rep] == v[1:] and all(r["domain"] == "VENTURES" and "korunmuş alan" in r["reason"] for r in rep)
    assert all(r["waiting_ms"] >= 90_000 and r["times"] >= 2 for r in rep)
    env.control("allocation.set", {"capacity_total": 3, "domains": {"CORE": {"reserved_slots": 1}}})  # kapasite artınca erteleme kalkar
    assert env.pulse.claim_next("w2")["task_id"] == v[1]
    assert [r["task_id"] for r in allocation.report(env.conn, clock)] == v[2:]


def test_no_allocation_configured_means_no_deferral(env):
    ready(env, "VENTURES", 2, "V")
    assert env.pulse.claim_next("w1") and env.pulse.claim_next("w2") and allocation.report(env.conn, env.clock) == []
