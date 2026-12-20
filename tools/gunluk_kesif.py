#!/usr/bin/env python3
"""Günlük keşif turu: kayıtlı kaynaklardan yeni talep sinyallerini okur, fırsat adaylarını yeniden değerlendirir.

Yalnızca OKUR (Fetch Gateway üzerinden, kaynakların hız sınırları içinde). Kimseye mesaj göndermez, para harcamaz, model çağırmaz.
Her koşu bugünün tarihine özgü görev kimlikleri üretir; aynı gün ikinci kez çalıştırılırsa aynı görevleri yeniden oluşturmaz.
Kullanım: tools/gunluk_kesif.py            (elle)   ·   zamanlamak için: docs/runbooks/gunluk-kesif.md
"""
from __future__ import annotations

import datetime
import os
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kernel import contracts as C  # noqa: E402

HOME = Path.home() / "Library" / "Application Support" / "MENTIS"
M = str(ROOT / "bin" / "mentis")


def tasks_for(day: datetime.date) -> list[dict]:
    """Görev tanımlarının tek kaynağı ritim üretecidir (kernel/rhythm.py); elle koşu da aynısını kullanır."""
    from kernel import rhythm
    out = rhythm.gen_kesif_gunluk({"goal_id": "GOAL-VENTURES-PROFIT"}, day, None)
    for t in out:
        C.validate("task", t)
    return out


def main() -> int:
    day = datetime.datetime.now(datetime.timezone.utc).date()
    db = sqlite3.connect(f"file:{HOME / 'control.db'}?mode=ro", uri=True)
    have = {r[0] for r in db.execute("SELECT task_id FROM tasks WHERE task_id LIKE 'TASK-GUNLUK-%'")}
    before = db.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0]
    ids = []
    with tempfile.TemporaryDirectory() as d:
        for t in tasks_for(day):
            ids.append(t["task_id"])
            if t["task_id"] in have:
                continue
            f = Path(d) / f"{t['task_id']}.yaml"
            f.write_text(yaml.safe_dump(t, allow_unicode=True, sort_keys=False))
            subprocess.run([M, "task", "create", str(f), "--agent", "sample_agent"], cwd=ROOT, check=True, capture_output=True)
    env = {**os.environ, "MENTIS_NO_UI": "1"}
    daemon = subprocess.Popen([M, "daemon"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    worker = subprocess.Popen([M, "worker", "--worker-id", f"gunluk-{os.getpid()}", "--agent", "sample_agent"], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        q = f"SELECT COUNT(*) FROM tasks WHERE task_id IN ({','.join('?' * len(ids))}) AND state NOT IN ('COMPLETED','FAILED','CANCELLED')"
        end = time.time() + 45 * 60
        while time.time() < end and db.execute(q, ids).fetchone()[0]:
            time.sleep(5)
    finally:
        worker.terminate()
        daemon.terminate()
    states = dict(db.execute(f"SELECT task_id, state FROM tasks WHERE task_id IN ({','.join('?' * len(ids))})", ids).fetchall())
    after = db.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0]
    subprocess.run([M, "ventures", "score"], cwd=ROOT, capture_output=True)
    subprocess.run([str(ROOT / ".venv/bin/python"), "tools/ilerleme.py", "log",
                    f"Günlük keşif {day}: {after - before} yeni fırsat adayı (toplam {after}); görevler: " + ", ".join(f"{k.split('-')[2]}={v}" for k, v in sorted(states.items()))], cwd=ROOT)
    print(f"{day}: yeni fırsat adayı {after - before}, toplam {after}; " + ", ".join(f"{k}={v}" for k, v in sorted(states.items())))
    return 0 if all(v == "COMPLETED" for v in states.values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
