"""İlerleme ekranının yerel sunucusu. Yalnızca 127.0.0.1'i dinler. Tek yazma yolu fikir kaydıdır (ADR-108): kullanıcının panelden yazdığı
fikir, komut satırındakiyle AYNI yoldan (`mentis fikir`) kaydedilir; sunucu veritabanına kendisi yazmaz. Yazma isteği aynı kökenden gelmeli,
JSON olmalı ve sunucunun o oturum için ürettiği belirteci taşımalıdır (başka bir web sayfası bu adrese istek gönderip fikir ekleyemesin).

Durum dosyasına ek olarak canlı gerçekleri kendisi toplar (son commit'ler, çalışma ağacı, kurulum durumu);
böylece ekrandaki bilgi beyan değil, depodan ve kurulumdan okunan şeydir.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from apps.ilerleme import durum

ROOT = durum.ROOT
INDEX = ROOT / "apps" / "ilerleme" / "index.html"
UNIVERSE = ROOT / "apps" / "ilerleme" / "universe.html"
RAPOR = ROOT / "apps" / "ilerleme" / "rapor.html"
FIKIR = ROOT / "apps" / "ilerleme" / "fikir.html"
ZIHIN = ROOT / "apps" / "ilerleme" / "zihin.html"
TOKEN = __import__("secrets").token_urlsafe(24)
MENTIS = [str(ROOT / "bin" / "mentis")]
_VDIR = ROOT / "apps" / "ilerleme" / "vendor"
VENDOR = {"/vendor/" + f.relative_to(_VDIR).as_posix(): f for f in _VDIR.rglob("*.js")}   # açık liste: yalnızca başlangıçta var olan dosyalar; istekten yol kurulmaz
_cache: dict = {}


def _run(args: list[str], timeout: int = 20) -> str:
    try:
        return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, errors="replace", timeout=timeout).stdout
    except Exception as e:  # ekran, bir alt komut takıldı diye düşmemeli
        return f"HATA: {e}"


def _cached(key: str, ttl: float, fn):
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    val = fn()
    _cache[key] = (time.time(), val)
    return val


def live() -> dict:
    commits = [dict(zip(("hash", "at", "subject"), ln.split("\x1f"), strict=False))
               for ln in _run(["git", "log", "-12", "--format=%h%x1f%cI%x1f%s"]).splitlines() if "\x1f" in ln]
    dirty = [ln for ln in _run(["git", "status", "--short"]).splitlines() if ln.strip() and "ilerleme/durum.json" not in ln]
    status = _cached("status", 30, lambda: _run([str(ROOT / "bin" / "mentis"), "status"], 40))
    m = re.search(r"kök CHF ([\d.]+).*harcanan CHF ([\d.]+)", status)
    return {"commits": commits, "dirty_files": len(dirty), "head": _cached("code", 4, durum.code_id),
            "install": {"profile": (re.search(r"Onay kipi: (\S+)", status) or [None, "bilinmiyor"])[1],
                        "audit": (re.search(r"denetim kaydı: ([^\n]+)", status) or [None, "bilinmiyor"])[1],
                        "stop": (re.search(r"Durdurma: ([^\n]+)", status) or [None, "bilinmiyor"])[1],
                        "last_backup": (re.search(r"Son yedek: (\S+)", status) or [None, "yok"])[1],
                        "recovery_key_pending": "kurtarma anahtarı dosyası hâlâ duruyor" in status,
                        "budget_chf": float(m.group(1)) if m else None, "spent_chf": float(m.group(2)) if m else None},
            "server_time": durum.now_iso()}


def snapshot() -> dict:
    try:
        state = durum.load()
    except Exception as e:
        state = {"error": f"durum dosyası okunamadı: {e}"}
    state["live"] = live()
    return state


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data: blob:")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        port = self.server.server_address[1]
        if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}"):
            return self._send(403, b"forbidden", "text/plain")
        if self.path == "/api":
            return self._send(200, json.dumps(snapshot(), ensure_ascii=False).encode(), "application/json; charset=utf-8")
        if self.path == "/api/graph":
            from apps.ilerleme import graph
            return self._send(200, json.dumps(_cached("graph", 15, graph.build), ensure_ascii=False).encode(), "application/json; charset=utf-8")
        if self.path == "/api/stations":
            from apps.ilerleme import stations
            return self._send(200, json.dumps(_cached("stations", 10, stations.build), ensure_ascii=False).encode(), "application/json; charset=utf-8")
        if self.path.split("?")[0] == "/zihin":
            return self._send(200, ZIHIN.read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/zihin":
            from apps.ilerleme import zihin
            return self._send(200, json.dumps(_cached("zihin", 5, zihin.build), ensure_ascii=False).encode(), "application/json; charset=utf-8")
        if self.path.split("?")[0] == "/fikir":
            return self._send(200, FIKIR.read_bytes(), "text/html; charset=utf-8")
        if self.path == "/api/fikir":
            raw = _run([*MENTIS, "fikir", "--json"], 40)
            try:
                items = json.loads(raw)
            except ValueError:
                items = []
            return self._send(200, json.dumps({"token": TOKEN, "items": items}, ensure_ascii=False).encode(), "application/json; charset=utf-8")
        if self.path.split("?")[0] == "/rapor":
            return self._send(200, RAPOR.read_bytes(), "text/html; charset=utf-8")
        if self.path.split("?")[0] == "/universe":
            return self._send(200, UNIVERSE.read_bytes(), "text/html; charset=utf-8")
        if self.path in VENDOR:
            return self._send(200, VENDOR[self.path].read_bytes(), "text/javascript; charset=utf-8")
        if self.path.split("?")[0] == "/":
            return self._send(200, INDEX.read_bytes(), "text/html; charset=utf-8")
        if self.path == "/favicon.ico":
            return self._send(204, b"", "image/x-icon")
        return self._send(404, b"yok", "text/plain")


    def do_POST(self):
        port = self.server.server_address[1]
        ok_origin = self.headers.get("Origin") in (f"http://127.0.0.1:{port}", f"http://localhost:{port}")
        if self.headers.get("Host") not in (f"127.0.0.1:{port}", f"localhost:{port}") or not ok_origin or self.headers.get("Content-Type", "").split(";")[0] != "application/json" or self.path != "/api/fikir":
            return self._send(403, b"forbidden", "text/plain")
        try:
            n = int(self.headers.get("Content-Length") or 0)
            d = json.loads(self.rfile.read(n)) if 0 < n <= 20_000 else None
        except ValueError:
            d = None
        if not isinstance(d, dict) or d.get("token") != TOKEN:
            return self._send(403, b"forbidden", "text/plain")
        res = handle_idea(d)
        return self._send(200 if res.get("ok") else 400, json.dumps(res, ensure_ascii=False).encode(), "application/json; charset=utf-8")


INTENTS = ("sakla", "arastir", "degerlendir", "uygula")
KINDS = ("is_fikri", "proje", "kisisel_hedef", "arastirma_konusu", "ozellik_istegi", "kaynak", "dusunce")
USER_STAGES = ("onaylandi", "duraklatildi", "reddedildi")


def handle_idea(d: dict, run=subprocess.run) -> dict:
    """Panelden gelen isteği doğrular ve `mentis fikir` komutuna çevirir. Metin komut satırı argümanı olarak değil standart girdiden verilir."""
    if d.get("action") == "stage":
        rid, stage = str(d.get("record_id") or ""), str(d.get("stage") or "")
        if not re.fullmatch(r"[A-Z0-9-]{6,60}", rid) or stage not in USER_STAGES:
            return {"ok": False, "error": "geçersiz kayıt ya da aşama"}
        r = run([*MENTIS, "fikir", "--asama", rid, stage, "--kim", "user:panel", "--acik", str(d.get("note") or "")[:300]], cwd=ROOT, capture_output=True, text=True, timeout=60)
    else:
        text = str(d.get("text") or "").strip()
        if not 10 <= len(text) <= 4000:
            return {"ok": False, "error": "Fikir 10–4000 karakter olmalı."}
        args = [*MENTIS, "fikir", "--stdin", "--kim", "user:panel"]
        if d.get("intent") in INTENTS:
            args += ["--niyet", d["intent"]]
        if d.get("kind") in KINDS:
            args += ["--tur", d["kind"]]
        r = run(args, input=text, cwd=ROOT, capture_output=True, text=True, timeout=90)
    _cache.pop("graph", None)
    return {"ok": r.returncode == 0, "message": (r.stdout or r.stderr or "").strip()[-400:]}


def main() -> int:
    srv = ThreadingHTTPServer(("127.0.0.1", int(os.environ.get("MENTIS_ILERLEME_PORT", "8765"))), H)
    print(f"http://127.0.0.1:{srv.server_address[1]}/", flush=True)
    srv.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
