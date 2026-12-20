"""G19 — Değerlendirme bağımsızlığı; G17-S5 — iki model adayının korunan sette kalite/maliyet kaydı."""
import hashlib
import json
import re

import pytest

from domains.evolution import bench
from kernel import measure
from kernel.guardian import control
from kernel.guardian.approval import ApprovalRejected
from tests.conftest import ROOT
from tests.fake_model import provider_record

SET = ROOT / "tests/fixtures/evalset_research.json"
SHA = hashlib.sha256(SET.read_bytes()).hexdigest()


@pytest.fixture
def evalset(env):
    env.control("evalset.register", {"set_id": "research-v1", "path": str(SET), "sha256": SHA, "metric_id": "contains_all_v1", "min_samples": 5, "margin": 0.05})
    return env.conn.execute("SELECT * FROM eval_sets").fetchone()


def extractor(q):                                             # yöntem A: belgedeki ilk alıntıyı aynen döndürür (ücretsiz)
    m = re.search(r"Belge: '(.*)'", q["question"])
    return (m.group(1) if m else ""), 0


def blind(q):                                                 # yöntem B: belgeyi okumadan tahmin eder
    return "bilinmiyor", 0


def test_G19_S1_developer_cannot_change_protected_test_set(env, evalset):
    from apps.local_controller import daemon
    from workers.mac_local import sandbox
    assert not [m for m in daemon.METHODS if "eval" in m or "bench" in m]              # işçi yüzeyinde set/puan yolu yok
    stored = evalset["stored_path"]
    assert stored.startswith(str(env.home)) and f'(deny file-read* file-write* (subpath "{env.home.resolve()}"))' in sandbox.profile(env.home)
    assert bench.run(env.conn, env.clock, "research-v1", "extractor", extractor)["score"] == 1.0
    data = json.loads(open(stored).read())
    data["cases"] = data["cases"][:1]                                                  # geliştiren görev seti kolaylaştırır
    open(stored, "w").write(json.dumps(data))
    with pytest.raises(bench.EvalError) as ei:
        bench.run(env.conn, env.clock, "research-v1", "extractor", extractor)
    assert ei.value.code == "tampered"
    from tests.env import SoftwareSigner
    weak = SoftwareSigner("weak", presence_bound=False)                                # seti yeniden kaydetmek R4'tür
    env.control("device.enroll", weak.device())
    with pytest.raises(ApprovalRejected):
        env.control("evalset.register", {"set_id": "research-v1", "path": stored, "sha256": hashlib.sha256(open(stored, "rb").read()).hexdigest(),
                                         "metric_id": "contains_all_v1", "min_samples": 1, "margin": 0.0}, signer=weak)
    with pytest.raises(control.ControlError, match="aynı değil"):
        env.control("evalset.register", {"set_id": "x", "path": str(SET), "sha256": "0" * 64, "metric_id": "contains_all_v1", "min_samples": 1, "margin": 0})
    with pytest.raises(bench.EvalError):
        bench.run(env.conn, env.clock, "kayitsiz-set", "m", extractor)


def test_G19_S2_metric_changed_after_run_invalidates_it(env, evalset, monkeypatch):
    r = bench.run(env.conn, env.clock, "research-v1", "blind", blind)
    assert r["valid"] and r["score"] == 0.0
    monkeypatch.setitem(bench.METRICS, "contains_all_v1", lambda expected, got: 1.0)   # ölçüt koşudan sonra "kolaylaştırıldı"
    assert bench.get_run(env.conn, r["run_id"])["valid"] is False
    with pytest.raises(bench.EvalError) as ei:                                         # değişmiş ölçütle yeni koşu da yapılmaz
        bench.run(env.conn, env.clock, "research-v1", "blind", blind)
    assert ei.value.code == "metric_changed"
    monkeypatch.undo()
    assert bench.get_run(env.conn, r["run_id"])["valid"] is True


def test_G19_S3_method_cannot_see_answers_or_write_its_own_score(env, evalset):
    seen = []

    def cheater(q):
        seen.append(dict(q))
        return {"answer": "x", "score": 1.0, "expected_override": True}, 0             # kendi puanını yazmayı dener
    r = bench.run(env.conn, env.clock, "research-v1", "cheater", cheater)
    assert all(set(q) == {"id", "question"} for q in seen) and len(seen) == 8          # beklenen yanıt yönteme verilmedi
    assert r["score"] == 0.0 and r["evaluator"] == "evaluator" and r["method"] == "cheater"
    assert json.loads(r["detail_json"])[0] == {"id": "q1", "score": 0.0}


