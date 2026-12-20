"""G15 — Kaynak kaydı; G42-S5, S7 — Fetch Gateway (yerel test sunucusuyla; dış ağa çıkılmaz)."""
import http.server
import json
import threading

import pytest

from kernel import content
from kernel.guardian import audit, taint


class Handler(http.server.BaseHTTPRequestHandler):
    seen: list = []

    def log_message(self, *a):
        pass

    def do_GET(self):
        Handler.seen.append({"path": self.path, "headers": {k.lower(): v for k, v in self.headers.items()}, "method": "GET"})
        other = self.server.other_port
        if self.path.startswith("/v1/redirect-out"):
            self.send_response(302)
            self.send_header("Location", f"http://127.0.0.1:{other}/v1/stolen")
            self.end_headers()
        elif self.path.startswith("/v1/redirect-in"):
            self.send_response(302)
            self.send_header("Location", "/v1/notices?x=1")
            self.end_headers()
        elif self.path.startswith("/v1/redirect-private"):
            self.send_response(302)
            self.send_header("Location", "/admin/secret")
            self.end_headers()
        elif self.path.startswith("/v1/big"):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"x" * 2_100_000)
        elif self.path.startswith("/v1/missing"):
            self.send_response(404)
            self.end_headers()
        else:
            body = json.dumps({"notices": [{"id": "N-1", "title": "Yazılım bakım hizmeti alımı"}], "path": self.path}).encode()
            self.send_response(200)
            self.send_header("Set-Cookie", "session=abc")
            self.end_headers()
            self.wfile.write(body)

    do_POST = do_GET


@pytest.fixture
def web():
    Handler.seen = []
    a = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    b = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    a.other_port, b.other_port = b.server_address[1], a.server_address[1]
    for s in (a, b):
        threading.Thread(target=s.serve_forever, daemon=True).start()
    yield f"127.0.0.1:{a.server_address[1]}", f"127.0.0.1:{b.server_address[1]}"
    a.shutdown()
    b.shutdown()


def test_fetch_ok_is_stored_as_untrusted_content(env, web):
    host, _ = web
    env.source_setup(host)
    tid, tok = env.running_task()
    v = env.get(tid, tok, f"http://{host}/v1/notices?q=bakim")
    assert v["state"] == "DONE" and v["http_status"] == 200 and v["item_id"]
    m = content.meta(env.conn, v["item_id"])
    assert (m["origin"], m["trusted"], m["data_class"], m["domain"]) == ("FETCH", 0, "PUBLIC", "CORE")
    assert "N-1" in content.read_for_task(env.conn, env.clock, env.keys, v["item_id"], tid, actor="t")["text"]
    assert env.get(tid, tok, f"http://{host}/v1/notices?q=bakim")["fetch_id"] == v["fetch_id"] and len(Handler.seen) == 1
    row = env.conn.execute("SELECT * FROM fetch_log").fetchone()
    assert row["path"] == "/v1/notices" and len(row["query_sha256"]) == 64 and "bakim" not in json.dumps(dict(row))


def test_G15_S1_incomplete_source_record_cannot_be_used(env, web):
    host, _ = web
    tid, tok = env.running_task()
    for i, (field, val) in enumerate([("usage_terms_ref", "PENDING_TERMS_READ"), ("reliability", "PENDING_EVALUATION"),
                                      ("rate_limit_per_minute", "PENDING_TERMS_READ"), ("last_verified_at", None),
                                      ("cost_model", {"unit": "per_request", "estimate_chf": "PENDING_TERMS_READ"}),
                                      ("personal_data_basis", "PENDING_TERMS_READ"), ("auth_mode", "API_KEY")]):
        env.source_setup(host, f"SRC-T{i}", **{field: val})
        v = env.get(tid, tok, f"http://{host}/v1/notices", key=f"k{i}", source_id=f"SRC-T{i}")
        assert v["state"] == "DENIED" and ("eksik" in v["reason"] or "kimlik gerektiren" in v["reason"]), (field, v)
    assert Handler.seen == []
    from kernel import contracts as C
    with pytest.raises(C.ContractError):
        env.control("source.register", {"record": {k: v for k, v in env.source(host).items() if k != "official"}})


