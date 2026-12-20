"""Yöntem kitaplığı (ADR-096): çalışma notlarındaki her videonun yöntemi ayrı bir kayıt olur — ana fikir, adımlar, örnekler, dayanak, kullanım.
İlke 'ne yapılmalı' der; yöntem 'nasıl yapılır' der. Ayrıştırma kodladır (model yok). Tek bir anlatıcının anlattığı şey kanıt değil iddiadır;
kayıt bunu her zaman söyler."""
import hashlib
import re
import sqlite3

from domains.core import retrieval
from kernel.clock import Clock
from kernel.storage import tx

HEAD = re.compile(r"^##\s+(.+?)\s*\((https?://[^\s)]+)\)\s*$")
FIELDS = (("idea", ("ana fikir",)), ("method", ("öğrettiği yöntem", "yöntem")), ("examples", ("verdiği somut", "örnek")), ("basis", ("dayana",)), ("use_note", ("kullanım", "bir iş", "bundan nasıl")))
ID = re.compile(r"\b(ILK-[A-ZÇĞİÖŞÜ]{3}-[0-9A-F]{6}|YNT-[0-9A-F]{6})\b")


def extract(note: str) -> list[dict]:
    """Nottaki video bölümleri. Başlığı '## Başlık (bağlantı)' biçiminde olmayan ya da yöntemi yazılmamış bölüm alınmaz: uydurma yok."""
    out, cur, field = [], None, None
    for line in (note or "").splitlines():
        m = HEAD.match(line)
        if line.startswith("## "):
            if cur and cur.get("method"):
                out.append(cur)
            cur, field = ({"title": m.group(1)[:200], "url": m.group(2)} if m else None), None
            continue
        if cur is None or not line.strip():
            continue
        b = re.match(r"^\s*[-*]\s+\**([^:*]{3,90})\**\s*:\s*(.*)$", line)
        key = next((k for k, names in FIELDS if b and any(b.group(1).strip().lower().startswith(n) for n in names)), None) if b else None
        if key:
            field, cur[key] = key, b.group(2).strip()
        elif field:
            cur[field] = (cur[field] + " " + line.strip(" -*")).strip()
    if cur and cur.get("method"):
        out.append(cur)
    return [{k: " ".join(str(p.get(k, "")).split())[:1500] for k in ("title", "url", "idea", "method", "examples", "basis", "use_note")} for p in out]


STALE_MONTHS = 12
DATE_LINE = re.compile(r"^=== VİDEO: .*? \| (https?://\S+) \| tarih (\d{4}-\d{2}-\d{2}) ===", re.M)


def dates_from_pack(pack_text: str) -> dict[str, str]:
    """Paket metnindeki video başlık satırlarından bağlantı → yayın tarihi."""
    return {u: d for u, d in DATE_LINE.findall(pack_text or "")}


def months_old(published: str | None, now_ms: int) -> int | None:
    import datetime
    try:
        d = datetime.date.fromisoformat((published or "")[:10])
    except ValueError:
        return None
    t = datetime.datetime.fromtimestamp(now_ms / 1000).date()
    return (t.year - d.year) * 12 + t.month - d.month


