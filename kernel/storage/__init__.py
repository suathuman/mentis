"""Kontrol veritabanı (SQLite, ADR-046): bağlantı, işlem, bütünlük denetimi."""
from __future__ import annotations

import contextlib
import os
import sqlite3
from pathlib import Path


class IntegrityFailure(RuntimeError):
    """Veritabanı bozuk. Bozuk veriyle çalışmaya devam edilmez (G35-S2)."""


def default_db_path() -> Path:
    home = os.environ.get("MENTIS_HOME")
    base = Path(home) if home else Path.home() / "Library/Application Support/MENTIS"
    return base / "control.db"


def connect(path: Path | str, *, create: bool = False) -> sqlite3.Connection:
    path = Path(path)
    if not create and not path.exists():
        raise FileNotFoundError(f"kontrol veritabanı yok: {path}")
    if create:
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    try:
        conn = sqlite3.connect(path, isolation_level=None, timeout=30, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=30000")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=FULL")
        conn.execute("PRAGMA foreign_keys=ON")
    except sqlite3.DatabaseError as e:
        raise IntegrityFailure(f"veritabanı açılamadı: {e}") from e
    if create:
        os.chmod(path, 0o600)
    return conn


def check_integrity(conn: sqlite3.Connection) -> None:
    try:
        rows = [r[0] for r in conn.execute("PRAGMA integrity_check")]
        fk = conn.execute("PRAGMA foreign_key_check").fetchall()
    except sqlite3.DatabaseError as e:
        raise IntegrityFailure(f"bütünlük denetimi çalışmadı: {e}") from e
    if rows != ["ok"]:
        raise IntegrityFailure("integrity_check: " + "; ".join(rows[:5]))
    if fk:
        raise IntegrityFailure(f"foreign_key_check: {len(fk)} ihlal")


def open_checked(path: Path | str) -> sqlite3.Connection:
    """Açılışta bütünlük denetimi yapar; bozuksa IntegrityFailure."""
    conn = connect(path)
    try:
        check_integrity(conn)
    except IntegrityFailure:
        conn.close()
        raise
    return conn


_ALWAYS: dict[int, list] = {}


def record_always(conn: sqlite3.Connection, fn) -> None:
    """fn(conn), en dıştaki işlem başarıyla da bitse geri de alınsa kalıcı olarak çalıştırılır.
    Red kararlarının denetim kaydı böyle yazılır: reddedilen iş geri alınır, red kaydı kalır."""
    if not conn.in_transaction:
        with tx(conn):
            fn(conn)
        return
    _ALWAYS.setdefault(id(conn), []).append(fn)


@contextlib.contextmanager
def tx(conn: sqlite3.Connection):
    """Yazma işlemi. İç içe çağrıda dıştaki işleme katılır (tek commit noktası)."""
    if conn.in_transaction:
        yield conn
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except BaseException:
        conn.execute("ROLLBACK")
        pending = _ALWAYS.pop(id(conn), [])
        if pending:
            conn.execute("BEGIN IMMEDIATE")
            for fn in pending:
                fn(conn)
            conn.execute("COMMIT")
        raise
    else:
        for fn in _ALWAYS.pop(id(conn), []):
            fn(conn)
        conn.execute("COMMIT")
