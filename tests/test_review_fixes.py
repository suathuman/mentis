"""Bağımsız incelemenin (11.11.2026) bulguları için regresyon testleri."""
import json
import os

import pytest

from infrastructure.backup import tombstones
from kernel.capability_factory import tools
from kernel.gateways import action as gw_mod
from kernel.guardian import registry
from kernel.pulse import FencingRejected
from tests.fake_provider.server import effects


def test_reserved_action_is_not_wedged_after_reservation_expiry(env, provider, monkeypatch, clock):
    """Bulgu 1: RESERVED'dan sonra süreç ölür, rezervasyon süresi dolar → eylem sonsuza dek takılmamalı."""
    env.grant()
    env.pulse.lease_ttl_ms = 3600_000
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.note", target="note:1", target_type="note")

    def die(name):
        if name == "gateway.before_dispatch":
            raise KeyboardInterrupt
    monkeypatch.setattr(gw_mod, "crashpoint", die)
    with pytest.raises(KeyboardInterrupt):
        env.gw.execute(v["action_id"], worker_id="w1", token=tok)
    assert env.gw.view(v["action_id"])["state"] == "RESERVED"
    monkeypatch.undo()
    clock.advance(11 * 60 * 1000)
    assert env.gw.budget.sweep_expired() == 1
    out = env.gw.execute(v["action_id"], worker_id="w1", token=tok)          # yeniden rezerve edip gönderir
    assert out["outcome"] == "SUCCEEDED" and len(effects(provider)) == 1
    assert env.conn.execute("SELECT COUNT(*) FROM reservations WHERE state='HELD'").fetchone()[0] == 0


def test_stale_authorization_is_cancelled_and_frees_quota(env, provider, clock):
    """Bulgu 8: yetkilendirilip gönderilmeyen eylem süresiz beklemez; kota ve onay tutulmaz."""
    env.grant(limits={"concurrency": 1})
    env.pulse.lease_ttl_ms = 3600_000
    tid, tok = env.running_task()
    a = env.propose(tid, tok, "fake.note", key="a", target="note:a", target_type="note")
    assert a["state"] == "AUTHORIZED"
    assert env.propose(tid, tok, "fake.note", key="b", target="note:b", target_type="note")["state"] == "DENIED"   # eşzamanlılık dolu
    clock.advance(gw_mod.AUTHORIZATION_TTL_MS + 1)
    env.gw.tick()
    assert env.gw.view(a["action_id"])["state"] == "CANCELLED"
    assert env.gw.execute(a["action_id"], worker_id="w1", token=tok)["state"] == "CANCELLED" and effects(provider) == []
    again = env.propose(tid, tok, "fake.note", key="a", target="note:a", target_type="note")    # yeni kayıt, baştan yetki
    assert again["action_id"] != a["action_id"] and again["state"] == "AUTHORIZED"


def rpc(daemon, method, **params):
    return daemon.handle({"method": method, "params": params})


@pytest.fixture
def daemon(env):
    from apps.local_controller.daemon import Core, Daemon
    d = Daemon(env.home, env.clock)
    core = Core.__new__(Core)
    core.home, core.clock, core.conn, core.pulse, core.keys, core.gateway = env.home, env.clock, env.conn, env.pulse, env.keys, env.gw
    d.make_core = lambda: core
    return d


def test_worker_surface_requires_lease_secret(env, provider, daemon):
    """Bulgu 2: işçi kimliği ve küçük sayaç tahmin edilebilir; lease sırrı olmadan başka görevin işine dokunulamaz."""
    env.grant()
    claim = None
    env.pulse.create_task(__import__("tests.helpers", fromlist=["task_record"]).task_record(requested_effects=["write_note"]),
                          agent_id="sample_agent", actor="user")
    tid = env.conn.execute("SELECT task_id FROM tasks").fetchone()[0]
    env.pulse.transition(tid, "PLANNED", actor="o", system=True)
    env.pulse.transition(tid, "READY", actor="o", system=True)
    claim = rpc(daemon, "task.claim", worker_id="w1")["result"]
    secret, tok = claim["lease_secret"], claim["token"]
    assert len(secret) >= 24
    base = {"task_id": tid, "worker_id": "w1", "token": tok}
    prop = {**base, "tool": "fake.note", "logical_key": "k", "target_ref": "note:1",
            "payload": {"target": "note:1", "target_type": "note", "data_class": "INTERNAL"}}
    # saldırgan işçi: doğru worker_id ve doğru sayaç, ama sır yok ya da yanlış
    for bad in ({}, {"lease_secret": "tahmin"}, {"lease_secret": ""}):
        for method, p in (("action.propose", prop), ("task.checkpoint", {**base, "data": {}}), ("lease.renew", base),
                          ("task.finish", base), ("task.fail", base), ("evidence.add", {**base, "kind": "x", "content_hash": "sha256:a", "location": "l"})):
            r = rpc(daemon, method, **p, **bad)
            assert r["ok"] is False and r["error"]["code"] == "fencing_rejected", (method, r)
    v = rpc(daemon, "action.propose", **prop, lease_secret=secret)["result"]
    assert v["state"] == "AUTHORIZED"
    for bad in ({}, {"lease_secret": "tahmin"}):
        assert rpc(daemon, "action.execute", **base, action_id=v["action_id"], **bad)["ok"] is False
        assert rpc(daemon, "action.get", task_id=tid, action_id=v["action_id"], **bad)["ok"] is False
    # başka görevin sırrıyla bu görevin eylemi okunamaz/yürütülemez
    other, otok = env.running_task(worker="w2")
    osecret = env.conn.execute("SELECT lease_secret FROM tasks WHERE task_id=?", (other,)).fetchone()[0]
    r = rpc(daemon, "action.execute", task_id=other, worker_id="w2", token=otok, action_id=v["action_id"], lease_secret=osecret)
    assert r["ok"] is False and r["error"]["code"] == "not_found"
    assert rpc(daemon, "action.get", task_id=other, action_id=v["action_id"], lease_secret=osecret)["ok"] is False
    assert effects(provider) == []
    assert rpc(daemon, "action.execute", **base, action_id=v["action_id"], lease_secret=secret)["result"]["outcome"] == "SUCCEEDED"
    with pytest.raises(FencingRejected):
        env.pulse.check_lease_secret(tid, None)


