"""Kontrol veritabanının şifreli yedeği ve geri yüklemesi (G35, G44).

Yedek: çevrimiçi tutarlı anlık kopya → bütünlük denetimi → AES-256-GCM ('backup' veri anahtarı) → hedefe atomik
yazma → geri okuyup doğrulama. Başlık, veri anahtarlarının SARILI hâllerini taşır (kök ve kurtarma anahtarıyla);
düz anahtar hiçbir yerde yoktur. Geri yükleme mevcut dosyayı silmez, yanına ayırır; ardından silme günlüğü uygulanır,
yarım eylemler mutabakata alınır ve kullanıcı gözden geçirene kadar GLOBAL durdurma konur.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import sqlite3
import time
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from infrastructure.backup import tombstones
from kernel.clock import Clock
from kernel.guardian import audit, registry, stop
from kernel.guardian import keys as keys_mod
from kernel.guardian.keys import Keys, KeyStore
from kernel.storage import check_integrity, connect, tx
from kernel.storage.migrate import restore_file, schema_version

MAGIC = "MENTIS-BACKUP-1"
SUFFIX = ".mbk"


class BackupError(Exception):
    pass


class TooManyAttempts(BackupError):
    pass


class OlderBackup(BackupError):
    """Bu Mac daha yeni bir yedek almıştı: geri sarma olabilir (O-49)."""


def target_dir(conn: sqlite3.Connection) -> Path:
    r = conn.execute("SELECT value FROM meta WHERE key='backup_target'").fetchone()
    if r is None:
        raise BackupError("yedek hedefi tanımlı değil (mentis backup target <klasör>)")
    return Path(r["value"])


def create(conn: sqlite3.Connection, clock: Clock, keys: Keys, home: Path, target: Path | None = None) -> Path:
    target = Path(target) if target else target_dir(conn)
    if not target.is_dir():
        raise BackupError(f"yedek hedefi erişilebilir değil: {target}")
    home = Path(home)
    snap = home / f"backup-snapshot-{time.time_ns()}.db"
    try:
        conn.execute("VACUUM INTO ?", (str(snap),))
        c2 = connect(snap)
        try:
            check_integrity(c2)                               # bozuk veritabanının yedeği alınmaz
            sv = schema_version(c2)
            wrapped = [{"purpose": r["purpose"], "generation": r["generation"], "wrapped_by": r["wrapped_by"],
                        "nonce": base64.b64encode(r["nonce"]).decode(), "ciphertext": base64.b64encode(r["ciphertext"]).decode()}
                       for r in c2.execute("SELECT * FROM wrapped_keys ORDER BY purpose, generation, wrapped_by")]
        finally:
            c2.close()
        plain = snap.read_bytes()
    finally:
        snap.unlink(missing_ok=True)                          # geçici anlık kopya (şifresiz) diskte bırakılmaz
    name = f"mentis-control-{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime(clock.now_ms() / 1000))}-{clock.now_ms() % 1000:03d}"
    seq = max(keys.store.get_counter("backup-seq"), _db_seq(conn)) + 1     # tekdüze artan yedek sıra numarası
    name = f"{name}-s{seq:06d}"
    gen, nonce, ct = keys.seal("backup", plain, name)
    header = {"magic": MAGIC, "name": name, "seq": seq, "created_at": clock.iso(), "schema_version": sv, "key_generation": gen,
              "nonce": base64.b64encode(nonce).decode(), "plaintext_sha256": hashlib.sha256(plain).hexdigest(),
              "wrapped_keys": wrapped}
    blob = json.dumps(header, sort_keys=True).encode() + b"\n" + ct
    out = target / (name + SUFFIX)
    tmp = target / (name + ".partial")
    with open(tmp, "wb") as f:
        f.write(blob)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, out)
    (target / (name + SUFFIX + ".sha256")).write_text(hashlib.sha256(blob).hexdigest() + f"  {out.name}\n")
    local_log = home / tombstones.NAME                         # silme günlüğünün hedef kopyasını eşitle
    merged = tombstones.merge_files(local_log, target / tombstones.NAME)
    if merged and merged != tombstones._lines(target / tombstones.NAME):
        (target / tombstones.NAME).write_text("\n".join(merged) + "\n")
    verify(out, lambda p, g: keys.data_key(p, g)[1])           # yazılanı geri oku ve çöz
    keys.store.put_counter("backup-seq", seq)                  # veritabanından bağımsız en yüksek sıra
    with tx(conn):
        conn.execute("INSERT INTO meta (key, value) VALUES ('backup_seq', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (str(seq),))
        conn.execute("INSERT INTO meta (key, value) VALUES ('last_backup', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                     (json.dumps({"file": str(out), "at": clock.iso(), "sha256": header["plaintext_sha256"]}),))
        audit.append(conn, clock, actor="backup", kind="backup.create", subject=out.name, decision="RECORDED",
                     reason="şifreli yedek alındı ve doğrulandı", detail={"bytes": len(blob), "schema_version": sv})
    return out


def _seq(header: dict) -> int:
    """Sıra numarası addan okunur: ad şifrelemenin doğrulanan verisidir, başlıktaki alan değiştirilse de işe yaramaz."""
    m = re.search(r"-s(\d{6})$", header.get("name", ""))
    return int(m.group(1)) if m else 0


def _db_seq(conn: sqlite3.Connection) -> int:
    r = conn.execute("SELECT value FROM meta WHERE key='backup_seq'").fetchone()
    return int(r["value"]) if r else 0


def _parse(path: Path) -> tuple[dict, bytes]:
    blob = Path(path).read_bytes()
    side = Path(str(path) + ".sha256")
    if side.exists() and side.read_text().split()[0] != hashlib.sha256(blob).hexdigest():
        raise BackupError("yedek dosyası özetiyle uyuşmuyor (bozulmuş)")
    head, sep, ct = blob.partition(b"\n")
    try:
        header = json.loads(head)
    except ValueError as e:
        raise BackupError("yedek başlığı okunamadı") from e
    if not sep or header.get("magic") != MAGIC:
        raise BackupError("bu bir MENTIS yedeği değil")
    return header, ct


def verify(path: Path, key_for) -> dict:
    """Yedeği çözer ve düz metin özetini doğrular. `key_for(purpose, generation)` veri anahtarını verir."""
    header, ct = _parse(path)
    try:
        plain = AESGCM(key_for("backup", header["key_generation"])).decrypt(base64.b64decode(header["nonce"]), ct, header["name"].encode())
    except InvalidTag as e:
        raise keys_mod.WrongKey("yedek bu anahtarla açılmıyor") from e
    if hashlib.sha256(plain).hexdigest() != header["plaintext_sha256"]:
        raise BackupError("yedek içeriği özetiyle uyuşmuyor")
    return header | {"_plain": plain}


def latest(target: Path) -> Path:
    files = sorted(Path(target).glob("mentis-control-*" + SUFFIX))
    if not files:
        raise BackupError(f"hedefte yedek yok: {target}")
    return files[-1]


def _header_unwrap(header: dict, kek: bytes, by: str):
    def key_for(purpose: str, generation: int) -> bytes:
        for w in header["wrapped_keys"]:
            if (w["purpose"], w["generation"], w["wrapped_by"]) == (purpose, generation, by):
                try:
                    return AESGCM(kek).decrypt(base64.b64decode(w["nonce"]), base64.b64decode(w["ciphertext"]),
                                               f"{purpose}:{generation}:{by}".encode())
                except InvalidTag as e:
                    raise keys_mod.WrongKey("anahtar bu yedeği açmıyor") from e
        raise BackupError(f"yedekte sarılı anahtar yok: {purpose} g{generation} {by}")
    return key_for


# ---- kaba kuvvet sınırı (G44-S2) ----
def _throttle_file(home: Path) -> Path:
    return Path(home) / "recovery-attempts.json"


def _check_throttle(home: Path, clock: Clock) -> dict:
    f = _throttle_file(home)
    st = json.loads(f.read_text()) if f.exists() else {"failures": 0, "locked_until_ms": 0}
    if clock.now_ms() < st["locked_until_ms"]:
        raise TooManyAttempts(f"çok fazla yanlış deneme; {(st['locked_until_ms'] - clock.now_ms()) // 1000 + 1} sn sonra yeniden dene")
    return st


def _note_failure(home: Path, clock: Clock, st: dict) -> None:
    st["failures"] += 1
    if st["failures"] >= 3:                                    # 3. yanlıştan sonra: 1 dk, 2 dk, 4 dk ... en çok 24 saat
        st["locked_until_ms"] = clock.now_ms() + min(60_000 * 2 ** (st["failures"] - 3), 86_400_000)
    Path(home).mkdir(parents=True, exist_ok=True)
    _throttle_file(home).write_text(json.dumps(st))


def restore(backup_file: Path, home: Path, store: KeyStore, clock: Clock, *, recovery_key: str | None = None,
            tombstone_log: Path | None = None, new_device: dict | None = None, allow_older: bool = False) -> dict:
    """Yedekten döner. Aynı Mac'te kök anahtarla; yeni cihazda/temiz hesapta kurtarma anahtarıyla.
    Dönen: {'recovery_key': yeni kurtarma anahtarı | None, 'rto_ms', 'tombstones_applied', 'reconciling', ...}"""
    t0 = time.monotonic()
    home, backup_file = Path(home), Path(backup_file)
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    header, _ = _parse(backup_file)
    seen = store.get_counter("backup-seq")
    if header.get("seq", _seq(header)) != _seq(header):
        raise BackupError("yedek başlığındaki sıra numarası adıyla uyuşmuyor")
    if _seq(header) < seen and not allow_older:
        raise OlderBackup(f"bu yedek (sıra {_seq(header)}, {header['created_at']}) bu Mac'in aldığı en yeni yedekten "
                          f"(sıra {seen}) eski; en yenisi kaybolmuş ya da değiştirilmiş olabilir. Bilerek eskiye dönmek için: --allow-older")
    if recovery_key is not None:
        st = _check_throttle(home, clock)
        try:
            kek = keys_mod.parse_recovery_key(recovery_key)
            key_for = _header_unwrap(header, kek, "RECOVERY")
            data = verify(backup_file, key_for)
        except keys_mod.WrongKey:
            _note_failure(home, clock, st)
            raise
        _throttle_file(home).unlink(missing_ok=True)
    else:
        root = store.get()
        if not root:
            raise BackupError("kök anahtar yok; kurtarma anahtarı gerekli")
        key_for = _header_unwrap(header, root, "ROOT")
        data = verify(backup_file, key_for)
    db = home / "control.db"
    staged = home / "control.db.restored"
    staged.write_bytes(data["_plain"])
    os.chmod(staged, 0o600)
    c = connect(staged)
    try:
        check_integrity(c)
        c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    finally:
        c.close()
    for suffix in ("-wal", "-shm"):
        Path(str(staged) + suffix).unlink(missing_ok=True)
    replaced = restore_file(db, staged) if db.exists() else None   # mevcut dosya silinmez, yanına ayrılır
    if replaced is None:
        os.replace(staged, db)
    else:
        staged.unlink(missing_ok=True)
    conn = connect(db)
    try:
        keys = Keys(conn, clock, store)
        new_recovery = None
        if recovery_key is not None:
            new_recovery = keys.recover(recovery_key)          # yeni kök; eski kök ve eski onay cihazları geçersiz
            if new_device is not None:                         # kurtarma anahtarını bilen kullanıcıdır: yeni cihaz kaydı
                registry.enroll_device(conn, clock, authority=registry._authority("recovery"), **new_device)
        log = tombstone_log or (backup_file.parent / tombstones.NAME)
        best = max((p for p in (log, home / tombstones.NAME) if p.exists()), key=lambda p: len(tombstones._lines(p)), default=None)
        entries = tombstones.read(keys, best) if best else []
        if best and best != home / tombstones.NAME:
            (home / tombstones.NAME).write_text(best.read_text())
        applied = tombstones.apply(conn, clock, entries)
        with tx(conn):
            pending = [r["action_id"] for r in conn.execute("SELECT action_id FROM actions WHERE state IN ('DISPATCHED','UNKNOWN')")]
            conn.execute("UPDATE tasks SET lease_owner=NULL, lease_expires_ms=NULL WHERE lease_owner IS NOT NULL")
            last_event = conn.execute("SELECT MAX(json_extract(record_json,'$.recorded_at')) FROM events").fetchone()[0]
            stop.stop(conn, clock, "GLOBAL", actor="restore", reason="yedekten dönüldü; kullanıcı gözden geçirip devam ettirmeli")
            rto_ms = int((time.monotonic() - t0) * 1000)
            audit.append(conn, clock, actor="restore", kind="backup.restore", subject=backup_file.name, decision="RECORDED",
                         reason="yedekten geri yüklendi", detail={"backup_created_at": header["created_at"], "rto_ms": rto_ms,
                                                                 "tombstones_applied": applied, "reconciling": len(pending),
                                                                 "with_recovery_key": recovery_key is not None})
        check_integrity(conn)
    finally:
        conn.close()
    store.put_counter("backup-seq", max(seen, _seq(header)))
    return {"recovery_key": new_recovery, "backup_seq": _seq(header), "rto_ms": rto_ms, "tombstones_applied": applied, "reconciling": pending,
            "backup_created_at": header["created_at"], "last_event_in_backup": last_event,
            "replaced_file": str(replaced) if replaced else None}


def drill(backup_file: Path, key_for, live: sqlite3.Connection, scratch: Path) -> dict:
    """Geri yükleme tatbikatı (ADR-123): yedek çözülür, özeti doğrulanır, düz kopya GEÇİCİ bir klasörde açılır, bütünlüğü denetlenir ve tablo sayıları
    canlı veritabanıyla karşılaştırılır. Gerçek ev dizinine, anahtar deposuna ve sıra sayacına dokunulmaz; geçici kopya iş bitince kaldırılır."""
    t0 = time.monotonic()
    data = verify(Path(backup_file), key_for)
    scratch = Path(scratch)
    scratch.mkdir(parents=True, exist_ok=True, mode=0o700)
    staged = scratch / "tatbikat-control.db"
    try:
        staged.write_bytes(data["_plain"])
        c = sqlite3.connect(f"file:{staged}?mode=ro", uri=True)
        try:
            ok = c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
            tables = [r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            restored = {t: c.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0] for t in tables}
            schema = data.get("schema_version")
        finally:
            c.close()
    finally:
        for p in (staged, Path(str(staged) + "-wal"), Path(str(staged) + "-shm")):
            p.unlink(missing_ok=True)
    live_counts = {}
    for t in restored:
        try:
            live_counts[t] = live.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0]
        except sqlite3.OperationalError:
            live_counts[t] = None
    missing = [t for t in restored if live_counts[t] is None]
    shrunk = [t for t in restored if live_counts[t] is not None and restored[t] > live_counts[t]]    # canlıda yedekten AZ satır: yedekten sonra silinmiş ya da bozulmuş
    return {"file": Path(backup_file).name, "integrity_ok": ok, "schema": schema, "tables": len(restored), "rows": sum(restored.values()),
            "live_rows": sum(v for v in live_counts.values() if v), "missing_in_live": missing, "fewer_in_live": shrunk,
            "seconds": round(time.monotonic() - t0, 1), "passed": ok and not missing}
