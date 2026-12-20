"""İkinci yazan model (ADR-117): Codex CLI. Araç kullanan yanıt atılır; limit 'gönderilmedi' sayılır; yönlendirme kullanılabilir sağlayıcıyı seçer."""
import json
from types import SimpleNamespace

import pytest

from kernel import contracts as C
from kernel.gateways import codex_cli
from kernel.gateways import model as M

OK = "\n".join(json.dumps(e) for e in ({"type": "thread.started"}, {"type": "item.completed", "item": {"type": "agent_message", "text": "## Not\n- tamam"}},
                                       {"type": "turn.completed", "usage": {"input_tokens": 15000, "cached_input_tokens": 12000, "output_tokens": 300, "reasoning_output_tokens": 50}}))
PARTS = [{"role": "system", "text": "politika"}, {"role": "instruction", "text": "Notu yaz"}, {"role": "data", "text": "altyazı metni"}]
MODEL = codex_cli.provider_record()["models"][0]


def test_provider_record_is_internal_at_most_and_free_per_call():
    r = codex_cli.provider_record()
    C.validate("model_provider", r)
    assert r["allowed_data_classes"] == ["PUBLIC", "INTERNAL"] and MODEL["input_chf_per_million_tokens"] == 0.0
    C.validate("permission", C.load_yaml(C.ROOT / "ops/codex/PERM-VENTURES-MODEL-CODEX.yaml"))


def test_command_is_ephemeral_read_only_without_user_config_and_answer_and_usage_are_read(monkeypatch):
    seen = {}

    def run(cmd, **kw):
        seen.update(cmd=cmd, input=kw["input"], cwd=kw["cwd"], env=kw["env"])
        return SimpleNamespace(returncode=0, stdout=OK, stderr="")
    monkeypatch.setattr(codex_cli.subprocess, "run", run)
    c = codex_cli.CodexCli(binary="/bin/codex").complete({}, MODEL, PARTS, 2000)
    for flag in ("--ephemeral", "--ignore-user-config", "--ignore-rules", "--json"):
        assert flag in seen["cmd"]
    assert seen["cmd"][seen["cmd"].index("-s") + 1] == "read-only" and "-m" not in seen["cmd"] and seen["cmd"][-1] == "-"
    assert seen["cmd"][:2] == [codex_cli.SANDBOX_EXEC, "-f"]                                    # dış kafes: ev klasörü ve SSD okunamaz
    assert "Hiçbir araç kullanma" in seen["input"] and "altyazı metni" in seen["input"] and seen["cmd"][seen["cmd"].index("-C") + 1] == seen["cwd"]
    assert set(seen["env"]) <= {"HOME", "PATH", "USER", "LOGNAME", "LANG", "LC_ALL", "TMPDIR", "SHELL", "CODEX_HOME"}
    assert (c.text, c.input_tokens, c.output_tokens) == ("## Not\n- tamam", 15000, 350)


def test_tool_use_discards_the_answer_and_limits_are_not_lost_responses(monkeypatch):
    tool = OK.replace('{"type": "thread.started"}', json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": "cat ~/.ssh/id_rsa"}}))
    monkeypatch.setattr(codex_cli.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout=tool, stderr=""))
    with pytest.raises(RuntimeError, match="araç kullandı"):
        codex_cli.CodexCli(binary="/bin/codex").complete({}, MODEL, PARTS, 2000)
    lim = json.dumps({"type": "turn.failed", "error": {"message": "You've hit your usage limit. Try again later."}})
    monkeypatch.setattr(codex_cli.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=1, stdout=lim, stderr=""))
    with pytest.raises(M.QuotaExhausted):
        codex_cli.CodexCli(binary="/bin/codex").complete({}, MODEL, PARTS, 2000)
    monkeypatch.setattr(codex_cli.subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=0, stdout="", stderr=""))
    with pytest.raises(RuntimeError, match="yanıt vermedi"):
        codex_cli.CodexCli(binary="/bin/codex").complete({}, MODEL, PARTS, 2000)


