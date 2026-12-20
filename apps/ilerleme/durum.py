"""İlerleme ekranının durum dosyası: adımlar, şu an yapılan iş, denetim sonuçları, günlük.

Tek kaynak `ilerleme/durum.json` dosyasıdır. Yazma her zaman geçici dosya + yer değiştirme ile yapılır;
ekran yarım yazılmış dosya görmez. Buraya sır, arşiv içeriği ya da müşteri verisi yazılmaz.
"""
from __future__ import annotations

import json
import os
import pathlib
import subprocess
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
PATH = ROOT / "ilerleme" / "durum.json"
STATUSES = ("done", "active", "next", "waiting_user", "planned")
MAX_LOG = 200


def code_id() -> str:
    """Çalışma ağacının (durum dosyası hariç) içerik kimliği. Denetimin tam olarak hangi koda karşı koştuğunu bağlar:
    denetimden sonra tek satır değişirse kimlik değişir ve ekran denetimi 'eski' gösterir."""
    with tempfile.TemporaryDirectory() as d:
        env = {**os.environ, "GIT_INDEX_FILE": os.path.join(d, "index")}
        def run(*a):
            return subprocess.run(["git", *a], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
        run("read-tree", "HEAD")
        run("add", "-A")
        run("rm", "--cached", "-q", "--ignore-unmatch", "ilerleme/durum.json")
        return run("write-tree").stdout.strip()[:12]


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def load(path: pathlib.Path = PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def save(state: dict, path: pathlib.Path = PATH) -> None:
    state["updated_at"] = now_iso()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, path)


def report(state: dict, title: str, body: str) -> None:
    """İş raporu: bir iş bitince yerel rapor ekranında (/rapor) gösterilir. En yeni 40 rapor tutulur; eskiler Git geçmişindedir."""
    state.setdefault("reports", []).append({"at": now_iso(), "title": title[:160], "body": body[:12000]})
    del state["reports"][:-40]


def log(state: dict, text: str, kind: str = "info") -> None:
    state.setdefault("log", []).append({"at": now_iso(), "kind": kind, "text": text})
    del state["log"][:-MAX_LOG]


def set_now(state: dict, text: str, step_id: str | None = None) -> None:
    state["now"] = {"text": text, "step_id": step_id, "since": now_iso()}
    log(state, text, "now")


def set_step(state: dict, step_id: str, status: str, note: str | None = None) -> None:
    if status not in STATUSES:
        raise ValueError(f"geçersiz durum: {status}")
    for phase in state["phases"]:
        for step in phase["steps"]:
            if step["id"] == step_id:
                step["status"] = status
                if note is not None:
                    step["note"] = note
                log(state, f"{step_id} → {status}" + (f": {note}" if note else ""), "step")
                return
    raise KeyError(step_id)


def record_check(state: dict, name: str, ok: bool, detail: str, commit: str = "") -> None:
    state.setdefault("checks", {})[name] = {"ok": ok, "detail": detail, "at": now_iso(), "commit": commit}
    log(state, f"denetim {name}: {'GEÇTİ' if ok else 'BAŞARISIZ'} — {detail}", "check_ok" if ok else "check_bad")
