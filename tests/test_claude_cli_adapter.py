"""ADR-060 — Claude Code başsız kip bağdaştırıcısı (sahte `claude` ikilisiyle; gerçek çağrı ayrıca elle doğrulandı)."""
import json
import stat

import pytest

from kernel import contracts as C
from kernel.gateways import claude_cli
from kernel.gateways import model as M


def fake_bin(tmp_path, body):
    p = tmp_path / "claude"
    p.write_text("#!/bin/sh\n" + body)
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return str(p)


PARTS = [{"role": "system", "trusted": True, "text": "POLITIKA"}, {"role": "instruction", "trusted": True, "text": "Özetle."},
         {"role": "data", "trusted": False, "item_id": "CNT-1", "text": "<<<GUVENILMEYEN_VERI id=CNT-1 sha256=x>>>\nBELGE\nGUVENILMEYEN_VERI_SONU>>>"}]


def test_provider_record_is_valid_and_conservative():
    rec = claude_cli.provider_record()
    C.validate("model_provider", rec)
    assert rec["allowed_data_classes"] == ["PUBLIC", "INTERNAL", "CONFIDENTIAL"] and "RESTRICTED" not in rec["allowed_data_classes"] and rec["models"][0]["model_id"] == "claude-opus-5-5"
    assert all(isinstance(m["input_chf_per_million_tokens"], float) for m in rec["models"])


def test_call_is_toolless_and_keeps_untrusted_data_out_of_the_system_prompt(tmp_path):
    log = tmp_path / "args.json"
    binary = fake_bin(tmp_path, f'''python3 - "$@" <<'PY'
import json, sys, os
json.dump({{"argv": sys.argv[1:], "stdin": sys.stdin.read() if False else None, "cwd": os.getcwd(), "env": sorted(os.environ)}}, open({str(log)!r}, "w"))
PY
cat > {tmp_path}/stdin.txt
echo '{{"result": "Kısa özet.", "usage": {{"input_tokens": 3, "cache_creation_input_tokens": 600, "output_tokens": 9}}, "is_error": false}}'
''')
    out = claude_cli.ClaudeCli(binary).complete({}, {"model_id": "claude-opus-5-5"}, PARTS, 128)
    assert (out.text, out.input_tokens, out.output_tokens) == ("Kısa özet.", 603, 9)
    rec = json.loads(log.read_text())
    a = rec["argv"]
    assert a[a.index("--tools") + 1] == "" and "--strict-mcp-config" in a and "--no-session-persistence" in a          # araçsız, MCP'siz, kayıtsız
    assert a[a.index("--setting-sources") + 1] == "" and a[a.index("--model") + 1] == "claude-opus-5-5"
    system = a[a.index("--system-prompt") + 1]
    assert "POLITIKA" in system and "Özetle." in system and "BELGE" not in system                                      # dış içerik sistem isteminde yok
    assert "BELGE" in (tmp_path / "stdin.txt").read_text() and "GUVENILMEYEN_VERI" in (tmp_path / "stdin.txt").read_text()
    assert not any(k.startswith(("MENTIS_", "CLAUDECODE", "ANTHROPIC_")) for k in rec["env"])                          # ortam sızdırılmaz
    assert "mentis" not in rec["cwd"].lower()                                                                          # boş geçici dizin


def test_failures_map_to_down_or_lost(tmp_path):
    with pytest.raises(M.ProviderDown):
        claude_cli.ClaudeCli(str(tmp_path / "yok")).complete({}, {"model_id": "m"}, PARTS, 16)        # gönderilmedi: maliyet yok
    for body in ("echo 'json değil'; exit 1", "echo '{\"is_error\": true, \"result\": \"limit\"}'", "echo '{\"usage\": {}}'"):
        with pytest.raises(RuntimeError):                                                              # gönderilmiş olabilir: sonuç bilinmiyor
            claude_cli.ClaudeCli(fake_bin(tmp_path, "cat >/dev/null\n" + body)).complete({}, {"model_id": "m"}, PARTS, 16)


