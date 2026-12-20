"""Model politikası (ADR-089): iş türüne göre model seçimi tek dosyadan okunur (`ops/bilgi/model-politikasi.yaml`).

Kalite önce gelir: denetleyen testi olmayan düşünme işleri en güçlü modelle; test ya da ayrı doğruluk denetimi olan işler daha ucuz
modelle başlar. Politika bir veridir, kod değil: öz değişim hattının izinli kapsamındadır ve ölçüme göre değiştirilebilir.
"""
from __future__ import annotations

from kernel import contracts as C

FILE = C.ROOT / "ops" / "bilgi" / "model-politikasi.yaml"
KNOWN = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5")
DEFAULTS = {"dusunme": "claude-opus-5-5", "arastirma": "claude-sonnet-5-5", "derin_arastirma": "claude-opus-5-5", "dogruluk": "claude-sonnet-5-5", "calisma_ara": "claude-sonnet-5-5"}


def load() -> dict:
    d = C.load_yaml(FILE)
    kinds = d.get("kinds")
    if d.get("schema") != "model-politikasi/1" or not isinstance(kinds, dict):
        raise ValueError("model politikası okunamadı")
    for k, v in kinds.items():
        models = [v["model"]] if "model" in v else v.get("ladder") or []
        if not models or any(m not in KNOWN for m in models) or len(str(v.get("why", ""))) < 10:
            raise ValueError(f"model politikası kaydı hatalı: {k}")
    return d


def choose(kind: str) -> str:
    """İş türü için model. Dosya okunamazsa güvenli varsayılana düşer (iş durmaz); bilinmeyen tür en güçlü modeli alır."""
    try:
        v = load()["kinds"].get(kind)
        if v and "model" in v:
            return v["model"]
    except Exception:  # noqa: S110 — politika dosyası bozuksa varsayılan kullanılır; bozukluk testte yakalanır
        pass
    return DEFAULTS.get(kind, "claude-opus-5-5")


# ---------------------------------------------------------------- gerçek başarı tablosu (plan 13.11.2026 adım 10, ilk parça; ADR-114)
KIND_OF = (("TASK-CALISMA-", "çalışma notu ve sentez"), ("TASK-OGRENME-", "web araştırması"), ("TASK-DOGRULUK-", "doğruluk denetimi"), ("TASK-OLCUM", "ölçüm araştırması"),
           ("TASK-GIRISIM-", "girişim değerlendirmesi"), ("TASK-OZ-", "öz değerlendirme"), ("TASK-YAP-", "emir"), ("TASK-BECERI-", "beceri taslağı"), ("TASK-UYGULA-", "rapor sonrası"),
           ("TASK-ELEME", "fırsat eleme"), ("TASK-CAKISMA-", "çakışma denetimi"), ("TASK-ONELEME-", "video ön elemesi"), ("TASK-STRATEJI-", "strateji"), ("TASK-KUR-", "araç yazma"), ("TASK-KASIF-", "keşif"), ("TASK-HAZIRLIK-", "iç hazırlık paketi"), ("TASK-TALEPKART-", "talep hattı"))


