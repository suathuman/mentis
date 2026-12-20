"""ADR-142 / MBS-006: yama önerisi MENTIS'in görev sisteminde. Model çağrıları Model Gateway'den (sahte sağlayıcı); gizli test ev dizininde,
modele ve işçiye gitmez; sonuç yalnız öneridir (depo değişmez)."""
import json
import subprocess
import time

import pytest

from domains.evolution import patchwork as P
from kernel.storage import connect
from tests.fake_model import provider_record
from tests.helpers import task_record
from tests.proc import Procs

HIDDEN = {"test_gizli_sayac.py": "from kernel.sayac import iki\n\nGIZLI_ISARET = 'GIZLI-KABUL-4417'\n\ndef test_iki():\n    assert iki() == 2\n"}


@pytest.fixture(autouse=True)
def _git_ortami_temiz(monkeypatch):
    """Commit kancası içinden koşarken GIT_DIR / GIT_INDEX_FILE devralınır; oyuncak depo komutları gerçek deponun index'ine ve
    yapılandırmasına yazar (18.11.2026: index girdileri silindi, core.bare=true oldu). Testteki her git çağrısı temiz ortamda koşar."""
    import os
    for k in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(k)


def _repo(tmp_path):
    r = tmp_path / "depo"
    (r / "kernel").mkdir(parents=True)
    (r / "tests").mkdir()
    (r / "docs/notlar").mkdir(parents=True)
    for f, t in {"kernel/__init__.py": "", "kernel/sayac.py": "def iki():\n    return 1\n", "tests/__init__.py": "", "tests/conftest.py": "",
                 "tests/test_var.py": "from kernel.sayac import iki\n\ndef test_cagrilabilir():\n    assert callable(iki)\n",
                 "docs/notlar/teshis.md": "Çözüm: iki() 2 dönmeli."}.items():
        (r / f).write_text(t)
    g = ["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    subprocess.run(g + ["add", "-A"], check=True)
    subprocess.run(g + ["commit", "-qm", "ilk"], check=True)
    return r


def _edit(old, new):
    return f"Teşhis: sayaç bir dönüyor.\n```python\n# değiştir: kernel/sayac.py\n<<<<<<< ARA\n{old}\n=======\n{new}\n>>>>>>> YENİ\n```\n"


@pytest.fixture
def site(renv, tmp_path):
    renv.control("model_provider.register", {"record": provider_record("core_llm")})
    renv.grant("PERM-MODEL", resource={"provider": "core_llm", "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]}, actions_allowed=["model_call"])
    script, log, repo = tmp_path / "script.json", tmp_path / "log.jsonl", _repo(tmp_path)
    procs = Procs(renv.home)
    yield {"env": renv, "procs": procs, "script": script, "log": log, "repo": repo,
           "penv": {**renv.proc_env(), "MENTIS_FAKE_MODELS": "core_llm", "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_FAKE_MODEL_LOG": str(log),
                    "MENTIS_NO_UI": "1", "MENTIS_PATCH_REPO": str(repo)}}
    procs.cleanup()


def run(site, outputs, tid, hidden_sha=None, timeout=240, crash_after_plan=False, hidden=None, visible=None):
    hidden = hidden or HIDDEN
    env = site["env"]
    d = env.home / P.HIDDEN_ROOT / "T1"
    d.mkdir(parents=True, exist_ok=True)
    for n, t in hidden.items():
        (d / n).write_text(t)
    site["script"].write_text(json.dumps(outputs))
    from domains.core import selfreview
    from kernel.clock import Clock
    c = connect(env.db)
    selfreview.store_help(c, Clock(), json.dumps({"yardim_istekleri": [{"konu": "Sayaç", "soru": f"Sayaç iki yerine bir dönüyor ({tid})."}]}), task_id="TASK-OZ-T")
    h = selfreview.help_requests(c)[-1]
    c.close()
    rec = task_record(task_id=tid, objective="Yama önerisi: sayaç", requested_effects=["model_call"],
                      inputs={"patch": {"problem": "Sayaç iki yerine bir dönüyor.", "base_rev": "HEAD", "hidden_ref": "T1",
                                        "hidden_sha256": hidden_sha or P.hidden_sha(hidden), "visible": ["tests/test_var.py"] if visible is None else visible,
                                        "help_request": {"no": 1, "task": h["task"], "at_ms": h["at_ms"]}},
                              "plan": [{"op": "compute", "steps": 1, "step_ms": 10}] + P.task_plan(3, provider_id=None)})
    env.pulse.create_task(rec, agent_id="sample_agent", actor="user")
    site["procs"].daemon(env=site["penv"])
    if crash_after_plan:                                  # işçi ilk model isteğinden hemen sonra ölür; ikinci işçi görevi kaldığı yerden sürdürür
        once = env.home.parent / "cokme-bir-kez"
        once.mkdir(exist_ok=True)
        w = site["procs"].worker("w0", env={**site["penv"], "MENTIS_CRASH_AT": "worker.model.after_request", "MENTIS_CRASH_ONCE_DIR": str(once)})
        w.wait(120)
    site["procs"].worker("w1", env=site["penv"])
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        c = connect(env.db)
        st = c.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0]
        c.close()
        if st in ("COMPLETED", "FAILED", "CANCELLED"):
            return st
        time.sleep(0.2)
    c = connect(env.db)
    print([tuple(r) for r in c.execute("SELECT kind, decision, substr(reason,1,160) FROM audit_log WHERE subject=? OR kind LIKE 'patch.%' OR kind LIKE 'model%' ORDER BY seq", (tid,))])
    print([tuple(r) for r in c.execute("SELECT state, logical_key FROM model_calls WHERE task_id=?", (tid,))])
    print(c.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0])
    c.close()
    for pr in site["procs"].all:
        pr.kill()
        print("SÜREÇ ÇIKTISI:", (pr.stderr.read() or "")[-3000:])
    return "TIMEOUT"


def test_patch_task_runs_through_gateway_hidden_tests_stay_hidden_and_result_is_only_a_proposal(site):
    env, repo = site["env"], site["repo"]
    before = (repo / "kernel/sayac.py").read_text()
    st = run(site, ["kernel/sayac.py — sayacın tanımı", _edit("    return 1", "    return 3"), _edit("    return 1", "    return 2")], "TASK-YAMA-T1")
    site["procs"].cleanup()
    if st != "COMPLETED":
        c = connect(env.db)
        print([tuple(r) for r in c.execute("SELECT kind, decision, substr(reason,1,200) FROM audit_log WHERE subject='TASK-YAMA-T1' AND kind NOT LIKE 'task.t%' ORDER BY seq")])
        c.close()
    assert st == "COMPLETED"
    c = connect(env.db)
    assert [r[0] for r in c.execute("SELECT decision FROM audit_log WHERE kind='patch.verify' ORDER BY seq")] == ["DENY", "ALLOW"]
    assert c.execute("SELECT COUNT(*) FROM model_calls WHERE task_id='TASK-YAMA-T1' AND state='SUCCEEDED'").fetchone()[0] == 3   # her çağrı geçitten
    c.close()
    d = P.task_dir(env.home, "TASK-YAMA-T1")
    assert "+    return 2" in (d / "oneri.diff").read_text() and json.loads((d / "taban.json").read_text())["hidden"]["passed"] is False
    sent = site["log"].read_text()
    assert "GIZLI-KABUL-4417" not in sent and "test_gizli_sayac" not in sent and "Çözüm: iki() 2" not in sent   # gizli test ve teşhis notu modele gitmedi
    assert "0 geçti, 1 kaldı" in sent                                                                            # gizliden yalnız sayı
    from domains.core import selfreview
    c = connect(env.db)
    y = next(x for x in selfreview.help_requests(c) if "TASK-YAMA-T1" in x["soru"])["yama"]
    assert y["task"] == "TASK-YAMA-T1" and "GEÇTİ" in y["sonuc"]                                      # ölçülmüş sonuç MENTIS'in kendi kanıtına döndü
    assert any("kendi yama denemen" in ln for ln in selfreview.evidence_lines(c, None, 0))
    c.close()
    assert (repo / "kernel/sayac.py").read_text() == before and not subprocess.run(["git", "-C", str(repo), "status", "--porcelain"], capture_output=True, text=True).stdout


def test_patch_task_refuses_when_hidden_tests_changed(site):
    st = run(site, ["kernel/sayac.py"], "TASK-YAMA-T2", hidden_sha="0" * 64, timeout=90)
    site["procs"].cleanup()
    assert st == "FAILED"
    c = connect(site["env"].db)
    assert c.execute("SELECT COUNT(*) FROM model_calls WHERE task_id='TASK-YAMA-T2'").fetchone()[0] == 0           # değerlendirme kurulamadıysa model çağrısı yok
    c.close()


def test_cli_installs_hidden_tests_once_and_opens_task_only_from_mentis_own_help_request(renv, tmp_path):
    from domains.core import selfreview
    from kernel import contracts as C
    from kernel.clock import Clock
    from tests.conftest import run_py
    renv.control("goal.register", {"record": C.load_yaml(C.ROOT / "ops/hedefler/GOAL-CORE.yaml")})

    def cli(*args):
        return run_py(["-m", "apps.cli.main", "--home", str(renv.home), *args], env=renv.proc_env())
    f = tmp_path / "test_gizli_sayac.py"
    f.write_text(HIDDEN["test_gizli_sayac.py"])
    out = cli("yama", "gizli", "T9", str(f))
    assert out.returncode == 0 and P.hidden_sha(HIDDEN) in out.stdout
    assert cli("yama", "gizli", "T9", str(f)).returncode != 0                                     # üzerine yazılmaz
    assert cli("yama", "oner", "--yardim", "1", "--gizli", "T9", "--sha", P.hidden_sha(HIDDEN)).returncode != 0   # MENTIS'in isteği yoksa görev yok
    c = connect(renv.db)
    selfreview.store_help(c, Clock(), json.dumps({"yardim_istekleri": [{"konu": "Sayaç hatası", "soru": "Sayaç iki yerine bir dönüyor, nedenini bulamadım."}]}), task_id="TASK-OZ-X")
    c.close()
    assert cli("yama", "oner", "--yardim", "1", "--gizli", "T9", "--sha", "0" * 64).returncode != 0   # özet tutmuyorsa görev açılmaz
    out = cli("yama", "oner", "--yardim", "1", "--gizli", "T9", "--sha", P.hidden_sha(HIDDEN), "--gorunur", "tests/test_var.py -k 'not yok'",
              "--olcut", "iki() iki dönmeli.")
    assert out.returncode == 0, out.stderr
    c = connect(renv.db)
    rec = json.loads(c.execute("SELECT record_json FROM tasks WHERE task_id LIKE 'TASK-YAMA-%'").fetchone()[0])
    c.close()
    spec = rec["inputs"]["patch"]
    assert spec["problem"] == "Sayaç hatası: Sayaç iki yerine bir dönüyor, nedenini bulamadım." and spec["hidden_ref"] == "T9"
    assert spec["visible"] == ["tests/test_var.py", "-k", "not yok"] and spec["criterion"] == "iki() iki dönmeli."
    assert "GIZLI-KABUL-4417" not in json.dumps(rec, ensure_ascii=False)                           # görev kaydında gizli testin metni yok


def test_problem_text_with_personal_data_or_private_name_is_not_declassified(renv):
    from apps.local_controller.daemon import _patch_declassify
    c = connect(renv.db)
    assert _patch_declassify(c, "RTM-OGRENME-GUNLUK CREATED'da 0 görevle kaldı; MENTIS teşhis edemedi.") is None
    assert "kişisel" in _patch_declassify(c, "Sorun şu: humansuat@example.com adresine giden ...")
    assert "doucee" in _patch_declassify(c, "Doucee girişiminin ritmi takıldı")
    c.close()


def test_patch_task_is_held_before_claim_when_its_provider_share_is_full():
    """MBS-006 canlı bulgu: yama adımı pay ön tutmasında tanınmazsa görev pay doluyken her turda alınıp yeniden bekletiliyordu (döngü).
    Aile tanınınca görev alınmadan sırada bekler (ADR-139, ADR-116)."""
    from kernel.gateways import model as M
    assert M.families(P.task_plan(3, provider_id="claude_code_cli")) == {"claude"}
    assert M.families(P.task_plan(3, provider_id="openai_codex_cli")) == {"openai"}


def test_patch_task_survives_worker_crash_and_reclaim_without_idempotency_conflict(site):
    """MBS-006 canlı bulgu: yeniden alışta hazırlık yeni içerik öğesi üretiyordu; aynı mantıksal anahtarlı model isteği reddediliyor, görev
    her alışta düşüyordu. İşçi plan isteğinden sonra ölür; ikinci işçi aynı öğelerle sürdürür; ücretli çağrı yinelenmez."""
    env = site["env"]
    st = run(site, ["kernel/sayac.py — sayacın tanımı", _edit("    return 1", "    return 2")], "TASK-YAMA-T3", crash_after_plan=True)
    site["procs"].cleanup()
    assert st == "COMPLETED"
    c = connect(env.db)
    calls = c.execute("SELECT logical_key, state FROM model_calls WHERE task_id='TASK-YAMA-T3' ORDER BY created_ms").fetchall()
    c.close()
    assert [(k, s) for k, s in calls] == [("yama:plan#1", "SUCCEEDED"), ("yama:a1#1", "SUCCEEDED")]           # kesintiye rağmen tam iki çağrı
    assert len(site["log"].read_text().splitlines()) == 2                                                     # sağlayıcıya giden çağrı da iki