def test_lease_secret_rotates_on_takeover(env, clock):
    tid, tok = env.running_task()
    s1 = env.conn.execute("SELECT lease_secret FROM tasks WHERE task_id=?", (tid,)).fetchone()[0]
    clock.advance(env.pulse.lease_ttl_ms + 1)
    env.pulse.sweep()
    assert env.conn.execute("SELECT lease_secret FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] is None
    c = env.pulse.claim_next("w2")
    assert c["lease_secret"] != s1
    with pytest.raises(FencingRejected):
        env.pulse.check_lease_secret(tid, s1)


def test_long_payload_cannot_be_approved_from_screen(env, provider):
    """Bulgu 3: ekranda tamamı gösterilemeyen içerik ekrandan onaylanamaz."""
    from kernel import observability
    env.grant()
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.send", body="zararsız giriş " + "x" * 30_000 + " SONDAKİ GİZLİ KISIM")
    (a,) = observability.snapshot(env.conn, env.clock, env.keys)["approvals"]
    assert a["payload_truncated"] is True and a["payload_chars"] > observability.PREVIEW_LIMIT
    assert a["payload_hash"].startswith("sha256:") and a["action_id"] == v["action_id"]
    tid2, tok2 = env.running_task(worker="w2")
    env.propose(tid2, tok2, "fake.send", worker="w2", key="s", target="contact:bob", body="kısa")
    short = [x for x in observability.snapshot(env.conn, env.clock, env.keys)["approvals"] if x["target_ref"] == "contact:bob"][0]
    assert short["payload_truncated"] is False and '"body": "kısa"' in short["payload_preview"]


@pytest.fixture
def fs(env, tmp_path):
    root = tmp_path / "proje"
    root.mkdir()
    env.control("project.register", {"project_id": "PRJ-DEMO", "root_path": str(root)})
    return tools.ADAPTERS["fs.write_project_file"], tools.Ctx(env.conn, env.home), root


def payload(target, content="içerik"):
    return {"target": target, "target_type": "project_file", "data_class": "INTERNAL", "content": content}


def test_file_tool_refuses_any_symlink_in_path(fs, tmp_path):
    """Bulgu 4: yol bileşenleri O_NOFOLLOW ile açılır; denetimle yazma arasında bağ takası işe yaramaz."""
    adapter, ctx, root = fs
    outside = tmp_path / "disarisi"
    outside.mkdir()
    (root / "a").mkdir()
    os.symlink(outside, root / "a" / "kacis")                 # dizin bağı (kök dışına)
    (root / "gercek").mkdir()
    os.symlink(root / "gercek", root / "takma")                # dizin bağı (kök içinde başka yola)
    os.symlink(outside / "hedef.txt", root / "a" / "dosya-bagi.md")   # dosya bağı
    for t in ("file:PRJ-DEMO/a/kacis/x.md", "file:PRJ-DEMO/takma/x.md", "file:PRJ-DEMO/a/dosya-bagi.md"):
        r = adapter.execute(ctx, payload(t), action_id="ACT-1", idempotency_key="k")
        assert r.outcome == "FAILED", t
        assert adapter.reconcile(ctx, payload(t), action_id="ACT-1", idempotency_key="k") == "NOT_EXECUTED"
    assert list(outside.iterdir()) == [] and list((root / "gercek").iterdir()) == []
    for t in ("file:PRJ-DEMO/../x", "file:PRJ-DEMO//x", "file:PRJ-DEMO/a/./x", "file:PRJ-DEMO/", "file:BILINMEYEN/x", "dosya:PRJ-DEMO/x"):
        assert adapter.execute(ctx, payload(t), action_id="ACT-2", idempotency_key="k").outcome == "FAILED", t
    ok = adapter.execute(ctx, payload("file:PRJ-DEMO/yeni/alt/n.md", "merhaba"), action_id="ACT-3", idempotency_key="k")
    assert ok.outcome == "SUCCEEDED" and (root / "yeni/alt/n.md").read_text() == "merhaba"
    assert adapter.reconcile(ctx, payload("file:PRJ-DEMO/yeni/alt/n.md", "merhaba"), action_id="ACT-3", idempotency_key="k") == "SUCCEEDED"
    again = adapter.execute(ctx, payload("file:PRJ-DEMO/yeni/alt/n.md", "ikinci"), action_id="ACT-4", idempotency_key="k")
    assert again.outcome == "SUCCEEDED" and (env_home := ctx.home / "undo" / "ACT-4.prev").read_bytes() == b"merhaba" and env_home.exists()
    assert not [p for p in (root / "yeni/alt").iterdir() if p.name.endswith(".tmp")]


def test_tombstone_revocation_does_not_kill_later_regrant(env, tmp_path):
    """Bulgu 6: iptal, yalnızca o andan önce verilmiş izne uygulanır."""
    env.grant()
    tombstones.revoke(env.conn, env.clock, env.keys, env.home, kind="permission", record_id="PERM-TEST", actor="user", reason="x")
    assert registry.active_permissions(env.conn) == []
    env.clock.advance(1000)
    env.grant(version=2)                                       # kullanıcı sonradan yeniden verdi
    entries = tombstones.read(env.keys, env.home / tombstones.NAME)
    assert tombstones.apply(env.conn, env.clock, entries) == 0  # her açılışta yeniden uygulanır; yeni izni iptal etmemeli
    assert [(p["permission_id"], p["version"]) for p in registry.active_permissions(env.conn)] == [("PERM-TEST", 2)]


def test_permission_cost_usage_ignores_actions_that_never_ran(env, provider):
    env.grant()
    env.conn.execute("UPDATE tool_manifests SET record_json=json_set(record_json,'$.cost_model.estimate_chf',0.5) WHERE tool_id='fake.lookup'")
    tid, tok = env.running_task()
    v = env.propose(tid, tok, "fake.lookup", target="company:a", target_type="company", query="q")
    env.gw.reject(v["action_id"])
    assert registry.permission_usage(env.conn, env.clock.now_ms()).get("PERM-TEST", {"cost_rappen": 0})["cost_rappen"] == 0
    assert json.loads(env.conn.execute("SELECT record_json FROM tool_manifests WHERE tool_id='fake.lookup'").fetchone()[0])["cost_model"]["estimate_chf"] == 0.5


def test_O49_restore_refuses_rollback_to_older_backup(env, provider, tmp_path):
    """Bulgu 7 / O-49: en yeni yedek silinir ya da eskisiyle değiştirilirse geri yükleme sessizce eskiye dönmez."""
    from infrastructure import backup
    target = tmp_path / "hedef"
    target.mkdir()
    env.grant()
    old = backup.create(env.conn, env.clock, env.keys, env.home, target)
    env.clock.advance(1000)
    tombstones.revoke(env.conn, env.clock, env.keys, env.home, kind="permission", record_id="PERM-TEST", actor="user", reason="x")
    env.grant("PERM-YENI")
    new = backup.create(env.conn, env.clock, env.keys, env.home, target)
    assert "-s000001" in old.name and "-s000002" in new.name and env.store.get_counter("backup-seq") == 2
    env.conn.close()
    new.rename(tmp_path / "saldirgan-sakladi.mbk")                       # hedefe yazabilen biri en yeni yedeği kaldırdı
    assert backup.latest(target) == old
    with pytest.raises(backup.OlderBackup, match="eski"):
        backup.restore(old, env.home, env.store, env.clock)
    from kernel.storage import connect
    c = connect(env.db)
    assert {p["permission_id"] for p in registry.active_permissions(c)} == {"PERM-YENI"}      # veritabanına dokunulmadı
    c.close()
    r = backup.restore(old, env.home, env.store, env.clock, allow_older=True)                  # bilerek eskiye dönüş mümkün
    assert r["backup_seq"] == 1 and env.store.get_counter("backup-seq") == 2
    # başlıktaki sıra numarası değiştirilemez: ad (sıra dahil) şifrelemenin doğrulanan verisidir
    blob = old.read_bytes().replace(b'"seq": 1', b'"seq": 9', 1)
    forged = target / "sahte.mbk"
    forged.write_bytes(blob)
    with pytest.raises(backup.BackupError):
        backup.restore(forged, env.home, env.store, env.clock)
