"""Salt-okuma kamu API sorgusu (ADR-148): OSV.dev, TED, USAspending. Ağ yok (sahte bağlantı); Guardian riski kendisi türetir, kurallar gevşetilmez."""
import json
from pathlib import Path

import pytest

from kernel import contracts as C
from kernel.capability_factory import public_api as P
from kernel.capability_factory import tools as T

ROOT = Path(__file__).resolve().parents[1]
OSV = {"package": {"name": "jinja2", "ecosystem": "PyPI"}, "version": "2.10"}


class FakeConn:
    sent: list = []

    def __init__(self, host, status=200, body=b'{"vulns": []}'):
        self.host, self.status, self.body = host, status, body

    def request(self, method, path, body=None, headers=None):
        FakeConn.sent.append({"host": self.host, "method": method, "path": path, "body": body, "headers": headers})

    def getresponse(self):
        s, b = self.status, self.body

        class R:
            status = s

            def read(self, n):
                return b[:n]
        return R()

    def close(self):
        pass


@pytest.fixture
def net(monkeypatch):
    FakeConn.sent = []
    state = {"status": 200, "body": b'{"vulns": [{"id": "GHSA-x"}]}'}
    monkeypatch.setattr(P.http.client, "HTTPSConnection", lambda host, timeout, context: FakeConn(host, state["status"], state["body"]))
    return state


def test_only_allowlisted_endpoints_with_schema_valid_bodies_are_sent(net):
    assert P.post("osv:/v1/query", OSV)["data"]["vulns"][0]["id"] == "GHSA-x"
    s = FakeConn.sent[-1]
    assert s["host"] == "api.osv.dev" and s["path"] == "/v1/query" and s["method"] == "POST"
    assert set(s["headers"]) == {"Content-Type", "Accept", "User-Agent"}                       # kimlik bilgisi, çerez, özel başlık yok
    for ep, q in [("osv:/v1/delete", OSV), ("evil:/x", {}), ("osv:/v1/query", {"package": {"name": "x", "ecosystem": "PyPI"}, "extra": 1}),
                  ("ted:/v3/notices/search", {"query": "FT~x", "fields": ["Bad Field!"]})]:
        with pytest.raises(P.PublicApiError):
            P.post(ep, q)
    assert len(FakeConn.sent) == 1                                                             # reddedilen hiçbir sorgu ağa çıkmadı


def test_personal_data_and_credentials_never_leave(net):
    for q in [{"query": "FT~x AND mail ali@example.com", "fields": ["notice-title"]}, {"query": "FT~x +41 79 123 45 67", "fields": ["notice-title"]},
              {"query": "api_key=abc FT~x", "fields": ["notice-title"]}]:
        assert P.check("ted:/v3/notices/search", q), q
    assert P.check("ted:/v3/notices/search", {"query": "FT~\"software\" AND PD>=20261101", "fields": ["publication-number"]}) == []


@pytest.mark.parametrize("status,body", [(302, b""), (500, b"x"), (200, b"not json"), (200, b"{" + b" " * (P.MAX_BYTES + 5) + b"}")])
def test_redirects_errors_non_json_and_oversize_fail_closed(net, status, body):
    net.update(status=status, body=body)
    with pytest.raises(P.PublicApiError):
        P.post("osv:/v1/query", OSV)


def test_adapter_writes_untrusted_result_file_and_reconcile_is_side_effect_free(net, tmp_path):
    a = T.ADAPTERS["api.read_query"]
    pay = {"target": "osv:/v1/query", "target_type": "public_api_endpoint", "data_class": "PUBLIC", "query": OSV, "purpose": "bağımlılık açığı denetimi (gerçek ihtiyaç)"}
    assert a.validate(pay) == []
    assert a.validate(dict(pay, data_class="INTERNAL")) and a.validate(dict(pay, target="osv:/v1/delete")) and a.validate(dict(pay, body={"x": 1}))
    ctx = T.Ctx(conn=None, home=tmp_path)
    assert a.reconcile(ctx, pay, action_id="ACT-1", idempotency_key="k") == "NOT_EXECUTED"
    r = a.execute(ctx, pay, action_id="ACT-1", idempotency_key="k")
    assert r.outcome == "SUCCEEDED" and r.receipt["untrusted"] and r.receipt["actual_cost_rappen"] == 0
    assert json.loads(Path(r.receipt["path"]).read_text())["vulns"][0]["id"] == "GHSA-x"
    assert a.reconcile(ctx, pay, action_id="ACT-1", idempotency_key="k") == "SUCCEEDED"
    net.update(status=500)
    assert a.execute(ctx, pay, action_id="ACT-2", idempotency_key="k2").outcome == "FAILED"


