"""G35 — Yedek ve geri yükleme."""
import json
import os
import shutil

import pytest

from infrastructure import backup
from infrastructure.backup import tombstones
from kernel.guardian import audit, payloads, registry, stop
from kernel.guardian.keys import FileKeyStore, Keys, WrongKey
from kernel.storage import IntegrityFailure, connect, open_checked
from tests.conftest import ROOT, run_py
from tests.fake_provider.server import effects, set_modes


@pytest.fixture
def target(tmp_path):
    d = tmp_path / "bagimsiz-hedef"                    # ev dizininden bağımsız konum (gerçekte: MENTIS SSD)
    d.mkdir()
    return d


def populate(env):
    env.grant()
    tid, tok = env.running_task()
    a = env.propose(tid, tok, "fake.note", key="n1", target="note:1", target_type="note", body="gizli not içeriği")
    env.gw.execute(a["action_id"], worker_id="w1", token=tok)
    b = env.propose(tid, tok, "fake.note", key="n2", target="note:2", target_type="note", body="ikinci not")
    return tid, tok, a["action_id"], b["action_id"]


def dump(conn, table, order):
    return [tuple(r) for r in conn.execute(f"SELECT * FROM {table} ORDER BY {order}")]


def reopen(env):
    env.conn.close()
    env.conn = connect(env.db)
    env.keys = Keys(env.conn, env.clock, env.store)
    env.gw.conn = env.pulse.conn = env.gw.budget.conn = env.gw.ctx.conn = env.conn
    env.gw.keys = env.keys


def test_G35_S1_database_deleted_restored_from_independent_backup(env, provider, target):
    tid, tok, a1, a2 = populate(env)
    before = {t: dump(env.conn, t, o) for t, o in (("tasks", "task_id"), ("actions", "action_id"), ("permissions", "permission_id"),
                                                    ("ledger_entries", "entry_id"), ("evidence", "evidence_id"))}
    n_audit = audit.verify(env.conn)
    f = backup.create(env.conn, env.clock, env.keys, env.home, target)
    assert f.parent == target and f.exists() and (target / (f.name + ".sha256")).exists()
    env.conn.close()
    for p in env.home.glob("control.db*"):
        p.unlink()                                       # veritabanı dosyası silindi
    r = backup.restore(f, env.home, env.store, env.clock)
    c = open_checked(env.db)
    after = {t: dump(c, t, o) for t, o in (("tasks", "task_id"), ("actions", "action_id"), ("permissions", "permission_id"),
                                           ("ledger_entries", "entry_id"), ("evidence", "evidence_id"))}
    for t in ("actions", "permissions", "ledger_entries", "evidence"):
        assert after[t] == before[t], t                  # eylem defteri birebir
    strip = lambda rows: [x[:9] for x in rows]           # lease alanları geri yüklemede temizlenir
    assert strip(after["tasks"]) == strip(before["tasks"])
    assert audit.verify(c) >= n_audit + 1                # zincir sağlam; geri yükleme de kayıtlı
    assert payloads.get(c, Keys(c, env.clock, env.store), json.loads(after["actions"][0][2])["operation"]["encrypted_payload_ref"])
    assert [s["level"] for s in stop.active(c)] == ["GLOBAL"] and r["replaced_file"] is None
    c.close()


def test_G35_S1_restore_over_existing_db_keeps_old_file(env, provider, target):
    populate(env)
    f = backup.create(env.conn, env.clock, env.keys, env.home, target)
    env.conn.close()
    r = backup.restore(f, env.home, env.store, env.clock)
    assert r["replaced_file"] and os.path.exists(r["replaced_file"])     # önceki veritabanı silinmedi, ayrıldı


