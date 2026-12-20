"""G31 — Durum gösteriminin gerçekliği (asgari ekran). Gerçek tarayıcıyla (kurulu Chrome, başsız)."""
import json
import time
import urllib.error
import urllib.request

import pytest
from playwright.sync_api import sync_playwright

from kernel import observability
from kernel.storage import connect
from tests.helpers import task_record
from tests.proc import Procs, wait_until

LEASE_MS = 1200


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome", headless=True)
        yield b
        b.close()


@pytest.fixture
def ui(renv, rprovider):
    renv.grant()
    procs = Procs(renv.home)
    state = {"procs": procs, "env": renv}

    def start(extra=None):
        d = procs.daemon(env={**renv.proc_env(), "MENTIS_LEASE_TTL_MS": str(LEASE_MS), **(extra or {})})
        wait_until(lambda: (renv.home / "ui.json").exists() and json.loads((renv.home / "ui.json").read_text())["pid"] == d.pid, 10, "ekran açılmadı")
        state["info"] = json.loads((renv.home / "ui.json").read_text())
        state["daemon"] = d
        return d
    state["start"] = start
    yield state
    procs.cleanup()


def open_page(browser, ui):
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto(ui["info"]["url"])
    page.wait_for_selector("[data-testid=conn]:has-text('canlı')", timeout=8000)
    return ctx, page


def long_task(env, steps=400):
    rec = task_record(objective="Uzun örnek iş", inputs={"plan": [{"op": "compute", "steps": steps, "step_ms": 25}]})
    env.pulse.create_task(rec, agent_id="sample_agent", actor="user")
    return rec["task_id"]


def approval_task(env, body="Merhaba"):
    rec = task_record(objective="Onay gerektiren iş", requested_effects=["send_message"], evidence_required=["action_receipt"],
                      success_criteria={"evaluator": "action_receipt_evaluator", "rule": "makbuz"},
                      inputs={"plan": [{"op": "action", "key": "m", "tool": "fake.send", "target": "contact:alice", "account": "acct-1",
                                        "payload": {"target_type": "contact", "data_class": "INTERNAL", "body": body, "channel": "email", "purpose": "test",
                                                    "country": "CH"}}]})
    env.consent("contact:alice")
    env.pulse.create_task(rec, agent_id="sample_agent", actor="user")
    return rec["task_id"]


def test_G31_S1_killed_worker_stops_showing_as_working_within_lease(browser, ui):
    env = ui["env"]
    ui["start"]()
    tid = long_task(env)
    w = ui["procs"].worker("w1", env=env.proc_env())
    ctx, page = open_page(browser, ui)
    row = page.locator(f"[data-task='{tid}']")
    row.locator("[data-testid=working]").wait_for(timeout=8000)             # çalışırken "çalışıyor" görünür
    assert "çalışıyor (w1)" in row.inner_text()
    ui["procs"].kill(w)
    t0 = time.monotonic()
    page.wait_for_function("id => document.querySelector(`[data-task='${id}']`).dataset.working === 'false'", arg=tid,
                           timeout=LEASE_MS + 2500)
    elapsed = (time.monotonic() - t0) * 1000
    assert elapsed <= LEASE_MS + 1500, elapsed                              # en geç lease süresi (+ bir yoklama) sonunda
    assert row.locator("[data-testid=working]").count() == 0 and "çalışmıyor" in row.inner_text()
    ctx.close()


def test_G31_S1_working_is_derived_from_lease_not_stored_state(env):
    """Süpürücü hiç çalışmasa bile: durum RUNNING ama lease dolmuşsa ekran 'çalışıyor' demez."""
    tid, tok = env.running_task()
    snap = observability.snapshot(env.conn, env.clock, env.keys)
    (t,) = [x for x in snap["tasks"] if x["task_id"] == tid]
    assert t["working"] is True and t["lease_owner"] == "w1"
    env.clock.advance(env.pulse.lease_ttl_ms + 1)
    (t,) = [x for x in observability.snapshot(env.conn, env.clock, env.keys)["tasks"] if x["task_id"] == tid]
    assert t["state"] == "RUNNING" and t["working"] is False and t["lease_owner"] is None


