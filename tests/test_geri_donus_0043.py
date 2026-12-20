"""Göç 43 → 42 geri dönüşü (ADR-139, canlıya geçiş paketi §4): YENİ kodun yazdığı v43 veritabanında geri dönüş betiği
kayıtları önce dışa aktarır, sonra şemayı indirir; ardından ESKİ kod (taban commit, git archive ile geçici dizine) aynı
veritabanını hatasız açar. Prova ağacındaki elle eklenen testin kalıcı, yoldan bağımsız hâli (MBS-005 §3)."""
import json
import os
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from tests.test_pay_denetimi import _seed, _setup

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "docs/notlar/MBS-004-geri-donus-0043.sh"
BASE = "132b8e8"   # 0043 öncesi son commit (şema 42)


def _old_code(tmp_path) -> Path:
    if subprocess.run(["git", "-C", str(ROOT), "cat-file", "-e", f"{BASE}^{{commit}}"], capture_output=True).returncode:
        pytest.skip(f"taban commit {BASE} bu depoda yok")
    dst = tmp_path / "eski"
    dst.mkdir()
    arc = subprocess.run(["git", "-C", str(ROOT), "archive", BASE, "kernel", "infrastructure", "domains", "workers"],
                         capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(dst)], input=arc, check=True)
    return dst


def test_rollback_script_exports_then_downgrades_and_old_code_opens_the_db(env, tmp_path):
    from tools import deney_pay
    _setup(env, budget=1000)
    _seed(env, 1000)
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("kamu notu", "PUBLIC"))
    assert env.model.execute(v["call_id"], worker_id="w1", token=tok)["deferred"]          # tutulan çağrı, PAUSED görev
    env.conn.execute("UPDATE meta SET value=? WHERE key='claude_budget'", (json.dumps({"input_tokens_per_day": 10_000}),))
    env.conn.commit()
    env.control("usage.reserve", deney_pay.reserve_payload("DENEY-GD", "claude", 500, 3_600_000))
    _seed(env, None, state="DISPATCHED", reserved=700)                                     # uçuşta rezervasyonlu çağrı
    db = env.conn.execute("PRAGMA database_list").fetchone()["file"]
    env.conn.commit()
    c = sqlite3.connect(db)
    c.executescript((ROOT / "docs/notlar/MBS-015-geri-donus-0044.sql").read_text())            # baş sürüm 44 (talep hattı): 43'e indir; bu test v43 veritabanını sınar
    n_exp = c.execute("SELECT COUNT(*) FROM experiment_usage").fetchone()[0]
    n_res = c.execute("SELECT COUNT(*) FROM model_calls WHERE reserved_input_tokens IS NOT NULL OR dispatched_ms IS NOT NULL").fetchone()[0]
    n_calls = c.execute("SELECT COUNT(*) FROM model_calls").fetchone()[0]
    n_tasks = c.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
    c.close()
    env.conn.close()
    assert n_exp >= 1 and n_res >= 1

    out = tmp_path / "disa-aktarim"
    r = subprocess.run(["bash", str(SCRIPT), db, str(out)], env={**os.environ, "GERI_TEST": "1"}, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    sql = (out / "experiment_usage.sql").read_text()
    assert sql.count("INSERT INTO") == n_exp                                                # deney kayıtları kaybolmadı
    assert len((out / "model_calls_rezervasyon.csv").read_text().strip().splitlines()) == n_res + 1
    assert (out / "SHA256SUMS").exists()
    again = subprocess.run(["bash", str(SCRIPT), db, str(out)], env={**os.environ, "GERI_TEST": "1"}, capture_output=True, text=True)
    assert again.returncode != 0                                                            # dışa aktarımın üzerine yazmaz

    c = sqlite3.connect(db)
    assert c.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] == 42
    assert c.execute("SELECT COUNT(*) FROM model_calls").fetchone()[0] == n_calls          # diğer kayıtlar yerinde
    assert c.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == n_tasks
    c.close()

    old = _old_code(tmp_path)
    code = ("import json; from kernel.storage.migrate import migrate; from kernel.storage import connect; from kernel.gateways import model as M;"
            f"r=migrate({db!r}); c=connect({db!r});"
            "print(json.dumps({'mig': r, 'used': M.claude_used_24h(c, 0), 'blocked': M.claude_blocked(c, 0)}))")
    r = subprocess.run([sys.executable, "-c", code], cwd=old, env={"PYTHONPATH": str(old), "PATH": "/usr/bin:/bin"},
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    res = json.loads(r.stdout)
    assert res["mig"]["from"] == 42 == res["mig"]["to"]                                    # eski kod göç denemez, açar
