"""Sözleşme yükleme, doğrulama ve kanonik özet (G01).

Tek kaynak `contracts/` dizinidir; burada hiçbir alan, durum ya da kural kopyalanmaz.
Şema sürümleme (O-42): `contracts/schemas/v<n>/<ad>.schema.json`. Kayıt `schema_version` ile saklanır;
eski sürüm okunurken yükseltici (upcaster) zinciri uygulanır. Bilinmeyen sürüm açık hatadır.
"""
from __future__ import annotations

import copy
import functools
import hashlib
import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import jsonschema
import rfc8785
import yaml

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "contracts"


class ContractError(ValueError):
    """Sözleşmeye uymayan kayıt. Sessizce kabul edilmez."""


class UnknownSchemaVersion(ContractError):
    pass


def load_yaml(path: Path | str) -> Any:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


@functools.cache
def _versions(name: str) -> tuple[int, ...]:
    out = []
    for d in (CONTRACTS / "schemas").iterdir():
        if re.fullmatch(r"v\d+", d.name) and (d / f"{name}.schema.json").exists():
            out.append(int(d.name[1:]))
    if not out:
        raise ContractError(f"bilinmeyen sözleşme: {name}")
    return tuple(sorted(out))


def versions(name: str) -> tuple[int, ...]:
    return _versions(name)


def current_version(name: str) -> int:
    return _versions(name)[-1]


@functools.cache
def _validator(name: str, version: int) -> jsonschema.Draft202012Validator:
    p = CONTRACTS / "schemas" / f"v{version}" / f"{name}.schema.json"
    if not p.exists():
        raise UnknownSchemaVersion(f"{name}: bilinmeyen schema_version {version!r}")
    return jsonschema.Draft202012Validator(json.loads(p.read_text(encoding="utf-8")))


def errors(name: str, record: Any, version: int | None = None) -> list[str]:
    """Kaydın şema hataları (boş liste = geçerli). Sürüm verilmezse kaydın kendi sürümü kullanılır."""
    if not isinstance(record, dict):
        return ["kayıt bir nesne değil"]
    v = record.get("schema_version") if version is None else version
    if isinstance(v, bool) or not isinstance(v, int) or v not in _versions(name):
        raise UnknownSchemaVersion(f"{name}: bilinmeyen schema_version {v!r}")
    return [f"{'/'.join(map(str, e.absolute_path)) or '.'}: {e.message}" for e in _validator(name, v).iter_errors(record)]


def validate(name: str, record: Any, version: int | None = None) -> None:
    errs = errors(name, record, version)
    if errs:
        raise ContractError(f"{name} sözleşmesine uymuyor: " + "; ".join(errs[:5]))


# --- yükselticiler (upcaster): (ad, eski sürüm) -> eski kaydı bir sonraki sürüme çeviren saf işlev ---
_UPCASTERS: dict[tuple[str, int], Callable[[dict], dict]] = {}


def upcaster(name: str, from_version: int):
    def deco(fn):
        _UPCASTERS[(name, from_version)] = fn
        return fn
    return deco


def read_record(name: str, record: dict) -> dict:
    """Saklanan kaydı güncel sürüme getirir ve doğrular. Bilinmeyen sürüm → UnknownSchemaVersion."""
    validate(name, record)  # kendi sürümüne göre
    rec = copy.deepcopy(record)
    cur = current_version(name)
    while rec["schema_version"] < cur:
        v = rec["schema_version"]
        fn = _UPCASTERS.get((name, v))
        if fn is None:
            raise ContractError(f"{name}: v{v} → v{v + 1} yükselticisi yok")
        rec = fn(rec)
        if rec.get("schema_version") != v + 1:
            raise ContractError(f"{name}: yükseltici sürümü artırmadı")
    validate(name, rec)
    return rec


# --- kanonik biçim (RFC 8785) ---
def canonical_bytes(obj: Any) -> bytes:
    try:
        return rfc8785.dumps(obj)
    except Exception as e:  # tarih, bayt, NaN vb. JSON dışı tür
        raise ContractError(f"kanonikleştirilemeyen değer: {e}") from e


def payload_hash(obj: Any) -> str:
    return "sha256:" + hashlib.sha256(canonical_bytes(obj)).hexdigest()


def file_hash(path: Path | str) -> str:
    return "sha256:" + hashlib.sha256(Path(path).read_bytes()).hexdigest()


@functools.cache
def required_fields() -> dict:
    return load_yaml(CONTRACTS / "required_fields.yaml")


@functools.cache
def enums() -> dict:
    return required_fields()["enums"]


@functools.cache
def state_machines() -> dict:
    return load_yaml(CONTRACTS / "state_machines.yaml")


def contract_names() -> list[str]:
    return [k for k in required_fields() if k != "enums"]


# --- kayıtlı yükselticiler ---
@upcaster("action", 1)
def _action_1_to_2(r: dict) -> dict:
    ex = r["execution"]
    final = ex["state"] in ("RECONCILED", "FINALIZED")
    ex.update(logical_key=ex["idempotency_key"], attempt=1,
              outcome={"SUCCEEDED": "SUCCEEDED", "FAILED": "FAILED"}.get(ex["state"]) if not final else None)
    return {**r, "schema_version": 2}


@upcaster("permission", 1)
def _permission_1_to_2(r: dict) -> dict:
    # Eski kayıtta hedef kapsamı yoktu: boş liste hiçbir hedefe izin vermez (fail closed); kullanıcı yeniden verir.
    r["resource"]["targets"] = []
    r["limits"]["auto_risk_ceiling"] = "R1"
    return {**r, "schema_version": 2}


@upcaster("tool_manifest", 1)
def _tool_manifest_1_to_2(r: dict) -> dict:
    provider, _, action = r["tool_id"].partition(".")
    return {**r, "schema_version": 2, "provider": provider, "permission_action": action}
