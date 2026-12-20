"""İkinci yazan model: kullanıcının ChatGPT aboneliğiyle giriş yapılmış Codex CLI'nin başsız kipi (`codex exec`) — ADR-117.

Neden: MENTIS yalnız kullanıcının Claude aboneliğine bağlıydı; 13.11.2026'da haftalık limit doldu ve iş durdu. Codex, kullanıcının ayrı bir aboneliğinin
kotasını kullanır; yeni ücret doğurmaz (API anahtarı DEĞİL, ChatGPT girişi). Yalnızca Model Gateway çağırır; veri sınıfı, izin ve kayıt orada denetlenir.

Güvenlik: Codex bir ajandır (kabuk aracı vardır) ve bu sürümde aracı kapatan belgeli bir bayrak yok. Kendi 'read-only' kum havuzu yazmayı engeller ama
OKUMAYI engellemez: 13.11.2026 denemesinde çalışma klasörü dışındaki bir dosyayı okuyup yanıtına koydu. Bu yüzden Codex bir DIŞ macOS kafesi (sandbox-exec)
içinde çalıştırılır: ev klasörünü, SSD'yi ve /private/tmp'yi okuyamaz (yalnız kendi ~/.codex klasörü ve kurulumu), ev klasörüne yazamaz. Bu kafesin içinde
Codex komut da çalıştıramaz (denemede her komut 'Operation not permitted' ile reddedildi). Ek olarak: (a) yalnız PUBLIC ve INTERNAL veri alır; (b) boş geçici
klasörde, kullanıcı ayarları ve kuralları yüklenmeden, oturum kaydı tutulmadan çalışır; (c) uygulama ve tarayıcı özellikleri kapalıdır; (d) yanıtta herhangi
bir araç kullanımı görülürse yanıt atılır.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile

from kernel.gateways.model import ADAPTERS, Adapter, Completion, ProviderDown, QuotaExhausted

PROVIDER_ID = "openai_codex_cli"
DEFAULT_MODEL = "codex-default"          # aboneliğin CLI'deki varsayılan modeli; -m verilmez
TIMEOUT_S = 600
SANDBOX_EXEC = "/usr/bin/sandbox-exec"
ALLOWED_ITEMS = ("agent_message", "reasoning")
LIMIT = re.compile(r"usage limit|rate limit|limit reached|too many requests|quota", re.I)
NO_TOOLS = ("Bu bir yazma görevidir. Hiçbir araç kullanma: komut çalıştırma, dosya okuma ya da yazma, web araması yapma. "
            "Yalnızca aşağıdaki talimatı ve veriyi kullanarak yanıtı doğrudan yaz.")


def provider_record() -> dict:
    """Fiyat 0 yazılır: kullanım kullanıcının ChatGPT aboneliğinin kotasından düşer, çağrı başına ücret yoktur [DOĞRULANACAK: planın Codex kullanım sınırı].
    Gerçek kısıt kotadır; MENTIS'in payı ayrıca sınırlanır (ADR-116, ADR-117)."""
    return {"schema_version": 1, "provider_id": PROVIDER_ID, "version": 1, "name": "OpenAI Codex CLI (kullanıcının ChatGPT aboneliği; araçsız yazma)",
            "endpoint_host": "chatgpt.com", "account_ref": "chatgpt_codex_local", "region": "global",
            "data_processing_terms_ref": "Kullanıcının ChatGPT aboneliğinin koşulları; veri saklama ve eğitimde kullanım ayarı doğrulanmadı — bu yüzden yalnız PUBLIC ve INTERNAL",
            "allowed_data_classes": ["PUBLIC", "INTERNAL"],
            "models": [{"model_id": DEFAULT_MODEL, "pinned_version": DEFAULT_MODEL, "input_chf_per_million_tokens": 0.0, "output_chf_per_million_tokens": 0.0, "max_output_tokens": 8000}],
            "priority": 3, "status": "ACTIVE", "last_verified_at": None}


