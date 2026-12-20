#!/usr/bin/env python3
"""İlerleme ekranını güncelleyen komut. Kullanım:
  tools/ilerleme.py now "ne yapılıyor" [--step ID]
  tools/ilerleme.py step ID done|active|next|waiting_user|planned [--note "..."]
  tools/ilerleme.py log "metin"
  tools/ilerleme.py check        # make check koşar, sonucu (başarısızlık dahil) ekrana yazar
"""
from __future__ import annotations

import argparse
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from apps.ilerleme import durum  # noqa: E402


def run_check(state: dict) -> bool:
    spec = subprocess.run([str(ROOT / ".venv/bin/python"), "tools/check_spec.py"], cwd=ROOT, capture_output=True, text=True, errors="replace")
    lines = [ln for ln in spec.stdout.strip().splitlines() if ln.strip()]
    commit = durum.code_id()
    durum.record_check(state, "sartname", spec.returncode == 0, " · ".join(lines[-2:]) if lines else "çıktı yok", commit)
    lint = subprocess.run([str(ROOT / ".venv/bin/ruff"), "check", "."], cwd=ROOT, capture_output=True, text=True, errors="replace")
    durum.record_check(state, "lint", lint.returncode == 0, (lint.stdout.strip().splitlines() or ["çıktı yok"])[-1], commit)
    durum.save(state)
    tests = subprocess.run([str(ROOT / ".venv/bin/python"), "-m", "pytest"], cwd=ROOT, capture_output=True, text=True, errors="replace")
    tail = (tests.stdout.strip().splitlines() or ["çıktı yok"])[-1]
    failed = re.findall(r"^FAILED (\S+)", tests.stdout, flags=re.M)[:10]
    durum.record_check(state, "testler", tests.returncode == 0, tail + (" · " + ", ".join(failed) if failed else ""), commit)
    if failed:                                                   # aralıklı hataların nedeni görülebilsin: hata çıktısı tarihli dosyaya (yalnız ekler; eskisi silinmez)
        import time as _t
        logd = ROOT / "ilerleme" / "test-hatalari"
        logd.mkdir(parents=True, exist_ok=True)
        (logd / f"{_t.strftime('%Y%m%d-%H%M%S')}-{commit[:8] if commit else 'x'}.log").write_text(tests.stdout[-60000:], encoding="utf-8")
    return spec.returncode == 0 and lint.returncode == 0 and tests.returncode == 0


def main() -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("now"); p.add_argument("text"); p.add_argument("--step")
    p = sub.add_parser("step"); p.add_argument("id"); p.add_argument("status", choices=durum.STATUSES); p.add_argument("--note")
    p = sub.add_parser("log"); p.add_argument("text")
    p = sub.add_parser("report"); p.add_argument("title"); p.add_argument("file", help="rapor metni (düz metin / basit Markdown)")
    sub.add_parser("check")
    a = ap.parse_args()
    state = durum.load()
    ok = True
    if a.cmd == "now":
        durum.set_now(state, a.text, a.step)
    elif a.cmd == "step":
        durum.set_step(state, a.id, a.status, a.note)
    elif a.cmd == "report":
        from pathlib import Path
        durum.report(state, a.title, Path(a.file).read_text(encoding="utf-8"))
    elif a.cmd == "log":
        durum.log(state, a.text)
    else:
        ok = run_check(state)
    durum.save(state)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
