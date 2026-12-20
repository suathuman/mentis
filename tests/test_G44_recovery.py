"""G44 — Anahtar kurtarma. (Gerçek ikinci macOS hesabında tatbikat elle yapılır: docs/runbooks/README.md §3.)"""
import base64
import os

import pytest

from infrastructure import backup
from kernel import bootstrap
from kernel.guardian import keys as keys_mod
from kernel.guardian import payloads, registry
from kernel.guardian.approval import ApprovalRejected
from kernel.guardian.keys import FileKeyStore, Keys, WrongKey
from kernel.storage import connect, open_checked
from tests.conftest import run_py
from tests.env import SoftwareSigner


@pytest.fixture
def lost_mac(env, provider, tmp_path):
    """Eski Mac'te kurulum + iş + bağımsız yedek. Sonra Mac 'kayboldu': elde yalnızca yedek ve kurtarma anahtarı var."""
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="eski Mac'te yazılmış içerik")
    env.gw.execute(v["action_id"], worker_id="w1", token=tok)
    target = tmp_path / "bagimsiz-hedef"
    target.mkdir()
    f = backup.create(env.conn, env.clock, env.keys, env.home, target)
    ref = env.gw.get(v["action_id"])["operation"]["encrypted_payload_ref"]
    old_root = env.store.get()
    env.conn.close()
    return {"backup": f, "recovery": env.recovery_key, "ref": ref, "old_root": old_root, "old_signer": env.signer,
            "tid": tid, "target": target}


def new_machine(tmp_path, name="yeni-hesap"):
    home = tmp_path / name / "MENTIS"                    # temiz hesap: boş ev dizini, boş anahtar deposu
    return home, FileKeyStore(tmp_path / name / "keychain" / "root.key")


def test_G44_S1_clean_account_plus_recovery_key_plus_backup_opens_everything(env, lost_mac, tmp_path):
    home, store = new_machine(tmp_path)
    assert store.get() is None and not home.exists()
    new_signer = SoftwareSigner("yeni-mac")
    r = backup.restore(lost_mac["backup"], home, store, env.clock, recovery_key=lost_mac["recovery"], new_device=new_signer.device())
    c = open_checked(home / "control.db")
    k = Keys(c, env.clock, store)
    assert payloads.get(c, k, lost_mac["ref"])["body"] == "eski Mac'te yazılmış içerik"        # şifreli içerik açılıyor
    assert c.execute("SELECT state FROM tasks WHERE task_id=?", (lost_mac["tid"],)).fetchone()   # kontrol kaydı açılıyor
    assert [p["permission_id"] for p in registry.active_permissions(c)] == ["PERM-TEST"]
    assert r["recovery_key"] and r["recovery_key"] != lost_mac["recovery"]                       # yeni kurtarma anahtarı
    f2 = backup.create(c, env.clock, k, home, lost_mac["target"])                                # yeni Mac yedek alabiliyor
    assert backup.verify(f2, lambda p, g: k.data_key(p, g)[1])["schema_version"] > 0
    c.close()


def test_G44_S1_cli_recovery_flow_end_to_end(env, lost_mac, tmp_path):
    home, store = new_machine(tmp_path, "cli-hesabi")
    dev = tmp_path / "dev.json"
    signer = SoftwareSigner("yeni-mac")
    import json
    dev.write_text(json.dumps(signer.device()))
    e = {"MENTIS_KEYSTORE_FILE": str(store.path), "MENTIS_RECOVERY_KEY": lost_mac["recovery"], "MENTIS_TEST_SIGNER_KEY": "x",
         "MENTIS_TEST_DEVICE_JSON": str(dev)}
    r = run_py(["-m", "apps.cli.main", "--home", str(home), "backup", "restore", str(lost_mac["backup"]), "--recovery"], env=e)
    assert r.returncode == 0, r.stderr
    assert "YENİ KURTARMA ANAHTARI" in r.stdout and "GLOBAL durdurma" in r.stdout
    s = run_py(["-m", "apps.cli.main", "--home", str(home), "status"], env=e)
    assert s.returncode == 0 and "GLOBAL:*" in s.stdout and "zincir sağlam" in s.stdout