def cage_profile(home: str, codex_dir: str, work_dir: str | None = None, tmp_root: str | None = None) -> str:
    """Dış kafes (ADR-117, sertleştirme ADR-122):
    - ev klasörü, SSD, /private/tmp ve kullanıcının geçici klasörü (TMPDIR) okunamaz; yalnız Codex'in kendi klasörü, kurulumu ve boş çalışma dizini okunur;
    - ev klasörüne yalnız ~/.codex'e, geçici alana yalnız çalışma dizinine yazılır;
    - süreç başlatma YASAKTIR; yalnız Codex'in kendi kurulum klasöründeki ikililer çalışır (kabuk, security, curl … çalışamaz).
    Komutların çalışamaması artık iç sandbox'ın kırılmasına bağlı değildir; kafesin kendi kuralıdır."""
    q = lambda x: x.replace("\\", "\\\\").replace('"', '\\"')   # noqa: E731
    deny_read = f'(subpath "{q(home)}") (subpath "/Volumes") (subpath "/private/tmp")' + (f' (subpath "{q(tmp_root)}")' if tmp_root else "")
    work = f' (subpath "{q(work_dir)}")' if work_dir else ""
    return (f'(version 1)\n(allow default)\n(deny file-read* {deny_read})\n'
            f'(allow file-read* (literal "{q(home)}") (subpath "{q(home)}/.codex") (subpath "{q(codex_dir)}") (literal "{q(home)}/.local") (literal "{q(home)}/.local/bin") '
            f'(literal "{q(home)}/.local/bin/codex") (subpath "{q(home)}/Library/Preferences"){work})\n'
            f'(deny file-write* (subpath "{q(home)}") (subpath "/Volumes")' + (f' (subpath "{q(tmp_root)}")' if tmp_root else "") + ')\n'
            f'(allow file-write* (subpath "{q(home)}/.codex"){work})\n'
            f'(deny process-exec*)\n(allow process-exec* (subpath "{q(codex_dir)}") (literal "{q(home)}/.local/bin/codex"))\n')


def parse_events(jsonl: str) -> tuple[str | None, dict, list[str]]:
    """Codex JSON olaylarından: son ajan mesajı, kullanım ve izinli olmayan öğe türleri."""
    text, usage, bad = None, {}, []
    for line in jsonl.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        item = ev.get("item") if isinstance(ev.get("item"), dict) else None
        if item:
            kind = item.get("type") or item.get("item_type")
            if kind == "agent_message" and isinstance(item.get("text"), str):
                text = item["text"]
            elif kind and kind not in ALLOWED_ITEMS:
                bad.append(kind)
        if ev.get("type") == "turn.completed" and isinstance(ev.get("usage"), dict):
            usage = ev["usage"]
        if ev.get("type") in ("error", "turn.failed"):
            msg = json.dumps(ev, ensure_ascii=False)
            if LIMIT.search(msg):
                raise QuotaExhausted(msg[:200])
            raise RuntimeError(f"codex hata döndürdü: {msg[:200]}")
    return text, usage, bad


def _tmp_root() -> str | None:
    """Kullanıcının geçici klasörü (/var/folders/../T): başka uygulamaların ve MENTIS'in geçici dosyaları burada durur."""
    t = os.environ.get("TMPDIR") or tempfile.gettempdir()
    t = os.path.realpath(t)
    return t if t.startswith("/private/var/folders/") else None