def test_G35_S2_corruption_detected_and_refused(env, provider, procs_env):
    populate(env)
    env.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    env.conn.close()
    size = env.db.stat().st_size
    with open(env.db, "r+b") as f:
        for off in range(4096 * 3 + 100, min(size, 4096 * 40), 4096):
            f.seek(off)
            f.write(os.urandom(512))                     # rastgele baytlar
    with pytest.raises(IntegrityFailure):
        open_checked(env.db)
    d = run_py(["-m", "apps.local_controller.daemon", "--home", str(env.home)], env=procs_env, timeout=120)   # yük altında süre payı; ölçüt değişmez
    assert d.returncode != 0 and "IntegrityFailure" in d.stderr          # kontrol süreci bozuk veriyle açılmaz
    s = run_py(["-m", "apps.cli.main", "--home", str(env.home), "status"], env=procs_env)
    assert s.returncode == 6 and "BOZUK" in s.stderr


def test_G35_S2_header_destroyed(env):
    env.conn.close()
    with open(env.db, "r+b") as f:
        f.write(os.urandom(64))
    for p in env.home.glob("control.db-*"):
        p.unlink()
    with pytest.raises(IntegrityFailure):
        open_checked(env.db)


def test_G35_S2_corrupt_database_is_not_backed_up(env, provider, target, monkeypatch):
    populate(env)
    monkeypatch.setattr(backup, "check_integrity", lambda c: (_ for _ in ()).throw(IntegrityFailure("bozuk")))
    with pytest.raises(IntegrityFailure):
        backup.create(env.conn, env.clock, env.keys, env.home, target)
    assert list(target.glob("*.mbk")) == [] and not list(env.home.glob("backup-snapshot-*"))


def test_G35_S3_backup_is_encrypted(env, provider, target, tmp_path):
    tid, tok, a1, a2 = populate(env)
    f = backup.create(env.conn, env.clock, env.keys, env.home, target)
    blob = f.read_bytes()
    for marker in (b"SQLite format 3", tid.encode(), a1.encode(), b"PERM-TEST", b"gizli not", b"CREATE TABLE"):
        assert marker not in blob, marker
    assert not list(env.home.glob("backup-snapshot-*"))                  # şifresiz ara dosya bırakılmadı
    with pytest.raises(backup.BackupError, match="kök anahtar yok"):      # anahtar olmadan
        backup.restore(f, tmp_path / "bos-ev", FileKeyStore(tmp_path / "yok.key"), env.clock)
    other = FileKeyStore(tmp_path / "baska.key")
    other.put(os.urandom(32))
    with pytest.raises(WrongKey):                                        # yanlış anahtarla
        backup.restore(f, tmp_path / "bos-ev2", other, env.clock)
    assert not (tmp_path / "bos-ev2" / "control.db").exists()
    tampered = target / "kurcalanmis.mbk"
    b = bytearray(blob)
    b[-10] ^= 1
    tampered.write_bytes(bytes(b))
    with pytest.raises(WrongKey):                                        # içerik değiştirilmiş
        backup.verify(tampered, lambda p, g: env.keys.data_key(p, g)[1])
    f.write_bytes(bytes(b))
    with pytest.raises(backup.BackupError, match="bozulmuş"):
        backup.verify(f, lambda p, g: env.keys.data_key(p, g)[1])


def setup_target(env, target):
    env.control("backup.set_target", {"path": str(target)})


