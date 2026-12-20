import json
import re

from solution import build_workflow

W = None


def wf():
    global W
    if W is None:
        W = json.loads(json.dumps(build_workflow()))                       # JSON'a dökülebilmeli
    return W


def nodes_of(t):
    return [n for n in wf()["nodes"] if n["type"] == t]


def out_edges(name):
    return wf()["connections"].get(name, {}).get("main", [])


def test_basic_n8n_structure():
    w = wf()
    assert isinstance(w.get("name"), str) and isinstance(w["nodes"], list) and isinstance(w["connections"], dict)
    names = [n["name"] for n in w["nodes"]]
    assert len(names) == len(set(names))
    for n in w["nodes"]:
        assert n["type"].startswith("n8n-nodes-base.") and isinstance(n.get("typeVersion"), (int, float))
        assert isinstance(n.get("id"), str) and n["id"] and isinstance(n.get("parameters"), dict)
        assert isinstance(n.get("position"), list) and len(n["position"]) == 2 and all(isinstance(x, (int, float)) for x in n["position"])
    assert w.get("settings", {}).get("executionOrder") == "v1"


def test_connections_are_by_name_and_targets_exist():
    names = {n["name"] for n in wf()["nodes"]}
    for src, c in wf()["connections"].items():
        assert src in names
        for branch in c["main"]:
            for e in branch:
                assert e["node"] in names and e["type"] == "main" and isinstance(e["index"], int)


def test_acyclic():
    g = {s: {e["node"] for b in c["main"] for e in b} for s, c in wf()["connections"].items()}
    seen, stack = set(), set()
    def dfs(v):
        assert v not in stack, "döngü"
        if v in seen:
            return
        stack.add(v)
        for u in g.get(v, ()):
            dfs(u)
        stack.discard(v)
        seen.add(v)
    for v in list(g):
        dfs(v)


def test_webhook_trigger_uses_response_node():
    wh = nodes_of("n8n-nodes-base.webhook")
    assert len(wh) == 1
    p = wh[0]["parameters"]
    assert p.get("httpMethod") == "POST" and p.get("path") == "lead" and p.get("responseMode") == "responseNode"


def test_if_validation_with_false_branch_responding_400():
    ifs = nodes_of("n8n-nodes-base.if")
    assert ifs
    br = out_edges(ifs[0]["name"])
    assert len(br) == 2 and br[0] and br[1]
    byname = {n["name"]: n for n in wf()["nodes"]}
    false_target = byname[br[1][0]["node"]]
    assert false_target["type"] == "n8n-nodes-base.respondToWebhook" and false_target["parameters"]["options"]["responseCode"] == 400


def test_http_request_retry_and_error_output():
    hr = [n for n in nodes_of("n8n-nodes-base.httpRequest") if "crm.example.com" in json.dumps(n["parameters"])]
    assert len(hr) == 1
    n = hr[0]
    assert n.get("retryOnFail") is True and n.get("maxTries", 0) >= 3 and n.get("waitBetweenTries", 0) >= 1000
    assert n.get("onError") == "continueErrorOutput"
    br = out_edges(n["name"])
    byname = {x["name"]: x for x in wf()["nodes"]}
    assert len(br) == 2 and br[0] and br[1]
    codes = [byname[b[0]["node"]]["parameters"]["options"]["responseCode"] for b in br]
    assert codes == [200, 502]
    assert n["parameters"].get("method") == "POST" and n["parameters"].get("url") == "https://crm.example.com/api/leads"


def test_credentials_by_reference_not_inline():
    n = next(x for x in nodes_of("n8n-nodes-base.httpRequest") if "crm.example.com" in json.dumps(x["parameters"]))
    assert n["parameters"].get("authentication") == "genericCredentialType" and n["parameters"].get("genericAuthType") == "httpHeaderAuth"
    cred = n.get("credentials", {}).get("httpHeaderAuth")
    assert isinstance(cred, dict) and cred.get("id") and cred.get("name")


def test_no_secrets_anywhere():
    text = json.dumps(wf()["nodes"])
    assert not re.search(r"Bearer\s+\S|sk_[A-Za-z0-9]|api[_-]?key\s*[:=]\s*\S|password\s*[:=]", text, re.I)
