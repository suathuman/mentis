"""Toplu talep (ADR-128): tek ilan değil, AYNI hizmet kategorisinde FARKLI alıcıların tekrar tekrar para harcaması.

Kanıt düzeyleri karıştırılmaz (kullanıcı talimatı, 14.11.2026); güçlüden zayıfa:
  gerceklesmis_odeme   ödendiği kayıtlı harcama (ör. kamu harcama verisi) — bu pilotta YOK
  kazanilmis_sozlesme  verilmiş sözleşme ve değeri (OCDS 'award')
  ayrilmis_butce       ihale duyurusunda yazılı tahmini bütçe (OCDS 'tender' + value)
  ihale_duyurusu       bütçesi yazmayan ihale duyurusu
  is_ilani             işe alım ilanı (talep değildir)
Kaynak: UK Contracts Finder OCDS araması (Open Government Licence v3.0). Hesap tamamen koddur; model çağrılmaz."""
import json
import sqlite3
import statistics
import urllib.parse
from datetime import date, timedelta

from kernel.clock import Clock

LEVELS = ("gerceklesmis_odeme", "kazanilmis_sozlesme", "ayrilmis_butce", "ihale_duyurusu", "is_ilani")
LEVEL_TR = {"gerceklesmis_odeme": "gerçekleşmiş ödeme", "kazanilmis_sozlesme": "kazanılmış sözleşme", "ayrilmis_butce": "ayrılmış bütçe",
            "ihale_duyurusu": "ihale duyurusu", "is_ilani": "iş ilanı"}
SOURCE = "SRC-UK-CF"
BASE = "https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search"
PREFIX = "TASK-TALEP-"
PAGE = 100


def pilot_plan(end: date, days: int = 14) -> list[dict]:
    """Son `days` günün sözleşme ve ihale kayıtları: gün başına iki istek (izin günde 40; 14 gün = 28 istek)."""
    ops = [{"op": "compute", "steps": 1, "step_ms": 10}]
    for i in range(days):
        d0, d1 = end - timedelta(days=i + 1), end - timedelta(days=i)
        for stage in ("award", "tender"):
            q = urllib.parse.urlencode({"stages": stage, "limit": PAGE, "publishedFrom": d0.isoformat(), "publishedTo": d1.isoformat()})
            ops.append({"op": "fetch", "key": f"{stage}:{d0.isoformat()}", "source_id": SOURCE, "url": f"{BASE}?{q}", "as": f"f{stage[0]}{i}"})
            ops.append({"op": "compute", "steps": 1, "step_ms": 16000})          # dakikada 4 istek sınırının altında kalmak için
    return ops


def refill_plan(days: list[date], parts: int = 2, stage: str = "award") -> list[dict]:
    """100 kayıtta kesilen günleri daha kısa pencerelerle yeniden çeker (gün başına `parts` istek). Aynı kaynak ve aynı yol; tekilleştirme collect()'tedir."""
    ops = [{"op": "compute", "steps": 1, "step_ms": 10}]
    step = 24 // parts
    for d in days:
        for k in range(parts):
            a, b = f"{d.isoformat()}T{k * step:02d}:00:00", (f"{d.isoformat()}T{(k + 1) * step:02d}:00:00" if k + 1 < parts else f"{(d + timedelta(days=1)).isoformat()}T00:00:00")
            q = urllib.parse.urlencode({"stages": stage, "limit": PAGE, "publishedFrom": a, "publishedTo": b})
            ops.append({"op": "fetch", "key": f"{stage}:{d.isoformat()}:{k}", "source_id": SOURCE, "url": f"{BASE}?{q}", "as": f"r{len(ops)}"})
            ops.append({"op": "compute", "steps": 1, "step_ms": 16000})
    return ops


def _cpv(rel: dict) -> tuple[str, str] | None:
    t = rel.get("tender") or {}
    c = t.get("classification") or next((it.get("classification") for it in t.get("items") or [] if it.get("classification")), None)
    if not c or c.get("scheme") != "CPV" or not str(c.get("id") or "")[:2].isdigit():
        return None
    return str(c["id"]), str(c.get("description") or "")


def _framework_kind(rel: dict) -> str:
    """'call_off': çerçeveden gerçek alım (değeri gerçek sözleşmedir); 'cerceve_tavan': çerçeve kuruluşu (değer TAVANDIR, harcama değil); 'dogrudan'."""
    t = rel.get("tender") or {}
    det = f"{t.get('procurementMethodDetails') or ''} {t.get('title') or ''}".lower()
    if "call-off" in det or "call off" in det:
        return "call_off"
    if "framework" in det or (t.get("techniques") or {}).get("hasFrameworkAgreement"):
        return "cerceve_tavan"
    return "dogrudan"


