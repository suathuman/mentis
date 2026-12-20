"""Kişisel dijital arşiv — ham kanıt arşivinin yerel dosya bağlayıcısı (§8.2, ADR-059).

- Her kaynak kayıtlıdır: kök, amaç, saklama, veri sınıfı. Kayıt kontrol düzlemi değişikliğidir.
- Dosyalar AES-256-GCM ile parça parça şifrelenir, içerik özetiyle tekilleştirilir ve arşiv kökünde durur.
  Anahtar, veri anahtarından türetilir (HKDF); kurtarma anahtarıyla geri kazanılabilir.
- Sır dosyaları (özel anahtar, parola/çerez deposu, `.env`) ARŞİVE ALINMAZ: yalnızca adı ve nedeni dizine yazılır.
- Varsayılan sınıf RESTRICTED: arşiv içeriği hiçbir model sağlayıcısına ve hiçbir web sorgusuna gitmez (I-24).
- Bu modül içerik yazdırmaz; yalnızca sayım döner.
"""
from __future__ import annotations

import fnmatch
import hashlib
import json
import os
import sqlite3
import struct
import time
from pathlib import Path

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from kernel.clock import Clock
from kernel.guardian import audit
from kernel.guardian.keys import Keys
from kernel.ids import new_id
from kernel.storage import tx

MAGIC = b"MENTISARCH1\n"
CHUNK = 1 << 20
DEFAULT_MAX_BLOB = 256 * 1024 * 1024
SF_DATALESS = 0x40000000                                     # macOS: içerik yerelde değil (iCloud/OneDrive yer tutucusu)
# Sır taşıyan dosyalar: içerik alınmaz ("Gizli dosyalar SSD'ye kopyalanmaz").
SECRET_NAMES = (".env", ".env.*", "*.pem", "*.key", "*.p12", "*.pfx", "*.keychain", "*.keychain-db", "id_rsa*", "id_ed25519*", "id_ecdsa*",
                "id_dsa*", ".netrc", "*.kdbx", "*.jks", "Login Data*", "Cookies", "Cookies-journal", "Web Data*", "*.agekey",
                "credentials", "credentials.json", "*credentials*.json", "*.mobileprovision", "authorized_keys", "known_hosts",
                "device.key", "device-auto.key", "root.key", "KURTARMA-ANAHTARI*", "secrets.*", "*.secret", "token.json", "*token*.json",
                "key4.db", "logins.json", "cert9.db", "Local State")
SECRET_DIRS = (".ssh", ".gnupg", ".aws", ".azure", ".kube", "Keychains", ".docker", ".password-store", "gcloud", "1Password", "Bitwarden")
# Gürültü: yeniden üretilebilir ya da değersiz; dizine de alınmaz.
NOISE_DIRS = ("node_modules", ".venv", "venv", "__pycache__", ".git", ".cache", "Caches", "Cache", "Code Cache", "GPUCache", "DerivedData",
              ".Trash", ".npm", ".pnpm-store", ".gradle", ".m2", "target", ".next", ".turbo", "dist-newstyle", "Pods", ".tox",
              ".mypy_cache", ".ruff_cache", ".pytest_cache", "CachedData", "Service Worker", "ShaderCache", "blob_storage", "Crashpad",
              "logs", "Logs", "tmp", "Temp", "IndexedDB", "Local Storage", "Session Storage", "WebKit", "com.apple.metadata")


class ArchiveError(Exception):
    pass


def archive_key(keys: Keys, generation: int | None = None) -> tuple[int, bytes]:
    gen, base = keys.data_key("control_payloads", generation)
    return gen, HKDF(algorithm=hashes.SHA256(), length=32, salt=None, info=b"mentis-archive-v1").derive(base)


def root_dir(conn: sqlite3.Connection) -> Path:
    r = conn.execute("SELECT value FROM meta WHERE key='archive_root'").fetchone()
    if r is None:
        raise ArchiveError("arşiv kökü tanımlı değil (mentis archive root <klasör>)")
    return Path(r["value"])


