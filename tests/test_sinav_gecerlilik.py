"""Üretim sınavlarının geçerliliği (ADR-134): sabit testler kendi referans çözümleriyle GEÇİLEBİLİR olmalı; aksi hâlde sınav ölçmez, cezalandırır.
Referanslar modele hiçbir zaman verilmez (ops/sinav'da değil, tests/ altında durur)."""
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from domains.evolution import exams

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("exam", sorted(exams.EXAMS))
def test_reference_solution_passes_the_fixed_tests(exam, tmp_path):
    ref = ROOT / "tests" / "sinav_referans" / exam.lower()
    if (ref / "solution.py").exists():
        shutil.copy(ref / "solution.py", tmp_path / "solution.py")
    else:                                                         # çok dosyalı sınav: referans bir paket
        for d in ref.iterdir():
            shutil.copytree(d, tmp_path / d.name)
    (tmp_path / "test_acceptance.py").write_text(exams.tests(exam), encoding="utf-8")
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_acceptance.py"], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout[-2000:]


@pytest.mark.parametrize("exam", sorted(exams.EXAMS))
def test_exam_task_hides_tests_and_arms_differ_only_in_methods(exam, env):
    a, b = (exams.make_task(exam, arm, env.clock) for arm in exams.ARMS)
    for t in (a, b):
        d = next(o for o in t["inputs"]["plan"] if o["op"] == "deliver")
        assert "def test_" not in d["instruction"] and d["provider_id"] == exams.PROVIDER and d["model_ladder"] == [exams.MODEL]   # testler modele gösterilmez
        assert t["inputs"]["delivery"]["acceptance_tests"] == exams.tests(exam)
    da, db = (next(o for o in t["inputs"]["plan"] if o["op"] == "deliver") for t in (a, b))
    assert da["items"] == ["$y", "$b"] and db["items"] == [] and da["instruction"].startswith(exams.spec(exam)) and db["instruction"].startswith(exams.spec(exam))
    assert "sinav_referans" not in str(a) and "sinav_referans" not in str(b)


def test_export_writes_code_tests_and_readme_and_never_overwrites(env, tmp_path):
    from kernel import content, rhythm
    env.pulse.create_task(rhythm._core_task("TASK-SINAV-A-YONTEMSIZ-2026-11-14", "s", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10}]), agent_id="sample_agent", actor="user")
    item = content.put(env.conn, env.clock, env.keys, "def run_pipeline(*a, **k): pass\n", data_class="PUBLIC", domain="CORE", project_id="PRJ-DEMO", origin="MODEL", trusted=False, source_ref="t")
    env.conn.execute("INSERT INTO delivery_proofs VALUES ('DPRF-1','TASK-SINAV-A-YONTEMSIZ-2026-11-14','[]','s','t','c',?,1,1,1,'11 passed',1)", (item,))
    env.conn.commit()
    got = exams.export_components(env.conn, env.keys, tmp_path / "b")
    assert len(got) == 1 and {p.name for p in Path(got[0]).iterdir()} == {"solution.py", "test_acceptance.py", "README.md"}
    assert "ÖLÇÜLMEDİ" in (Path(got[0]) / "README.md").read_text() and exams.export_components(env.conn, env.keys, tmp_path / "b") == []


def test_skill_from_exam_has_all_required_fields_and_is_registered_once(env):
    from kernel import rhythm
    env.pulse.create_task(rhythm._core_task("TASK-SINAV-D-YONTEMSIZ-2026-11-14", "s", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10}]), agent_id="sample_agent", actor="user")
    env.conn.execute("INSERT INTO delivery_proofs VALUES ('DPRF-9','TASK-SINAV-D-YONTEMSIZ-2026-11-14','[]','s','t','c','x',1,1,1,'9 passed',1)")
    env.conn.commit()
    assert exams.register_skills(env.conn, env.clock) == ["SKL-SINAV-D"] and exams.register_skills(env.conn, env.clock) == []
    import json as _j
    card = _j.loads(env.conn.execute("SELECT card_json FROM skills WHERE skill_id='SKL-SINAV-D'").fetchone()[0])
    for k in ("girdi", "cikti", "calisma_kosullari", "gereken_izinler", "bagimliliklar", "test_sonucu", "surum", "geri_alma", "dogrulanmis_sinirlar", "dogrulanmamis"):
        assert card[k], k
    assert "DPRF-9" in card["surum"] and "ölçülmedi" in env.conn.execute("SELECT note FROM skill_tests WHERE skill_id='SKL-SINAV-D'").fetchone()[0]