def parse(text: str, stage: str) -> tuple[list[dict], int]:
    """Bir OCDS yanıtından satırlar ve yanıttaki kayıt sayısı (PAGE'e eşitse pencere kesilmiş olabilir)."""
    try:
        d = json.loads(text)
    except ValueError:
        return [], 0
    rels = d.get("releases") or []
    out = []
    for r in rels:
        cpv = _cpv(r)
        buyer = (r.get("buyer") or {}).get("name") or next((p.get("name") for p in r.get("parties") or [] if "buyer" in (p.get("roles") or [])), None)
        if not cpv or not buyer:
            continue
        kind = _framework_kind(r)
        if stage == "award":
            scale = {p.get("name"): (p.get("details") or {}).get("scale") for p in r.get("parties") or [] if "supplier" in (p.get("roles") or [])}
            for a in r.get("awards") or [{}]:
                v = (a.get("value") or {})
                sups = [s.get("name") for s in a.get("suppliers") or [] if s.get("name")] or list(scale)
                out.append({"ocid": r.get("ocid"), "buyer": buyer, "cpv": cpv[0], "cpv_desc": cpv[1], "level": "kazanilmis_sozlesme", "kind": kind,
                            "suppliers": sups, "sme": any(scale.get(x) == "sme" for x in sups),
                            "value": v.get("amount"), "currency": v.get("currency"), "date": (r.get("date") or "")[:10], "title": ((r.get("tender") or {}).get("title") or "")[:160]})
        else:
            v = (r.get("tender") or {}).get("value") or {}
            out.append({"ocid": r.get("ocid"), "buyer": buyer, "cpv": cpv[0], "cpv_desc": cpv[1], "level": "ayrilmis_butce" if v.get("amount") else "ihale_duyurusu", "kind": kind, "suppliers": [], "sme": False,
                        "value": v.get("amount"), "currency": v.get("currency"), "date": (r.get("date") or "")[:10], "title": ((r.get("tender") or {}).get("title") or "")[:160]})
    return out, len(rels)


def collect(conn: sqlite3.Connection, keys) -> tuple[list[dict], dict]:
    """Bütün talep görevlerinin çektiği yanıtlardan satırlar (ocid + düzey + alıcı başına tekil) ve kapsam bilgisi."""
    from kernel import content
    rows, seen, cov = [], set(), {"responses": 0, "truncated": 0, "failed": 0, "duplicates": 0}
    fetched = conn.execute("SELECT logical_key, item_id, state FROM fetch_log WHERE task_id LIKE ? AND source_id=?", (PREFIX + "%", SOURCE)).fetchall()
    refilled = {":".join(str(f["logical_key"]).split(":")[-3:-1]) for f in fetched if str(f["logical_key"]).count(":") >= 2 and f["state"] == "DONE"}   # 'award:GÜN' yarım günle tamamlandı
    for f in fetched:
        if f["state"] != "DONE" or not f["item_id"]:
            cov["failed"] += 1
            continue
        got, n = parse(content.read_internal(conn, keys, f["item_id"]), "award" if "award" in str(f["logical_key"]) else "tender")
        cov["responses"] += 1
        lk = str(f["logical_key"]).split("#")[-1]
        cov["truncated"] += int(n >= PAGE and ":".join(lk.split(":")[:2]) not in refilled)
        for r in got:
            k = (r["ocid"], r["level"], tuple(sorted(r.get("suppliers") or [])))
            if k in seen:
                cov["duplicates"] += 1                            # aynı sözleşmenin yeniden yayımı (değişiklik/yinelenen bildirim) bir kez sayılır
                continue
            seen.add(k)
            rows.append(r)
    return rows, cov


SMALL_GBP = 100_000
OUTLIER_X, OUTLIER_FLOOR_GBP = 50, 50_000_000