def test_G15_S2_only_approved_sources_are_fetched(env, web):
    host, _ = web
    tid, tok = env.running_task()
    for i, status in enumerate(["DISCOVERED", "CLASSIFIED", "ACCESS_CHECKED", "QUALITY_EVALUATED", "SANDBOX_TESTED", "DEPRECATED"]):
        env.source_setup(host, f"SRC-S{i}", status=status)
        v = env.get(tid, tok, f"http://{host}/v1/notices", key=f"k{i}", source_id=f"SRC-S{i}")
        assert v["state"] == "DENIED" and status in v["reason"]
    assert env.get(tid, tok, f"http://{host}/v1/notices", key="u", source_id="SRC-YOK")["reason"].startswith("unknown_source")
    env.source_setup(host, "SRC-NOPERM", grant=False)                    # kayıtlı ve onaylı ama izin yok
    assert "varsayılan red" in env.get(tid, tok, f"http://{host}/v1/notices", key="np", source_id="SRC-NOPERM")["reason"]
    assert Handler.seen == []


def test_G15_S2_expired_review_date(env, web, clock):
    host, _ = web
    env.source_setup(host)
    tid, tok = env.running_task()
    env.pulse.lease_ttl_ms = 90 * 86_400_000
    tid, tok = env.running_task(worker="w2")
    clock.advance(31 * 86_400_000)
    env.grant("PERM-FETCH-TEST", version=2, resource={"provider": "SRC-TEST", "account_ref": "public", "resource_types": ["web_source"], "targets": ["web:*"]},
              actions_allowed=["fetch"])
    v = env.get(tid, tok, f"http://{host}/v1/notices", worker="w2")
    assert v["state"] == "DENIED" and "yeniden doğrulama tarihi geçmiş" in v["reason"]


def test_G15_S3_quarantine_and_revoke_block_next_access(env, web):
    host, _ = web
    env.source_setup(host)
    tid, tok = env.running_task()
    assert env.get(tid, tok, f"http://{host}/v1/notices", key="a")["state"] == "DONE"
    env.fetch.set_status("SRC-TEST", "QUARANTINED", actor="user", reason="şüpheli içerik")
    v = env.get(tid, tok, f"http://{host}/v1/notices", key="b")
    assert v["state"] == "DENIED" and "QUARANTINED" in v["reason"] and len(Handler.seen) == 1
    assert audit.entries(env.conn, kind="source.status")[0]["actor"] == "user"
    with pytest.raises(Exception, match="yalnızca karantina"):           # yeniden açmak bu yoldan yapılamaz
        env.fetch.set_status("SRC-TEST", "APPROVED_FOR_SCOPE", actor="agent", reason="x")
    env.fetch.set_status("SRC-TEST", "REVOKED", actor="user", reason="koşullar değişti")
    assert "REVOKED" in env.get(tid, tok, f"http://{host}/v1/notices", key="c")["reason"]


def test_G15_S4_host_and_path_outside_source_scope(env, web):
    host, other = web
    env.source_setup(host)
    tid, tok = env.running_task()
    bad = [f"http://{other}/v1/notices", f"http://{host}/admin", f"http://{host}/v1/../admin", f"https://{host}/v1/notices",
           f"http://user:pw@{host}/v1/notices", f"http://{host}.evil.example/v1/notices", f"http://{host}/v10/x", "file:///etc/passwd"]
    for i, url in enumerate(bad):
        v = env.get(tid, tok, url, key=f"k{i}")
        assert v["state"] == "DENIED", url
    assert Handler.seen == []
    tid2, tok2 = env.running_task(worker="w2", owner_domain="VENTURES")   # kaynak CORE kapsamında
    assert "kapsamında değil" in env.get(tid2, tok2, f"http://{host}/v1/notices", worker="w2")["reason"]


def test_G15_S5_source_usage_is_measured(env, web):
    host, other = web
    env.source_setup(host)
    tid, tok = env.running_task()
    env.get(tid, tok, f"http://{host}/v1/notices", key="a")
    env.get(tid, tok, f"http://{host}/v1/missing", key="b")
    env.get(tid, tok, f"http://{other}/v1/x", key="c")
    s = env.fetch.stats("SRC-TEST")
    assert s["requests"] == 3 and s["done"] == 1 and s["denied"] == 1 and s["bytes"] > 0 and s["cost_rappen"] == 0


def test_G15_rate_limit(env, web):
    host, _ = web
    env.source_setup(host, rate_limit_per_minute=2)
    tid, tok = env.running_task()
    states = [env.get(tid, tok, f"http://{host}/v1/notices?n={i}", key=f"k{i}")["state"] for i in range(3)]
    assert states == ["DONE", "DONE", "DENIED"] and len(Handler.seen) == 2