def performance(conn, days: int = 7) -> list[dict]:
    """Görev türü × sağlayıcı × model başına gerçek sonuç: kaç çağrı, kaçı başarılı, kaçı sağlayıcıca işlenmedi (limit), ortalama maliyet ve süre.
    Model seçiminin dayanağıdır (kalite eşiğini geçen en ucuz); bugün yalnız gösterilir. 'Başarı' çağrının yanıt vermesidir; çıktının doğruluğu ayrı ölçülür."""
    import time
    since = int(time.time() * 1000) - days * 86_400_000
    agg: dict[tuple, dict] = {}
    for r in conn.execute("SELECT task_id, provider_id, model, state, COALESCE(actual_cost_rappen,0) c, updated_ms - created_ms d, COALESCE(last_reason,'') why FROM model_calls WHERE created_ms>?", (since,)).fetchall():
        kind = next((name for pre, name in KIND_OF if r["task_id"].startswith(pre)), "diğer")
        a = agg.setdefault((kind, r["provider_id"] or "?", r["model"] or "?"), {"calls": 0, "ok": 0, "limit": 0, "cost": 0, "ms": 0})
        a["calls"] += 1
        if r["state"] == "SUCCEEDED":
            a["ok"], a["cost"], a["ms"] = a["ok"] + 1, a["cost"] + r["c"], a["ms"] + max(0, r["d"] or 0)
        elif "limit" in r["why"]:
            a["limit"] += 1
    return [{"kind": k[0], "provider": k[1], "model": k[2], "calls": v["calls"], "ok": v["ok"], "not_processed": v["limit"],
             "success_pct": round(100 * v["ok"] / max(1, v["calls"] - v["limit"])), "avg_rappen": round(v["cost"] / v["ok"], 2) if v["ok"] else None,
             "avg_seconds": round(v["ms"] / v["ok"] / 1000) if v["ok"] else None} for k, v in sorted(agg.items(), key=lambda kv: (kv[0][0], -kv[1]["calls"]))]


# ---------------------------------------------------------------- abonelikler arası yönlendirme (ADR-117)
# İş türü başına tercih sırası: (sağlayıcı, model). İlk KULLANILABİLİR olan seçilir: kayıtlı ve etkin, izni var, limit beklemesinde değil, günlük payı dolmamış.
# Kalite kuralı: derin düşünme ve karar işleri en güçlü Claude modelinde kalır; derleme ve yazma işleri önce Codex'e gider (kullanıcının ayrı aboneliği,
# ek ücret yok). Web araştırması (arama ve sayfa okuma araçları gerekir) yalnız Claude'dadır: Codex araçsız çalıştırılır.
ROUTES = {
    "calisma_not": (("openai_codex_cli", "codex-default"), ("claude_code_research", "claude-sonnet-5-5")),
    "calisma_ara": (("openai_codex_cli", "codex-default"), ("claude_code_research", "claude-sonnet-5-5")),
    "calisma_buyuk": (("claude_code_research", "claude-opus-5-5"), ("openai_codex_cli", "codex-default")),   # kullanıcı kararı (13.11.2026): Claude limitteyse yarım iş Codex'le biter
    "rapor_sonrasi": (("claude_code_research", "claude-opus-5-5"), ("openai_codex_cli", "codex-default")),
    "beceri": (("claude_code_research", "claude-sonnet-5-5"), ("openai_codex_cli", "codex-default")),       # Codex'te web yok: güncellik 'doğrulanamadı' kalır
}


def available(conn, provider_id: str, now_ms: int) -> bool:
    import json as _json

    from kernel.gateways import model as _m
    from kernel.guardian import registry
    r = conn.execute("SELECT record_json FROM model_providers WHERE provider_id=?", (provider_id,)).fetchone()
    if r is None or _json.loads(r["record_json"]).get("status") != "ACTIVE":
        return False
    if not any((p.get("resource") or {}).get("provider") == provider_id for p in registry.active_permissions(conn)):
        return False
    return _m.blocked(conn, now_ms, _m.family(provider_id)) is None


def route(conn, kind: str, now_ms: int) -> tuple[str, str]:
    """İş türü için (sağlayıcı, model). Hiçbiri şu an kullanılabilir değilse kayıtlı olan ilk tercih (iş sırada bekler, düşmez); hiçbiri kayıtlı değilse
    Claude seçeneği (yönlendirmeden önceki davranış)."""
    opts = ROUTES[kind]
    hit = next((o for o in opts if available(conn, o[0], now_ms)), None)
    if hit:
        return hit
    reg = {r[0] for r in conn.execute("SELECT provider_id FROM model_providers").fetchall()}
    return next((o for o in opts if o[0] in reg), next((o for o in opts if o[0].startswith("claude")), opts[0]))