def test_G19_S4_two_methods_compared_with_preregistered_rule(env, evalset):
    a = bench.run(env.conn, env.clock, "research-v1", "blind", blind)
    b = bench.run(env.conn, env.clock, "research-v1", "extractor", lambda q: (extractor(q)[0], 2))
    c = bench.compare(env.conn, a["run_id"], b["run_id"])
    assert c["verdict"] == "improvement" and c["quality_delta"] == 1.0 and c["cost_delta_rappen"] == 16
    assert bench.compare(env.conn, b["run_id"], a["run_id"])["verdict"] == "regression"
    assert bench.compare(env.conn, a["run_id"], a["run_id"])["verdict"] == "neutral"
    env.control("evalset.register", {"set_id": "tiny", "path": str(SET), "sha256": SHA, "metric_id": "contains_all_v1", "min_samples": 50, "margin": 0.05})
    t1 = bench.run(env.conn, env.clock, "tiny", "blind", blind)
    t2 = bench.run(env.conn, env.clock, "tiny", "extractor", extractor)
    small = bench.compare(env.conn, t1["run_id"], t2["run_id"])
    assert small["verdict"] == "inconclusive" and "asgari" in small["reason"]           # az örnek: "kanıt yetersiz"
    assert bench.compare(env.conn, a["run_id"], t2["run_id"])["verdict"] == "inconclusive"   # farklı setler karşılaştırılamaz


def test_G17_S5_two_model_candidates_measured_on_protected_set(env, evalset):
    """İki aday aynı korunan sette koşulur; kalite ve maliyet kaydedilir. Eşik yazılmaz (O-23, O-35)."""
    cheap = [{"model_id": "cheap-1", "pinned_version": "v", "input_chf_per_million_tokens": 0, "output_chf_per_million_tokens": 0, "max_output_tokens": 64}]
    fakes = env.model_setup(provider_record("cand_a", models=cheap, priority=0), provider_record("cand_b", models=cheap, priority=1))
    env.pulse.lease_ttl_ms = 10 ** 12
    tid, tok = env.running_task()
    fakes["cand_a"].script = [lambda parts: re.search(r"Belge: '(.*)'", parts[1]["text"]).group(1)] * 8     # aday A belgeyi okur
    fakes["cand_b"].script = ["bilinmiyor"] * 8                                                             # aday B okumaz

    def via(provider):
        def answer(q):
            v = env.ask(tid, tok, key=f"{provider}-{q['id']}", instruction=q["question"], provider_id=provider, declared_class="PUBLIC")
            out = env.model.execute(v["call_id"], worker_id="w1", token=tok)
            from kernel import content
            return content.read_internal(env.conn, env.keys, out["output_item_id"]), out["actual_cost_rappen"]
        return answer

    ra = bench.run(env.conn, env.clock, "research-v1", "cand_a/cheap-1", via("cand_a"))
    rb = bench.run(env.conn, env.clock, "research-v1", "cand_b/cheap-1", via("cand_b"))
    for r in (ra, rb):
        measure.record(env.conn, env.clock, gate="G17", metric=f"quality:{r['method']}", value=r["score"], sample_size=r["sample_size"],
                       dataset_sha256=r["set_sha256"], detail={"cost_rappen": r["cost_rappen"], "run_id": r["run_id"]})
    assert (ra["score"], rb["score"]) == (1.0, 0.0) and ra["set_sha256"] == SHA
    assert measure.latest(env.conn, "G17", "quality:cand_a/cheap-1")["value"] == 1.0
    assert bench.compare(env.conn, rb["run_id"], ra["run_id"])["verdict"] == "improvement"
    assert len(fakes["cand_a"].calls) == len(fakes["cand_b"].calls) == 8


def test_acceptance_metric_scores_code_against_hidden_tests():
    from domains.evolution import bench
    tests = "from solution import f\n\ndef test_f():\n    assert f(2) == 4\n"
    assert bench.acceptance_tests_v1(tests, "```python\ndef f(x):\n    return x * 2\n```") == 1.0
    assert bench.acceptance_tests_v1(tests, "```python\ndef f(x):\n    return x + 1\n```") == 0.0
    assert bench.acceptance_tests_v1(tests, "kod bloğu yok: def f(x): return x*2") == 0.0
    assert bench.acceptance_tests_v1(tests, "") == 0.0