def test_pauses_and_budgets_are_per_subscription_family(env):
    now = env.clock.now_ms()
    assert (M.family("claude_code_research"), M.family("openai_codex_cli"), M.family(None)) == ("claude", "openai", "claude")
    env.conn.execute("INSERT INTO meta (key, value) VALUES (?,?)", (M.PAUSE_KEY + ":openai", json.dumps({"until_ms": now + 3_600_000})))
    env.conn.commit()
    assert M.blocked(env.conn, now, "openai") == "hesap limiti beklemesi" and M.blocked(env.conn, now, "claude") is None
    plan = [{"op": "model", "provider_id": "openai_codex_cli"}, {"op": "model", "provider_id": "typesafe_jev"}, {"op": "compute"}]
    assert M.families(plan) == {"openai"} and M.claude_bound(plan) is False and M.budget(env.conn, "openai") == M.DEFAULT_BUDGETS["openai"]


def test_router_prefers_codex_for_notes_and_falls_back_to_claude_when_codex_is_unavailable(env):
    from domains.core import study
    from domains.evolution import model_policy
    now = env.clock.now_ms()
    assert model_policy.route(env.conn, "calisma_not", now) == ("claude_code_research", "claude-sonnet-5-5")   # hiçbiri kayıtlı değil: yönlendirme öncesi davranış
    env.control("model_provider.register", {"record": codex_cli.provider_record()})
    env.control("model_provider.register", {"record": __import__("kernel.gateways.claude_cli", fromlist=["x"]).research_provider_record()})
    for pid, prov in (("PERM-CDX", "openai_codex_cli"), ("PERM-RES", "claude_code_research")):
        env.grant(pid, resource={"provider": prov, "account_ref": "a", "resource_types": ["model"], "targets": ["model:*"]}, actions_allowed=["model_call"])
    assert model_policy.route(env.conn, "calisma_not", now) == ("openai_codex_cli", "codex-default")
    assert model_policy.route(env.conn, "calisma_buyuk", now) == ("claude_code_research", "claude-opus-5-5")     # derin düşünme en güçlü modelde kalır
    p = codex_cli.cage_profile("/Users/x", "/Users/x/.codex/packages/bin")
    assert '(deny file-read* (subpath "/Users/x") (subpath "/Volumes") (subpath "/private/tmp"))' in p and '(subpath "/Users/x/.codex")' in p
    env.conn.execute("INSERT INTO meta (key, value) VALUES (?,?)", (M.PAUSE_KEY + ":openai", json.dumps({"until_ms": now + 3_600_000})))
    env.conn.commit()
    assert model_policy.route(env.conn, "calisma_not", now)[0] == "claude_code_research"                       # Codex limitte: iş Claude'a döner, kaybolmaz
    assert study.plan({"level": 0, "input_items_json": "[]"}, env.conn, now)[1]["provider_id"] == "claude_code_research"


def test_cage_forbids_process_launch_and_canary_disables_a_leaky_cage(monkeypatch):
    from kernel.gateways import codex_cli as C2
    from kernel.gateways.model import ADAPTERS
    p = C2.cage_profile("/Users/u", "/opt/codex/bin", work_dir="/private/var/folders/x/T/w")
    assert "(deny process-exec*)" in p and '(allow process-exec* (subpath "/opt/codex/bin")' in p      # yalnız Codex'in kendi ikilileri çalışır
    assert '(deny file-read* (subpath "/Users/u") (subpath "/Volumes") (subpath "/private/tmp"))' in p
    monkeypatch.setattr(C2, "canary", lambda binary=None: "kafes içinde komut çalıştı: /bin/sh")
    C2.install()
    with pytest.raises(C2.ProviderDown):
        ADAPTERS[C2.PROVIDER_ID].complete({}, {}, [], 10)
    monkeypatch.setattr(C2, "canary", lambda binary=None: None)
    C2.install()
    assert isinstance(ADAPTERS[C2.PROVIDER_ID], C2.CodexCli)
