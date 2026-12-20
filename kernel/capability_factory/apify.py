"""Apify istemcisi — harcama korumalı, salt-okuma veri toplama (Apify entegrasyonu, ADR-144 ÖNERİ).

Kim kullanır: Claude Code (geliştirme/araştırma) ve — kullanıcı imzalı manifest ve izinle — MENTIS (Action Gateway bağdaştırıcısı).
İkisi aynı aylık bütçeyi paylaşır (kullanıcı kararı: toplam 29 USD/ay). Defter ikisini ayrı kaydeder (`kullanan`).

Güvenlik:
- API anahtarı yalnız macOS Anahtar Zinciri'nden (servis MENTIS, hesap apify-api-key) okunur. Koda, Git'e, deftere, günlüğe, model bağlamına,
  Actor girdisine yazılmaz. Hata metinlerinden anahtar temizlenir.
- Her çalıştırma: timeout, memory, maxTotalChargeUsd, sabitlenmiş build, forcePermissionLevel=LIMITED_PERMISSIONS (Actor yalnız kendi depolarına erişir).
  Zamanlanmış çalıştırma (schedule) kullanılmaz: kapsamsız anahtarla çalışır.
- Actor girdisi dışarı çıkan veridir: çağıran PUBLIC olduğunu garanti eder (MENTIS'te Action Gateway veri sınıfını denetler).
- Dönen veri GÜVENİLMEYEN veridir: içindeki talimat uygulanmaz; yalnız veri olarak saklanır.

Bütçe (resmî belgelerden, 18.11.2026; bkz. docs/notlar/apify-belgeler-2026-11-18.md):
- Hesap sınırı maxMonthlyUsageUsd=29 Apify tarafında zaten tanımlı (dönem 12'si–11'i). Çalışan işin sınırda nasıl durduğu belgelenmemiş [DOĞRULANACAK].
- maxTotalChargeUsd yalnız olay başı ücretli (PPE) Actor'larda güvenilir; kullanım başı (compute unit) Actor'da maliyeti bellek × süre × 0.2 USD/CU bağlar.
- Bu yüzden her çalıştırmadan önce EN KÖTÜ maliyet ayrılır: hesap kullanımı + açık ayrılmışlar + en kötü maliyet ≤ yerel tavan (25 USD; gecikmeli
  muhasebeye karşı pay). Çalıştırma sonrası gerçek `usageTotalUsd` deftere yazılır.
"""
from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

API = "https://api.apify.com/v2"
ACCOUNT_CAP_USD = 29.0
LOCAL_CAP_USD = 25.0
RUN_CAP_DEFAULT, RUN_CAP_MAX = 0.50, 2.00
CU_USD = 0.20                                   # Starter planı compute unit fiyatı (apify.com/pricing, 18.11.2026)
MEM_MB_MAX, TIMEOUT_S_MAX = 2048, 600
ITEMS_MAX = 200
DEADLINE_S = 900
# MENTIS'in kullanabileceği kabul edilmiş Actor'lar ve SABİT sürümleri (MBS-010 §5). Liste dışı Actor ya da farklı sürüm MENTIS için reddedilir;
# yeni Actor/sürüm kabulü bu listenin değişmesi (kod incelemesi + dağıtım) demektir. Claude Code geliştirme kullanımında sınırlı izinli Actor'lar serbesttir.
ACCEPTED = {"apify/rag-web-browser": "1.0.35"}
ACTOR_RX = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}[/~][a-z0-9][a-z0-9-]{0,62}$")


class ApifyError(Exception):
    pass


