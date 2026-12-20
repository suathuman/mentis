"""Kalıcı olumsuz kararlar günlüğü (O-44, I-17): silmeler ve iptaller.

Kontrol veritabanından BAĞIMSIZ saklanır: yerel dosya + yedek hedefindeki kopya. Yedekten dönüldüğünde
uygulanır; böylece yedekten SONRA silinen kayıt ya da iptal edilen izin/cihaz geri gelmez. Satırlar
'tombstones' veri anahtarıyla şifrelidir (içerik: tür, kimlik, zaman; payload yok) ve zincirleme özetlidir.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import sqlite3
from pathlib import Path

from kernel.clock import Clock
from kernel.guardian import audit, registry
from kernel.guardian.keys import Keys
from kernel.storage import tx

NAME = "tombstones.log"
PURPOSE = "tombstones"
DELETABLE = {"payload": ("payloads", "ref"), "evidence": ("evidence", "evidence_id")}
# İptal, günlüğe yazıldığı andan ÖNCE verilmiş kayıtlara uygulanır: sonradan yeniden verilen izin etkilenmez.
REVOCABLE = {"permission": "UPDATE permissions SET revoked_ms=?, revoked_reason='silme günlüğü' WHERE permission_id=? AND revoked_ms IS NULL AND granted_ms<=?",
             "device": "UPDATE devices SET revoked_ms=? WHERE device_id=? AND revoked_ms IS NULL AND enrolled_ms<=?"}


def _target(conn: sqlite3.Connection) -> Path | None:
    r = conn.execute("SELECT value FROM meta WHERE key='backup_target'").fetchone()
    return Path(r["value"]) if r else None


def _append(path: Path, line: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    with os.fdopen(fd, "a") as f:
        f.write(line + "\n")
        f.flush()
        os.fsync(f.fileno())


def _lines(path: Path) -> list[str]:
    return [x for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def record(conn: sqlite3.Connection, clock: Clock, keys: Keys, home: Path, *, kind: str, record_id: str,
           extra: dict | None = None) -> dict:
    """Günlüğe bir satır ekler: önce yerel dosya (fsync), sonra yedek hedefi. Hedefe yazılamazsa bunu bildirir."""
    local = Path(home) / NAME
    prev = hashlib.sha256(_lines(local)[-1].encode()).hexdigest() if _lines(local) else "0" * 64
    entry = {"kind": kind, "id": record_id, "at_ms": clock.now_ms(), "prev": prev, **(extra or {})}
    gen, nonce, ct = keys.seal(PURPOSE, json.dumps(entry, sort_keys=True).encode(), "tombstone")
    line = f"{gen}:{base64.b64encode(nonce).decode()}:{base64.b64encode(ct).decode()}"
    _append(local, line)
    target, mirrored = _target(conn), False
    if target is not None:
        try:
            _append(target / NAME, line)
            mirrored = True
        except OSError:
            mirrored = False
    return {"entry": entry, "mirrored_to_backup_target": mirrored}


def read(keys: Keys, path: Path, unwrap=None) -> list[dict]:
    """Günlüğü çözer ve zinciri doğrular. `unwrap(purpose, generation)` verilirse anahtar oradan alınır (kurtarma)."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    out, prev = [], "0" * 64
    for line in _lines(path):
        gen, nonce, ct = line.split(":")
        if unwrap is not None:
            data = AESGCM(unwrap(PURPOSE, int(gen))).decrypt(base64.b64decode(nonce), base64.b64decode(ct), b"tombstone")
        else:
            data = keys.open(PURPOSE, int(gen), base64.b64decode(nonce), base64.b64decode(ct), "tombstone")
        e = json.loads(data)
        if e["prev"] != prev:
            raise ValueError("silme günlüğü zinciri kopuk")
        prev = hashlib.sha256(line.encode()).hexdigest()
        out.append(e)
    return out


def merge_files(*paths: Path) -> list[str]:
    """Yerel ve hedef kopyalardan en uzun geçerli günlüğü seçer (biri diğerinin önekidir)."""
    best: list[str] = []
    for p in paths:
        lines = _lines(p)
        if len(lines) > len(best):
            best = lines
    return best


def delete_record(conn: sqlite3.Connection, clock: Clock, keys: Keys, home: Path, *, kind: str, record_id: str, actor: str) -> dict:
    """Kullanıcının istediği kalıcı silme: önce günlük (dayanıklı), sonra veritabanı. Sıra önemlidir:
    günlükten sonra süreç ölürse açılışta `apply` silmeyi tamamlar; kayıt asla 'silinmemiş' kalmaz."""
    if kind not in DELETABLE:
        raise ValueError(f"silinebilir tür değil: {kind}")
    res = record(conn, clock, keys, home, kind=kind, record_id=record_id)
    table, col = DELETABLE[kind]
    with tx(conn):
        cur = conn.execute(f"DELETE FROM {table} WHERE {col}=?", (record_id,))
        audit.append(conn, clock, actor=actor, kind="record.delete", subject=f"{kind}:{record_id}", decision="RECORDED",
                     reason="kalıcı silme", detail={"rows": cur.rowcount, "mirrored": res["mirrored_to_backup_target"]})
    return res | {"rows": cur.rowcount}


def revoke(conn: sqlite3.Connection, clock: Clock, keys: Keys, home: Path, *, kind: str, record_id: str, actor: str,
           reason: str) -> dict:
    """İzin ya da cihaz iptali: önce günlük (yedekten dönüşte iptal geri gelmesin), sonra veritabanı."""
    if kind not in REVOCABLE:
        raise ValueError(f"iptal edilebilir tür değil: {kind}")
    res = record(conn, clock, keys, home, kind=kind, record_id=record_id)
    if kind == "permission":
        rows = registry.revoke_permission(conn, clock, record_id, actor=actor, reason=reason)
    else:
        with tx(conn):
            rows = conn.execute(REVOCABLE[kind], (clock.now_ms(), record_id, clock.now_ms())).rowcount
            audit.append(conn, clock, actor=actor, kind="device.revoke", subject=record_id, decision="RECORDED", reason=reason)
    return res | {"rows": rows}


def apply(conn: sqlite3.Connection, clock: Clock, entries: list[dict]) -> int:
    """Günlükteki her kararı veritabanına uygular (idempotent). Geri yüklemeden sonra ve her açılışta çalışır."""
    n = 0
    with tx(conn):
        for e in entries:
            if e["kind"] in DELETABLE:
                table, col = DELETABLE[e["kind"]]
                n += conn.execute(f"DELETE FROM {table} WHERE {col}=?", (e["id"],)).rowcount
            elif e["kind"] == "memory":                       # hafıza silme zinciri (G12): kayıt, dizin, türetilmişler, yasaklı özetler
                from kernel.memory import cascade_delete
                n += cascade_delete(conn, clock, e["id"], e.get("ban", []))
            elif e["kind"] in REVOCABLE:
                n += conn.execute(REVOCABLE[e["kind"]], (e["at_ms"], e["id"], e["at_ms"])).rowcount
        if n:
            audit.append(conn, clock, actor="restore", kind="tombstones.apply", subject="control.db", decision="RECORDED",
                         reason="silme günlüğü uygulandı", detail={"changed_rows": n, "entries": len(entries)})
    return n