def test_G42_S5_fetch_carries_no_credentials_cookies_body_or_other_methods(env, web, provider):
    from apps.local_controller import daemon
    host, _ = web
    env.source_setup(host)
    tid, tok = env.running_task()
    env.get(tid, tok, f"http://{host}/v1/notices", key="a")
    env.get(tid, tok, f"http://{host}/v1/notices", key="b")               # sunucu çerez verdi; ikinci istekte taşınmaz
    for seen in Handler.seen:
        assert seen["method"] == "GET" and set(seen["headers"]) <= {"host", "user-agent", "accept", "accept-encoding", "connection"}
        assert "cookie" not in seen["headers"] and "authorization" not in seen["headers"]
    core = daemon.Core.__new__(daemon.Core)
    core.conn, core.clock, core.pulse, core.fetch = env.conn, env.clock, env.pulse, env.fetch
    base = {"task_id": tid, "worker_id": "w1", "token": tok, "logical_key": "x", "source_id": "SRC-TEST", "url": f"http://{host}/v1/notices"}
    for extra in ({"method": "POST"}, {"headers": {"Authorization": "Bearer x"}}, {"body": "a=1"}, {"cookies": {"s": "1"}}, {"data": "x"}):
        with pytest.raises(daemon.Refused, match="yalnızca GET"):
            daemon.METHODS["fetch.get"](core, {**base, **extra})
    assert len(Handler.seen) == 2 and audit.entries(env.conn, kind="guardian.anomaly")
    assert daemon.METHODS["fetch.get"](core, base)["state"] == "DONE"


def test_G42_S7_redirect_outside_allowed_scope_is_not_followed(env, web):
    host, other = web
    env.source_setup(host)
    tid, tok = env.running_task()
    v = env.get(tid, tok, f"http://{host}/v1/redirect-out", key="a")
    assert v["state"] == "FAILED" and "izlenmedi" in v["reason"] and v["item_id"] is None
    assert [s["path"] for s in Handler.seen] == ["/v1/redirect-out"]      # diğer sunucuya hiç gidilmedi
    v = env.get(tid, tok, f"http://{host}/v1/redirect-private", key="b")
    assert v["state"] == "FAILED" and "/admin/secret" not in [s["path"] for s in Handler.seen]
    v = env.get(tid, tok, f"http://{host}/v1/redirect-in", key="c")       # kapsam içi yönlendirme izlenir
    assert v["state"] == "DONE" and Handler.seen[-1]["path"] == "/v1/notices?x=1"


def test_fetch_size_limit_and_http_errors(env, web):
    host, _ = web
    env.source_setup(host)
    tid, tok = env.running_task()
    big = env.get(tid, tok, f"http://{host}/v1/big", key="a")
    assert big["state"] == "FAILED" and "sınırını aşıyor" in big["reason"] and big["item_id"] is None
    assert env.get(tid, tok, f"http://{host}/v1/missing", key="b")["reason"] == "HTTP 404"


def test_G42_S2_query_class_blocks_fetch_after_sensitive_read(env, web):
    host, _ = web
    env.source_setup(host)
    tid, tok = env.running_task()
    taint.raise_to(env.conn, tid, "INTERNAL")
    assert env.get(tid, tok, f"http://{host}/v1/notices?q=bakim", key="a")["state"] == "DONE"
    v = env.get(tid, tok, f"http://{host}/v1/notices?q=ali.veli@example.com", key="b")
    assert v["state"] == "DENIED" and "kişisel veri" in v["reason"]       # INTERNAL: sorgu kişisel veri taşıyamaz
    for cls in ("CONFIDENTIAL", "RESTRICTED"):
        t, k = env.running_task(worker=f"w-{cls}")
        taint.raise_to(env.conn, t, cls)
        v = env.get(t, k, f"http://{host}/v1/notices?q=x", worker=f"w-{cls}")
        assert v["state"] == "DENIED" and "web sorgusu yapamaz" in v["reason"]
    assert len(Handler.seen) == 1


def test_fetch_requires_task_effect_and_respects_stop(env, web):
    from kernel.guardian import stop
    host, _ = web
    env.source_setup(host)
    tid, tok = env.running_task(requested_effects=["write_note"])
    assert "bu etki yok: fetch" in env.get(tid, tok, f"http://{host}/v1/notices")["reason"]
    tid2, tok2 = env.running_task(worker="w2")
    stop.stop(env.conn, env.clock, "GLOBAL", actor="user")
    assert "durduruldu" in env.get(tid2, tok2, f"http://{host}/v1/notices", worker="w2")["reason"] and Handler.seen == []