def test_manifest_and_permission_are_valid_and_narrow():
    man = C.load_yaml(ROOT / "kernel/capability_factory/manifests/api.read_query.yaml")
    perm = C.load_yaml(ROOT / "ops/izin/PERM-VENTURES-API-OKUMA.yaml")
    C.validate("tool_manifest", man)
    C.validate("permission", perm)
    assert man["effect_class"] == "READ" and man["max_data_class"] == "PUBLIC" and man["external"] is True
    assert set(perm["resource"]["targets"]) == set(P.ENDPOINTS)                               # izin listesi = koddaki uç noktalar, joker yok
    assert perm["limits"]["total_cost_chf"] == 0 and perm["data"]["maximum_sensitivity"] == "PUBLIC" and "publish" in perm["actions_denied"]


def _signed(env, goal):
    from kernel.guardian import registry
    if registry.manifest(env.conn, "api.read_query") is None:
        env.control("tool.register", {"record": C.load_yaml(ROOT / "kernel/capability_factory/manifests/api.read_query.yaml")})
    rec = C.load_yaml(ROOT / "ops/izin/PERM-VENTURES-API-OKUMA.yaml")
    rec["subject"]["goal_ids"] = [goal]
    rec["validity"] = {"from": "2000-01-01T00:00:00Z", "until": "2100-01-01T00:00:00Z", "revocable": True, "require_recheck": True}
    env.control("permission.grant", {"record": rec})


def test_guardian_derives_risk_first_use_needs_one_approval_then_runs_within_permission(tmp_path, clock, net):
    """Canlı AUTONOMOUS kip: dış hedef → R3 (izin kapsamında onaysız); ilk kez kullanılan uç nokta R4 → bir kez onay. Kapsam dışı uç nokta reddedilir."""
    from tests.env import Env
    env = Env(tmp_path / "h", clock, profile="AUTONOMOUS")
    try:
        tid, tok = env.running_task(owner_domain="VENTURES", requested_effects=["read_query", "model_call"])
        _signed(env, env.pulse.get_task(tid)["goal_id"])
        pay = {"target": "osv:/v1/query", "target_type": "public_api_endpoint", "data_class": "PUBLIC", "query": OSV, "purpose": "bağımlılık açığı denetimi (gerçek ihtiyaç)"}
        prop = lambda key, p: env.gw.propose(task_id=tid, worker_id="w1", token=tok, tool="api.read_query", logical_key=key, target_ref=p["target"],  # noqa: E731
                                             external_account_ref="public", risk_hint=None, payload=p)
        v = prop("q0", pay)
        assert v["state"] == "WAITING_APPROVAL" and v["risk"] == "R4", v
        env.approve(v["action_id"])
        tok = env.reclaim(tid)
        assert env.gw.execute(v["action_id"], worker_id="w1", token=tok)["outcome"] == "SUCCEEDED"
        v = prop("q1", pay)
        assert v["state"] in ("AUTHORIZED", "RESERVED") and v["risk"] == "R3", v
        bad = dict(pay, target="evil:/x")
        assert prop("q2", bad)["state"] == "DENIED"
    finally:
        env.conn.close()


def test_unknown_or_missing_fields_are_rejected_before_sending():
    from kernel.capability_factory import public_api as P
    assert P.check("ted:/v3/notices/search", {"query": "FT~\"software\"", "fields": ["notice-titel"]})          # bilinmeyen alan: 400 yerine gönderilmez
    assert not P.check("ted:/v3/notices/search", {"query": "FT~\"software\"", "fields": ["notice-title", "winner-name"]})
    u = "usaspending:/api/v2/search/spending_by_award/"
    assert P.check(u, {"filters": {"keywords": ["software"]}, "fields": ["Award ID"]})                          # award_type_codes zorunlu
    assert not P.check(u, {"filters": {"keywords": ["software"], "award_type_codes": ["A"]}, "fields": ["Award ID", "Award Amount"]})


def test_schema_negative_cases_from_independent_review():
    """MBS-013 §2: kamu API şeması için olumsuz sınamalar (inceleme listesi #5) ve olumlu denetim."""
    u = "usaspending:/api/v2/search/spending_by_award/"
    good = {"filters": {"keywords": ["software"], "award_type_codes": ["A"]}, "fields": ["Award ID"]}
    assert not P.check(u, good)
    assert P.check(u, {"filters": {"keywords": ["software"], "award_type_codes": []}, "fields": ["Award ID"]})       # boş liste
    assert P.check(u, dict(good, sort="Bogus"))                                                                        # sıralama enum dışı
    assert P.check(u, dict(good, fields=["Award ID", "Recipient SSN"]))                                                # bilinmeyen alan
    assert P.check(u, dict(good, fields=list(P.USA_FIELDS) + ["Award ID"]))                                            # alan sayısı sınırı/tekrar
    assert P.check(u, dict(good, extra={"x": 1}))                                                                      # tanımsız üst alan
    t = "ted:/v3/notices/search"
    assert not P.check(t, {"query": "FT~\"software\"", "fields": ["notice-title"]})
    assert P.check(t, {"query": "FT~\"software\"", "fields": list(P.TED_FIELDS) + ["notice-title"]})
    assert P.check(t, {"query": "FT~\"software\"", "fields": ["notice-title"], "scope": "X"})
    assert P.check(t, {"query": "", "fields": ["notice-title"]})                                                       # boş sorgu
