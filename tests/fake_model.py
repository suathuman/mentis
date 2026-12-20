"""Sahte model sağlayıcısı (test): deterministik yanıt, betiklenebilir arıza, gelen isteğin kaydı."""
from __future__ import annotations

import json
import os
from pathlib import Path

from kernel.gateways.model import ADAPTERS, Adapter, Completion, ProviderDown


class FakeModel(Adapter):
    tool_free = True           # araçsız: dosya, ağ ve komut yok (ADR-117 / --tools "")
    def __init__(self):
        self.calls: list[dict] = []
        self.script: list = []          # sıradaki yanıtlar: metin | "DOWN" | "LOST" | callable(parts)->metin

    def complete(self, provider, model, parts, max_output_tokens):
        step = self.script.pop(0) if self.script else None
        f = os.environ.get("MENTIS_FAKE_MODEL_SCRIPT")          # süreçler arası betik (JSON listesi dosyası)
        if step is None and f and Path(f).exists():
            q = json.loads(Path(f).read_text() or "[]")
            if q:
                step = q.pop(0)
                Path(f).write_text(json.dumps(q))
        if isinstance(step, str) and step.startswith("SLEEP:"):             # "SLEEP:<saniye>:<yanıt>" — yavaş sağlayıcı
            import time
            _, secs, step = step.split(":", 2)
            time.sleep(float(secs))
        if step == "DOWN":
            raise ProviderDown("bağlantı kurulamadı")
        self.calls.append({"provider": provider["provider_id"], "model": model["model_id"], "parts": parts, "max": max_output_tokens})
        log = os.environ.get("MENTIS_FAKE_MODEL_LOG")
        if log:
            with open(log, "a") as fh:
                fh.write(json.dumps(self.calls[-1], ensure_ascii=False) + "\n")
        if step == "LOST":
            raise ConnectionError("yanıt alınamadı")
        data = "\n".join(p["text"] for p in parts if p["role"] == "data")
        text = step(parts) if callable(step) else step if isinstance(step, str) else f"ÖZET({len(data)} karakter veri): " + data[:60]
        n_in = sum(len(p["text"].encode()) for p in parts) // 4 + 1
        return Completion(text=text[: max_output_tokens * 4], input_tokens=n_in, output_tokens=len(text.encode()) // 4 + 1)


def provider_record(provider_id="fake_llm", **over) -> dict:
    rec = {"schema_version": 1, "provider_id": provider_id, "version": 1, "name": f"Sahte {provider_id}", "endpoint_host": "llm.test.invalid",
           "account_ref": "llm-acct", "region": "test", "data_processing_terms_ref": "test", "allowed_data_classes": ["PUBLIC", "INTERNAL"],
           "models": [{"model_id": "fake-1", "pinned_version": "2026-11-01", "input_chf_per_million_tokens": 0, "output_chf_per_million_tokens": 0,
                       "max_output_tokens": 256}],
           "priority": 0, "status": "ACTIVE", "last_verified_at": None}
    rec.update(over)
    return rec


def install(*provider_ids: str) -> dict[str, FakeModel]:
    out = {}
    for pid in provider_ids:
        out[pid] = ADAPTERS[pid] = FakeModel()
    return out


def load_from_env() -> None:
    """Kontrol süreci içinde (yalnızca test kipi): MENTIS_FAKE_MODELS=a,b"""
    if os.environ.get("MENTIS_TEST_MODE") == "1" and os.environ.get("MENTIS_FAKE_MODELS"):
        install(*os.environ["MENTIS_FAKE_MODELS"].split(","))
