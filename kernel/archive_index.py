"""Kişisel arşivin yerel arama dizini ve sır taraması (ADR-062).

- Dizin ayrı bir SQLite dosyasıdır ve arşiv kökünde (şifreli diskte) durur; kontrol veritabanına ve yedeklerine metin girmez.
- Metin, arşivdeki şifreli bloktan çıkarılır; özgün dosyaya dokunulmaz. Dizin yalnızca içerik özetini bilir; dosya yolu sorgu anında kontrol veritabanından çözülür.
- Her parça sır örüntülerine karşı taranır. Sır içeren parça dizinde kalır (yerel aramada bulunabilsin diye) ama `secret=1` işaretlenir.
- Modele gidebilecek parça üç koşulu birlikte sağlar: (1) dosyanın göründüğü TÜM kaynaklar EXCERPTABLE, (2) parçada sır yok, (3) çağıran kapı ayrıca çıkış matrisini uygular.
  Bu modül (1) ve (2)'yi verir; hiçbir şeyi kendiliğinden bir sağlayıcıya göndermez.
- Bu modül içerik yazdırmaz/loglamaz; sayım döner. Arama sonucu yalnızca çağırana döner.
"""
from __future__ import annotations

import io
import re
import sqlite3
import time
import zipfile
from html import unescape
from pathlib import Path

from kernel import archive
from kernel.guardian.keys import Keys

TIERS = ("LOCAL_ONLY", "EXCERPTABLE")
CHUNK_CHARS = 1500
MAX_DOC_CHARS = 400_000
MAX_TEXT_BYTES = 5 * 1024 * 1024
MAX_BINARY_DOC_BYTES = 40 * 1024 * 1024
MAX_PDF_PAGES = 150
SCANNER_VERSION = 1
ELIGIBLE_SCAN = 1500

TEXT_EXT = {".txt", ".md", ".markdown", ".rst", ".csv", ".tsv", ".json", ".jsonl", ".yaml", ".yml", ".xml", ".tex", ".log", ".ini", ".toml", ".cfg",
            ".py", ".js", ".ts", ".tsx", ".jsx", ".sh", ".swift", ".java", ".c", ".h", ".cpp", ".go", ".rs", ".sql", ".rb", ".php", ".css", ".srt", ".vtt"}