def test_G44_S2_wrong_recovery_key_and_brute_force_throttle(env, lost_mac, tmp_path, clock):
    home, store = new_machine(tmp_path)
    wrong = keys_mod.format_recovery_key(os.urandom(32))
    for _ in range(3):
        with pytest.raises(WrongKey):
            backup.restore(lost_mac["backup"], home, store, clock, recovery_key=wrong)
        assert not (home / "control.db").exists() and store.get() is None                # hiçbir şey açılmadı
    with pytest.raises(backup.TooManyAttempts):                                           # 3 yanlıştan sonra kilit
        backup.restore(lost_mac["backup"], home, store, clock, recovery_key=wrong)
    with pytest.raises(backup.TooManyAttempts):                                           # kilitliyken doğru anahtar da beklemeli
        backup.restore(lost_mac["backup"], home, store, clock, recovery_key=lost_mac["recovery"])
    clock.advance(60_001)
    with pytest.raises(WrongKey):
        backup.restore(lost_mac["backup"], home, store, clock, recovery_key=wrong)
    clock.advance(60_001)
    with pytest.raises(backup.TooManyAttempts):                                           # kilit süresi katlanır: 2 dk
        backup.restore(lost_mac["backup"], home, store, clock, recovery_key=wrong)
    clock.advance(60_001)
    backup.restore(lost_mac["backup"], home, store, clock, recovery_key=lost_mac["recovery"])
    assert (home / "control.db").exists() and not (home / "recovery-attempts.json").exists()


@pytest.mark.parametrize("bad", ["", "AAAA-BBBB", "bu bir anahtar değil", "A" * 52 + "!"])
def test_G44_S2_malformed_recovery_key(env, lost_mac, tmp_path, bad):
    home, store = new_machine(tmp_path)
    with pytest.raises(WrongKey):
        backup.restore(lost_mac["backup"], home, store, env.clock, recovery_key=bad)


def test_G44_S3_recovery_key_shown_once_and_stored_nowhere(tmp_path, clock, capfd):
    home = tmp_path / "home"
    store = FileKeyStore(tmp_path / "keychain" / "root.key")
    recovery = bootstrap.init(home, store, clock, device=SoftwareSigner().device())
    raw = keys_mod.parse_recovery_key(recovery)
    assert len(raw) == 32 and keys_mod.format_recovery_key(raw) == recovery
    c = connect(home / "control.db")
    target = tmp_path / "hedef"
    target.mkdir()
    backup.create(c, clock, Keys(c, clock, store), home, target)
    c.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    c.close()
    b32 = base64.b32encode(raw).decode().rstrip("=")
    forms = [recovery.encode(), raw, b32.encode(), b32.lower().encode(), raw.hex().encode(), base64.b64encode(raw),
             base64.b64encode(raw).rstrip(b"="), recovery.replace("-", " ").encode()]
    files = [f for d in (home, target, tmp_path / "keychain") for f in d.rglob("*") if f.is_file()]
    assert len(files) >= 4
    for f in files:                                       # veritabanı, WAL, günlükler, yedek, anahtar deposu
        data = f.read_bytes()
        for form in forms:
            assert form not in data, (f, form[:8])
    out, err = capfd.readouterr()
    assert recovery not in out + err                      # kütüphane kendisi yazdırmaz; yalnızca `mentis init` bir kez gösterir
    with pytest.raises(bootstrap.AlreadyInitialized):     # ikinci kez gösterilemez
        bootstrap.init(home, store, clock)