def test_through_gateway_with_real_record_and_cost_booking(env, tmp_path):
    binary = fake_bin(tmp_path, '''cat >/dev/null
echo '{"result": "Özet: belge kısa.", "usage": {"input_tokens": 1200, "output_tokens": 300}, "is_error": false}'
''')
    M.ADAPTERS[claude_cli.PROVIDER_ID] = claude_cli.ClaudeCli(binary)
    env.control("model_provider.register", {"record": claude_cli.provider_record()})
    env.grant("PERM-CLAUDE", resource={"provider": claude_cli.PROVIDER_ID, "account_ref": "claude_code_local", "resource_types": ["model"], "targets": ["model:*"]},
              actions_allowed=["model_call"])
    env.pulse.lease_ttl_ms = 10 ** 9
    tid, tok = env.running_task()
    v = env.ask(tid, tok, env.item("Bir belge. " * 50, "INTERNAL"), max_output_tokens=512)
    assert v["state"] == "WAITING_APPROVAL" and v["model"] == "claude-opus-5-5" and v["est_cost_rappen"] >= 1          # katı kip: ücretli çağrı onay ister
    env.model.approve(v["call_id"], env.signer.sign(env.model.approval_template(v["call_id"], env.signer.device_id)))
    tok = env.reclaim(tid)
    out = env.model.execute(v["call_id"], worker_id="w1", token=tok)
    assert out["state"] == "SUCCEEDED" and out["actual_cost_rappen"] == 2          # 1200×4 + 300×20 = 10.800 → 1,08 rappen → yukarı: 2
    assert env.model.budget.status()["spent_rappen"] == 2
    r = env.ask(tid, tok, env.item("özel arşiv parçası", "RESTRICTED"), key="r")                                      # sınıf sınırı: RESTRICTED hiçbir zaman
    assert r["state"] == "DENIED" and "hiçbir model sağlayıcısına gitmez" in r["reason"]
    tid2, tok2 = env.running_task(worker="w2")
    c = env.ask(tid2, tok2, env.item("gizli sözleşme", "CONFIDENTIAL"), key="c", worker="w2")                         # ADR-063: adı sözleşmede yazılı olduğu için
    assert c["state"] == "WAITING_APPROVAL" and c["data_class"] == "CONFIDENTIAL" and c["provider_id"] == claude_cli.PROVIDER_ID


@pytest.fixture
def temiz_abonelik():
    claude_cli.ClaudeCli.api_billing_seen = None
    yield
    claude_cli.ClaudeCli.api_billing_seen = None


def test_api_key_never_reaches_the_cli_and_bare_is_never_passed(tmp_path, monkeypatch, temiz_abonelik):
    """MBS-012: ebeveyn ortamında API anahtarı olsa da alt sürece geçmez; --bare (abonelik oturumunu atlar) hiç verilmez."""
    log = tmp_path / "env.json"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-degil-gercek")
    monkeypatch.setenv("CLAUDE_CODE_USE_BEDROCK", "1")
    binary = fake_bin(tmp_path, f'''python3 - "$@" <<'PY'
import json, sys, os
json.dump({{"argv": sys.argv[1:], "env": sorted(os.environ)}}, open({str(log)!r}, "w"))
PY
cat >/dev/null
echo '{{"result": "ok", "usage": {{"input_tokens": 1, "output_tokens": 1}}, "is_error": false}}'
''')
    claude_cli.ClaudeCli(binary).complete({}, {"model_id": "m"}, PARTS, 16)
    rec = json.loads(log.read_text())
    assert not set(claude_cli.AUTH_ENV) & set(rec["env"]) and "--bare" not in rec["argv"]


def test_non_subscription_auth_source_is_refused_and_stops_further_calls(tmp_path, temiz_abonelik):
    calls = tmp_path / "n"
    binary = fake_bin(tmp_path, f'''cat >/dev/null; echo x >> {calls}
echo '{{"result": "ok", "apiKeySource": "ANTHROPIC_API_KEY", "usage": {{"input_tokens": 1, "output_tokens": 1}}, "is_error": false}}'
''')
    with pytest.raises(claude_cli.NotSubscription):
        claude_cli.ClaudeCli(binary).complete({}, {"model_id": "m"}, PARTS, 16)
    with pytest.raises(M.ProviderDown):                                  # aynı süreçte yeni çağrı gönderilmez
        claude_cli.ClaudeCli(binary).complete({}, {"model_id": "m"}, PARTS, 16)
    assert calls.read_text().count("x") == 1


def test_subscription_auth_source_is_accepted(tmp_path, temiz_abonelik):
    binary = fake_bin(tmp_path, "cat >/dev/null\necho '{\"result\": \"ok\", \"apiKeySource\": \"none\", \"usage\": {\"input_tokens\": 1, \"output_tokens\": 1}, \"is_error\": false}'")
    assert claude_cli.ClaudeCli(binary).complete({}, {"model_id": "m"}, PARTS, 16).text == "ok"


@pytest.mark.parametrize("body", ["echo '{\"is_error\": true, \"result\": \"Invalid API key · Please run /login\"}'; exit 1",
                                  "echo 'Not logged in · Please run /login' >&2; exit 1"])
def test_missing_login_fails_closed_as_not_sent(tmp_path, body, temiz_abonelik):
    """--bare varsayılan olursa anahtarsız çağrı kimlik hatasıyla düşer: faturalanmamış (ProviderDown), bilinmeyen sonuç değil."""
    with pytest.raises(M.ProviderDown, match="abonelik oturumu yok"):
        claude_cli.ClaudeCli(fake_bin(tmp_path, "cat >/dev/null\n" + body)).complete({}, {"model_id": "m"}, PARTS, 16)