class CodexCli(Adapter):
    tool_free = True           # araçsız: dosya, ağ ve komut yok (ADR-117 / --tools "")
    timeout_s = TIMEOUT_S

    def __init__(self, binary: str | None = None):
        self.binary = binary

    def _bin(self) -> str | None:
        return self.binary or os.environ.get("MENTIS_CODEX_BIN") or shutil.which("codex") or (
            os.path.expanduser("~/.local/bin/codex") if os.path.exists(os.path.expanduser("~/.local/bin/codex")) else None)

    def complete(self, provider: dict, model: dict, parts: list[dict], max_output_tokens: int) -> Completion:
        binary = self._bin()
        if not binary:
            raise ProviderDown("codex komutu bulunamadı")
        system = "\n\n".join(p["text"] for p in parts if p["role"] in ("system", "instruction"))
        data = "\n\n".join(p["text"] for p in parts if p["role"] == "data") or "(ek veri yok; talimatı uygula)"
        prompt = f"{NO_TOOLS}\n\n=== TALİMAT ===\n{system}\n\nYanıtın en çok yaklaşık {max_output_tokens} belirteç olsun. Yalnızca yanıtı yaz.\n\n=== VERİ ===\n{data}"
        env = {k: v for k, v in os.environ.items() if k in ("HOME", "PATH", "USER", "LOGNAME", "LANG", "LC_ALL", "TMPDIR", "SHELL", "CODEX_HOME")}
        cmd = [binary, "exec", "--ephemeral", "--skip-git-repo-check", "--ignore-user-config", "--ignore-rules", "-s", "read-only", "--color", "never", "--json",
               "--disable", "apps", "--disable", "browser_use", "--disable", "in_app_browser"]
        if model.get("model_id") not in (None, DEFAULT_MODEL):
            cmd += ["-m", model["model_id"]]
        home = os.path.expanduser("~")
        real = os.path.realpath(binary)
        if not os.path.exists(SANDBOX_EXEC):
            raise ProviderDown("sandbox-exec yok: Codex kafessiz çalıştırılmaz")
        with tempfile.TemporaryDirectory() as cwd:             # boş çalışma dizini: proje dosyası, ayar, kural yok
            prof = os.path.join(cwd, "..", os.path.basename(cwd) + ".sb")
            with open(prof, "w") as f:
                f.write(cage_profile(home, os.path.dirname(real), work_dir=os.path.realpath(cwd)))   # TMPDIR yasağı Codex'i başlatmıyor (14.11 denemesi); okuma yolu olan kabuk zaten yasak
            try:
                r = subprocess.run([SANDBOX_EXEC, "-f", prof, *cmd, "-C", cwd, "-"], input=prompt, capture_output=True, text=True, timeout=self.timeout_s, cwd=cwd, env=env)
            except FileNotFoundError as e:
                raise ProviderDown(str(e)) from e
            finally:
                os.unlink(prof)
        if LIMIT.search(r.stderr or "") and r.returncode != 0:
            raise QuotaExhausted((r.stderr or "")[-200:])
        text, usage, bad = parse_events(r.stdout)
        if bad:                                                # araç kullanıldı: yanıt güvenilir sayılmaz ve atılır (gönderildi; abonelik kotasından düştü)
            raise RuntimeError(f"codex araç kullandı ({', '.join(sorted(set(bad)))}); yanıt atıldı")
        if r.returncode != 0 or not text:
            raise RuntimeError(f"codex yanıt vermedi (çıkış kodu {r.returncode}): {(r.stderr or '')[-200:]}")
        return Completion(text=text, input_tokens=int(usage.get("input_tokens", 0)), output_tokens=int(usage.get("output_tokens", 0)) + int(usage.get("reasoning_output_tokens", 0)),
                          usage={"fresh_in": int(usage.get("input_tokens", 0)) - int(usage.get("cached_input_tokens", 0)), "cache_read": int(usage.get("cached_input_tokens", 0)),
                                 "out": int(usage.get("output_tokens", 0)), "reasoning_out": int(usage.get("reasoning_output_tokens", 0))})


def canary(binary: str | None = None) -> str | None:
    """Kafes kanaryası (ADR-122): Codex çağırmadan, ücretsiz. Kafesin içinde kabuk ve dosya okuma denenir; biri başarılı olursa sorun metni döner.
    Servis her başlarken koşar; Codex kurulumu güncellenip kafes davranışı değişirse sağlayıcı kapanır."""
    b = binary or CodexCli()._bin()
    if not b:
        return None
    if not os.path.exists(SANDBOX_EXEC):
        return "sandbox-exec yok"
    home = os.path.expanduser("~")
    with tempfile.TemporaryDirectory() as cwd:
        marker = os.path.join(home, ".codex", f"mentis-kanarya-{os.getpid()}.txt")
        prof = os.path.join(cwd, "k.sb")
        try:
            with open(marker, "w") as f:
                f.write("KANARYA")
            with open(prof, "w") as f:
                f.write(cage_profile(home, os.path.dirname(os.path.realpath(b)), work_dir=os.path.realpath(cwd)))
            for cmd in (["/bin/sh", "-c", "echo KANARYA-KABUK"], ["/bin/cat", marker]):
                r = subprocess.run([SANDBOX_EXEC, "-f", prof, *cmd], capture_output=True, text=True, timeout=20)
                if r.returncode == 0 or "KANARYA" in (r.stdout or ""):
                    return f"kafes içinde komut çalıştı: {cmd[0]}"
        except (OSError, subprocess.SubprocessError) as e:
            return f"kanarya koşmadı: {e}"
        finally:
            if os.path.exists(marker):
                os.unlink(marker)
    return None


class _Disabled(Adapter):
    def __init__(self, why: str):
        self.why = why

    def complete(self, provider, model, parts, max_output_tokens):
        raise ProviderDown(f"Codex kapalı: kafes kanaryası başarısız ({self.why})")


def install() -> None:
    why = canary()
    ADAPTERS[PROVIDER_ID] = _Disabled(why) if why else CodexCli()