def _blob_path(root: Path, sha: str) -> Path:
    return root / "blobs" / sha[:2] / f"{sha}.mar"


def _is_secret(name: str) -> bool:
    return any(fnmatch.fnmatchcase(name, p) for p in SECRET_NAMES)


def _store_blob(root: Path, key: bytes, gen: int, src: Path, size: int) -> str | None:
    """Dosyayı okurken özetler ve şifreler. Okuma sırasında dosya değişirse None (bir sonraki koşuda yeniden denenir)."""
    h = hashlib.sha256()
    aes = AESGCM(key)
    base = os.urandom(8)
    tmp = root / "tmp" / f"{os.getpid()}-{time.time_ns()}.part"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    n, total = 0, 0
    with open(src, "rb") as f, open(tmp, "wb") as out:
        out.write(MAGIC + struct.pack(">IQ", gen, size) + base)
        while True:
            chunk = f.read(CHUNK)
            last = len(chunk) < CHUNK
            h.update(chunk)
            total += len(chunk)
            ct = aes.encrypt(base + struct.pack(">I", n), chunk, struct.pack(">I?", n, last))    # AAD: sıra + son parça işareti
            out.write(struct.pack(">I", len(ct)) + ct)
            n += 1
            if last:
                break
        out.flush()
        os.fsync(out.fileno())
    if total != size:
        tmp.unlink(missing_ok=True)
        return None
    sha = h.hexdigest()
    dst = _blob_path(root, sha)
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        tmp.unlink()
    else:
        os.replace(tmp, dst)
    return sha


def read_blob(conn: sqlite3.Connection, keys: Keys, sha: str) -> bytes:
    """Arşivden bir dosyanın düz içeriğini döner (doğrulama ve geri alma için)."""
    p = _blob_path(root_dir(conn), sha)
    with open(p, "rb") as f:
        if f.read(len(MAGIC)) != MAGIC:
            raise ArchiveError("arşiv dosyası tanınmıyor")
        gen, size = struct.unpack(">IQ", f.read(12))
        base = f.read(8)
        aes = AESGCM(archive_key(keys, gen)[1])
        out, n = bytearray(), 0
        while True:
            head = f.read(4)
            if not head:
                raise ArchiveError("arşiv dosyası kesik (son parça yok)")
            ct = f.read(struct.unpack(">I", head)[0])
            last = f.peek(1) == b"" if hasattr(f, "peek") else False
            try:
                out += aes.decrypt(base + struct.pack(">I", n), ct, struct.pack(">I?", n, last))
            except Exception as e:
                raise ArchiveError("arşiv dosyası bozuk ya da değiştirilmiş") from e
            n += 1
            if last:
                break
    if len(out) != size or hashlib.sha256(out).hexdigest() != sha:
        raise ArchiveError("arşiv içeriği özetiyle uyuşmuyor")
    return bytes(out)


def verify_blob(conn: sqlite3.Connection, keys: Keys, sha: str) -> int:
    """Arşivdeki bloğu baştan sona çözer ve özetini doğrular; içeriği bellekte biriktirmez (çok büyük dosyalar için).
    Çözülen bayt sayısını döner; uyuşmazlıkta ArchiveError. Bir dosyanın arşivde SAĞLAM durduğunun kanıtı budur."""
    p = _blob_path(root_dir(conn), sha)
    h, total, n = hashlib.sha256(), 0, 0
    with open(p, "rb") as f:
        if f.read(len(MAGIC)) != MAGIC:
            raise ArchiveError("arşiv dosyası tanınmıyor")
        gen, size = struct.unpack(">IQ", f.read(12))
        base = f.read(8)
        aes = AESGCM(archive_key(keys, gen)[1])
        while True:
            head = f.read(4)
            if not head:
                raise ArchiveError("arşiv dosyası kesik (son parça yok)")
            ct = f.read(struct.unpack(">I", head)[0])
            last = f.peek(1) == b""
            try:
                pt = aes.decrypt(base + struct.pack(">I", n), ct, struct.pack(">I?", n, last))
            except Exception as e:
                raise ArchiveError("arşiv dosyası bozuk ya da değiştirilmiş") from e
            h.update(pt)
            total += len(pt)
            n += 1
            if last:
                break
    if total != size or h.hexdigest() != sha:
        raise ArchiveError("arşiv içeriği özetiyle uyuşmuyor")
    return total


