"""İlk gerçek model bağdaştırıcısı: bu Mac'te kurulu Claude Code'un başsız kipi (`claude -p`) — ADR-060.

Yeni API anahtarı gerektirmez; kullanıcının mevcut Claude Code oturumunu kullanır. Model ARAÇSIZ çağrılır
(`--tools ""`, MCP yok, ayar dosyaları yok, oturum kaydı yok): tek istek, tek yanıt; modelin dosyaya, ağa ya da komuta
erişimi yoktur. Bu bağdaştırıcıyı yalnızca Model Gateway çağırır; veri sınıfı, izin, bütçe ve kayıt orada denetlenir.
"""
from __future__ import annotations

import datetime
import json
import os
import re
import shutil
import subprocess
import tempfile

from kernel.gateways.model import ADAPTERS, Adapter, Completion, ProviderDown, QuotaExhausted

PROVIDER_ID = "claude_code_cli"
TIMEOUT_S = 300
RESEARCH_ID = "claude_code_research"
RESEARCH_TIMEOUT_S = 540
RESEARCH_TOOLS = ("WebSearch", "WebFetch")          # yalnızca okuma: dosya, komut, MCP ve başka araç YOK


def usage_breakdown(out: dict) -> dict:
    """Claude CLI JSON çıktısından ölçüm dökümü (ADR-137). input_tokens alanımız yeni girdi + önbellek yazma + önbellek okuma TOPLAMIDIR;
    burada ayrı ayrı saklanır. WebFetch sayfa özetleri ikincil modelde (ör. Haiku) işlenir; ana 'usage' onları içermez, modelUsage içerir."""
    u = out.get("usage") or {}
    models = {m: {k: x.get(k) for k in ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens", "thinkingTokens", "costUSD")}
              for m, x in (out.get("modelUsage") or {}).items() if isinstance(x, dict)}
    return {"fresh_in": int(u.get("input_tokens", 0)), "cache_write": int(u.get("cache_creation_input_tokens", 0)), "cache_read": int(u.get("cache_read_input_tokens", 0)),
            "out": int(u.get("output_tokens", 0)), "turns": out.get("num_turns"), "api_cost_usd": out.get("total_cost_usd"), "api_ms": out.get("duration_api_ms"), "models": models}


LIMIT = re.compile(r"hit your .{0,40}limit|usage limit|rate limit", re.I)
# Abonelik koruması (MBS-012, ADR-146): MENTIS Claude'u YALNIZ kullanıcının abonelik oturumuyla çağırır; sessizce ücretli API faturalamasına geçmez.
# `claude --bare` OAuth ve anahtar zincirini okumaz, yalnız ANTHROPIC_API_KEY / apiKeyHelper kullanır (yerel `claude --help`, 2.1.327); bu yüzden
# --bare hiçbir zaman verilmez, API kimlik değişkenleri alt sürece hiç geçmez. Bir sürüm --bare'i varsayılan yaparsa anahtarsız çağrı kimlik
# hatasıyla düşer (faturalanmaz) ve "abonelik oturumu yok" diye raporlanır. Çıktı abonelik dışı bir kimlik kaynağı bildirirse çağrı reddedilir ve
# bu süreçte Claude'a yeni çağrı gitmez (kullanıcı denetler).
AUTH_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "ANTHROPIC_BEDROCK_BASE_URL", "ANTHROPIC_VERTEX_BASE_URL",
            "CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY", "CLAUDE_CODE_SIMPLE", "AWS_BEARER_TOKEN_BEDROCK")
NO_LOGIN = re.compile(r"invalid api key|not logged in|please run /login|/login|credit balance is too low|authentication_error|oauth token", re.I)
SUBSCRIPTION_SOURCES = (None, "none", "oauth", "claude.ai", "subscription")


class NotSubscription(RuntimeError):
    """Çağrı abonelik dışı bir kimlikle gitti (gönderildi: sonuç/maliyet kullanıcı tarafından denetlenmeli)."""


def auth_source(out: dict) -> str | None:
    """CLI çıktısının bildirdiği kimlik kaynağı (alan yoksa None). Bilinen adlar: apiKeySource (akış başlangıcı), auth.source."""
    v = out.get("apiKeySource")
    if v is None and isinstance(out.get("auth"), dict):
        v = out["auth"].get("source")
    return None if v is None else str(v)


