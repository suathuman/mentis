"""Yetenek keşfi (MBS-012 §3, ADR-148): MENTIS KENDİ ihtiyacından yola çıkıp MCP Registry'de aday araç arar, adayları kodla puanlar ve
`KESFEDILDI → DEGERLENDIRILDI` kaydı yazar. Hiçbir paket kurulmaz, hiçbir uzak sunucu çağrılmaz, hiçbir araç çalıştırılmaz: yalnız registry'nin
salt-okuma kayıtları (imzalı SRC-MCP-REGISTRY, Fetch Gateway) okunur. Bağdaştırıcı yalnız PLAN olarak önerilir ve yalnız anahtarsız, salt-okuma,
uzak (kurulum gerektirmeyen) adaylar için; planın uygulanması ayrı geliştirme + manifest + kullanıcı imzası ister.

İhtiyaç kaynağı (uydurma yok): araç yönlendiricinin "model_okuma" ve "arac_yok" kararları ile sayfa aracının hiçbir sayfayı açamadığı
("ulasilamadi") iddialar — yani bir iddiayı doğrulayacak imzalı ücretsiz kaynak ya da araç bulunamayan durumlar (v21: Apify hazırken yönlendirici
"apify" döndürdüğü için yalnız "model_okuma"ya bakan sayaç hiç ihtiyaç bulamıyordu). Her iddia bir kez sayılır (takip kalemleri iddiaları taşır). Arama terimi yalnız kamuya açık iki parçadan türetilir: iddia türü (sabit sözlükten) ve kaynak alan adının ana etiketi.
"""
from __future__ import annotations

import datetime
import json
import re
import sqlite3
from urllib.parse import quote, urlsplit

META_KEY = "yetenek_adaylari"
SOURCE_ID = "SRC-MCP-REGISTRY"
URL = "https://registry.modelcontextprotocol.io/v0.1/servers?search={q}&limit=20"
MAX_NEEDS = 4
KEEP = 200
TERM = re.compile(r"^[a-z0-9][a-z0-9-]{1,39}$")
CLAIM_TERMS = {"rakip_hizmet_fiyati": "pricing", "yazilim_abonelik_fiyati": "pricing", "odeme_iddiasi": "reviews", "talep_iddiasi": "search",
               "kamu_alim": "procurement", "sirket_bilgisi": "company"}
GENERIC_HOSTS = {"www", "com", "org", "net", "co", "uk", "ch", "de", "io", "app", "gov"}


NO_TOOL = ("model_okuma", "arac_yok")


def tool_needs(work_items: list[dict], now_ms: int, *, days: int = 30) -> list[dict]:
    """İddia başına araç ihtiyacı sinyali: {wid, cid, sinyal, claim}. sinyal ∈ model_okuma | arac_yok | kaynak_ulasilamadi | sayfa_desteklemedi.
    Not: yeni biçim raporda bağlantısız olumlu iddia parse'ta reddedilir; Apify hazırken canlıda asıl sinyal 'sayfa_desteklemedi' ve 'kaynak_ulasilamadi'dir.
    Aynı iddia kimliği (takip kalemlerine kopyalanır) yalnız bir kez sayılır; en yeni kalem kazanır."""
    out, seen = [], set()
    for w in sorted(work_items, key=lambda x: -int(x.get("at_ms") or 0)):
        if now_ms - int(w.get("at_ms") or 0) > days * 86_400_000:
            continue
        claims = {c.get("id"): c for c in w.get("iddialar") or []}
        for cid, r in (w.get("yonlendirme") or {}).items():
            sig = (r.get("yol") if r.get("yol") in NO_TOOL else "kaynak_ulasilamadi" if r.get("ulasilamadi")
                   else "sayfa_desteklemedi" if r.get("desteklemedi") else None)
            if sig is None or cid in seen:
                continue
            seen.add(cid)
            out.append({"wid": w.get("id"), "cid": cid, "sinyal": sig, "claim": claims.get(cid) or {}})
    return out


def needs(work_items: list[dict], now_ms: int, *, days: int = 30) -> list[dict]:
    """Yönlendiricinin araç bulamadığı iddialardan arama ihtiyaçları (en çok MAX_NEEDS, en sık önce). Her ihtiyaç kanıt kalemlerini ve sinyal türlerini taşır."""
    count: dict[str, dict] = {}
    for s in tool_needs(work_items, now_ms, days=days):
        cid, c = s["cid"], s["claim"]
        terms = []
        if CLAIM_TERMS.get(c.get("tur")):
            terms.append(CLAIM_TERMS[c["tur"]])
        host = (urlsplit(c.get("kaynak") or "").hostname or "").lower()
        label = next((p for p in host.split(".") if p and p not in GENERIC_HOSTS), "")
        if label:
            terms.append(label)
        for t in terms:
            if TERM.match(t):
                e = count.setdefault(t, {"terim": t, "sayi": 0, "kanit": [], "sinyaller": {}})
                e["sayi"] += 1
                e["sinyaller"][s["sinyal"]] = e["sinyaller"].get(s["sinyal"], 0) + 1
                if len(e["kanit"]) < 5:
                    e["kanit"].append(f"{s['wid']}:{cid}")
    return sorted(count.values(), key=lambda e: (-e["sayi"], e["terim"]))[:MAX_NEEDS]