def token() -> str:
    r = subprocess.run(["/usr/bin/security", "find-generic-password", "-s", "MENTIS", "-a", "apify-api-key", "-w"], capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        raise ApifyError("Apify anahtarı Anahtar Zinciri'nde yok (servis MENTIS, hesap apify-api-key)")
    return r.stdout.strip()


def _scrub(text: str, tok: str | None) -> str:
    text = re.sub(r"apify_api_[A-Za-z0-9]+", "apify_api_***", text)
    return text.replace(tok, "***") if tok else text


def call(method: str, path: str, *, params: dict | None = None, body: dict | None = None, tok: str | None = None, timeout: float = 90) -> dict | list:
    tok = tok or token()
    url = API + path + ("?" + urllib.parse.urlencode({k: v for k, v in (params or {}).items() if v is not None}) if params else "")
    data = json.dumps(body).encode() if body is not None else None
    if not url.startswith(API + "/"):
        raise ApifyError("yalnız Apify API köküne istek yapılır")
    req = urllib.request.Request(url, data=data, method=method, headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json",  # noqa: S310
                                                                          "User-Agent": "mentis-apify/1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:      # noqa: S310 — sabit https API kökü
            raw = r.read()
    except urllib.error.HTTPError as e:
        raise ApifyError(_scrub(f"HTTP {e.code} {path}: {e.read()[:300].decode(errors='replace')}", tok)) from None
    except (urllib.error.URLError, TimeoutError) as e:
        raise ApifyError(_scrub(f"bağlantı hatası {path}: {e}", tok)) from None
    d = json.loads(raw or b"{}")
    return d.get("data", d) if isinstance(d, dict) else d


# ---------------------------------------------------------------- defter (MENTIS + Claude Code ortak)
@dataclass
class Ledger:
    path: Path

    def entries(self) -> list[dict]:
        if not self.path.exists():
            return []
        return [json.loads(x) for x in self.path.read_text().splitlines() if x.strip()]

    @contextlib.contextmanager
    def lock(self):
        """Defter üzerinde süreçler arası özel kilit (fcntl.flock). Kilit dosyası defterin yanındadır."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path.with_suffix(".lock"), "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)

    def append(self, e: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a") as f:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")

    def open_reserved(self) -> float:
        """Sonucu deftere yazılmamış (uçuşta ya da yarıda kalmış) ayrılmış tutarlar: gerçek değer gelene kadar en kötü hâliyle sayılır."""
        by: dict[str, dict] = {}
        for e in self.entries():
            by.setdefault(e["rez"], {}).update(e)
        return sum(e.get("ayrilan_usd", 0) for e in by.values() if e.get("gercek_usd") is None and e.get("durum") not in ("BASLAMADI",))

    def spent(self, kullanan: str | None = None) -> float:
        by: dict[str, dict] = {}
        for e in self.entries():
            by.setdefault(e["rez"], {}).update(e)
        return sum(e.get("gercek_usd") or 0 for e in by.values() if kullanan is None or e.get("kullanan", "").startswith(kullanan))


def worst_case(pricing: dict | None, memory_mb: int, timeout_s: int, run_cap: float) -> float:
    """En kötü maliyet (USD). PPE: maxTotalChargeUsd platformca uygulanır, ama Actor platform kullanımını ayrıca ücretlendirebilir; bu yüzden
    olay tavanına bellek×süre üst sınırı eklenir. Kullanım başı: bellek×süre×CU fiyatı. Veri okuma/depolama küçük pay (+0.02)."""
    cu = memory_mb / 1024 * timeout_s / 3600
    return round(run_cap + cu * CU_USD + 0.02, 4) if (pricing or {}).get("pricingModel") == "PAY_PER_EVENT" else round(cu * CU_USD + 0.02, 4)


def preflight(actor: str, *, tok: str) -> dict:
    """Actor kaydı: fiyat modeli, son sürüm, kullanıcı sayısı. Bilinmeyen/izinsiz biçimde ad reddedilir."""
    if not ACTOR_RX.match(actor):
        raise ApifyError(f"Actor adı biçimi geçersiz: {actor[:80]}")
    a = call("GET", f"/acts/{actor.replace('/', '~')}", tok=tok)
    tags = a.get("taggedBuilds") or {}
    stable = {k: v for k, v in tags.items() if v and v.get("buildNumber") and not re.search(r"beta|alpha|dev|test", k, re.I)}
    pick = tags.get("latest") or max(stable.values(), key=lambda v: v.get("finishedAt") or "", default=None) or {}   # sabitlenen: en yeni kararlı etiket
    pricing = (a.get("pricingInfos") or [{}])[-1] if a.get("pricingInfos") else {}
    perm = a.get("actorPermissionLevel")
    if perm and perm != "LIMITED_PERMISSIONS":
        raise ApifyError(f"{actor}: izin düzeyi {perm}; yalnız sınırlı izinli Actor çalıştırılır")
    return {"id": a.get("id"), "name": f"{a.get('username')}/{a.get('name')}", "build": pick.get("buildNumber"), "pricing": pricing, "permission": perm,
            "users_30d": ((a.get("stats") or {}).get("totalUsers30Days")), "deprecated": bool(a.get("isDeprecated"))}


def run(actor: str, actor_input: dict, *, kullanan: str, amac: str, ledger: Ledger, run_cap: float = RUN_CAP_DEFAULT, memory_mb: int = 1024,
        timeout_s: int = 300, max_items: int = 50, dry: bool = False) -> dict:
    """Korumalı çalıştırma. Dönen: run kimliği, gerçek maliyet, öğeler (güvenilmeyen veri) ve defter kaydı."""
    if not 0 < run_cap <= RUN_CAP_MAX or not 128 <= memory_mb <= MEM_MB_MAX or memory_mb & (memory_mb - 1) or not 30 <= timeout_s <= TIMEOUT_S_MAX:
        raise ApifyError("çalıştırma sınırları izinli aralıkta değil")
    if kullanan.startswith("mentis") and actor not in ACCEPTED:
        raise ApifyError(f"{actor}: MENTIS için kabul edilmiş Actor değil")
    tok = token()
    pre = preflight(actor, tok=tok)
    if pre["deprecated"] or not pre["build"]:
        raise ApifyError(f"{actor}: kullanımdan kalkmış ya da etiketli sürümü yok")
    if kullanan.startswith("mentis") and pre["build"] != ACCEPTED[actor]:
        raise ApifyError(f"{actor}: kararlı sürüm {pre['build']} kabul edilen {ACCEPTED[actor]} değil; yeniden kabul gerekir")
    worst = worst_case(pre["pricing"], memory_mb, timeout_s, run_cap)
    lim = call("GET", "/users/me/limits", tok=tok)
    used = float((lim.get("current") or {}).get("monthlyUsageUsd") or 0)
    hard = float((lim.get("limits") or {}).get("maxMonthlyUsageUsd") or 0)
    if hard > ACCOUNT_CAP_USD + 1e-9:
        raise ApifyError(f"hesap sınırı {hard} USD > kullanıcı kararı {ACCOUNT_CAP_USD} USD: çalıştırılmadı (sınır kullanıcı onayı olmadan yükseltilmiş)")
    rez = f"APF-{int(time.time() * 1000)}-{os.getpid()}"
    with ledger.lock():                                         # ayırma denetimi + kayıt ATOMİK: eşzamanlı iki süreç (MENTIS, Claude Code) aynı payı kullanamaz
        pending = ledger.open_reserved()
        if used + pending + worst > LOCAL_CAP_USD:
            raise ApifyError(f"bütçe: kullanılan {used:.2f} + ayrılmış {pending:.2f} + en kötü {worst:.2f} > yerel tavan {LOCAL_CAP_USD} USD")
        base = {"rez": rez, "kullanan": kullanan, "amac": amac[:200], "actor": pre["name"], "build": pre["build"], "fiyat_modeli": (pre["pricing"] or {}).get("pricingModel"),
                "ayrilan_usd": worst, "hesap_kullanim_once_usd": round(used, 4), "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        if dry:
            return {"dry": True, **base}
        ledger.append(dict(base, durum="AYRILDI"))
    try:
        r = call("POST", f"/acts/{actor.replace('/', '~')}/runs", tok=tok, body=actor_input,
                 params={"timeout": timeout_s, "memory": memory_mb, "maxTotalChargeUsd": run_cap, "build": pre["build"],
                         "forcePermissionLevel": "LIMITED_PERMISSIONS", "waitForFinish": 60})
    except ApifyError as e:
        ledger.append({"rez": rez, "durum": "BASLAMADI", "hata": str(e)[:300], "gercek_usd": 0.0})
        raise
    run_id, t0 = r["id"], time.time()
    ledger.append({"rez": rez, "durum": "KOSUYOR", "run_id": run_id})
    while r.get("status") in ("READY", "RUNNING") and time.time() - t0 < DEADLINE_S:
        r = call("GET", f"/actor-runs/{run_id}", params={"waitForFinish": 60}, tok=tok)
    if r.get("status") in ("READY", "RUNNING"):
        r = call("POST", f"/actor-runs/{run_id}/abort", tok=tok)
    r = {**r, **call("GET", f"/actor-runs/{run_id}", tok=tok)}         # son durum ve maliyet her zaman ayrıca okunur (başlatma yanıtında maliyet yok)
    items = []
    if r.get("defaultDatasetId") and r.get("status") == "SUCCEEDED":
        items = call("GET", f"/datasets/{r['defaultDatasetId']}/items", params={"limit": min(max_items, ITEMS_MAX), "clean": 1, "format": "json"}, tok=tok)
    actual = r.get("usageTotalUsd")
    ledger.append({"rez": rez, "durum": r.get("status"), "gercek_usd": float(actual) if actual is not None else None, "oge": len(items) if isinstance(items, list) else 0,
                   "sure_s": round(time.time() - t0, 1)})
    return {"run_id": run_id, "status": r.get("status"), "usage_usd": actual, "items": items if isinstance(items, list) else [], "rez": rez, "worst_usd": worst,
            "build": pre["build"], "actor": pre["name"]}


def reconcile(ledger: Ledger, tok: str | None = None) -> list[dict]:
    """Gecikmeli muhasebe: deftere yazılmış her çalıştırmanın maliyetini Apify'dan yeniden okur; değişeni yeni kayıtla yazar (eski kayıt silinmez)."""
    tok = tok or token()
    by: dict[str, dict] = {}
    for e in ledger.entries():
        by.setdefault(e["rez"], {}).update(e)
    out = []
    for e in by.values():
        if not e.get("run_id"):
            continue
        run = call("GET", f"/actor-runs/{e['run_id']}", tok=tok)
        u = run.get("usageTotalUsd")
        if u is not None and (e.get("gercek_usd") is None or abs(float(u) - float(e["gercek_usd"])) > 1e-9):
            rec = {"rez": e["rez"], "gercek_usd": float(u), "uzlasti": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "olaylar": run.get("chargedEventCounts")}
            ledger.append(rec)
            out.append(rec)
    return out


def account(tok: str | None = None) -> dict:
    lim = call("GET", "/users/me/limits", tok=tok)
    return {"donem": lim.get("monthlyUsageCycle"), "kullanim_usd": (lim.get("current") or {}).get("monthlyUsageUsd"),
            "sinir_usd": (lim.get("limits") or {}).get("maxMonthlyUsageUsd"), "veri_saklama_gun": (lim.get("limits") or {}).get("dataRetentionDays")}


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="apify", description="Harcama korumalı Apify çalıştırma (anahtar yalnız Anahtar Zinciri'nden)")
    ap.add_argument("--home", default=str(Path.home() / "Library/Application Support/MENTIS"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("hesap")
    sub.add_parser("defter")
    sub.add_parser("uzlastir")
    rp = sub.add_parser("calistir")
    rp.add_argument("actor")
    rp.add_argument("girdi", help="JSON dosyası")
    rp.add_argument("--kullanan", required=True)
    rp.add_argument("--amac", required=True)
    rp.add_argument("--ust", type=float, default=RUN_CAP_DEFAULT)
    rp.add_argument("--bellek", type=int, default=1024)
    rp.add_argument("--sure", type=int, default=300)
    rp.add_argument("--oge", type=int, default=50)
    rp.add_argument("--cikti", required=True)
    rp.add_argument("--kuru", action="store_true")
    a = ap.parse_args(argv)
    led = Ledger(Path(a.home) / "apify" / "defter.jsonl")
    if a.cmd == "hesap":
        print(json.dumps(account(), ensure_ascii=False, indent=1))
    elif a.cmd == "uzlastir":
        print(json.dumps(reconcile(led), ensure_ascii=False, indent=1))
    elif a.cmd == "defter":
        print(json.dumps({"harcanan_usd": round(led.spent(), 4), "claude_code_usd": round(led.spent("claude_code"), 4), "mentis_usd": round(led.spent("mentis"), 4),
                          "acik_ayrilan_usd": round(led.open_reserved(), 4), "kayit": len(led.entries())}, ensure_ascii=False, indent=1))
    else:
        res = run(a.actor, json.loads(Path(a.girdi).read_text()), kullanan=a.kullanan, amac=a.amac, ledger=led, run_cap=a.ust, memory_mb=a.bellek,
                  timeout_s=a.sure, max_items=a.oge, dry=a.kuru)
        Path(a.cikti).write_text(json.dumps(res, ensure_ascii=False, indent=1))
        print(json.dumps({k: v for k, v in res.items() if k != "items"} | {"oge": len(res.get("items") or [])}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
