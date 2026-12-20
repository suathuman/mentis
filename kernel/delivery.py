"""Teslimat hattı (§14.9, I-27): üretilen iş, ÖNCEDEN sabitlenmiş kabul testlerinden yalıtılmış ortamda geçmeden "teslim edilebilir" sayılmaz.

- Kabul testleri görev kaydındadır ve modele HİÇ gösterilmez; model yalnızca iş tanımını görür. Başarısız denemede modele
  giden geri bildirim testin çıktısıdır (güvenilmeyen veri), testin kendisi değil.
- Üretilen kod güvenilmeyen içeriktir: ağsız, kullanıcının klasörlerini okuyamayan, yalnızca geçici dizine yazabilen bir
  sandbox'ta koşar. Yalıtım önce bir kanaryayla doğrulanır; doğrulanamazsa kod hiç çalıştırılmaz.
- Sonuç bir kanıt kaydıdır (delivery_proofs): tanım, test ve kod özetleri, deneme sayısı, geçti/kaldı.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from kernel.capability_factory.admission import CANARY
from workers.mac_local import sandbox

MAX_CODE_CHARS = 60_000
MAX_ATTEMPTS = 4
_FENCE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.S)
PRIVATE_DIRS = ("Documents", "Desktop", "Downloads", "Library", "Pictures", "Movies", "Music")


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


# Çok dosyalı teslimat (14.11.2026, ADR-135): her kod bloğunun İLK satırı "# dosya: <göreli yol>" ise bloklar bir paket olur.
# Yol güvenliği: yalnız göreli, '..' yok, izinli uzantılar, en çok MAX_FILES dosya ve toplam MAX_CODE_CHARS; sandbox ve testler değişmez.
BUNDLE = "MENTIS-PAKET\n"
MAX_FILES = 16
ALLOWED_EXT = (".py", ".html", ".css", ".js", ".json", ".sql", ".txt", ".md")
_FILE_HDR = re.compile(r"^#\s*dosya:\s*(\S+)\s*$")
_ANY_FENCE = re.compile(r"```[a-zA-Z0-9]*\s*\n(.*?)```", re.S)


def safe_path(rel: str) -> bool:
    p = Path(rel)
    return (not p.is_absolute() and ".." not in p.parts and p.suffix in ALLOWED_EXT and all(part and not part.startswith(".") for part in p.parts)
            and rel != "test_acceptance.py" and len(rel) <= 120)


def extract_files(model_text: str) -> dict[str, str] | None:
    files = {}
    for b in _ANY_FENCE.findall(model_text):
        lines = b.splitlines()
        m = _FILE_HDR.match(lines[0].strip()) if lines else None
        if m:
            if not safe_path(m.group(1)):
                return None
            files[m.group(1)] = "\n".join(lines[1:]).rstrip() + "\n"
    if not files or len(files) > MAX_FILES or sum(len(v) for v in files.values()) > MAX_CODE_CHARS:
        return None
    return files


def extract_code(model_text: str) -> str | None:
    """Model çıktısındaki SON python kod bloğu; bloklar '# dosya:' başlıklıysa çok dosyalı paket. Blok yoksa None: düz metin kod sayılmaz."""
    if any(_FILE_HDR.match((b.splitlines() or [""])[0].strip()) for b in _ANY_FENCE.findall(model_text)):
        files = extract_files(model_text)                   # paket kipi: biri bile güvensizse paketin tamamı reddedilir
        return BUNDLE + json.dumps(files, ensure_ascii=False) if files else None
    blocks = _FENCE.findall(model_text)
    code = blocks[-1].strip() if blocks else None
    return code if code and len(code) <= MAX_CODE_CHARS else None


def _write_solution(w: Path, code: str) -> None:
    if code.startswith(BUNDLE):
        files = json.loads(code[len(BUNDLE):])
        for rel, text in files.items():
            if not safe_path(rel):
                raise ValueError(f"güvensiz dosya yolu: {rel}")
            f = (w / rel).resolve()
            if w.resolve() not in f.parents:
                raise ValueError(f"çalışma dizini dışı: {rel}")
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
    else:
        (w / "solution.py").write_text(code, encoding="utf-8")


def run_acceptance(home: Path, code: str, tests: str, *, timeout: int = 90) -> dict:
    env = {"PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1", "PYTHONHASHSEED": "0"}
    denied = tuple(Path.home() / d for d in PRIVATE_DIRS) + (Path("/Volumes"),)
    with tempfile.TemporaryDirectory() as work:
        w = Path(work)
        _write_solution(w, code)
        (w / "test_acceptance.py").write_text(tests, encoding="utf-8")

        def wrap(argv):
            return sandbox.wrap(home, argv, extra_denied_reads=denied, write_only=w)
        probe = Path.home() / f".mentis-delivery-canary-{os.getpid()}.tmp"
        try:
            c = subprocess.run(wrap([sys.executable, "-B", "-c", CANARY, str(home), "9", str(probe)]), capture_output=True, text=True, timeout=30, cwd=work, env=env)
            canary = json.loads(c.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError, subprocess.SubprocessError):
            canary = {}
        finally:
            probe.unlink(missing_ok=True)
        if not all(canary.get(k) == "blocked" for k in ("network", "dns", "home_read", "user_write")):
            return {"passed": False, "isolation_verified": False, "summary": "yalıtım doğrulanamadı: kod çalıştırılmadı", "output_tail": ""}
        try:
            p = subprocess.run(wrap([sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider", "--no-header", "test_acceptance.py"]),
                               capture_output=True, text=True, errors="replace", timeout=timeout, cwd=work, env=env)
            out, code_ = (p.stdout + ("\n" + p.stderr if p.returncode not in (0, 1) else ""))[-2500:], p.returncode
        except subprocess.TimeoutExpired:
            out, code_ = f"zaman aşımı: testler {timeout} saniyede bitmedi", 124
    last = next((ln for ln in reversed(out.strip().splitlines()) if ln.strip()), "")
    return {"passed": code_ == 0, "isolation_verified": True, "summary": last[:200], "output_tail": out.replace(work, "<calisma>")}