def plan(found: list[dict]) -> list[dict]:
    """Görev planı: her ihtiyaç için tek registry araması (Fetch Gateway, GET, imzalı kaynak). Model ve araç çağrısı yok."""
    ops = [{"op": "compute", "steps": 1, "step_ms": 10}]
    for i, n in enumerate(found):
        if TERM.match(n["terim"]):
            ops.append({"op": "fetch", "key": f"mcp{i}", "source_id": SOURCE_ID, "url": URL.format(q=quote(n["terim"])), "as": f"m{i}"})
    return ops


def _days_since(iso: str | None, now_ms: int) -> int | None:
    try:
        t = datetime.datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return max(0, int((now_ms / 1000 - t.timestamp()) // 86400))


def score(entry: dict, now_ms: int) -> dict:
    """Bir registry kaydının kodla değerlendirmesi. Lisans ve ücretsizlik registry'de doğrulanmış alan değildir: [DOĞRULANACAK] kalır."""
    s = entry.get("server") or {}
    meta = (entry.get("_meta") or {}).get("io.modelcontextprotocol.registry/official") or {}
    remotes = [r for r in s.get("remotes") or [] if isinstance(r, dict)]
    packages = s.get("packages") or []
    secret = any(h.get("isSecret") and h.get("isRequired", True) for r in remotes for h in r.get("headers") or [] if isinstance(h, dict))
    https_remote = any(str(r.get("url", "")).startswith("https://") for r in remotes)
    age = _days_since(meta.get("updatedAt"), now_ms)
    desc = str(s.get("description") or "")[:300]
    out = {
        "ad": str(s.get("name") or "?")[:120], "surum": str(s.get("version") or "?")[:40], "aciklama": desc,
        "depo": str((s.get("repository") or {}).get("url") or "")[:200] or None,
        "lisans": "[DOĞRULANACAK] registry lisans alanı taşımıyor; depodan okunmalı",
        "bakim": {"durum": meta.get("status"), "son_guncelleme_gun": age, "en_son": meta.get("isLatest")},
        "kimlik": "anahtar/gizli başlık gerekli" if secret else ("anahtarsız (uzak)" if https_remote else "bilinmiyor"),
        "veri_cikisi": ("sorgu üçüncü taraf sunucuya gider (uzak MCP)" if https_remote else "") + ("; yerel paket kurulumu gerekir (MENTIS kurmaz)" if packages else ""),
        "maliyet": "[DOĞRULANACAK] açıklamada 'free' iddiası" if re.search(r"\bfree\b", desc, re.I) else "[DOĞRULANACAK] bilinmiyor",
    }
    pts = 40 if (https_remote and not secret) else 10
    pts += 25 if meta.get("status") == "active" else 0
    pts += 20 if age is not None and age <= 180 else (5 if age is not None and age <= 365 else 0)
    pts += 10 if meta.get("isLatest") else 0
    pts += 5 if out["depo"] else 0
    out["puan"] = pts
    eligible = https_remote and not secret and meta.get("status") == "active" and age is not None and age <= 180
    out["bagdastirici_plani"] = ("salt-okuma bağdaştırıcı TASLAĞI uygun: önce lisans ve kullanım koşulları birincil kaynaktan, sonra manifest (READ, PUBLIC), "
                                 "veri çıkışı değerlendirmesi, sahte bağlantıyla test ve kullanıcı imzası; registry paketi kurulmaz/çalıştırılmaz") if eligible else None
    out["durum"] = "DEGERLENDIRILDI"
    return out


def evaluate(pages: list[str], need_terms: list[str], now_ms: int) -> list[dict]:
    """Registry yanıtlarını (güvenilmeyen veri) puanlar; ihtiyaç terimini aday kaydına bağlar. Bozuk yanıt atlanır."""
    out = []
    for i, raw in enumerate(pages):
        try:
            servers = (json.loads(raw) or {}).get("servers") or []
        except (ValueError, AttributeError):
            continue
        for e in servers[:20]:
            if isinstance(e, dict):
                out.append(dict(score(e, now_ms), ihtiyac=need_terms[i] if i < len(need_terms) else None))
    return sorted(out, key=lambda c: -c["puan"])


def record(conn: sqlite3.Connection, clock, candidates: list[dict], *, task_id: str | None) -> int:
    """Adayları kayda yazar (ad+sürüm tekil; son KEEP). Kayıt yetki doğurmaz; yalnız değerlendirmedir."""
    from kernel.guardian import audit
    from kernel.storage import tx
    r = conn.execute("SELECT value FROM meta WHERE key=?", (META_KEY,)).fetchone()
    try:
        cur = json.loads(r[0]) if r else []
    except ValueError:
        cur = []
    seen = {(c.get("ad"), c.get("surum")) for c in cur}
    new = [dict(c, gorev=task_id, at_ms=clock.now_ms()) for c in candidates if (c["ad"], c["surum"]) not in seen]
    if not new:
        return 0
    rows = (cur + new)[-KEEP:]
    with tx(conn):
        conn.execute("INSERT INTO meta (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (META_KEY, json.dumps(rows, ensure_ascii=False)))
        audit.append(conn, clock, actor="system:yetenek_kesfi", kind="capability.discovered", subject=task_id or "-", decision="RECORDED",
                     reason=f"{len(new)} aday DEGERLENDIRILDI; {sum(1 for c in new if c['bagdastirici_plani'])} bağdaştırıcı planına uygun")
    return len(new)


PROMOTE_MAX = 2
OPEN_MAX = 6          # açık (karar bekleyen) aday kalemi en çok bu kadar: keşif geliştirici kuyruğunu doldurmaz


def promote(conn: sqlite3.Connection, clock, cands: list[dict], *, actor: str, task_id: str | None) -> list[str]:
    """B4 (v21): değerlendirmeden geçen (bağdaştırıcı planına uygun) aday → karar kaydı + B sınıfı geliştirici kalemi (bağdaştırıcı TASLAĞI).
    Koşu başına en çok PROMOTE_MAX; aynı aday adı için ikinci kalem açılmaz. Kurulum, uzak çağrı, manifest ya da izin YOK: kalem kullanıcı
    imzası gerektiren işin tanımıdır. Kalem odak/öneri kökeni taşımadığından otonom mühendislik ritmi onu kendiliğinden seçmez (ADR-147)."""
    from domains.core import autonomy, focus
    items = autonomy.work_items(conn)
    have = {w.get("aday") for w in items if w.get("aday")}
    open_n = sum(1 for w in items if w.get("aday") and w.get("durum") == "ACIK")
    out = []
    for c in sorted((c for c in cands if c.get("bagdastirici_plani")), key=lambda c: -c["puan"]):
        if len(out) >= PROMOTE_MAX or open_n + len(out) >= OPEN_MAX:
            break
        if c["ad"] in have:
            continue
        did = focus.add_decision(conn, clock, {
            "baslik": f"Yetenek adayı: {c['ad'][:80]} — salt-okuma bağdaştırıcı taslağı",
            "secenekler": ["bağdaştırıcı taslağını geliştirici kalemi yap", "adayı izlemede bırak", "adayı reddet"],
            "secilen": "bağdaştırıcı taslağını geliştirici kalemi yap",
            "neden": (f"İhtiyaç '{c.get('ihtiyac') or '?'}': yönlendirici bu tür iddialar için araç bulamadı. Aday puanı {c['puan']}, kimlik {c['kimlik']}, "
                      f"bakım {c['bakim'].get('durum')}/{c['bakim'].get('son_guncelleme_gun')} gün. Lisans ve maliyet [DOĞRULANACAK]."),
            "varsayimlar": ["registry kaydı güvenilmeyen veridir", "lisans ve kullanım koşulları birincil kaynaktan okunmadan kullanılmaz"],
            "beklenen": "lisans/koşul okuması, manifest (READ, PUBLIC), sahte bağlantıyla test ve kullanıcı imzası; o zamana dek araç kullanılmaz",
            "gozden_gecirme_gun": 7}, actor=actor)
        if not did:
            continue
        items.append({"id": autonomy._iid("B", "yetenek", c["ad"]), "sinif": "B", "gerekce": "yetenek keşfi: değerlendirmeden geçen aday", "aday": c["ad"],
                      "metin": f"Salt-okuma bağdaştırıcı taslağı: {c['ad'][:80]} (ihtiyaç: {c.get('ihtiyac') or '?'})", "odaklar": [], "durum": "ACIK",
                      "at_ms": clock.now_ms(), "kaynak_karar": did, "kaynak_gorev": task_id, "kok_neden": f"'{c.get('ihtiyac')}' iddiaları için katalogda araç yok",
                      "cozum": c["bagdastirici_plani"], "kabul": "manifest + sahte bağlantı testi + kullanıcı imzası; registry paketi kurulmaz",
                      "bagimlilik": None, "eksik": False})
        have.add(c["ad"])
        out.append(did)
    if out:
        autonomy._save(conn, autonomy.WORK_KEY, items)
    return out


def candidates(conn: sqlite3.Connection) -> list[dict]:
    r = conn.execute("SELECT value FROM meta WHERE key=?", (META_KEY,)).fetchone()
    try:
        return json.loads(r[0]) if r else []
    except ValueError:
        return []