MARKUP_EXT = {".html", ".htm", ".rtf", ".eml", ".emlx"}
OOXML_EXT = {".docx": ("word/document.xml",), ".pptx": ("ppt/slides/",), ".xlsx": ("xl/sharedStrings.xml",), ".odt": ("content.xml",)}
INDEXABLE = TEXT_EXT | MARKUP_EXT | set(OOXML_EXT) | {".pdf"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS docs (sha256 TEXT PRIMARY KEY, kind TEXT NOT NULL, chars INTEGER NOT NULL, chunks INTEGER NOT NULL,
  secret_chunks INTEGER NOT NULL, status TEXT NOT NULL, scanner INTEGER NOT NULL, indexed_ms INTEGER NOT NULL) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS chunk_meta (rowid INTEGER PRIMARY KEY, sha256 TEXT NOT NULL, seq INTEGER NOT NULL, secret INTEGER NOT NULL, UNIQUE (sha256, seq));
CREATE VIRTUAL TABLE IF NOT EXISTS chunk_fts USING fts5(text, tokenize='unicode61 remove_diacritics 2');
CREATE TABLE IF NOT EXISTS virtual_docs (sha256 TEXT PRIMARY KEY, parent_sha256 TEXT NOT NULL, label TEXT NOT NULL) WITHOUT ROWID;
"""

# Sır örüntüleri: adı raporlanır, eşleşen değer hiçbir yere yazılmaz.
_SECRET_PATTERNS = [
    ("private_key", re.compile(r"-----BEGIN (?:[A-Z ]+ )?PRIVATE KEY-----")),
    ("aws_key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("api_token", re.compile(r"\b(?:sk-[A-Za-z0-9_\-]{16,}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|xox[abprs]-[A-Za-z0-9\-]{10,}|AIza[0-9A-Za-z_\-]{35}|glpat-[A-Za-z0-9_\-]{20,})")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")),
    ("credential_assignment", re.compile(
        r"(?i)\b(?:pass(?:word|wd)?|parola|[sş]ifre|kennwort|passwort|secret|token|api[_\- ]?key|access[_\- ]?key|client[_\- ]?secret|auth)\b[\"']?\s*[:=]\s*[\"']?[^\s\"']{6,}")),
    ("url_credentials", re.compile(r"\b[a-z][a-z0-9+.\-]*://[^\s/:@]+:[^\s/:@]{3,}@")),
    ("iban", re.compile(r"\b[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){3,7}(?: ?[A-Z0-9]{1,4})?\b")),
]
_CARD = re.compile(r"\b(?:\d[ \-]?){13,19}\b")


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        d = int(ch)
        if alt:
            d = d * 2 - 9 if d > 4 else d * 2
        total, alt = total + d, not alt
    return total % 10 == 0


def secret_kinds(text: str) -> list[str]:
    """Parçada bulunan sır türlerinin adları. Değer dönmez."""
    kinds = [name for name, rx in _SECRET_PATTERNS if rx.search(text)]
    for m in _CARD.finditer(text):
        digits = re.sub(r"\D", "", m.group())
        if 13 <= len(digits) <= 19 and len(set(digits)) > 1 and _luhn(digits):
            kinds.append("card_number")
            break
    return kinds


_TAG = re.compile(r"<(script|style)\b.*?</\1>|<[^>]+>", re.S | re.I)
_RTF = re.compile(r"\\[a-z]+-?\d* ?|[{}]|\\'[0-9a-f]{2}")
_WS = re.compile(r"[ \t\r\f\v]+")


def _decode(data: bytes) -> str:
    for enc in ("utf-8", "utf-16", "cp1254", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeError:
            continue
    return data.decode("utf-8", "replace")


def extract_text(data: bytes, ext: str) -> tuple[str, str]:
    """(metin, tür). Çıkarılamayan içerik için boş metin döner; istisna yükseltmez (bozuk dosya dizini durdurmamalı)."""
    try:
        if ext in TEXT_EXT:
            if b"\x00" in data[:4096] and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
                return "", "binary"
            return _decode(data), "text"
        if ext in MARKUP_EXT:
            raw = _decode(data)
            return (unescape(_TAG.sub(" ", raw)) if ext != ".rtf" else _RTF.sub(" ", raw)), "markup"
        if ext in OOXML_EXT:
            parts = []
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                for name in sorted(z.namelist()):
                    if name.endswith(".xml") and any(name == p or (p.endswith("/") and name.startswith(p)) for p in OOXML_EXT[ext]):
                        if z.getinfo(name).file_size > MAX_BINARY_DOC_BYTES:
                            continue
                        parts.append(unescape(_TAG.sub(" ", z.read(name).decode("utf-8", "replace"))))
            return "\n".join(parts), "office"
        if ext == ".pdf":
            import logging

            from pypdf import PdfReader
            logging.getLogger("pypdf").setLevel(logging.CRITICAL)
            reader = PdfReader(io.BytesIO(data), strict=False)
            out, total = [], 0
            for i, page in enumerate(reader.pages):
                if i >= MAX_PDF_PAGES or total >= MAX_DOC_CHARS:
                    break
                t = page.extract_text() or ""
                out.append(t)
                total += len(t)
            return "\n".join(out), "pdf"
    except Exception:
        return "", "unreadable"
    return "", "unsupported"


def chunk(text: str) -> list[str]:
    text = _WS.sub(" ", text).strip()[:MAX_DOC_CHARS]
    out, i = [], 0
    while i < len(text):
        end = min(len(text), i + CHUNK_CHARS)
        if end < len(text):
            cut = max(text.rfind("\n", i + CHUNK_CHARS // 2, end), text.rfind(". ", i + CHUNK_CHARS // 2, end))
            if cut > i:
                end = cut + 1
        piece = text[i:end].strip()
        if piece:
            out.append(piece)
        i = end
    return out


def index_path(conn: sqlite3.Connection) -> Path:
    return archive.root_dir(conn) / "index" / "index.db"


def open_index(conn: sqlite3.Connection) -> sqlite3.Connection:
    p = index_path(conn)
    p.parent.mkdir(parents=True, exist_ok=True)
    ix = sqlite3.connect(p)
    ix.row_factory = sqlite3.Row
    ix.executescript(SCHEMA)
    return ix


def set_tier(conn: sqlite3.Connection, p: dict, authority) -> None:
    """Kontrol düzlemi değişikliği: bir kaynağın alıntıları modele gidebilir mi."""
    authority.check()
    if p["tier"] not in TIERS:
        raise archive.ArchiveError(f"bilinmeyen kademe: {p['tier']}")
    prefixes = p.get("prefixes") or []
    if not isinstance(prefixes, list) or any(not isinstance(x, str) or not x.strip("/") or x.startswith(("/", "..")) or "/../" in f"/{x}/" for x in prefixes):
        raise archive.ArchiveError("alt klasör listesi göreli, boş olmayan yollardan oluşmalı")
    import json
    if conn.execute("UPDATE archive_sources SET egress_tier=?, excerpt_prefixes_json=? WHERE source_id=?",
                    (p["tier"], json.dumps([x.strip("/") for x in prefixes], ensure_ascii=False), p["source_id"])).rowcount != 1:
        raise archive.ArchiveError(f"kayıtlı arşiv kaynağı değil: {p['source_id']}")


def build(conn: sqlite3.Connection, keys: Keys, *, source_id: str | None = None, limit: int | None = None, progress=None, deadline_s: float | None = None) -> dict:
    """Arşivdeki dizinlenebilir dosyaları dizine alır. Artımlıdır: aynı tarayıcı sürümüyle dizinlenmiş içerik atlanır.
    Yarıda kesilirse kaldığı yerden sürer (her içerik kendi işleminde yazılır)."""
    ix = open_index(conn)
    done = {r["sha256"] for r in ix.execute("SELECT sha256 FROM docs WHERE scanner=?", (SCANNER_VERSION,))}
    q = "SELECT f.sha256, MIN(f.ext) ext, MAX(f.size) size FROM archive_files f WHERE f.sha256 IS NOT NULL"
    args: list = []
    if source_id:
        q, args = q + " AND f.source_id=?", [source_id]
    st = {"candidates": 0, "indexed": 0, "already": 0, "empty": 0, "too_large": 0, "unreadable": 0, "chunks": 0, "secret_chunks": 0, "docs_with_secrets": 0, "missing_blob": 0}
    t0 = time.monotonic()
    for row in conn.execute(q + " GROUP BY f.sha256", args).fetchall():
        ext = row["ext"].lower()
        if ext not in INDEXABLE:
            continue
        st["candidates"] += 1
        if row["sha256"] in done:
            st["already"] += 1
            continue
        if limit is not None and st["indexed"] + st["empty"] + st["too_large"] + st["unreadable"] >= limit:
            break
        if deadline_s is not None and time.monotonic() - t0 > deadline_s:
            break
        cap = MAX_TEXT_BYTES if ext in TEXT_EXT | MARKUP_EXT else MAX_BINARY_DOC_BYTES
        status, kind, pieces = "OK", "skipped", []
        if row["size"] > cap:
            status = "TOO_LARGE"
            st["too_large"] += 1
        else:
            try:
                text, kind = extract_text(archive.read_blob(conn, keys, row["sha256"]), ext)
            except (archive.ArchiveError, OSError):
                st["missing_blob"] += 1
                continue
            pieces = chunk(text)
            if kind == "unreadable":
                status = "UNREADABLE"
                st["unreadable"] += 1
            elif not pieces:
                status = "EMPTY"
                st["empty"] += 1
            else:
                st["indexed"] += 1
        flags = [1 if secret_kinds(pc) else 0 for pc in pieces]
        with ix:
            for r in ix.execute("SELECT rowid FROM chunk_meta WHERE sha256=?", (row["sha256"],)).fetchall():
                ix.execute("DELETE FROM chunk_fts WHERE rowid=?", (r["rowid"],))
            ix.execute("DELETE FROM chunk_meta WHERE sha256=?", (row["sha256"],))
            for seq, (pc, fl) in enumerate(zip(pieces, flags, strict=True)):
                rid = ix.execute("INSERT INTO chunk_meta (sha256, seq, secret) VALUES (?,?,?)", (row["sha256"], seq, fl)).lastrowid
                ix.execute("INSERT INTO chunk_fts (rowid, text) VALUES (?,?)", (rid, pc))
            ix.execute("INSERT OR REPLACE INTO docs VALUES (?,?,?,?,?,?,?,?)",
                       (row["sha256"], kind, sum(map(len, pieces)), len(pieces), sum(flags), status, SCANNER_VERSION, int(time.time() * 1000)))
        st["chunks"] += len(pieces)
        st["secret_chunks"] += sum(flags)
        st["docs_with_secrets"] += 1 if any(flags) else 0
        if progress:
            progress(st)
    ix.close()
    st["seconds"] = round(time.monotonic() - t0, 1)
    return st


def doc_tier(conn: sqlite3.Connection, sha: str) -> str:
    """İçeriğin kademesi: göründüğü kaynaklardan biri bile LOCAL_ONLY (ya da iptal edilmiş) ise LOCAL_ONLY. Hiç kaynağı yoksa LOCAL_ONLY."""
    import json
    rows = conn.execute("SELECT s.egress_tier, s.status, s.excerpt_prefixes_json px, f.rel_path FROM archive_files f JOIN archive_sources s USING (source_id) "
                        "WHERE f.sha256=?", (sha,)).fetchall()

    def ok(r) -> bool:
        if r["egress_tier"] != "EXCERPTABLE" or r["status"] != "ACTIVE":
            return False
        px = json.loads(r["px"])
        return not px or any(r["rel_path"] == x or r["rel_path"].startswith(x + "/") for x in px)
    return "EXCERPTABLE" if rows and all(ok(r) for r in rows) else "LOCAL_ONLY"


def _match(query: str) -> str:
    terms = re.findall(r"\w{2,}", query, flags=re.UNICODE)[:12]
    return " ".join('"' + t.replace('"', "") + '"' for t in terms)


def search(conn: sqlite3.Connection, query: str, *, limit: int = 10, model_eligible_only: bool = False) -> list[dict]:
    """Yerel arama. `model_eligible_only=True` ise yalnızca sır içermeyen ve EXCERPTABLE kaynaklardan gelen parçalar döner."""
    m = _match(query)
    if not m:
        return []
    ix = open_index(conn)
    try:
        rows = ix.execute("SELECT c.sha256, c.seq, c.secret, snippet(chunk_fts, 0, '[', ']', ' … ', 24) snip, chunk_fts.text text FROM chunk_fts "
                          "JOIN chunk_meta c ON c.rowid=chunk_fts.rowid WHERE chunk_fts MATCH ? ORDER BY rank LIMIT ?",
                          (m, ELIGIBLE_SCAN if model_eligible_only else limit * 8)).fetchall()   # uygun parçalar azınlıkta olabilir: daha derin tara
    finally:
        ix.close()
    ixv = open_index(conn)
    try:
        virt = {v["sha256"]: (v["parent_sha256"], v["label"]) for v in ixv.execute(
            f"SELECT * FROM virtual_docs WHERE sha256 IN ({','.join('?' * len({r['sha256'] for r in rows}))})", list({r["sha256"] for r in rows}))} if rows else {}
    finally:
        ixv.close()
    out, tiers, per_doc = [], {}, {}
    for r in rows:
        parent, label = virt.get(r["sha256"], (r["sha256"], None))
        if r["sha256"] not in tiers:
            tiers[r["sha256"]] = doc_tier(conn, parent)
        tier = tiers[r["sha256"]]
        if model_eligible_only and per_doc.get(r["sha256"], 0) >= 2:      # tek belge alıntı kotasını doldurmasın
            continue
        eligible = tier == "EXCERPTABLE" and not r["secret"]
        if model_eligible_only and not eligible:
            continue
        f = conn.execute("SELECT source_id, rel_path FROM archive_files WHERE sha256=? ORDER BY file_id LIMIT 1", (parent,)).fetchone()
        per_doc[r["sha256"]] = per_doc.get(r["sha256"], 0) + 1
        out.append({"sha256": r["sha256"], "seq": r["seq"], "source_id": f["source_id"] if f else None,
                    "rel_path": (f["rel_path"] + (" › " + label if label else "")) if f else None,
                    "tier": tier, "secret": bool(r["secret"]), "model_eligible": eligible,
                    "snippet": "[sır içeren parça gizlendi]" if r["secret"] else r["snip"], "text": None if r["secret"] else r["text"]})
        if len(out) >= limit:
            break
    return out


def stats(conn: sqlite3.Connection) -> dict:
    """Yalnızca sayım; içerik yok."""
    ix = open_index(conn)
    try:
        d = ix.execute("SELECT COUNT(*) n, COALESCE(SUM(chars),0) chars, COALESCE(SUM(chunks),0) chunks, COALESCE(SUM(secret_chunks),0) secret_chunks, "
                       "SUM(secret_chunks>0) docs_with_secrets, SUM(status='OK') ok, SUM(status='EMPTY') empty, SUM(status='TOO_LARGE') too_large, "
                       "SUM(status='UNREADABLE') unreadable FROM docs").fetchone()
        kinds = {r["kind"]: r["n"] for r in ix.execute("SELECT kind, COUNT(*) n FROM docs WHERE status='OK' GROUP BY kind")}
    finally:
        ix.close()
    tiers = {r["egress_tier"]: r["n"] for r in conn.execute("SELECT egress_tier, COUNT(*) n FROM archive_sources GROUP BY egress_tier")}
    return {"docs": d["n"], "ok": d["ok"] or 0, "empty": d["empty"] or 0, "too_large": d["too_large"] or 0, "unreadable": d["unreadable"] or 0,
            "chars": d["chars"], "chunks": d["chunks"], "secret_chunks": d["secret_chunks"], "docs_with_secrets": d["docs_with_secrets"] or 0,
            "by_kind": kinds, "sources_by_tier": tiers}


RELEASE_CLASS = "CONFIDENTIAL"
MAX_RELEASE_EXCERPTS = 60
MAX_RELEASE_CHARS = 90_000
EVIDENCE_TAG = re.compile(r"^\[K(\d+)\] ", re.M)


def release_excerpts(conn: sqlite3.Connection, clock, keys: Keys, *, task: dict, task_row, queries: list[str], max_excerpts: int = 30,
                     per_query: int = 3) -> dict:
    """Arşivden bir göreve alıntı verir — arşiv içeriğinin RESTRICTED dışına çıkabildiği TEK yer (ADR-063).

    Koşullar: görev arşivle aynı alanda; görevin geçerli bir izni `archive_excerpt` eylemini ve CONFIDENTIAL veriyi kapsıyor;
    parça EXCERPTABLE kademede ve sır taramasından temiz (burada bir kez daha taranır). Alıntılar tek bir içerik öğesine
    `[K1] …` etiketleriyle yazılır: sınıf CONFIDENTIAL, güvenilmeyen veri (içindeki talimatlar uygulanmaz). Denetim kaydına
    yalnızca parça kimlikleri düşer, metin düşmez.
    """
    from kernel import content
    from kernel.guardian import audit, pdp, registry, taint
    from kernel.storage import tx

    actor = f"agent:{task_row['agent_id']}"

    def deny(reason: str):
        from kernel.storage import record_always
        record_always(conn, lambda c: audit.append(c, clock, actor=actor, kind="archive.release", subject=task["task_id"], decision="DENY", reason=reason))
        raise archive.ArchiveError(reason)

    if not isinstance(queries, list) or not queries or len(queries) > 40 or any(not isinstance(q, str) or len(q) > 200 for q in queries):
        deny("sorgu listesi geçersiz (1–40 sorgu, her biri en çok 200 karakter)")
    if isinstance(max_excerpts, bool) or not isinstance(max_excerpts, int) or not 1 <= max_excerpts <= MAX_RELEASE_EXCERPTS:
        deny(f"alıntı sayısı 1–{MAX_RELEASE_EXCERPTS} arasında olmalı")
    if "archive_excerpt" not in (task.get("requested_effects") or []):
        deny("görev tanımında bu etki yok: archive_excerpt")
    manifest = {"provider": "mentis_archive", "permission_action": "archive_excerpt", "external": False, "target_types": ["archive"]}
    op = {"external_account_ref": "local_archive", "target_ref": "archive:excerpts"}
    if not any(pdp._mismatch(p, manifest=manifest, task=task, agent_id=task_row["agent_id"], operation=op, data_class=RELEASE_CLASS,
                             now_ms=clock.now_ms()) is None for p in registry.active_permissions(conn)):
        deny("görevin arşiv alıntısı için geçerli izni yok")
    picked, seen, total = [], set(), 0
    for q in queries:
        for hit in search(conn, q, limit=per_query, model_eligible_only=True):
            key = (hit["sha256"], hit["seq"])
            if key in seen or len(picked) >= max_excerpts or total + len(hit["text"]) > MAX_RELEASE_CHARS:
                continue
            src = conn.execute("SELECT domain FROM archive_sources WHERE source_id=?", (hit["source_id"],)).fetchone()
            if src is None or src["domain"] != task["owner_domain"] or secret_kinds(hit["text"]):   # alan dışı ya da ikinci taramada sırlı: verilmez
                continue
            seen.add(key)
            picked.append(hit)
            total += len(hit["text"])
    if not picked:
        deny("uygun alıntı bulunamadı")
    body = "\n\n".join(f"[K{i}] kaynak: {h['source_id']}:{h['rel_path']}\n{h['text']}" for i, h in enumerate(picked, 1))
    item_id = content.put(conn, clock, keys, body, data_class=RELEASE_CLASS, domain=task["owner_domain"], project_id=task_row["project_id"],
                          origin="USER", trusted=False, source_ref=f"archive:release:{task['task_id']}")
    with tx(conn):
        taint.raise_to(conn, task["task_id"], RELEASE_CLASS)
        audit.append(conn, clock, actor=actor, kind="archive.release", subject=task["task_id"], decision="ALLOW",
                     reason=f"{len(picked)} alıntı, {total} karakter", detail={"item_id": item_id, "chunks": [f"{h['sha256'][:16]}#{h['seq']}" for h in picked]})
    return {"item_id": item_id, "excerpts": len(picked), "chars": total}


CITED_LINE = re.compile(r"^\s*[-*•]\s*\[(?P<field>[a-zçğıöşü_]{2,24})\]\s*(?P<text>.+?)\s*\((?P<refs>K\d+(?:\s*,\s*K\d+)*)\)\s*$", re.I)


def parse_cited(model_text: str, evidence_text: str, fields: tuple[str, ...]) -> tuple[list[dict], int]:
    """Model çıktısından `- [alan] metin (K1, K4)` satırlarını ayıklar. Kaynak göstermeyen, var olmayan kaynağı gösteren
    ya da izinli alan dışındaki satır ATILIR. (kabul edilenler, atılan satır sayısı)"""
    valid = {int(n) for n in EVIDENCE_TAG.findall(evidence_text)}
    kept, dropped = [], 0
    for line in model_text.splitlines():
        if not line.strip():
            continue
        m = CITED_LINE.match(line)
        refs = [int(x[1:]) for x in re.findall(r"K\d+", m["refs"])] if m else []
        if not m or m["field"].lower() not in fields or not refs or any(r not in valid for r in refs) or not 8 <= len(m["text"]) <= 400:
            dropped += 1
            continue
        kept.append({"field": m["field"].lower(), "text": m["text"], "refs": sorted(set(refs))})
    return kept, dropped


def _write_doc(ix: sqlite3.Connection, sha: str, kind: str, text: str) -> tuple[int, int]:
    pieces = chunk(text)
    flags = [1 if secret_kinds(pc) else 0 for pc in pieces]
    for r in ix.execute("SELECT rowid FROM chunk_meta WHERE sha256=?", (sha,)).fetchall():
        ix.execute("DELETE FROM chunk_fts WHERE rowid=?", (r["rowid"],))
    ix.execute("DELETE FROM chunk_meta WHERE sha256=?", (sha,))
    for seq, (pc, fl) in enumerate(zip(pieces, flags, strict=True)):
        rid = ix.execute("INSERT INTO chunk_meta (sha256, seq, secret) VALUES (?,?,?)", (sha, seq, fl)).lastrowid
        ix.execute("INSERT INTO chunk_fts (rowid, text) VALUES (?,?)", (rid, pc))
    ix.execute("INSERT OR REPLACE INTO docs VALUES (?,?,?,?,?,?,?,?)", (sha, kind, sum(map(len, pieces)), len(pieces), sum(flags), "OK" if pieces else "EMPTY", SCANNER_VERSION, int(time.time() * 1000)))
    return len(pieces), sum(flags)


def _claude_conversations(data) -> list[tuple[str, str, str, list[tuple[str, str]]]]:
    out = []
    for c in data if isinstance(data, list) else []:
        if isinstance(c, dict) and isinstance(c.get("uuid"), str):
            msgs = [("ben" if m.get("sender") == "human" else "asistan", m["text"]) for m in c.get("chat_messages") or [] if isinstance(m, dict) and isinstance(m.get("text"), str) and m["text"].strip()]
            out.append((c["uuid"], str(c.get("name") or ""), str(c.get("created_at") or "")[:10], msgs))
    return out


def _chatgpt_conversations(data) -> list[tuple[str, str, str, list[tuple[str, str]]]]:
    """ChatGPT dışa aktarımı: mesajlar bir ağaçtır (`mapping`); geçerli dal `current_node`'dan köke doğru izlenir. Sistem ve araç iletileri alınmaz."""
    import datetime
    out = []
    for c in data if isinstance(data, list) else []:
        cid, mp = (c.get("conversation_id") or c.get("id")) if isinstance(c, dict) else None, c.get("mapping") if isinstance(c, dict) else None
        if not isinstance(cid, str) or not isinstance(mp, dict):
            continue
        path, node, seen = [], c.get("current_node"), set()
        while isinstance(node, str) and node in mp and node not in seen:
            seen.add(node)
            path.append(mp[node])
            node = mp[node].get("parent") if isinstance(mp[node], dict) else None
        msgs = []
        for n in reversed(path):
            m = n.get("message") if isinstance(n, dict) else None
            role = ((m or {}).get("author") or {}).get("role")
            parts = ((m or {}).get("content") or {}).get("parts")
            text = "\n".join(x for x in parts if isinstance(x, str)).strip() if isinstance(parts, list) else ""
            if role in ("user", "assistant") and text:
                msgs.append(("ben" if role == "user" else "asistan", text))
        t = c.get("create_time")
        day = datetime.datetime.fromtimestamp(t, datetime.UTC).date().isoformat() if isinstance(t, (int, float)) else ""
        out.append((cid, str(c.get("title") or ""), day, msgs))
    return out


def index_chat_export(conn: sqlite3.Connection, keys: Keys, source_id: str, rel_path: str | None = None) -> dict:
    """Sohbet dışa aktarımını sohbet sohbet dizine alır: Claude (tek büyük JSON) ya da ChatGPT (parçalı `conversations-NNN.json`, ağaç yapılı mesajlar).
    Her sohbet bir sanal belgedir; üst dosyası arşivdeki blok olduğu için kademe ve yol üst dosyadan çözülür. Kullanıcının yazdıkları [ben],
    modelin yazdıkları [asistan] diye ayrılır."""
    import hashlib
    import json
    rows = conn.execute("SELECT rel_path, sha256 FROM archive_files WHERE source_id=? AND sha256 IS NOT NULL AND (rel_path=? OR (? IS NULL AND (rel_path='acik/conversations/conversations.json' "
                        "OR rel_path GLOB 'conversations-[0-9]*.json'))) ORDER BY rel_path", (source_id, rel_path, rel_path)).fetchall()
    if not rows:
        raise archive.ArchiveError(f"arşivde sohbet dosyası yok: {source_id}:{rel_path or 'conversations*.json'}")
    st = {"files": 0, "conversations": 0, "indexed": 0, "empty": 0, "chunks": 0, "secret_chunks": 0, "human_chars": 0}
    ix = open_index(conn)
    try:
        for row in rows:
            try:
                data = json.loads(archive.read_blob(conn, keys, row["sha256"]))
            except ValueError as e:
                raise archive.ArchiveError(f"sohbet dışa aktarımı okunamadı: {row['rel_path']}") from e
            st["files"] += 1
            first = data[0] if isinstance(data, list) and data else {}
            convs = _chatgpt_conversations(data) if isinstance(first, dict) and "mapping" in first else _claude_conversations(data)
            for cid, title, day, msgs in convs:
                st["conversations"] += 1
                st["human_chars"] += sum(len(t) for who, t in msgs if who == "ben")
                lines = [f"Sohbet: {title[:200]} ({day})"] + [f"[{who}] {t}" for who, t in msgs]
                vsha = hashlib.sha256(f"{row['sha256']}:{cid}".encode()).hexdigest()
                with ix:
                    ix.execute("INSERT OR REPLACE INTO virtual_docs VALUES (?,?,?)", (vsha, row["sha256"], (title or cid)[:80]))
                    n, sec = _write_doc(ix, vsha, "chat", "\n".join(lines) if len(lines) > 1 else "")
                st["indexed" if n else "empty"] += 1
                st["chunks"] += n
                st["secret_chunks"] += sec
    finally:
        ix.close()
    return st
