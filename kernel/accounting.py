"""Model tüketim muhasebesi (MBS-012 §5, ADR-146). Salt-okuma. Üç ayrı ölçü karıştırılmaz:
  1. pay muhasebesi — MENTIS'in saydığı girdi (`model_calls.input_tokens`; Claude'da yeni + önbellek yazma + önbellek okuma toplamı) → günlük pay;
  2. liste fiyatı eşdeğeri — sağlayıcının bildirdiği API eşdeğeri USD (abonelikte ödenen para DEĞİL);
  3. kayıtlı gerçek gider — bütçeden düşülen CHF (`actual_cost_rappen`).
Ana model ile arka plan (ikincil) modeller ayrı tutulur: Claude CLI WebFetch sayfa özetlerini ikincil modelde (ör. Haiku) işler; bu tüketim
pay muhasebesine girmez ama modelUsage'da görünür. Ölçülmeyen değer None'dır, sıfır sayılmaz (kullanıcı kuralı: "ölçülemeyen tüketimi sıfır kabul etme").
Abonelik kotasının bu bileşenleri nasıl saydığı belgelenmemiştir [DOĞRULANACAK]."""
from __future__ import annotations

import json
import sqlite3


def _primary(models: dict, provider: str) -> str | None:
    """Ana model: en çok çıktı üreten model kaydı (ikincil modeller özet üretir, ana yanıtı değil)."""
    if not models:
        return None
    return max(models, key=lambda m: (models[m].get("outputTokens") or 0, models[m].get("inputTokens") or 0))


def _add(d: dict, k: str, v) -> None:
    if v is None:
        return
    d[k] = (d.get(k) or 0) + v


def breakdown(conn: sqlite3.Connection, since_ms: int) -> dict:
    rows = conn.execute(
        "SELECT m.call_id, m.task_id, m.provider_id, m.input_tokens, m.output_tokens, m.actual_cost_rappen, "
        "(SELECT detail_json FROM audit_log WHERE kind='model.call' AND subject=m.call_id ORDER BY seq DESC LIMIT 1) d "
        "FROM model_calls m WHERE m.state='SUCCEEDED' AND COALESCE(m.dispatched_ms, m.created_ms)>?", (since_ms,)).fetchall()
    agg: dict[tuple, dict] = {}
    for _cid, tid, prov, inp, out, real, d in rows:
        k = ("-".join((tid or "?").split("-")[:2]), prov)
        g = agg.setdefault(k, {"cagri": 0, "sayilan_girdi": 0, "cikti": 0, "dokumlu": 0, "olculmeyen": 0,
                               "ana": {}, "ikincil": {}, "liste_usd": None, "gercek_chf": None, "gercek_kayitsiz": 0})
        g["cagri"] += 1
        g["sayilan_girdi"] += inp or 0
        g["cikti"] += out or 0
        if real is None:
            g["gercek_kayitsiz"] += 1
        else:
            _add(g, "gercek_chf", real / 100)
        try:
            u = (json.loads(d or "{}").get("usage") or {})
        except (ValueError, TypeError):
            u = {}
        if not u:
            g["olculmeyen"] += 1                                         # döküm yok: ana/ikincil/önbellek bilinmiyor (sıfır değil)
            continue
        g["dokumlu"] += 1
        a = g["ana"]
        for src, dst in (("fresh_in", "yeni"), ("cache_read", "onbellek_okuma"), ("cache_write", "onbellek_yazma"), ("out", "cikti"), ("reasoning_out", "akil_yurutme")):
            _add(a, dst, u.get(src))
        _add(g, "liste_usd", float(u["api_cost_usd"]) if u.get("api_cost_usd") is not None else None)
        models = u.get("models") or {}
        main = _primary(models, prov)
        for m, v in models.items():
            if m == main or not isinstance(v, dict):
                continue
            s = g["ikincil"].setdefault(m, {})
            for src, dst in (("inputTokens", "girdi"), ("cacheReadInputTokens", "onbellek_okuma"), ("cacheCreationInputTokens", "onbellek_yazma"),
                             ("outputTokens", "cikti"), ("costUSD", "liste_usd")):
                _add(s, dst, v.get(src))
    total_counted = sum(g["sayilan_girdi"] for g in agg.values())
    out_rows = []
    for k, g in sorted(agg.items(), key=lambda kv: -kv[1]["sayilan_girdi"]):
        sec_in = sum((s.get("girdi") or 0) + (s.get("onbellek_okuma") or 0) + (s.get("onbellek_yazma") or 0) for s in g["ikincil"].values())
        g["ikincil_toplam_girdi"] = sec_in if g["dokumlu"] else None
        g["ikincil_sayilana_orani"] = round(sec_in / g["sayilan_girdi"], 2) if g["dokumlu"] and g["sayilan_girdi"] else None
        if g["liste_usd"] is not None:
            g["liste_usd"] = round(g["liste_usd"], 4)
        out_rows.append({"tur_saglayici": f"{k[0]} · {k[1]}", "pay_%": round(100 * g["sayilan_girdi"] / total_counted, 1) if total_counted else None, **g})
    return {"satirlar": out_rows, "toplam": {
        "sayilan_girdi": total_counted,
        "ikincil_girdi": sum(r["ikincil_toplam_girdi"] or 0 for r in out_rows) if any(r["dokumlu"] for r in out_rows) else None,
        "olculmeyen_cagri": sum(r["olculmeyen"] for r in out_rows),
        "liste_usd": round(sum(r["liste_usd"] for r in out_rows if r["liste_usd"] is not None), 4) if any(r["liste_usd"] is not None for r in out_rows) else None,
        "gercek_chf": round(sum(r["gercek_chf"] for r in out_rows if r["gercek_chf"] is not None), 2) if any(r["gercek_chf"] is not None for r in out_rows) else None}}
