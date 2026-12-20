"""Kota ölçümü (ADR-137): Claude ve Codex kullanımının dökümü ayrı saklanır; toplam ile önbellek okuması karıştırılmaz."""
from kernel.gateways import claude_cli


def test_usage_breakdown_separates_fresh_cache_and_secondary_models():
    out = {"usage": {"input_tokens": 4, "cache_creation_input_tokens": 3548, "cache_read_input_tokens": 2009, "output_tokens": 380}, "num_turns": 2, "total_cost_usd": 0.03,
           "modelUsage": {"claude-sonnet-5-5": {"inputTokens": 4, "outputTokens": 380, "cacheReadInputTokens": 2009, "cacheCreationInputTokens": 3548, "costUSD": 0.018},
                          "claude-haiku-5-5": {"inputTokens": 15538, "outputTokens": 1246, "costUSD": 0.012}}}
    b = claude_cli.usage_breakdown(out)
    assert (b["fresh_in"], b["cache_write"], b["cache_read"], b["out"], b["turns"]) == (4, 3548, 2009, 380, 2)
    assert b["models"]["claude-haiku-5-5"]["inputTokens"] == 15538                  # WebFetch özetleri ikincil modelde: ayrıca görünür