def register_source(conn: sqlite3.Connection, clock: Clock, p: dict, authority) -> None:
    """Kontrol düzlemi değişikliği: hangi klasör, hangi amaçla, hangi saklama politikasıyla arşivlenir."""
    authority.check()
    root = Path(p["root"]).resolve()
    if not root.is_dir():
        raise ArchiveError(f"kaynak klasör yok: {root}")
    conn.execute("INSERT INTO archive_sources (source_id, kind, root, purpose, retention, data_class, domain, exclude_json, status, registered_by, registered_ms) "
                 "VALUES (?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(source_id) DO UPDATE SET root=excluded.root, purpose=excluded.purpose, "
                 "retention=excluded.retention, exclude_json=excluded.exclude_json, status='ACTIVE', registered_by=excluded.registered_by, registered_ms=excluded.registered_ms",
                 (p["source_id"], "LOCAL_DIR", str(root), p["purpose"], p["retention"], p.get("data_class", "RESTRICTED"), p.get("domain", "CORE"),
                  json.dumps(p.get("exclude", [])), "ACTIVE", authority.ref, clock.now_ms()))


def ingest(conn: sqlite3.Connection, clock: Clock, keys: Keys, source_id: str, *, max_blob_bytes: int = DEFAULT_MAX_BLOB,
           progress=None, commit_every: int = 500) -> dict:
    """Kaynağı tarar; yeni/değişmiş dosyaları şifreleyip arşive alır. Artımlıdır (boyut + değişiklik zamanı aynıysa atlar)
    ve yarıda kesilirse kaldığı yerden sürer. Simgesel bağlar izlenmez."""
    src = conn.execute("SELECT * FROM archive_sources WHERE source_id=? AND status='ACTIVE'", (source_id,)).fetchone()
    if src is None:
        raise ArchiveError(f"kayıtlı ve etkin arşiv kaynağı değil: {source_id}")
    root, aroot = Path(src["root"]), root_dir(conn)
    if not aroot.is_dir():
        raise ArchiveError(f"arşiv kökü erişilebilir değil: {aroot}")
    gen, key = archive_key(keys)
    excl = [str(Path(x)) for x in json.loads(src["exclude_json"])] + [str(aroot.resolve())]
    run_id, now = new_id("ARUN"), clock.now_ms()
    st = {"scanned": 0, "stored": 0, "deduplicated": 0, "unchanged": 0, "secret_skipped": 0, "too_large": 0, "unreadable": 0, "changed_during_read": 0,
          "bytes_stored": 0, "bytes_seen": 0, "noise_dirs_skipped": 0, "secret_dirs_skipped": 0, "symlinks": 0, "not_local": 0}
    conn.execute("INSERT INTO archive_runs (run_id, source_id, started_ms, stats_json) VALUES (?,?,?,?)", (run_id, source_id, now, "{}"))
    known = {r["rel_path"]: (r["size"], r["mtime_ms"], r["sha256"], r["skip_reason"])
             for r in conn.execute("SELECT rel_path, size, mtime_ms, sha256, skip_reason FROM archive_files WHERE source_id=?", (source_id,))}
    have = {r[0] for r in conn.execute("SELECT sha256 FROM archive_blobs")}
    pending: list[tuple] = []

    def flush():
        if not pending:
            return
        with tx(conn):
            conn.executemany("INSERT INTO archive_files (source_id, rel_path, size, mtime_ms, sha256, skip_reason, ext, run_id, seen_ms) VALUES (?,?,?,?,?,?,?,?,?) "
                             "ON CONFLICT(source_id, rel_path) DO UPDATE SET size=excluded.size, mtime_ms=excluded.mtime_ms, sha256=excluded.sha256, "
                             "skip_reason=excluded.skip_reason, run_id=excluded.run_id, seen_ms=excluded.seen_ms", pending)
            conn.execute("UPDATE archive_runs SET stats_json=? WHERE run_id=?", (json.dumps(st), run_id))
        pending.clear()
        if progress:
            progress(st)

    for dirpath, dirnames, filenames in os.walk(root, followlinks=False):
        keep = []
        for d in dirnames:
            full = os.path.join(dirpath, d)
            if d in SECRET_DIRS:
                st["secret_dirs_skipped"] += 1
            elif d in NOISE_DIRS or d.endswith((".app", ".photoslibrary/resources", ".xcarchive")) or any(full == e or full.startswith(e + os.sep) for e in excl):
                st["noise_dirs_skipped"] += 1
            elif os.path.islink(full):
                st["symlinks"] += 1
            else:
                keep.append(d)
        dirnames[:] = keep
        for name in filenames:
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, root)
            try:
                s = os.lstat(full)
            except OSError:
                st["unreadable"] += 1
                continue
            if not os.path.isfile(full) or os.path.islink(full):
                st["symlinks"] += os.path.islink(full)
                continue
            st["scanned"] += 1
            st["bytes_seen"] += s.st_size
            mtime = int(s.st_mtime * 1000)
            ext = os.path.splitext(name)[1].lower()[:16]
            k = known.get(rel)
            still_cloud = bool(getattr(s, "st_flags", 0) & SF_DATALESS)
            # Atlama nedeni artık geçerli değilse (dosya indirilmiş, ya da boyut sınırı yükseltilmiş) dosya yeniden değerlendirilir.
            skip_holds = k is not None and (k[3] == "secret" or (k[3] == "not_local" and still_cloud) or (k[3] == "too_large" and s.st_size > max_blob_bytes))
            if k and still_cloud and k[2] in have:            # içeriği arşivde olan dosya yeniden yalnızca-buluta dönmüş: kayıt korunur
                st["unchanged"] += 1
                continue
            if k and k[0] == s.st_size and k[1] == mtime and (k[2] in have or skip_holds):
                st["unchanged"] += 1
                continue
            sha, reason = None, None
            if getattr(s, "st_flags", 0) & SF_DATALESS:       # yalnızca bulutta duran dosya: okumak indirme başlatır ve bekletir
                reason = "not_local"
                st["not_local"] += 1
            elif _is_secret(name):
                reason = "secret"
                st["secret_skipped"] += 1
            elif s.st_size > max_blob_bytes:
                reason = "too_large"
                st["too_large"] += 1
            else:
                try:
                    sha = _store_blob(aroot, key, gen, Path(full), s.st_size)
                except OSError:
                    reason = "unreadable"
                    st["unreadable"] += 1
                if sha is None and reason is None:
                    reason = "changed_during_read"
                    st["changed_during_read"] += 1
                elif sha is not None:
                    if sha in have:
                        st["deduplicated"] += 1
                    else:
                        have.add(sha)
                        st["stored"] += 1
                        st["bytes_stored"] += s.st_size
                        conn.execute("INSERT OR IGNORE INTO archive_blobs VALUES (?,?,?,?)", (sha, s.st_size, gen, clock.now_ms()))
            pending.append((source_id, rel, s.st_size, mtime, sha, reason, ext, run_id, clock.now_ms()))
            if len(pending) >= commit_every:
                flush()
    flush()
    with tx(conn):
        conn.execute("UPDATE archive_runs SET finished_ms=?, stats_json=? WHERE run_id=?", (clock.now_ms(), json.dumps(st), run_id))
        audit.append(conn, clock, actor="archive", kind="archive.ingest", subject=source_id, decision="RECORDED", reason="arşiv koşusu tamamlandı",
                     detail={k: st[k] for k in ("scanned", "stored", "deduplicated", "unchanged", "secret_skipped", "too_large", "bytes_stored")})
    return st | {"run_id": run_id}