def reset_ms(msg: str, now: datetime.datetime | None = None) -> int | None:
    """'resets 7:10pm' gibi bir ifadeden limitin açılacağı anı çıkarır (yerel saat); bulunamazsa None."""
    m = re.search(r"resets\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)", msg, re.I)
    if not m:
        return None
    now = now or datetime.datetime.now()
    h = int(m.group(1)) % 12 + (12 if m.group(3).lower() == "pm" else 0)
    t = now.replace(hour=h, minute=int(m.group(2) or 0), second=0, microsecond=0)
    if t <= now:
        t += datetime.timedelta(days=1)
    return int(t.timestamp() * 1000) + 60_000


def provider_record() -> dict:
    """Sağlayıcı kaydı. Fiyatlar Anthropic liste fiyatlarıdır (USD / milyon belirteç; kaynak: Claude API başvurusu, önbellek
    tarihi 2026-11-03). CHF karşılığı uydurulmadı: USD rakamı CHF olarak yazıldı; CHF'nin USD'den değerli olduğu sürece bu
    maliyeti OLDUĞUNDAN YÜKSEK gösterir (bütçe açısından temkinli). Abonelik kapsamındaki kullanım da liste fiyatından
    bütçeye yazılır; gerçek faturalama biçimi kullanıcının plan bilgisiyle düzeltilir (O-29)."""
    def m(mid, i, o):
        return {"model_id": mid, "pinned_version": mid, "input_chf_per_million_tokens": i, "output_chf_per_million_tokens": o, "max_output_tokens": 4096}
    return {"schema_version": 1, "provider_id": PROVIDER_ID, "version": 1, "name": "Claude Code (başsız kip, yerel kurulum)",
            "endpoint_host": "api.anthropic.com", "account_ref": "claude_code_local", "region": "global",
            "data_processing_terms_ref": "Kullanıcının mevcut Claude Code hesabının koşulları; plan türü doğrulanmadı (O-29)",
            "allowed_data_classes": ["PUBLIC", "INTERNAL", "CONFIDENTIAL"],   # ADR-063; RESTRICTED hiçbir zaman gitmez
            "models": [m("claude-opus-5-5", 4.0, 20.0), m("claude-sonnet-5-5", 2.0, 10.0), m("claude-haiku-5-5", 0.5, 2.5)],
            "priority": 0, "status": "ACTIVE", "last_verified_at": None}


class ClaudeCli(Adapter):
    tool_free = True           # araçsız: dosya, ağ ve komut yok (ADR-117 / --tools "")
    api_billing_seen: str | None = None   # süreç ömrü boyunca: abonelik dışı kimlik görüldüyse yeni çağrı gönderilmez
    def __init__(self, binary: str | None = None):
        self.binary = binary

    timeout_s = TIMEOUT_S

    def _tool_args(self) -> list[str]:
        return ["--tools", ""]

    def _bin(self) -> str | None:
        return self.binary or os.environ.get("MENTIS_CLAUDE_BIN") or shutil.which("claude") or (
            os.path.expanduser("~/.local/bin/claude") if os.path.exists(os.path.expanduser("~/.local/bin/claude")) else None)

    def complete(self, provider: dict, model: dict, parts: list[dict], max_output_tokens: int) -> Completion:
        binary = self._bin()
        if not binary:
            raise ProviderDown("claude komutu bulunamadı")
        if ClaudeCli.api_billing_seen:
            raise ProviderDown(f"abonelik dışı kimlik daha önce görüldü ({ClaudeCli.api_billing_seen}): Claude çağrısı gönderilmedi; kullanıcı denetlemeli")
        system = "\n\n".join(p["text"] for p in parts if p["role"] in ("system", "instruction"))
        system += f"\n\nYanıtın en çok yaklaşık {max_output_tokens} belirteç olsun. Yalnızca yanıtı yaz."
        user = "\n\n".join(p["text"] for p in parts if p["role"] == "data") or "(ek veri yok; talimatı uygula)"
        cmd = [binary, "-p", *self._tool_args(), "--strict-mcp-config", "--no-session-persistence", "--setting-sources", "",
               "--output-format", "json", "--model", model["model_id"], "--system-prompt", system]
        if "--bare" in cmd:                                       # abonelik oturumunu atlar: asla (gönderilmeden reddedilir)
            raise ProviderDown("--bare abonelik oturumunu kullanmaz: çağrı gönderilmedi")
        env = {k: v for k, v in os.environ.items() if k in ("HOME", "PATH", "USER", "LOGNAME", "LANG", "LC_ALL", "TMPDIR", "SHELL")}
        for k in AUTH_ENV:                                        # beyaz liste zaten dışlar; açıkça da silinir (gelecekteki liste değişikliğine karşı)
            env.pop(k, None)
        with tempfile.TemporaryDirectory() as cwd:             # boş çalışma dizini: proje ayarı, CLAUDE.md, kanca yüklenmez
            try:
                r = subprocess.run(cmd, input=user, capture_output=True, text=True, timeout=self.timeout_s, cwd=cwd, env=env)
            except FileNotFoundError as e:
                raise ProviderDown(str(e)) from e
        try:
            out = json.loads(r.stdout)
        except ValueError as e:                                # istek gitmiş olabilir: sonucu bilinmiyor
            if r.returncode != 0 and NO_LOGIN.search(f"{r.stdout}\n{r.stderr}"):
                raise ProviderDown("abonelik oturumu yok ya da kimlik reddedildi (CLI düz metin hata verdi): çağrı faturalanmadı") from e
            raise RuntimeError(f"claude çıktısı çözümlenemedi (çıkış kodu {r.returncode})") from e
        msg = str(out.get("result") or "")
        src = auth_source(out)
        if src is not None and src.lower() not in [x for x in SUBSCRIPTION_SOURCES if x]:
            ClaudeCli.api_billing_seen = src
            raise NotSubscription(f"abonelik dışı kimlik kaynağı ({src}): ücretli API faturalaması olabilir; sonuç kabul edilmedi, yeni Claude çağrısı durduruldu")
        if (r.returncode != 0 or out.get("is_error")) and NO_LOGIN.search(msg):   # anahtarsız --bare ya da oturum yok: istek faturalanmadı
            raise ProviderDown(f"abonelik oturumu yok ya da kimlik reddedildi: {msg[:160]}")
        if (r.returncode != 0 or out.get("is_error")) and LIMIT.search(msg):     # hesap limiti: istek işlenmedi, maliyet yok (12.11.2026: 105 çağrı 'kayıp' sayılıp ücretlendirilmişti)
            raise QuotaExhausted(msg[:200], reset_ms(msg))
        if r.returncode != 0 or out.get("is_error") or "result" not in out:
            raise RuntimeError(f"claude hata döndürdü: {str(out.get('result') or out.get('subtype') or r.returncode)[:200]}")
        u = out.get("usage") or {}
        n_in = int(u.get("input_tokens", 0)) + int(u.get("cache_creation_input_tokens", 0)) + int(u.get("cache_read_input_tokens", 0))
        return Completion(text=str(out["result"]), input_tokens=n_in, output_tokens=int(u.get("output_tokens", 0)), usage=usage_breakdown(out))


