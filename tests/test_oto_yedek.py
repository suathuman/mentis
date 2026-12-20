"""Kendiliğinden yedek (ADR-102): öğrenilenler veritabanındadır; sistem onu altı saatte bir kendisi yedekler."""
from types import SimpleNamespace

from apps.local_controller import daemon


def test_backup_runs_by_itself_when_due_and_idle_and_not_again_until_next_window(env, tmp_path):
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, home=env.home)
    assert daemon.auto_backup(core) is None                                                     # hedef yok: sessizce bekler
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='backup.auto'").fetchone()[0] == 1 and core._backup_block_until > env.clock.now_ms()
    target = tmp_path / "yedek"
    target.mkdir()
    env.control("backup.set_target", {"path": str(target)})
    assert daemon.auto_backup(core) is None                                                     # hata sonrası bir saat denemez
    env.clock.advance(3_700_000)
    name = daemon.auto_backup(core)
    assert name and (target / name).exists() and daemon.auto_backup(core) is None               # alındı; pencere dolmadan yenisi yok
    env.clock.advance(daemon.BACKUP_EVERY_MS + 1000)
    assert daemon.auto_backup(core) not in (None, name)


def test_disk_guard_stops_new_work_when_space_is_low_and_records_once(env, monkeypatch):
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, home=env.home)
    monkeypatch.setenv("MENTIS_MIN_FREE_BYTES", "1")                     # test makinenin gerçek boş alanına bağlı olmasın
    assert daemon.disk_guard(core) is False and env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='disk.guard'").fetchone()[0] == 0
    monkeypatch.setenv("MENTIS_MIN_FREE_BYTES", str(10 ** 18))
    assert daemon.disk_guard(core) is True and daemon.disk_guard(core) is True
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='disk.guard'").fetchone()[0] == 1          # durum değişince bir kez
    monkeypatch.setenv("MENTIS_MIN_FREE_BYTES", "1")
    assert daemon.disk_guard(core) is False and env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='disk.guard'").fetchone()[0] == 2


def test_old_snapshots_are_copied_verified_and_left_as_links_never_lost(tmp_path):
    home, target = tmp_path / "ev", tmp_path / "ssd" / "control-backups"
    (home / "snapshots").mkdir(parents=True)
    target.mkdir(parents=True)
    for i in range(4):
        (home / "snapshots" / f"control.pre-migration-v{i}.2026.db").write_bytes(bytes([i]) * 1000)
    assert daemon.relocate_snapshots(home, target, keep=2) == 2 and daemon.relocate_snapshots(home, target, keep=2) == 0
    snaps = sorted((home / "snapshots").iterdir())
    assert [p.is_symlink() for p in snaps] == [True, True, False, False]
    assert all(p.read_bytes() == bytes([i]) * 1000 for i, p in enumerate(snaps))                  # içerik her yerden okunabiliyor
    assert len(list((target.parent / "control-snapshots").iterdir())) == 2