def store(conn: sqlite3.Connection, clock: Clock, collection: str, task_id: str, note: str, dates: dict[str, str] | None = None) -> int:
    n, dates = 0, dates or {}
    with tx(conn):
        for url, day in dates.items():                           # önceden kaydedilmiş yöntemlerin eksik tarihi tamamlanır
            conn.execute("UPDATE playbooks SET published=? WHERE url=? AND published IS NULL", (day, url))
        for p in extract(note):
            norm = hashlib.sha256((p["url"] + "|" + p["title"]).encode()).hexdigest()
            if conn.execute("SELECT 1 FROM playbooks WHERE norm=?", (norm,)).fetchone():
                continue
            conn.execute("INSERT INTO playbooks (playbook_id, collection, title, url, idea, method, examples, basis, use_note, source_task_id, norm, created_ms, published) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (f"YNT-{norm[:6].upper()}", collection, p["title"], p["url"], p["idea"], p["method"], p["examples"], p["basis"], p["use_note"], task_id, norm, clock.now_ms(), dates.get(p["url"])))
            n += 1
    return n


def _rows(conn) -> list[dict]:
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM playbooks ORDER BY created_ms DESC, playbook_id").fetchall()]
    except sqlite3.OperationalError:
        return []


def search(conn: sqlite3.Connection, query: str, k: int = 12) -> list[dict]:
    rows = {r["playbook_id"]: r for r in _rows(conn)}
    ids = retrieval.rank(query, [(i, " ".join((r["title"], r["idea"], r["method"], r["examples"], r["use_note"]))) for i, r in rows.items()], k)
    return [rows[i] for i in ids]


def evidence_lines(conn: sqlite3.Connection, query: str | None, limit: int = 12) -> list[str]:
    """İşe verilecek yöntemler: sorgu varsa en ilgili olanlar, yoksa en yeniler. Her satır tek kaynağa dayandığını söyler."""
    rows = search(conn, query, limit) if query else _rows(conn)[:limit]
    from domains.core import constraints
    warn = constraints.warnings(conn)
    now = int(__import__("time").time() * 1000)

    def age(r) -> str:
        m = months_old(r.get("published"), now)
        if m is None:
            return ""
        return f"; video tarihi {r['published'][:7]}" + (f" — ESKİ ({m} ay): platform kuralı, fiyat ve arayüz değişmiş olabilir; güncelliğini doğrulamadan uygulama" if m >= STALE_MONTHS else "")
    return [f"öğrenilmiş yöntem {r['playbook_id']} [{r['title']}; tek kaynak: anlatıcının anlatımı, bağımsız doğrulanmadı{age(r)}] Ana fikir: {r['idea']} Yöntem: {r['method']} "
            f"Örnekler: {r['examples'] or '—'} Dayanak: {r['basis'] or 'belirtilmemiş'} Kullanım: {r['use_note'] or '—'} Kaynak: {r['url']}"[:1400] + warn.get(r["playbook_id"], "") for r in rows]


def record_use(conn: sqlite3.Connection, clock: Clock, task_id: str, text: str) -> int:
    """Bir işin çıktısında kimliğiyle anılan ilke ve yöntemleri kaydeder. Yalnız gerçekten var olan kimlik sayılır (model uydurmuş olabilir)."""
    n = 0
    with tx(conn):
        for ref in sorted(set(ID.findall(text or ""))):
            t = "principles WHERE principle_id" if ref.startswith("ILK-") else "playbooks WHERE playbook_id"
            if conn.execute(f"SELECT 1 FROM {t}=?", (ref,)).fetchone():   # noqa: S608 — tablo adı sabit iki seçenekten biridir
                n += conn.execute("INSERT OR IGNORE INTO knowledge_use (ref_id, task_id, created_ms) VALUES (?,?,?)", (ref, task_id, clock.now_ms())).rowcount
    return n


def usage(conn: sqlite3.Connection) -> dict:
    try:
        used = {r[0] for r in conn.execute("SELECT DISTINCT ref_id FROM knowledge_use").fetchall()}
        tasks = conn.execute("SELECT COUNT(DISTINCT task_id) FROM knowledge_use").fetchone()[0]
        return {"playbooks": conn.execute("SELECT COUNT(*) FROM playbooks").fetchone()[0], "principles": conn.execute("SELECT COUNT(*) FROM principles").fetchone()[0],
                "used_principles": sum(1 for u in used if u.startswith("ILK-")), "used_playbooks": sum(1 for u in used if u.startswith("YNT-")), "tasks": tasks,
                "top": [dict(r) for r in conn.execute("SELECT ref_id, COUNT(*) n FROM knowledge_use GROUP BY ref_id ORDER BY n DESC, ref_id LIMIT 8").fetchall()]}
    except sqlite3.OperationalError:
        return {"playbooks": 0, "principles": 0, "used_principles": 0, "used_playbooks": 0, "tasks": 0, "top": []}


def freshness(conn: sqlite3.Connection, now_ms: int) -> dict:
    rows = _rows(conn)
    ages = [months_old(r.get("published"), now_ms) for r in rows]
    return {"total": len(rows), "dated": sum(1 for a in ages if a is not None), "stale": sum(1 for a in ages if a is not None and a >= STALE_MONTHS)}


def summary_line(conn: sqlite3.Connection) -> str:
    u = usage(conn)
    return (f"bilgi kullanımı: {u['principles']} ilke ve {u['playbooks']} yöntem birikti; bugüne kadar {u['tasks']} işin çıktısında {u['used_principles']} ilke ve {u['used_playbooks']} yöntem kimliğiyle anıldı"
            + (lambda f: f"; güncellik: tarihi bilinen {f['dated']} yöntemin {f['stale']}'i {STALE_MONTHS} aydan eski — kullanmadan önce güncelliğini araştır")(freshness(conn, int(__import__("time").time() * 1000)))
            + ("; en çok anılanlar: " + ", ".join(f"{t['ref_id']} ({t['n']})" for t in u["top"][:5]) if u["top"] else "; henüz hiçbir işte kimliğiyle anılan bilgi yok — öğrenilen işe ulaşmıyor olabilir"))