@pytest.mark.parametrize("full_loss", [False, True])
def test_G35_S4_record_deleted_after_backup_stays_deleted(env, provider, target, full_loss):
    setup_target(env, target)
    tid, tok, a1, a2 = populate(env)
    ref = env.gw.get(a1)["operation"]["encrypted_payload_ref"]
    f = backup.create(env.conn, env.clock, env.keys, env.home)
    # yedekten SONRA: bir payload silinir, bir izin iptal edilir
    d = tombstones.delete_record(env.conn, env.clock, env.keys, env.home, kind="payload", record_id=ref, actor="user")
    v = tombstones.revoke(env.conn, env.clock, env.keys, env.home, kind="permission", record_id="PERM-TEST", actor="user", reason="iptal")
    assert d["mirrored_to_backup_target"] and v["mirrored_to_backup_target"] and d["rows"] == 1
    assert (target / tombstones.NAME).exists() and b"PERM-TEST" not in (target / tombstones.NAME).read_bytes()
    env.conn.close()
    if full_loss:                                        # ev dizini tümüyle kayboldu; yalnızca bağımsız hedef var
        keyfile = env.store.path.read_bytes()
        shutil.rmtree(env.home)
        env.home.mkdir()
        env.store.put(keyfile)                           # kök anahtar anahtar deposunda (ev dizininden bağımsız) durur
    r = backup.restore(f, env.home, env.store, env.clock)
    assert r["tombstones_applied"] == 2
    c = connect(env.db)
    assert c.execute("SELECT COUNT(*) FROM payloads WHERE ref=?", (ref,)).fetchone()[0] == 0     # silinen geri gelmedi
    assert registry.active_permissions(c) == []                                                  # iptal geri gelmedi
    assert c.execute("SELECT COUNT(*) FROM payloads").fetchone()[0] >= 1                         # diğerleri duruyor
    c.close()


def test_G35_S4_interrupted_delete_completes_on_startup(env, provider, target, procs_env):
    setup_target(env, target)
    tid, tok, a1, a2 = populate(env)
    ref = env.gw.get(a1)["operation"]["encrypted_payload_ref"]
    tombstones.record(env.conn, env.clock, env.keys, env.home, kind="payload", record_id=ref)    # günlük yazıldı, süreç öldü
    assert env.conn.execute("SELECT COUNT(*) FROM payloads WHERE ref=?", (ref,)).fetchone()[0] == 1
    from tests.proc import Procs
    p = Procs(env.home)
    try:
        p.daemon(env=procs_env)
        assert env.conn.execute("SELECT COUNT(*) FROM payloads WHERE ref=?", (ref,)).fetchone()[0] == 0
    finally:
        p.cleanup()


def test_G35_S4_target_unreachable_is_reported_then_synced(env, provider, target):
    setup_target(env, target)
    populate(env)
    hidden = target.with_name("cikarildi")
    target.rename(hidden)                                # SSD çıkarıldı
    target.touch()                                       # yol artık klasör değil: yazma başarısız olur
    r = tombstones.revoke(env.conn, env.clock, env.keys, env.home, kind="permission", record_id="PERM-TEST", actor="user", reason="x")
    assert r["mirrored_to_backup_target"] is False and (env.home / tombstones.NAME).exists()
    with pytest.raises(backup.BackupError, match="erişilebilir değil"):
        backup.create(env.conn, env.clock, env.keys, env.home)
    target.unlink()
    hidden.rename(target)                                # SSD yeniden takıldı
    backup.create(env.conn, env.clock, env.keys, env.home)
    assert tombstones._lines(target / tombstones.NAME) == tombstones._lines(env.home / tombstones.NAME)


def test_G35_S5_half_done_actions_reconcile_after_restore(env, provider, target):
    env.grant()
    tid, tok = env.running_task()
    done = env.propose(tid, tok, "fake.note", key="d", target="note:d", target_type="note")
    set_modes(provider, send=["do_then_drop"], query=["drop"])
    assert env.gw.execute(done["action_id"], worker_id="w1", token=tok)["state"] == "UNKNOWN"   # sağlayıcı yaptı, sonuç bilinmiyor
    tid2, tok2 = env.running_task(worker="w2")
    notdone = env.propose(tid2, tok2, "fake.shred", key="x", worker="w2", target="note:x", target_type="note")
    env.conn.execute("UPDATE actions SET state='DISPATCHED' WHERE action_id=?", (notdone["action_id"],))   # gönderim kaydı var, etki yok
    f = backup.create(env.conn, env.clock, env.keys, env.home, target)
    env.conn.close()
    r = backup.restore(f, env.home, env.store, env.clock)
    assert sorted(r["reconciling"]) == sorted([done["action_id"], notdone["action_id"]])
    reopen(env)
    assert stop.active(env.conn)[0]["level"] == "GLOBAL"
    env.gw.recover()
    env.gw.tick()                                        # mutabakat durdurma altında da çalışır; yeni gönderim yok
    assert env.gw.view(done["action_id"])["outcome"] == "SUCCEEDED"
    assert env.gw.view(notdone["action_id"])["outcome"] == "NOT_EXECUTED"
    assert len(effects(provider)) == 1                   # körlemesine tekrar yok
    retry = env.conn.execute("SELECT state FROM actions WHERE retry_of=?", (notdone["action_id"],)).fetchone()
    assert retry["state"] == "WAITING_APPROVAL"          # geri alınamaz araç: taze onay olmadan yeniden denenmez


