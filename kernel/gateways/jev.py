"""Karar modeli bağdaştırıcısı: TypeSafe Jev (ADR-095). Metin yazmaz; verilen durum hakkında tipli sorulara olasılıklı yanıt verir
(seçim, puan, evet/hayır olasılığı). Kullanım: ucuz ve hızlı ELEME — pahalı model yalnız eleği geçen işe çalıştırılır.

Bu bağdaştırıcıyı yalnızca Model Gateway çağırır; veri sınıfı, izin, bütçe ve kayıt orada denetlenir. Talimat, soruların JSON'udur:
{"questions": {"<ad>": {"type": "choice"|"score"|"noul", "instructions": "...", "criteria": ...}}}. Yanıt metni, sağlayıcının `answers`
nesnesinin JSON'udur. Anahtar macOS anahtar zincirinden okunur (servis MENTIS, hesap jev-api-key); dosyaya, kayda ve Git'e yazılmaz.
"""
from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.request

from kernel.gateways.model import ADAPTERS, Adapter, Completion, ProviderDown

PROVIDER_ID = "typesafe_jev"
URL = "https://api.typesafe.ai/v1/systemone"
TYPES = ("choice", "score", "noul")
MAX_QUESTIONS, MAX_STATE_CHARS = 40, 60_000      # 64 bin belirteçlik istek sınırının güvenli altı (12.11.2026: 234.000 karakterlik durum reddedildi)


def provider_record() -> dict:
    """Fiyat: sağlayıcının yayımladığı liste fiyatı USD 0,042 / milyon giriş belirteci, çıktı ücretsiz (docs.typesafe.ai/models, 12.11.2026'da okundu).
    Yukarı yuvarlanıp CHF olarak yazıldı (temkinli). Yalnız PUBLIC veri: sağlayıcının veri saklama ve eğitimde kullanım koşulları okunmadı [DOĞRULANACAK]."""
    return {"schema_version": 1, "provider_id": PROVIDER_ID, "version": 1, "name": "TypeSafe Jev (karar modeli: seçim, puan, olasılık; metin yazmaz)",
            "endpoint_host": "api.typesafe.ai", "account_ref": "typesafe_jev_key", "region": "global",
            "data_processing_terms_ref": "TypeSafe API koşulları; saklama ve eğitimde kullanım koşulları doğrulanmadı — bu yüzden yalnız PUBLIC",
            "allowed_data_classes": ["PUBLIC"],
            "models": [{"model_id": "jev-1.14.0", "pinned_version": "jev-1.14.0", "input_chf_per_million_tokens": 0.05, "output_chf_per_million_tokens": 0.0, "max_output_tokens": 4096}],
            "priority": 9, "status": "ACTIVE", "last_verified_at": None}


def questions(instruction: str) -> dict:
    """Talimattaki soru tanımını doğrular. Hatalıysa ValueError: istek GÖNDERİLMEZ."""
    q = json.loads(instruction).get("questions")
    if not isinstance(q, dict) or not 1 <= len(q) <= MAX_QUESTIONS:
        raise ValueError(f"1–{MAX_QUESTIONS} soru gerekli")
    for name, d in q.items():
        if not isinstance(d, dict) or d.get("type") not in TYPES or not isinstance(d.get("instructions"), str) or set(d) - {"type", "instructions", "criteria"}:
            raise ValueError(f"soru hatalı: {name}")
        c = d.get("criteria")
        if d["type"] == "choice" and not (isinstance(c, dict) and 2 <= len(c) <= 255):
            raise ValueError(f"seçim sorusunda 2–255 seçenek gerekli: {name}")
        if d["type"] == "score" and not (isinstance(c, list) and 2 <= len(c) <= 20):
            raise ValueError(f"puan sorusunda 2–20 düzey gerekli: {name}")
    return q


def _key() -> str | None:
    k = os.environ.get("MENTIS_JEV_KEY")
    if k:
        return k
    r = subprocess.run(["/usr/bin/security", "find-generic-password", "-s", "MENTIS", "-a", "jev-api-key", "-w"], capture_output=True, text=True)
    return r.stdout.strip() or None


class Jev(Adapter):
    timeout_s = 40

    def complete(self, provider: dict, model: dict, parts: list[dict], max_output_tokens: int) -> Completion:
        try:
            q = questions(next(p["text"] for p in parts if p["role"] == "instruction"))
        except (ValueError, StopIteration, AttributeError) as e:
            raise ProviderDown(f"karar isteği hatalı, gönderilmedi: {e}") from e
        key = _key()
        if not key:
            raise ProviderDown("Jev anahtarı anahtar zincirinde yok")
        state = "\n\n".join(p["text"] for p in parts if p["role"] == "data")[:MAX_STATE_CHARS] or "(veri yok)"
        req = urllib.request.Request(URL, data=json.dumps({"model": model["model_id"], "state": state, "questions": q}).encode(),
                                     headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json", "User-Agent": "mentis"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_s) as r:   # noqa: S310 — sabit https adresi
                out = json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404, 422, 400):                # sağlayıcı isteği işlemeden reddetti: maliyet yok
                raise ProviderDown(f"Jev isteği reddetti ({e.code})") from e
            raise RuntimeError(f"Jev hata döndürdü ({e.code})") from e
        except urllib.error.URLError as e:
            raise ProviderDown(f"Jev'e ulaşılamadı: {e.reason}") from e
        if not isinstance(out.get("answers"), dict):
            raise RuntimeError("Jev yanıtında 'answers' yok")
        u = out.get("usage") or {}
        return Completion(text=json.dumps(out["answers"], ensure_ascii=False), input_tokens=int(u.get("input_tokens", 0)), output_tokens=int(u.get("output_tokens", 0)))


def install() -> None:
    ADAPTERS[PROVIDER_ID] = Jev()