def test_G31_S2_lost_connection_marks_everything_stale_with_last_confirmed_time(browser, ui):
    env = ui["env"]
    d = ui["start"]()
    tid = long_task(env)
    ui["procs"].worker("w1", env=env.proc_env())
    ctx, page = open_page(browser, ui)
    page.locator(f"[data-task='{tid}'] [data-testid=working]").wait_for(timeout=8000)
    assert not page.locator("[data-testid=stale-banner]").is_visible()
    assert page.locator(".staleTag").first.is_hidden()
    ui["procs"].kill(d)                                                     # veri kaynağı kesildi
    page.wait_for_selector("body.stale", timeout=6000)
    confirmed = page.locator("[data-testid=confirmed]").inner_text()
    assert page.locator("[data-testid=stale-banner]").is_visible()
    assert page.locator("[data-testid=conn]").inner_text() == "BAYAT"
    assert confirmed not in ("—", "", "hiç teyit edilmedi")                 # son teyit zamanı görünür
    tags = page.locator(".staleTag")
    assert tags.count() >= 6 and all(tags.nth(i).is_visible() for i in range(tags.count()))   # gösterilen her öğe işaretli
    working = page.locator(f"[data-task='{tid}'] [data-testid=working]")
    assert "line-through" in working.evaluate("e => getComputedStyle(e).textDecorationLine")   # "çalışıyor" artık iddia edilmiyor
    time.sleep(2.2)
    assert page.locator("[data-testid=confirmed]").inner_text() == confirmed                  # teyit zamanı ilerlemiyor
    ctx.close()


def test_G31_S3_approve_shows_approved_only_after_backend_record(browser, ui):
    env = ui["env"]
    ui["start"]({"MENTIS_TEST_SIGN_DELAY_MS": "1500"})
    tid = approval_task(env, body="<script>window.__xss=1</script><img src=x onerror='window.__xss=2'>")
    ui["procs"].worker("w1", env=env.proc_env())
    ctx, page = open_page(browser, ui)
    card = page.locator("[data-testid=approval]")
    card.wait_for(timeout=10000)                                            # onay bekleyen eylem ekranda
    aid = card.get_attribute("data-action")
    text = card.inner_text()
    assert "fake.send → contact:alice" in text and "R4" in text and "<script>window.__xss=1</script>" in text
    assert page.evaluate("window.__xss") is None                            # dış içerik metin olarak gösterilir, çalıştırılmaz
    c = connect(env.db)
    card.locator("[data-testid=approve]").click()
    page.wait_for_selector("[data-testid=approve]:has-text('Kimlik doğrulanıyor')", timeout=3000)
    # kimlik doğrulama sürerken: arka uçta kayıt yok, ekranda "onaylandı" yok
    assert c.execute("SELECT COUNT(*) FROM approvals WHERE subject_id=?", (aid,)).fetchone()[0] == 0
    assert "Onaylandı" not in page.inner_text("body")
    page.wait_for_selector(f"[data-testid=approved-record][data-action='{aid}']", timeout=10000)
    shown = page.locator("[data-testid=approved-record]").inner_text()
    (row,) = c.execute("SELECT approval_id FROM approvals WHERE subject_id=?", (aid,)).fetchall()
    assert row["approval_id"] in shown                                      # gösterilen şey arka uç kaydının kimliği
    wait_until(lambda: c.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] == "COMPLETED", 20)
    page.wait_for_selector(f"[data-action='{aid}'][data-state='FINALIZED']", timeout=8000)
    c.close()
    ctx.close()


def test_G31_S3_failed_approval_is_never_shown_as_approved(browser, ui, tmp_path):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    env = ui["env"]
    wrong = tmp_path / "yanlis.pem"                                         # kayıtlı olmayan anahtar: imza reddedilecek
    wrong.write_bytes(ec.generate_private_key(ec.SECP256R1()).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    ui["start"]({"MENTIS_TEST_SIGNER_KEY": str(wrong)})
    approval_task(env)
    ui["procs"].worker("w1", env=env.proc_env())
    ctx, page = open_page(browser, ui)
    card = page.locator("[data-testid=approval]")
    card.wait_for(timeout=10000)
    aid = card.get_attribute("data-action")
    card.locator("[data-testid=approve]").click()
    note = page.locator("[data-testid=approval-note]")
    note.wait_for(timeout=8000)
    assert "Onaylanmadı" in note.inner_text() and page.locator("[data-testid=approved-record]").count() == 0
    assert page.locator(f"[data-testid=approval][data-action='{aid}']").count() == 1          # hâlâ onay bekliyor
    c = connect(env.db)
    assert c.execute("SELECT state FROM actions WHERE action_id=?", (aid,)).fetchone()[0] == "WAITING_APPROVAL"
    assert c.execute("SELECT COUNT(*) FROM approvals").fetchone()[0] == c.execute("SELECT COUNT(*) FROM approvals WHERE subject_id LIKE 'ACT-CTRL-%'").fetchone()[0]
    c.close()
    ctx.close()


def test_G31_S4_reopened_screen_rebuilds_from_backend_not_own_memory(browser, ui):
    env = ui["env"]
    ui["start"]()
    tid = long_task(env, steps=12)
    ctx, page = open_page(browser, ui)
    page.wait_for_selector(f"[data-task='{tid}'][data-state='READY']", timeout=8000)
    storage = page.evaluate("async () => ({ls: localStorage.length, ss: sessionStorage.length, "
                            "idb: (await indexedDB.databases()).length, cookies: document.cookie})")
    assert storage == {"ls": 0, "ss": 0, "idb": 0, "cookies": ""}             # tarayıcıda durum saklanmıyor (çerez HttpOnly)
    ctx.close()                                                             # ekran kapandı
    ui["procs"].worker("w1", env=env.proc_env())                            # ekran kapalıyken durum değişti
    c = connect(env.db)
    wait_until(lambda: c.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] == "COMPLETED", 20)
    c.close()
    ctx2, page2 = open_page(browser, ui)                                    # yeniden açıldı: yeni bağlam, boş bellek
    row = page2.locator(f"[data-task='{tid}']")
    row.wait_for(timeout=8000)
    assert row.get_attribute("data-state") == "COMPLETED" and "adım 12" in row.inner_text()
    page2.reload()
    page2.wait_for_selector(f"[data-task='{tid}'][data-state='COMPLETED']", timeout=8000)
    ctx2.close()