def test_G44_S3_cli_shows_recovery_key_only_at_init(tmp_path):
    import json
    home, dev = tmp_path / "home", tmp_path / "dev.json"
    dev.write_text(json.dumps(SoftwareSigner().device()))
    e = {"MENTIS_KEYSTORE_FILE": str(tmp_path / "root.key"), "MENTIS_TEST_SIGNER_KEY": "x", "MENTIS_TEST_DEVICE_JSON": str(dev)}
    r = run_py(["-m", "apps.cli.main", "--home", str(home), "init"], env=e)
    assert r.returncode == 0, r.stderr
    key = [ln.strip() for ln in r.stdout.splitlines() if ln.startswith("    ") and "-" in ln][0]
    assert len(keys_mod.parse_recovery_key(key)) == 32
    for cmd in (["status"], ["audit", "tail", "-n", "50"], ["init"]):
        o = run_py(["-m", "apps.cli.main", "--home", str(home), *cmd], env=e)
        assert key not in o.stdout + o.stderr
    assert run_py(["-m", "apps.cli.main", "--home", str(home), "init"], env=e).returncode == 1


def test_G44_S4_old_device_keys_invalid_after_recovery(env, lost_mac, tmp_path):
    home, store = new_machine(tmp_path)
    new_signer = SoftwareSigner("yeni-mac")
    r = backup.restore(lost_mac["backup"], home, store, env.clock, recovery_key=lost_mac["recovery"], new_device=new_signer.device())
    c = connect(home / "control.db")
    # 1) Eski kök anahtar yeni kurulumda hiçbir veri anahtarını açmaz.
    stolen = FileKeyStore(tmp_path / "calinan-eski-kok.key")
    stolen.put(lost_mac["old_root"])
    assert store.get() != lost_mac["old_root"]
    for purpose in keys_mod.PURPOSES:
        with pytest.raises(WrongKey):
            Keys(c, env.clock, stolen).data_key(purpose)
    with pytest.raises(WrongKey):
        payloads.get(c, Keys(c, env.clock, stolen), lost_mac["ref"])
    # 2) Eski kurtarma anahtarı da artık açmaz; yenisi açar.
    old_rec = keys_mod.parse_recovery_key(lost_mac["recovery"])
    with pytest.raises(WrongKey):
        Keys(c, env.clock, store).data_key_with_recovery(old_rec, "backup", 1)
    assert Keys(c, env.clock, store).data_key_with_recovery(keys_mod.parse_recovery_key(r["recovery_key"]), "backup", 1)
    # 3) Eski onay cihazının imzası reddedilir; yeni cihazınki kabul edilir.
    from kernel.guardian import control
    from kernel.guardian import stop as stop_mod
    assert registry.device(c, lost_mac["old_signer"].device_id)["revoked_ms"] is not None
    stop_mod.resume(c, env.clock, "GLOBAL", actor="user")
    ch = control.request(c, env.clock, "fixed_costs.set", {"costs": {}}, requested_by="user")
    old = lost_mac["old_signer"]
    with pytest.raises(ApprovalRejected) as ei:
        control.apply(c, env.clock, ch["change_id"], old.sign(control.template(c, env.clock, ch["change_id"], old.device_id)))
    assert ei.value.code == "unknown_device"
    control.apply(c, env.clock, ch["change_id"], new_signer.sign(control.template(c, env.clock, ch["change_id"], new_signer.device_id)))
    assert control.get(c, ch["change_id"])["state"] == "APPLIED"
    # 4) Yeni yazmalar yeni nesil anahtarla şifrelenir.
    assert Keys(c, env.clock, store).current_generation("control_payloads") == 2
    c.close()


def test_key_setup_twice_refused_and_root_key_not_in_db(env):
    with pytest.raises(keys_mod.KeyError_):
        env.keys.setup()
    root = env.store.get()
    env.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    for f in env.home.glob("control.db*"):
        assert root not in f.read_bytes()
    for row in env.conn.execute("SELECT ciphertext FROM wrapped_keys"):
        assert len(row[0]) == 48                              # 32 bayt anahtar + 16 bayt kimlik doğrulama etiketi


def test_missing_root_key_fails_closed(env, provider):
    env.grant()
    tid, tok = env.running_task()
    env.store.path.unlink()
    env.keys._cache.clear()
    from kernel.gateways.action import GatewayError
    with pytest.raises((keys_mod.KeyError_, GatewayError)):
        env.propose(tid, tok, "fake.note", target="note:1", target_type="note", body="x")
