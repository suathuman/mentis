"""G36 — Göç. (S1 ve S4'ün gerçek veriyle hâli: tests/test_G36_old_data.py)"""
import sqlite3

import pytest

from kernel.storage import check_integrity, connect
from kernel.storage.migrate import MigrationError, discover, migrate, schema_version
from tests.conftest import KILLED, run_py

M1 = "CREATE TABLE t (id INTEGER PRIMARY KEY, v TEXT NOT NULL) STRICT;\nINSERT INTO t VALUES (1, 'eski');\n"
M2 = ("ALTER TABLE t ADD COLUMN w TEXT;\nUPDATE t SET w = v || '-yeni';\n"
      "CREATE TABLE u (id INTEGER PRIMARY KEY) STRICT;\nINSERT INTO u VALUES (7);\n")
M3_BAD = "CREATE TABLE z (id INTEGER PRIMARY KEY) STRICT;\nINSERT INTO nonexistent VALUES (1);\n"


def mk(d, **files):
    d.mkdir(exist_ok=True)
    for n, sql in files.items():
        (d / f"{n}.sql").write_text(sql)
    return d


def test_real_migrations_apply_and_are_idempotent(tmp_path):
    p = tmp_path / "c.db"
    r = migrate(p)
    assert r["to"] == discover()[-1].version and r["snapshot"] is None   # boş veritabanında kopya gerekmez
    assert migrate(p)["from"] == migrate(p)["to"] == r["to"]
    c = connect(p)
    check_integrity(c)
    assert c.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    assert c.execute("PRAGMA synchronous").fetchone()[0] == 2  # FULL


def test_G36_S2_killed_mid_migration_is_old_or_new(tmp_path):
    d = mk(tmp_path / "m", **{"0001_a": M1})
    p = tmp_path / "c.db"
    migrate(p, d)
    mk(d, **{"0002_b": M2})
    code = f"from kernel.storage.migrate import migrate; from pathlib import Path; migrate(Path({str(p)!r}), Path({str(d)!r}))"
    for point in ("migration.2.mid", "migration.2.before_commit"):
        r = run_py(code, env={"MENTIS_CRASH_AT": point})
        assert r.returncode == KILLED, r.stderr
        c = connect(p)
        check_integrity(c)
        assert schema_version(c) == 1                      # eski sürüm: yarım göçten iz yok
        assert [k[1] for k in c.execute("PRAGMA table_info(t)")] == ["id", "v"]
        assert not c.execute("SELECT 1 FROM sqlite_master WHERE name='u'").fetchone()
        c.close()
    r = run_py(code, env={"MENTIS_CRASH_AT": "migration.2.after_commit"})
    assert r.returncode == KILLED
    c = connect(p)
    check_integrity(c)
    assert schema_version(c) == 2                          # yeni sürüm: tamamı
    assert c.execute("SELECT v, w FROM t").fetchone()[:] == ("eski", "eski-yeni")
    c.close()
    assert migrate(p, d)["to"] == 2                        # yeniden çalıştırmak zararsız


def test_G36_S3_snapshot_taken_and_restored_on_failure(tmp_path):
    d = mk(tmp_path / "m", **{"0001_a": M1})
    p = tmp_path / "c.db"
    migrate(p, d)
    mk(d, **{"0002_b": M2, "0003_c": M3_BAD})
    with pytest.raises(MigrationError, match="anlık kopyadan dönüldü"):
        migrate(p, d)
    snaps = list((tmp_path / "snapshots").glob("c.pre-migration-v1.*.db"))
    assert len(snaps) == 1
    c = connect(p)
    check_integrity(c)
    assert schema_version(c) == 1                          # 0002 başarılı olmuştu ama toplu göç geri alındı
    assert [k[1] for k in c.execute("PRAGMA table_info(t)")] == ["id", "v"]
    assert c.execute("SELECT v FROM t").fetchone()[0] == "eski"
    c.close()
    assert list(tmp_path.glob("c.db.failed-*"))            # başarısız dosya silinmedi, ayrıldı
    (d / "0003_c.sql").write_text("CREATE TABLE z (id INTEGER PRIMARY KEY) STRICT;\n")
    assert migrate(p, d)["to"] == 3


def test_tampered_applied_migration_is_refused(tmp_path):
    d = mk(tmp_path / "m", **{"0001_a": M1})
    p = tmp_path / "c.db"
    migrate(p, d)
    (d / "0001_a.sql").write_text(M1 + "-- değişti\n")
    with pytest.raises(MigrationError, match="sonradan değiştirilmiş"):
        migrate(p, d)


def test_db_newer_than_code_is_refused(tmp_path):
    d = mk(tmp_path / "m", **{"0001_a": M1, "0002_b": M2})
    p = tmp_path / "c.db"
    migrate(p, d)
    (d / "0002_b.sql").rename(tmp_path / "gone.sql")
    with pytest.raises(MigrationError, match="bilmediği"):
        migrate(p, d)


def test_audit_log_is_append_only(conn, clock):
    from kernel.guardian import audit
    from kernel.storage import tx
    with tx(conn):
        audit.append(conn, clock, actor="t", kind="k", subject="s", decision="DENY", reason="r")
        audit.append(conn, clock, actor="t", kind="k", subject="s", decision="ALLOW", reason="r")
    assert audit.verify(conn) == 2
    for q in ("UPDATE audit_log SET reason='x'", "DELETE FROM audit_log"):
        with pytest.raises(sqlite3.DatabaseError):
            conn.execute(q)
