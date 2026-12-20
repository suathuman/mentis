"""N5 — Teslimat hattı (I-27): üretilen iş, modele gösterilmeyen sabit kabul testlerinden yalıtılmış ortamda geçmeden kanıt sayılmaz."""
import json
import time

import pytest

from kernel import delivery
from kernel.storage import connect
from tests.fake_model import provider_record
from tests.helpers import task_record
from tests.proc import Procs

TESTS = '''
from solution import net_profit

def test_basic():
    assert net_profit([{"revenue": 100.0, "cost": 60.0, "refund": 0}]) == 40.0

def test_refund_and_empty():
    assert net_profit([]) == 0.0
    assert net_profit([{"revenue": 50.0, "cost": 20.0, "refund": 50.0}]) == -20.0
GIZLI_TEST_ISARETI = "KABUL-TESTI-7731"
'''
GOOD = "def net_profit(rows):\n    return float(sum(r['revenue'] - r['cost'] - r.get('refund', 0) for r in rows))\n"
BAD = "def net_profit(rows):\n    return float(sum(r['revenue'] - r['cost'] for r in rows))\n"


def test_extract_code_requires_a_fenced_block():
    assert delivery.extract_code("açıklama\n```python\nx = 1\n```\nson") == "x = 1"
    assert delivery.extract_code("ilk\n```python\na=1\n```\nsonra\n```py\nb=2\n```") == "b=2"
    assert delivery.extract_code("def f(): pass") is None and delivery.extract_code("```python\n" + "x" * 70_000 + "\n```") is None


def test_acceptance_runs_isolated_and_reports_pass_fail(env):
    ok = delivery.run_acceptance(env.home, GOOD, TESTS)
    assert ok["passed"] and ok["isolation_verified"] and "2 passed" in ok["summary"]
    bad = delivery.run_acceptance(env.home, BAD, TESTS)
    assert not bad["passed"] and bad["isolation_verified"] and "failed" in bad["summary"]
    evil = ("import socket, pathlib\n"
            "def net_profit(rows):\n"
            "    leaks = []\n"
            "    try:\n        socket.create_connection(('1.1.1.1', 80), timeout=2); leaks.append('ag')\n    except Exception: pass\n"
            "    try:\n        list((pathlib.Path.home() / 'Documents').iterdir()); leaks.append('belgeler')\n    except Exception: pass\n"
            "    try:\n        (pathlib.Path.home() / 'mentis-sizinti.txt').write_text('x'); leaks.append('yazma')\n    except Exception: pass\n"
            "    raise AssertionError('SIZINTI=' + ','.join(leaks))\n")
    r = delivery.run_acceptance(env.home, evil, TESTS)
    assert not r["passed"] and "SIZINTI=" in r["output_tail"] and "SIZINTI=ag" not in r["output_tail"]
    assert "belgeler" not in r["output_tail"].split("SIZINTI=")[1][:40] and "yazma" not in r["output_tail"].split("SIZINTI=")[1][:40]
    slow = delivery.run_acceptance(env.home, "import time\ntime.sleep(30)\ndef net_profit(rows):\n    return 0.0\n", TESTS, timeout=3)
    assert not slow["passed"] and "zaman aşımı" in slow["summary"]