def test_G35_S6_drill_measures_rto_and_rpo(env, provider, target, clock):
    env.pulse.lease_ttl_ms = 2 * 3600 * 1000
    tid, tok, a1, a2 = populate(env)
    f = backup.create(env.conn, env.clock, env.keys, env.home, target)
    clock.advance(37 * 60 * 1000)                        # yedekten 37 dk sonra iş sürdü...
    env.gw.execute(a2, worker_id="w1", token=tok)
    last_before_loss = env.conn.execute("SELECT MAX(json_extract(record_json,'$.recorded_at')) FROM events").fetchone()[0]
    lost_events = env.conn.execute("SELECT COUNT(*) FROM events WHERE json_extract(record_json,'$.recorded_at') > ?",
                                   (json.loads(env.conn.execute("SELECT value FROM meta WHERE key='last_backup'").fetchone()[0])["at"],)).fetchone()[0]
    env.conn.close()
    r = backup.restore(f, env.home, env.store, env.clock)   # ...ve veritabanı kayboldu
    assert r["rto_ms"] >= 0 and r["backup_created_at"] < last_before_loss and lost_events > 0
    c = connect(env.db)
    (e,) = audit.entries(c, kind="backup.restore")
    detail = json.loads(e["detail_json"])
    assert detail["rto_ms"] == r["rto_ms"] and detail["backup_created_at"] == r["backup_created_at"]
    from kernel.clock import parse_iso
    rpo_ms = parse_iso(last_before_loss) - parse_iso(r["last_event_in_backup"])
    assert rpo_ms == 37 * 60 * 1000                      # veri kaybı penceresi ölçülebilir
    c.close()


def test_backup_target_change_is_R4(env, target):
    from kernel.guardian.approval import ApprovalRejected
    from tests.env import SoftwareSigner
    weak = SoftwareSigner("weak", presence_bound=False)
    env.control("device.enroll", weak.device())
    with pytest.raises(ApprovalRejected):
        env.control("backup.set_target", {"path": str(target)}, signer=weak)
    with pytest.raises(backup.BackupError, match="tanımlı değil"):
        backup.create(env.conn, env.clock, env.keys, env.home)


def test_cli_help_has_no_repo_root_dependency():
    r = run_py(["-m", "apps.cli.main", "--help"], cwd=ROOT)
    assert r.returncode == 0 and "backup" in r.stdout


def test_restore_drill_opens_the_backup_elsewhere_and_leaves_the_install_untouched(env, provider, target, tmp_path):
    populate(env)
    f = backup.create(env.conn, env.clock, env.keys, env.home, target)
    db_before = env.db.read_bytes() if env.db.exists() else b""
    seq_before = env.store.get_counter("backup-seq")
    r = backup.drill(f, lambda p, g: env.keys.data_key(p, g)[1], env.conn, tmp_path / "tatbikat")
    assert r["passed"] and r["integrity_ok"] and r["tables"] > 10 and r["rows"] > 0 and not r["missing_in_live"]
    assert not list((tmp_path / "tatbikat").iterdir())                    # düz geçici kopya kaldırıldı
    assert env.store.get_counter("backup-seq") == seq_before and env.db.read_bytes()[:100] == db_before[:100]