def ingest_file(conn: sqlite3.Connection, clock: Clock, keys: Keys, source_id: str, rel_path: str, *, max_blob_bytes: int = DEFAULT_MAX_BLOB) -> str | None:
    """Kayıtlı bir kaynağın TEK dosyasını hemen arşive alır ve içerik özetini döner (alınamadıysa None). Tüm kaynağı taramaz:
    indirilen bir bulut dosyasını, sistem onu yeniden buluta bırakmadan önce arşive almak için kullanılır. Sır ve boyut kuralları aynıdır."""
    src = conn.execute("SELECT * FROM archive_sources WHERE source_id=? AND status='ACTIVE'", (source_id,)).fetchone()
    if src is None:
        raise ArchiveError(f"kayıtlı ve etkin arşiv kaynağı değil: {source_id}")
    root, aroot = Path(src["root"]), root_dir(conn)
    full = (root / rel_path)
    if ".." in Path(rel_path).parts or Path(rel_path).is_absolute() or not aroot.is_dir():
        raise ArchiveError("geçersiz yol ya da arşiv kökü erişilemez")
    s = os.lstat(full)
    name = os.path.basename(rel_path)
    if not os.path.isfile(full) or os.path.islink(full) or _is_secret(name) or s.st_size > max_blob_bytes or any(
            part in SECRET_DIRS or part in NOISE_DIRS for part in Path(rel_path).parts[:-1]):
        return None
    gen, key = archive_key(keys)
    sha = _store_blob(aroot, key, gen, full, s.st_size) if s.st_size else hashlib.sha256(b"").hexdigest()
    if sha is None:
        return None
    if s.st_size == 0 and not _blob_path(aroot, sha).exists():
        return None                                           # boş dosya: tam tarama ele alır
    with tx(conn):
        conn.execute("INSERT OR IGNORE INTO archive_blobs VALUES (?,?,?,?)", (sha, s.st_size, gen, clock.now_ms()))
        conn.execute("INSERT INTO archive_files (source_id, rel_path, size, mtime_ms, sha256, skip_reason, ext, run_id, seen_ms) VALUES (?,?,?,?,?,NULL,?,?,?) "
                     "ON CONFLICT(source_id, rel_path) DO UPDATE SET size=excluded.size, mtime_ms=excluded.mtime_ms, sha256=excluded.sha256, skip_reason=NULL, "
                     "run_id=excluded.run_id, seen_ms=excluded.seen_ms",
                     (source_id, rel_path, s.st_size, int(s.st_mtime * 1000), sha, os.path.splitext(name)[1].lower()[:16], "ARUN-TEK-DOSYA", clock.now_ms()))
    return sha