def research_provider_record() -> dict:
    """Web araştırma sağlayıcısı (ADR-078): aynı Claude Code kurulumu, yalnızca web arama ve sayfa okuma araçları açık.
    Yalnızca PUBLIC veri alır: sorgu metni arama servisine ve okunan sitelere gider; kişisel ya da iç veri bu yoldan çıkamaz (I-24).
    Fiyat liste fiyatıdır; araştırmada okunan sayfalar girdi belirteci olarak sayılır, bu yüzden gerçek maliyet tahmini aşabilir."""
    def m(mid, i, o):
        return {"model_id": mid, "pinned_version": mid, "input_chf_per_million_tokens": i, "output_chf_per_million_tokens": o, "max_output_tokens": 6000}
    return {"schema_version": 1, "provider_id": RESEARCH_ID, "version": 1, "name": "Claude Code web araştırması (yalnızca arama ve okuma)",
            "endpoint_host": "api.anthropic.com", "account_ref": "claude_code_local", "region": "global",
            "data_processing_terms_ref": "Kullanıcının mevcut Claude Code hesabının koşulları; sorgular arama servisine ve okunan sitelere gider",
            "allowed_data_classes": ["PUBLIC"],
            "models": [m("claude-sonnet-5-5", 2.0, 10.0), m("claude-opus-5-5", 4.0, 20.0)],
            "priority": 5, "status": "ACTIVE", "last_verified_at": None}


class ClaudeResearch(ClaudeCli):
    tool_free = False          # web arama/okuma araçlı
    """Aynı başsız çağrı; tek fark web arama ve sayfa okuma araçlarının açık olması. Okunan her şey güvenilmeyen içeriktir:
    model çıktısı da güvenilmeyen veri olarak saklanır (I-08). Araç listesi sabittir; istekle genişletilemez."""
    timeout_s = RESEARCH_TIMEOUT_S

    def _tool_args(self) -> list[str]:
        return ["--tools", ",".join(RESEARCH_TOOLS), "--allowedTools", *RESEARCH_TOOLS]


def install() -> None:
    ADAPTERS[PROVIDER_ID] = ClaudeCli()
    ADAPTERS[RESEARCH_ID] = ClaudeResearch()