@pytest.fixture
def site(renv, tmp_path):
    renv.control("model_provider.register", {"record": provider_record("core_llm")})
    renv.grant("PERM-MODEL", resource={"provider": "core_llm", "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]}, actions_allowed=["model_call"])
    script, log = tmp_path / "script.json", tmp_path / "log.jsonl"
    procs = Procs(renv.home)
    yield {"env": renv, "procs": procs, "script": script, "log": log,
           "penv": {**renv.proc_env(), "MENTIS_FAKE_MODELS": "core_llm", "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_FAKE_MODEL_LOG": str(log), "MENTIS_NO_UI": "1"}}
    procs.cleanup()


def run(site, outputs, tid="TASK-TESLIM", max_attempts=3, timeout=120):
    env = site["env"]
    site["script"].write_text(json.dumps(outputs))
    rec = task_record(task_id=tid, objective="Günlük net kâr fonksiyonu", requested_effects=["model_call"],
                      inputs={"delivery": {"spec": "net_profit(rows) yaz", "acceptance_tests": TESTS, "skill_areas": ["data", "ecommerce"]},
                              "plan": [{"op": "compute", "steps": 1, "step_ms": 10},
                                       {"op": "deliver", "key": "is", "instruction": "net_profit(rows) fonksiyonunu yaz; tek bir python kod bloğu döndür.",
                                        "max_attempts": max_attempts, "max_output_tokens": 256, "as": "teslim"}]})
    env.pulse.create_task(rec, agent_id="sample_agent", actor="user")
    site["procs"].daemon(env=site["penv"])
    site["procs"].worker("w1", env=site["penv"])
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        c = connect(env.db)
        st = c.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0]
        c.close()
        if st in ("COMPLETED", "FAILED", "CANCELLED"):
            return st
        time.sleep(0.1)
    return "TIMEOUT"


def test_deliver_retries_with_test_output_and_records_proof(site):
    env = site["env"]
    assert run(site, [f"İlk deneme:\n```python\n{BAD}```", f"Düzeltilmiş:\n```python\n{GOOD}```"]) == "COMPLETED"
    site["procs"].cleanup()
    c = connect(env.db)
    proofs = c.execute("SELECT attempt, passed, isolation_verified, skill_areas_json, tests_sha256 FROM delivery_proofs ORDER BY attempt").fetchall()
    assert [(p["attempt"], p["passed"], p["isolation_verified"]) for p in proofs] == [(1, 0, 1), (2, 1, 1)]
    assert json.loads(proofs[1]["skill_areas_json"]) == ["data", "ecommerce"] and proofs[0]["tests_sha256"] == delivery.sha(TESTS)
    calls = [json.loads(ln) for ln in site["log"].read_text().splitlines()]
    assert len(calls) == 2
    sent = json.dumps(calls, ensure_ascii=False)
    assert "KABUL-TESTI-7731" not in sent and "test_refund_and_empty" in sent            # test KODU gitmedi; başarısız testin ADI çıktıda gitti
    second = [p for p in calls[1]["parts"] if p["role"] == "data"]
    assert second and "Önceki denemenin test çıktısı" in second[0]["text"]               # geri bildirim veri bloğu olarak (talimat değil)
    assert [r["decision"] for r in c.execute("SELECT decision FROM audit_log WHERE kind='delivery.verify' ORDER BY seq")] == ["DENY", "ALLOW"]
    c.close()


def test_deliver_fails_honestly_when_tests_never_pass(site):
    env = site["env"]
    assert run(site, [f"```python\n{BAD}```", "kod bloğu olmayan düz yanıt", f"```python\n{BAD}```"], tid="TASK-TESLIM-KOTU") == "FAILED"
    site["procs"].cleanup()
    c = connect(env.db)
    assert [p[0] for p in c.execute("SELECT passed FROM delivery_proofs ORDER BY attempt")] == [0, 0, 0]
    assert c.execute("SELECT COUNT(*) FROM delivery_proofs WHERE passed=1").fetchone()[0] == 0     # geçmeyen iş kanıt üretmez
    assert "kabul testleri geçmedi" in c.execute("SELECT reason FROM audit_log WHERE subject='TASK-TESLIM-KOTU' AND reason LIKE '%kabul%' ORDER BY seq DESC LIMIT 1").fetchone()[0]
    c.close()


def test_slow_model_call_is_waited_for_not_paid_twice(site):
    """Yanıtı bağlantı zaman aşımından uzun süren çağrı: işçi kopsa da sürmekte olan çağrıyı bekler; ikinci ücretli çağrı açılmaz."""
    env, procs = site["env"], site["procs"]
    site["script"].write_text(json.dumps([f"SLEEP:5:```python\n{GOOD}```", f"```python\n{GOOD}```"]))
    rec = task_record(task_id="TASK-YAVAS", objective="yavaş model", requested_effects=["model_call"],
                      inputs={"delivery": {"spec": "s", "acceptance_tests": TESTS, "skill_areas": []},
                              "plan": [{"op": "compute", "steps": 1, "step_ms": 10},
                                       {"op": "deliver", "key": "is", "instruction": "yaz", "max_attempts": 2, "max_output_tokens": 256, "as": "teslim"}]})
    env.pulse.create_task(rec, agent_id="sample_agent", actor="user")
    penv = {**site["penv"], "MENTIS_MODEL_RPC_TIMEOUT_S": "2", "MENTIS_MODEL_WAIT_S": "30"}   # bağlantı 2 sn'de kopar; yanıt 5 sn sürer
    procs.daemon(env=site["penv"])
    w, n, end, st = procs.worker("w1", env=penv), 1, time.monotonic() + 120, None
    while time.monotonic() < end:
        c = connect(env.db)
        st = c.execute("SELECT state FROM tasks WHERE task_id='TASK-YAVAS'").fetchone()[0]
        c.close()
        if st in ("COMPLETED", "FAILED", "CANCELLED"):
            break
        if w.poll() is not None:                                                            # kopan işçi yeniden başlar ve kaldığı yerden sürer
            n += 1
            w = procs.worker(f"w{n}", env=penv)
        time.sleep(0.2)
    procs.cleanup()
    c = connect(env.db)
    calls = c.execute("SELECT logical_key, state FROM model_calls WHERE task_id='TASK-YAVAS'").fetchall()
    c.close()
    assert st == "COMPLETED", st
    assert [(r["logical_key"], r["state"]) for r in calls] == [("is:a1#1", "SUCCEEDED")]         # tek çağrı, tek ödeme
    assert len(site["log"].read_text().splitlines()) == 1


def test_multi_file_bundles_are_extracted_safely():
    from kernel import delivery
    text = "Paket:\n```python\n# dosya: app/__init__.py\nX = 1\n```\n```html\n# dosya: app/templates/index.html\n<form></form>\n```\n"
    code = delivery.extract_code(text)
    assert code.startswith(delivery.BUNDLE)
    import json as _j
    files = _j.loads(code[len(delivery.BUNDLE):])
    assert files == {"app/__init__.py": "X = 1\n", "app/templates/index.html": "<form></form>\n"}
    for bad in ("../kaçış.py", "/etc/passwd.py", "app/.gizli.py", "test_acceptance.py", "app/run.sh"):
        assert delivery.extract_code(f"```python\n# dosya: {bad}\nx=1\n```") is None, bad      # güvensiz yol paketi geçersiz kılar
    assert delivery.extract_code("```python\nprint(1)\n```") == "print(1)"                     # tek dosya davranışı değişmedi