def status(conn: sqlite3.Connection) -> dict:
    out = {"sources": []}
    for s in conn.execute("SELECT * FROM archive_sources ORDER BY source_id").fetchall():
        r = conn.execute("SELECT COUNT(*) n, COALESCE(SUM(size),0) bytes, SUM(sha256 IS NOT NULL) stored, SUM(skip_reason='secret') secret, "
                         "SUM(skip_reason='too_large') large, SUM(skip_reason='not_local') cloud FROM archive_files WHERE source_id=?", (s["source_id"],)).fetchone()
        out["sources"].append({"source_id": s["source_id"], "root": s["root"], "purpose": s["purpose"], "data_class": s["data_class"], "status": s["status"],
                               "files": r["n"], "bytes": r["bytes"], "with_content": r["stored"] or 0, "secret_skipped": r["secret"] or 0, "too_large": r["large"] or 0, "not_local": r["cloud"] or 0})
    b = conn.execute("SELECT COUNT(*) n, COALESCE(SUM(size),0) bytes FROM archive_blobs").fetchone()
    out["unique_blobs"], out["unique_bytes"] = b["n"], b["bytes"]
    return out


def verify_sample(conn: sqlite3.Connection, keys: Keys, n: int = 20) -> dict:
    """Rastgele n blobu çözer ve özetini doğrular."""
    ok = bad = 0
    for r in conn.execute("SELECT sha256 FROM archive_blobs ORDER BY RANDOM() LIMIT ?", (n,)).fetchall():
        try:
            read_blob(conn, keys, r["sha256"])
            ok += 1
        except (ArchiveError, OSError):
            bad += 1
    return {"checked": ok + bad, "ok": ok, "bad": bad}
