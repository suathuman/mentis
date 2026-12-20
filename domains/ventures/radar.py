"""Pazar radarı (ADR-097, ADR-104): platformların düzenli taranması. Kod çeker, ayrıştırır ve sayar; sayıyı model üretmez.

İlk kaynak: Apify Store (resmî, girişsiz API). Her araç için platformun beyan ettiği toplam ve 30 günlük kullanıcı, yorum, puan ve fiyat modeli.
Bu, 'bu tür araca kaç kişi para/emek veriyor' sorusunun (beş sorunun üçüncüsü) bir kaynağıdır; tek başına talep kanıtı değildir.
Kaynak kaydı ve çekme izni kullanıcı imzasıyla verilir; yoksa hiçbir şey üretilmez."""
import datetime
import json
import sqlite3
import statistics
import urllib.parse

from kernel.clock import Clock
from kernel.storage import tx

APIFY = "SRC-APIFY-STORE"
QUERIES = ("", "lead generation", "ecommerce", "social media", "seo", "ai agent")     # "" = mağazanın geneli (popülerlik sırası)
PAGE = 250                                                                             # yanıt 2 MB çekme sınırının altında kalsın


def enabled(conn: sqlite3.Connection, source_id: str = APIFY) -> bool:
    from kernel.guardian import registry
    try:
        ok = conn.execute("SELECT 1 FROM sources WHERE source_id=?", (source_id,)).fetchone()
    except sqlite3.OperationalError:
        return False
    return bool(ok) and any((p.get("resource") or {}).get("provider") == source_id for p in registry.active_permissions(conn))


def task_id(day: datetime.date) -> str:
    return f"TASK-RADAR-APIFY-{day.strftime('%Y%m%d')}"


def plan() -> list[dict]:
    ops = [{"op": "compute", "steps": 1, "step_ms": 10}]
    for i, q in enumerate(QUERIES):
        url = f"https://api.apify.com/v2/store?limit={PAGE}&sortBy=popularity" + (f"&search={urllib.parse.quote(q)}" if q else "")
        ops += [{"op": "fetch", "key": f"q{i}", "source_id": APIFY, "url": url, "as": f"q{i}"}, {"op": "compute", "steps": 1, "step_ms": 31000}]   # dakikada en çok iki istek
    return ops


def parse_apify(raw_json: str) -> list[dict]:
    """Mağaza yanıtını pazar kayıtlarına çevirir. Beklenen alanı olmayan öğe atlanır; hiçbir sayı türetilmez ya da tahmin edilmez."""
    try:
        items = json.loads(raw_json)["data"]["items"]
    except (ValueError, KeyError, TypeError):
        return []
    out = []
    for a in items if isinstance(items, list) else []:
        if not isinstance(a, dict) or not isinstance(a.get("name"), str) or not isinstance(a.get("username"), str):
            continue
        st, pr = a.get("stats") or {}, a.get("currentPricingInfo") or {}
        model = str(pr.get("pricingModel") or "FREE")
        price = (f"{model}: {pr['pricePerUnitUsd']} USD/{pr.get('unitName') or 'birim'}" if isinstance(pr.get("pricePerUnitUsd"), (int, float)) else model)[:80]

        def num(v, kind=int):
            return kind(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        out.append({"record_id": f"apify:{a['username']}/{a['name']}"[:120], "title": str(a.get("title") or a["name"])[:160], "url": f"https://apify.com/{a['username']}/{a['name']}",
                    "pricing": price, "buyers": num(st.get("totalUsers")), "buyers_30d": num(st.get("totalUsers30Days")), "rating": num(st.get("actorReviewRating"), float),
                    "reviews": num(st.get("actorReviewCount")), "categories": [str(c)[:40] for c in (a.get("categories") or [])][:6]})
    return out


def ingest(conn: sqlite3.Connection, clock: Clock, keys, tid: str) -> int:
    """Bir tarama görevinin çektiği yanıtları kayıtlara yazar. Hangi yanıtın hangi sorguya ait olduğu çekme kaydının anahtarından okunur."""
    from kernel import content
    n, now = 0, clock.now_ms()
    for f in conn.execute("SELECT logical_key, item_id FROM fetch_log WHERE task_id=? AND state='DONE' AND source_id=? AND item_id IS NOT NULL", (tid, APIFY)).fetchall():
        try:
            q = QUERIES[int(str(f["logical_key"]).lstrip("q"))]
        except (ValueError, IndexError):
            continue
        with tx(conn):
            for r in parse_apify(content.read_internal(conn, keys, f["item_id"])):
                conn.execute("INSERT INTO market_records (record_id, source_id, query, title, url, pricing, buyers, buyers_30d, rating, reviews, categories_json, first_seen_ms, seen_ms) "
                             "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(record_id) DO UPDATE SET title=excluded.title, pricing=excluded.pricing, buyers=excluded.buyers, "
                             "buyers_30d=excluded.buyers_30d, rating=excluded.rating, reviews=excluded.reviews, categories_json=excluded.categories_json, seen_ms=excluded.seen_ms, "
                             "query=CASE WHEN market_records.query='' THEN excluded.query ELSE market_records.query END",
                             (r["record_id"], APIFY, q, r["title"], r["url"], r["pricing"], r["buyers"], r["buyers_30d"], r["rating"], r["reviews"], json.dumps(r["categories"], ensure_ascii=False), now, now))
                n += 1
    return n


def evidence_lines(conn: sqlite3.Connection) -> list[str]:
    """Girişim gözden geçirmesine verilecek özet: sorgu başına kayıt sayısı, 30 günlük kullanıcı ortancası, ücretli oranı ve en çok kullanılan beş araç.
    Her satır kaynağı ve sınırı söyler. Sayılar platformun beyanıdır; 'kullanıcı' ücretsiz denemeyi de içerir."""
    out = []
    try:
        qs = [r[0] for r in conn.execute("SELECT DISTINCT query FROM market_records WHERE source_id=? ORDER BY query", (APIFY,)).fetchall()]
    except sqlite3.OperationalError:
        return out
    for q in qs:
        rows = [dict(r) for r in conn.execute("SELECT * FROM market_records WHERE source_id=? AND query=? ORDER BY COALESCE(buyers_30d,0) DESC", (APIFY, q)).fetchall()]
        if not rows:
            continue
        b30 = [r["buyers_30d"] for r in rows if r["buyers_30d"] is not None]
        paid = sum(1 for r in rows if not r["pricing"].startswith("FREE"))
        day = datetime.datetime.fromtimestamp(max(r["seen_ms"] for r in rows) / 1000, datetime.UTC).date().isoformat()
        top = "; ".join(f"{r['title'][:60]} ({r['buyers_30d']} kullanıcı/30 gün, {r['pricing'][:40]}, {r['reviews'] or 0} yorum)" for r in rows[:5])
        out.append(f"pazar radarı [Apify Store, sorgu: {q or 'mağazanın geneli'}, {day}; platformun beyanı, 'kullanıcı' ücretsiz denemeyi içerir; tek kaynak] {len(rows)} araç; "
                   f"30 günlük kullanıcı ortancası {int(statistics.median(b30)) if b30 else 'bilinmiyor'}; ücretli fiyat modeli olan {paid}/{len(rows)}; en çok kullanılanlar: {top}")
    return out