def aggregate(rows: list[dict]) -> list[dict]:
    """CPV bölümü (ilk 2 hane) başına: farklı alıcı, kayıt, düzey dağılımı; gerçek sözleşme değeri (çerçeve TAVANLARI hariç) toplam ve ortanca;
    ulaşılabilirlik: £100 binin altındaki sözleşme sayısı, KOBİ kazanan payı, farklı tedarikçi ve en büyük tedarikçinin payı."""
    groups: dict[str, dict] = {}
    for r in rows:
        g = groups.setdefault(r["cpv"][:2], {"cpv2": r["cpv"][:2], "descs": {}, "buyers": set(), "n": 0, "levels": {}, "values": [], "ceil": 0, "small": 0,
                                             "awards": 0, "sme": 0, "sup": {}, "titles": []})
        g["descs"][r["cpv_desc"]] = g["descs"].get(r["cpv_desc"], 0) + 1
        g["buyers"].add(r["buyer"])
        g["n"] += 1
        g["levels"][r["level"]] = g["levels"].get(r["level"], 0) + 1
        if r["level"] == "kazanilmis_sozlesme" and r.get("title"):
            try:
                v0 = float(r["value"]) if r["value"] else None
            except (TypeError, ValueError):
                v0 = None
            g["titles"].append((0 if (r.get("sme") and v0 is not None and v0 < SMALL_GBP) else 1, v0 or 0, r["title"]))
        if r["level"] == "kazanilmis_sozlesme":
            g["awards"] += 1
            g["sme"] += int(bool(r.get("sme")))
            for x in r.get("suppliers") or []:
                g["sup"][x] = g["sup"].get(x, 0) + 1
        if r.get("kind") == "cerceve_tavan":
            g["ceil"] += 1                                        # tavan değer harcama değildir: toplama girmez
            continue
        if r["value"] and r.get("currency") in (None, "GBP"):
            try:
                v = float(r["value"])
            except (TypeError, ValueError):
                continue
            g["values"].append(v)
            g["small"] += int(r["level"] == "kazanilmis_sozlesme" and v < SMALL_GBP)
    out = []
    for g in groups.values():
        vals, top = g["values"], max(g["sup"].values()) if g["sup"] else 0
        med = statistics.median(vals) if vals else 0
        cut = max(OUTLIER_FLOOR_GBP, OUTLIER_X * med)
        outl = [v for v in vals if v > cut]                       # aykırı değer (çok yıllık ya da toplu bildirilmiş): toplamdan çıkarılır, ayrıca sayılır
        vals = [v for v in vals if v <= cut]
        out.append({"cpv2": g["cpv2"], "ornek_kategori": max(g["descs"], key=g["descs"].get), "alici": len(g["buyers"]), "kayit": g["n"],
                    "duzeyler": {LEVEL_TR[k]: v for k, v in sorted(g["levels"].items(), key=lambda kv: LEVELS.index(kv[0]))},
                    "sozlesme_toplam_gbp": round(sum(vals)), "ortanca_gbp": round(statistics.median(vals)) if vals else None, "cerceve_tavan_haric": g["ceil"], "aykiri_haric": len(outl),
                    "kucuk_sozlesme": g["small"], "kobi_kazanan_pct": round(100 * g["sme"] / g["awards"]) if g["awards"] else None,
                    "tedarikci": len(g["sup"]), "en_buyuk_tedarikci_pct": round(100 * top / g["awards"]) if g["awards"] else None,
                    "lider_tedarikciler": [k for k, _ in sorted(g["sup"].items(), key=lambda kv: -kv[1])[:3]],
                    "ornek_basliklar": list(dict.fromkeys(t for _, _, t in sorted(g["titles"])))[:5]})       # önce KOBİ'nin kazandığı küçük sözleşmeler
    return sorted(out, key=lambda x: (-x["alici"], -x["kayit"]))


def lines(conn: sqlite3.Connection, keys, top: int = 25) -> list[str]:
    """Kâşife verilecek pazar düzeyi talep satırları (PUBLIC; OGL v3.0, kaynak belirtilerek)."""
    rows, cov = collect(conn, keys)
    if not rows:
        return []
    out = [f"kaynak: UK Contracts Finder OCDS (Open Government Licence v3.0), yalnız UK kamu alımı; {cov['responses']} yanıt, {len(rows)} tekil kayıt ({cov['duplicates']} yineleme atıldı); "
           f"{cov['truncated']} günlük pencere 100 kayıtta kesildi: sayılar EKSİK sayımdır. Düzeyler karıştırılmaz: kazanılmış sözleşme > ayrılmış bütçe > ihale duyurusu; "
           "kazanılmış sözleşme gerçekleşmiş ödeme DEĞİLDİR; çerçeve anlaşması kuruluş değerleri tavandır ve toplama girmez."]
    for g in aggregate(rows)[:top]:
        out.append(f"CPV {g['cpv2']} ({g['ornek_kategori'][:80]}): {g['alici']} farklı alıcı, {g['kayit']} kayıt; düzeyler {g['duzeyler']}; "
                   f"gerçek sözleşme değeri toplamı £{g['sozlesme_toplam_gbp']:,} (hariç: {g['cerceve_tavan_haric']} çerçeve tavanı, {g['aykiri_haric']} aykırı değer), ortanca £{g['ortanca_gbp'] if g['ortanca_gbp'] is not None else '—'}; "
                   f"£100 bin altı sözleşme {g['kucuk_sozlesme']}; KOBİ kazanan %{g['kobi_kazanan_pct']}; {g['tedarikci']} tedarikçi, en büyüğün payı %{g['en_buyuk_tedarikci_pct']}; "
                   f"en çok kazanan: {', '.join(g['lider_tedarikciler'])} (alt yüklenicilik açısı için); "
                   f"örnek sözleşme başlıkları (önce KOBİ'nin kazandığı küçükler): {' | '.join(x[:90] for x in g['ornek_basliklar'])}")
    return out


def task_id(day: date) -> str:
    return f"{PREFIX}UKCF-{day.isoformat()}"


def make_task(clock: Clock, goal_id: str, days: int = 12) -> dict:
    """Var olan UK Contracts Finder çekme görevinin şablonundan (aynı kaynak, aynı izin) salt okunur pilot görevi."""
    from kernel import contracts as C
    from kernel import rhythm
    end = date.fromtimestamp(clock.now_ms() / 1000)
    t = rhythm._dated(C.load_yaml(C.ROOT / "ops/kesif/task-ukcf.yaml"), task_id(end), f"Toplu talep pilotu: UK Contracts Finder, son {days} günün sözleşme ve ihale kayıtları (salt okunur)", goal_id)
    t["inputs"] = {"research": {"max_steps": 4 * days + 4, "max_seconds": 1800, "budget_chf": 0}, "plan": pilot_plan(end, days)}
    return t