def test_screen_global_stop_button_writes_backend_stop(browser, ui):
    env = ui["env"]
    ui["start"]()
    ctx, page = open_page(browser, ui)
    assert "yok" in page.locator("[data-testid=stops]").inner_text()
    page.locator("[data-testid=global-stop]").click()
    page.wait_for_selector("[data-testid=stops]:has-text('GLOBAL:*')", timeout=5000)
    c = connect(env.db)
    assert [(r["level"], r["actor"]) for r in c.execute("SELECT level, actor FROM stops WHERE lifted_ms IS NULL")] == [("GLOBAL", "user:screen")]
    c.close()
    ctx.close()


def req(url, *, method="GET", headers=None, data=None):
    r = urllib.request.Request(url, method=method, headers=headers or {}, data=data)
    try:
        with urllib.request.urlopen(r, timeout=5) as resp:
            return resp.status, resp.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_screen_server_rejects_unauthenticated_cross_origin_and_foreign_host(ui):
    ui["start"]()
    info = ui["info"]
    base = f"http://127.0.0.1:{info['port']}"
    tok = {"X-Mentis-Token": info["token"]}
    assert req(base + "/api/state")[0] == 401                                               # belirteç yok
    assert req(base + "/api/state", headers={"X-Mentis-Token": "yanlis"})[0] == 401
    assert req(base + "/")[0] == 401
    assert req(base + "/api/state", headers=tok)[0] == 200
    assert req(base + "/api/state", headers={**tok, "Host": "evil.example:80"})[0] == 403    # DNS rebinding
    body = json.dumps({}).encode()
    assert req(base + "/api/stop", method="POST", headers={**tok, "Content-Type": "application/json"}, data=body)[0] == 403   # Origin yok
    assert req(base + "/api/stop", method="POST", headers={**tok, "Origin": "http://evil.example"}, data=body)[0] == 403
    assert req(base + "/api/stop", method="POST", headers={"Origin": base}, data=body)[0] == 403                              # belirteç yok
    c = connect(ui["env"].db)
    assert c.execute("SELECT COUNT(*) FROM stops").fetchone()[0] == 0
    c.close()
    assert (ui["env"].home / "ui.json").stat().st_mode & 0o077 == 0                          # belirteç dosyası yalnızca kullanıcıya açık


def test_screen_shows_phase2_summary_profile_and_notifications(browser, ui):
    """Özerk kipte sistemi görebilmenin yolu: onay kipi, bildirimler, model harcaması, arşiv özeti ekranda."""
    from kernel.guardian import stop as stop_mod
    env = ui["env"]
    stop_mod.stop(env.conn, env.clock, "TASK", "TASK-X", actor="user", reason="deneme")
    ui["start"]()
    ctx, page = open_page(browser, ui)
    assert "KATI" in page.locator("[data-testid=profile]").inner_text()
    page.wait_for_selector("[data-testid=notification][data-severity=CRITICAL]", timeout=8000)
    assert "Durdurma kondu" in page.locator("[data-testid=notifications]").inner_text()
    assert "0 çağrı" in page.locator("[data-testid=model-summary]").inner_text()
    assert page.locator("[data-testid=archive-summary]").inner_text().startswith(("0 kaynak", "kurulu değil"))
    snap = observability.snapshot(env.conn, env.clock, env.keys)
    assert snap["phase2"]["profile"] == "STRICT" and "text" not in str(snap["phase2"]["notifications"])
    ctx.close()
