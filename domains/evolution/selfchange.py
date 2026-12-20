"""Öz değişim hattı (ADR-088, docs/16 EVOLUTION, G20, I-14): sistemin kendi dosyalarını güvenle değiştirmesinin tek yolu.

Bir değişiklik (yama) ancak şu dört kapıdan geçerse ana dala girer:
1. Yalıtım: yama ayrı bir Git çalışma ağacında ve `oz/...` dalında uygulanır; ana dala doğrudan yazılmaz.
2. Korunan çekirdek: yetki, geçit, görev motoru, depolama, sözleşme, göç, işçi sandbox'ı ve bu dosyanın kendisi DEĞİŞTİRİLEMEZ.
   İlk aşamada yalnızca izinli öneklerdeki (veri, bilgi tabanı, ölçüm seti, arayüz, belge) dosyalar değişebilir.
3. Kabul: denetim komutları (şartname, lint, testler) yalıtılmış ağaçta geçmeden birleştirme olmaz.
4. Geri alma: her değişiklik tek commit'tir ve "Öz değişim:" önekini taşır; `rollback` son öz değişimi `git revert` ile geri alır.
Bu modül yalnızca hattır: yamayı kimin ürettiğine karışmaz ve hiçbir yetki vermez.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

PREFIX = "Öz değişim: "
ALLOWED = ("ops/bilgi/", "ops/ogrenme/", "ops/olcum/", "ops/arastirma/ozel-terimler.yaml", "apps/ilerleme/rapor.html", "apps/ilerleme/universe.html", "apps/ilerleme/index.html", "docs/notlar/")
PROTECTED = ("kernel/", "contracts/", "infrastructure/", "workers/", "apps/cli/", "apps/local_controller/", "tools/", "domains/evolution/selfchange.py", "docs/adr/", "docs/26-", "docs/02-",
             "CLAUDE.md", "Makefile", ".git", "bin/", "tests/", "pyproject.toml", "uv.lock")


class SelfChangeError(Exception):
    pass


def violations(paths: list[str]) -> list[str]:
    """İzinli olmayan ya da korunan yollar. Boş liste: yama kapsam içinde."""
    bad = []
    for p in paths:
        q = p.replace("\\", "/").lstrip("./")
        if ".." in q.split("/") or q.startswith("/") or any(q == x or q.startswith(x) for x in PROTECTED) or not any(q == x or q.startswith(x) for x in ALLOWED):
            bad.append(p)
    return bad


def _clean_env() -> dict:
    """Git ortam değişkenleri temizlenir: bu kod bir commit kancasının içinden de çalışabilir; kancanın GIT_DIR / GIT_INDEX_FILE
    değerleri alt komutları yanlış depoya yönlendirmesin."""
    import os
    return {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, env=_clean_env())
    if check and r.returncode != 0:
        raise SelfChangeError(f"git {' '.join(args[:2])}: {(r.stderr or r.stdout).strip()[:300]}")
    return r


def apply(repo: Path, patch: str, title: str, *, check_cmds: list[list[str]], change_id: str) -> dict:
    """Yamayı yalıtılmış ağaçta dener; dört kapıyı geçerse ana dala tek commit olarak alır. Geçemezse ana dal değişmez."""
    if not 8 <= len(title) <= 120 or not change_id.replace("-", "").isalnum():
        raise SelfChangeError("başlık 8–120 karakter, kimlik harf/rakam olmalı")
    branch = f"oz/{change_id}"
    with tempfile.TemporaryDirectory() as tmp:
        wt = Path(tmp) / "agac"
        _git(repo, "worktree", "add", "-q", "-b", branch, str(wt), "main")
        try:
            (wt.parent / "yama.diff").write_text(patch, encoding="utf-8")
            r = _git(wt, "apply", "--index", "--whitespace=nowarn", str(wt.parent / "yama.diff"), check=False)
            if r.returncode != 0:
                return {"ok": False, "stage": "yama", "reason": f"yama uygulanamadı: {r.stderr.strip()[:200]}", "branch": None}
            paths = [p for p in _git(wt, "diff", "--cached", "--name-only").stdout.splitlines() if p]
            bad = violations(paths)
            if not paths or bad:
                return {"ok": False, "stage": "kapsam", "reason": "korunan ya da izinsiz dosya: " + ", ".join(bad) if bad else "yama boş", "paths": paths, "branch": None}
            for cmd in check_cmds:
                c = subprocess.run(cmd, cwd=wt, capture_output=True, text=True, env=_clean_env())
                if c.returncode != 0:
                    return {"ok": False, "stage": "denetim", "reason": f"{' '.join(cmd[:3])} başarısız: {(c.stdout + c.stderr).strip()[-300:]}", "paths": paths, "branch": None}
            _git(wt, "-c", "user.name=MENTIS", "-c", "user.email=mentis@localhost", "commit", "-q", "--no-verify", "-m", PREFIX + title)
            sha = _git(wt, "rev-parse", "HEAD").stdout.strip()
        finally:
            _git(repo, "worktree", "remove", "--force", str(wt), check=False)
    m = _git(repo, "merge", "-q", "--ff-only", branch, check=False)
    if m.returncode != 0:
        return {"ok": False, "stage": "birlestirme", "reason": f"ana dal ilerlemiş ya da çakışma: {m.stderr.strip()[:200]}", "paths": paths, "branch": branch}
    _git(repo, "branch", "-q", "-D", branch, check=False)
    return {"ok": True, "stage": "tamam", "commit": sha, "paths": paths, "branch": None}


def last_change(repo: Path) -> str | None:
    out = _git(repo, "log", "main", "--format=%H%x1f%s", "-n", "200").stdout.splitlines()
    return next((ln.split("\x1f")[0] for ln in out if ln.split("\x1f")[1].startswith(PREFIX)), None)


def rollback(repo: Path) -> dict:
    """Son öz değişimi geri alır (yeni bir geri alma commit'i; geçmiş silinmez)."""
    sha = last_change(repo)
    if sha is None:
        return {"ok": False, "reason": "geri alınacak öz değişim yok"}
    r = _git(repo, "-c", "user.name=MENTIS", "-c", "user.email=mentis@localhost", "revert", "--no-edit", sha, check=False)
    if r.returncode != 0:
        _git(repo, "revert", "--abort", check=False)
        return {"ok": False, "reason": f"geri alma çakıştı: {r.stderr.strip()[:200]}", "commit": sha}
    return {"ok": True, "reverted": sha, "commit": _git(repo, "rev-parse", "HEAD").stdout.strip()}
