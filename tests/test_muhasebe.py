"""ADR-146: model tüketim muhasebesi — pay muhasebesi, liste fiyatı eşdeğeri ve kayıtlı gerçek gider ayrı; ana ve arka plan (Haiku) modeli ayrı;
ölçülmeyen değer None (sıfır değil)."""
import json

from kernel import accounting
from kernel.guardian import audit


def _call(env, cid, *, inp, out, usage=None, real=None, provider="claude_code_research", task=None):
    env.conn.execute("PRAGMA foreign_keys=OFF")                         # yalnız muhasebe sorgusu sınanır; görev/sağlayıcı kaydı gerekmez
    cols = {r[1]: r for r in env.conn.execute("PRAGMA table_info(model_calls)").fetchall()}
    row = {"call_id": cid, "task_id": task or "TASK-ARASTIRMA-X", "provider_id": provider, "state": "SUCCEEDED", "input_tokens": inp, "output_tokens": out,
           "actual_cost_rappen": real, "created_ms": env.clock.now_ms(), "dispatched_ms": env.clock.now_ms()}
    for name, r in cols.items():                                      # şemanın diğer zorunlu alanları için yer tutucu
        if name not in row and r[3] and r[4] is None:
            row[name] = 0 if "INT" in (r[2] or "").upper() else "x"
    env.conn.execute(f"INSERT INTO model_calls ({','.join(row)}) VALUES ({','.join('?' * len(row))})", list(row.values()))
    if usage is not None:
        audit.append(env.conn, env.clock, actor="gateway:model", kind="model.call", subject=cid, decision="RECORDED", reason="test", detail={"usage": usage})
    env.conn.commit()


def test_primary_and_background_models_and_costs_are_separated(env):
    usage = {"fresh_in": 100, "cache_read": 5000, "cache_write": 900, "out": 700, "turns": 9, "api_cost_usd": 0.42,
             "models": {"claude-opus-x": {"inputTokens": 1000, "outputTokens": 700, "cacheReadInputTokens": 5000, "costUSD": 0.30},
                        "claude-haiku-x": {"inputTokens": 12000, "outputTokens": 300, "cacheReadInputTokens": 3000, "costUSD": 0.12}}}
    _call(env, "MC-1", inp=6000, out=700, usage=usage, real=None)
    b = accounting.breakdown(env.conn, 0)
    r = b["satirlar"][0]
    assert r["sayilan_girdi"] == 6000 and r["ana"]["onbellek_okuma"] == 5000 and r["ana"]["yeni"] == 100
    assert list(r["ikincil"]) == ["claude-haiku-x"] and r["ikincil_toplam_girdi"] == 15000      # ana model ikincil sayılmaz
    assert r["ikincil_sayilana_orani"] == 2.5
    assert r["liste_usd"] == 0.42 and r["gercek_chf"] is None and r["gercek_kayitsiz"] == 1        # liste fiyatı ödenen para değildir


def test_unmeasured_is_none_not_zero(env):
    _call(env, "MC-2", inp=500, out=50, usage=None, real=7)
    b = accounting.breakdown(env.conn, 0)
    t = b["toplam"]
    assert t["olculmeyen_cagri"] == 1 and t["ikincil_girdi"] is None and t["liste_usd"] is None
    assert t["gercek_chf"] == 0.07
    assert json.dumps(b)                                                   # rapor JSON'a dökülebilir
