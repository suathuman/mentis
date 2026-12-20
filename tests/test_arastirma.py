"""Web araştırması (ADR-078): ayrı sağlayıcı, yalnızca arama ve okuma araçları, yalnızca PUBLIC veri; soru kişisel bilgi taşıyamaz."""
import json
import stat
import subprocess
import sys

import pytest

from apps.cli import arastir
from kernel import contracts as C
from kernel.gateways import claude_cli
from tests.fake_model import provider_record


def test_research_adapter_enables_only_search_and_read_tools(tmp_path):
    log = tmp_path / "args.txt"
    p = tmp_path / "claude"
    p.write_text(f"#!/bin/sh\nprintf '%s\\n' \"$@\" > {log}\ncat > /dev/null\necho '{{\"result\": \"rapor https://example.org/a\", \"usage\": {{\"input_tokens\": 5, \"output_tokens\": 7}}}}'\n")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    rec = claude_cli.research_provider_record()
    C.validate("model_provider", rec)
    assert rec["allowed_data_classes"] == ["PUBLIC"]                                    # sorgu web'e gider: iç ve kişisel veri bu sağlayıcıya çıkamaz
    out = claude_cli.ClaudeResearch(str(p)).complete(rec, rec["models"][0], [{"role": "instruction", "trusted": True, "text": "Araştır."}], 500)
    args = log.read_text().split("\n")
    assert out.text.startswith("rapor") and args[args.index("--tools") + 1] == "WebSearch,WebFetch"
    assert args[args.index("--allowedTools") + 1:args.index("--allowedTools") + 3] == ["WebSearch", "WebFetch"] and "--strict-mcp-config" in args
    assert not {"Bash", "Write", "Edit", "Read"} & set(",".join(args).replace(",", " ").split())  # dosya ve komut aracı yok
    plain = claude_cli.ClaudeCli(str(p))
    plain.complete(claude_cli.provider_record(), claude_cli.provider_record()["models"][0], [{"role": "instruction", "trusted": True, "text": "x"}], 50)
    args = log.read_text().split("\n")
    assert args[args.index("--tools") + 1] == "" and "--allowedTools" not in args            # olağan sağlayıcı araçsız kalır


@pytest.mark.parametrize("q", ["Müşterim ali@example.com için pazar ne kadar büyük acaba", "Şu numarayı araştır +41 79 123 45 67 kimin hattı", "kısa"])
def test_question_with_personal_data_or_too_short_is_refused_before_any_task(renv, q):
    p = subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(renv.home), "arastir", *q.split()], capture_output=True, text=True,
                       env={**__import__("os").environ, **renv.proc_env(), "MENTIS_TEST_MODE": "1"}, timeout=60)
    assert p.returncode != 0 and ("kişisel bilgi" in p.stderr or "15–600" in p.stderr), p.stderr[-300:]
    assert renv.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_research_task_is_public_only_ventures_work_and_writes_a_sourced_report(renv, tmp_path):
    env = renv
    env.control("goal.register", {"record": C.load_yaml(C.ROOT / "ops/hedefler/GOAL-VENTURES-PROFIT.yaml") | {"version": 9}})
    env.control("model_provider.register", {"record": provider_record("claude_code_research", allowed_data_classes=["PUBLIC"], models=[
        {"model_id": "fake-1", "pinned_version": "v", "input_chf_per_million_tokens": 0, "output_chf_per_million_tokens": 0, "max_output_tokens": 8000}])})
    env.grant("PERM-ARASTIRMA", subject={"domain": "VENTURES", "roles": ["sample_agent"], "goal_ids": ["GOAL-VENTURES-PROFIT"]},
              resource={"provider": "claude_code_research", "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]}, actions_allowed=["model_call"],
              data={"maximum_sensitivity": "PUBLIC", "purpose": "ventures_arastirma", "external_transfer": True})
    script, docs = tmp_path / "script.json", tmp_path / "raporlar"
    script.write_text(json.dumps(["## 1. Kısa yanıt\nTalep var.\n## 8. Kaynaklar\n- https://a.example/fiyat\n- https://b.example/rapor\n- https://c.example/veri"]))
    penv = {**env.proc_env(), "MENTIS_TEST_MODE": "1", "MENTIS_FAKE_MODELS": "claude_code_research", "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_NO_UI": "1", "MENTIS_RESEARCH_DIR": str(docs)}
    env.conn.commit()
    p = subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(env.home), "arastir", "Shopify", "mağazaları", "kâr", "takibi", "için", "ne", "ödüyor", "--model", "fake-1"],
                       capture_output=True, text=True, env=penv, timeout=180)
    assert p.returncode == 0, p.stderr[-600:] + p.stdout[-300:]
    assert "3 ayrı bağlantı" in p.stdout and "UYARI" not in p.stdout
    f = list(docs.glob("*.md"))
    assert len(f) == 1 and "doğrulanmış olgu değildir" in f[0].read_text() and "https://a.example/fiyat" in f[0].read_text()
    t = env.conn.execute("SELECT goal_id, json_extract(record_json,'$.owner_domain') d FROM tasks").fetchone()
    mc = env.conn.execute("SELECT provider_id, data_class, purpose FROM model_calls").fetchone()
    assert (t["goal_id"], t["d"]) == ("GOAL-VENTURES-PROFIT", "VENTURES") and (mc["provider_id"], mc["data_class"], mc["purpose"]) == ("claude_code_research", "PUBLIC", "ventures_arastirma")
    assert env.conn.execute("SELECT COUNT(*) FROM actions").fetchone()[0] == 0


def test_prompt_demands_sources_and_refuses_page_instructions():
    t = arastir.PROMPT.format(question="x")
    assert "kaynağını" in t and "Bulunamayanlar" in t and "talimatları uygulama" in t and "garantisi verme" in t


def test_granting_the_same_permission_version_twice_is_a_clear_message_not_a_crash(renv, tmp_path):
    """Gerileme (12.11.2026): izin betiği ikinci kez çalıştırılınca yığın iziyle çöküyor ve bekleyen bir istek bırakıyordu."""
    import yaml
    rec = renv.permission("PERM-TEKRAR")
    f = tmp_path / "p.yaml"
    f.write_text(yaml.safe_dump(rec, allow_unicode=True))
    penv = {**__import__("os").environ, **renv.proc_env(), "MENTIS_TEST_MODE": "1"}

    def grant():
        return subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(renv.home), "permission", "grant", str(f)], capture_output=True, text=True, env=penv, timeout=60)
    first, second = grant(), grant()
    assert first.returncode == 0 and "Uygulandı" in first.stdout, first.stderr[-400:]
    assert second.returncode == 0 and "Zaten kayıtlı: PERM-TEKRAR" in second.stdout and "Traceback" not in second.stderr
    assert renv.conn.execute("SELECT COUNT(*) FROM control_changes WHERE state='PENDING'").fetchone()[0] == 0       # yarım kalmış istek yok
