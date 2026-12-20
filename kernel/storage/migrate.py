"""Sürümlü göç düzeneği (G36).

Göç dosyaları: infrastructure/migrations/NNNN_ad.sql (+ isteğe bağlı NNNN_ad.py: `apply(conn)`).
Her göç tek işlemdir. Dolu bir veritabanında göçten önce otomatik anlık kopya alınır; herhangi bir göç
başarısız olursa veritabanı o kopyadan geri kurulur (başarısız dosya silinmez, yanına ayrılır).
"""
from __future__ import annotations

import contextlib
import hashlib
import importlib.util
import re
import shutil
import sqlite3
import time
from dataclasses import dataclass
from pathlib import Path

from kernel.crashpoints import crashpoint
from kernel.storage import IntegrityFailure, check_integrity, connect, tx

MIGRATIONS_DIR = Path(__file__).resolve().parents[2] / "infrastructure" / "migrations"


class MigrationError(RuntimeError):
    pass


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql_path: Path
    py_path: Path | None

    @property
    def sha256(self) -> str:
        h = hashlib.sha256(self.sql_path.read_bytes())
        if self.py_path:
            h.update(self.py_path.read_bytes())
        return h.hexdigest()


def discover(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    out = []
    for p in sorted(Path(directory).glob("*.sql")):
        m = re.fullmatch(r"(\d{4})_([a-z0-9_]+)\.sql", p.name)
        if not m:
            raise MigrationError(f"göç dosya adı geçersiz: {p.name}")
        py = p.with_suffix(".py")
        out.append(Migration(int(m.group(1)), m.group(2), p, py if py.exists() else None))
    vs = [m.version for m in out]
    if vs != list(range(1, len(vs) + 1)):
        raise MigrationError(f"göç numaraları kesintisiz değil: {vs}")
    return out


def _statements(sql: str) -> list[str]:
    out, buf = [], ""
    for line in sql.splitlines(keepends=True):
        buf += line
        if sqlite3.complete_statement(buf):
            if buf.strip().strip(";").strip():
                out.append(buf.strip())
            buf = ""
    if buf.strip():
        raise MigrationError("tamamlanmamış SQL ifadesi")
    return [s for s in out if not all(ln.strip().startswith("--") or not ln.strip() for ln in s.splitlines())]


def applied(conn: sqlite3.Connection) -> dict[int, str]:
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='schema_migrations'").fetchone():
        return {}
    return {r["version"]: r["sha256"] for r in conn.execute("SELECT version, sha256 FROM schema_migrations")}


def schema_version(conn: sqlite3.Connection) -> int:
    return max(applied(conn), default=0)


def _snapshot(conn: sqlite3.Connection, db_path: Path, label: str) -> Path:
    d = db_path.parent / "snapshots"
    d.mkdir(exist_ok=True, mode=0o700)
    snap = d / f"{db_path.stem}.{label}.{time.strftime('%Y%m%dT%H%M%S')}.{time.time_ns() % 1_000_000:06d}.db"
    conn.execute("VACUUM INTO ?", (str(snap),))
    c2 = connect(snap)
    try:
        check_integrity(c2)
    finally:
        c2.close()
    return snap


def restore_file(db_path: Path, snapshot: Path) -> Path:
    """Veritabanını anlık kopyadan geri kurar. Mevcut dosyalar silinmez; `.failed-*` olarak ayrılır."""
    tag = f".failed-{time.strftime('%Y%m%dT%H%M%S')}-{time.time_ns() % 1_000_000:06d}"
    for suffix in ("", "-wal", "-shm"):
        p = Path(str(db_path) + suffix)
        if p.exists():
            p.rename(Path(str(db_path) + tag + suffix))
    tmp = Path(str(db_path) + ".restoring")
    shutil.copyfile(snapshot, tmp)
    tmp.rename(db_path)
    db_path.chmod(0o600)
    return Path(str(db_path) + tag)


def migrate(db_path: Path | str, directory: Path = MIGRATIONS_DIR, target: int | None = None) -> dict:
    """Bekleyen göçleri uygular. Dönen: {'from', 'to', 'snapshot'}."""
    db_path = Path(db_path)
    migs = discover(directory)
    conn = connect(db_path, create=True)
    try:
        with tx(conn):
            conn.execute("CREATE TABLE IF NOT EXISTS schema_migrations ("
                         "version INTEGER PRIMARY KEY, name TEXT NOT NULL, sha256 TEXT NOT NULL, applied_at TEXT NOT NULL)")
        done = applied(conn)
        by_v = {m.version: m for m in migs}
        for v, h in done.items():
            if v not in by_v:
                raise MigrationError(f"veritabanı bu kodun bilmediği göç sürümünde: {v}")
            if by_v[v].sha256 != h:
                raise MigrationError(f"uygulanmış göç {v} sonradan değiştirilmiş")
        start = max(done, default=0)
        end = migs[-1].version if target is None else target
        pending = [m for m in migs if start < m.version <= end]
        if not pending:
            return {"from": start, "to": start, "snapshot": None}
        snap = None
        if start > 0:
            check_integrity(conn)
            snap = _snapshot(conn, db_path, f"pre-migration-v{start}")
        try:
            for m in pending:
                with tx(conn):
                    stmts = _statements(m.sql_path.read_text(encoding="utf-8"))
                    for i, s in enumerate(stmts):
                        if i == max(1, len(stmts) // 2):
                            crashpoint(f"migration.{m.version}.mid")
                        conn.execute(s)
                    if m.py_path:
                        spec = importlib.util.spec_from_file_location(f"_mig_{m.version}", m.py_path)
                        mod = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(mod)
                        mod.apply(conn)
                    conn.execute("INSERT INTO schema_migrations VALUES (?,?,?,datetime('now'))",
                                 (m.version, m.name, m.sha256))
                    crashpoint(f"migration.{m.version}.before_commit")
                crashpoint(f"migration.{m.version}.after_commit")
            check_integrity(conn)
        except (Exception, IntegrityFailure) as e:
            conn.close()
            if snap is not None:
                failed = restore_file(db_path, snap)
                raise MigrationError(f"göç başarısız, anlık kopyadan dönüldü ({snap.name}); "
                                     f"başarısız dosya: {failed.name}: {e}") from e
            raise MigrationError(f"göç başarısız: {e}") from e
        return {"from": start, "to": end, "snapshot": str(snap) if snap else None}
    finally:
        with contextlib.suppress(Exception):
            conn.close()
