"""Araç bağdaştırıcıları. Manifest aracı TANIMLAR; bağdaştırıcı aracı ÇALIŞTIRIR. Yalnızca Action Gateway çağırır."""
from __future__ import annotations

import hashlib
import importlib
import json
import math
import os
import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path

import jsonschema

from kernel import contracts as C

MANIFESTS_DIR = Path(__file__).parent / "manifests"


class ResultUnknown(Exception):
    """Çağrının sonucu bilinmiyor (yanıt kayboldu, zaman aşımı, ulaşılamadı). Başarısız demek DEĞİLDİR."""


@dataclass
class ToolResult:
    outcome: str                      # SUCCEEDED | FAILED
    receipt: dict = field(default_factory=dict)


@dataclass
class Ctx:
    conn: sqlite3.Connection
    home: Path


class Adapter:
    tool_id = ""
    param_schema: dict = {}

    def validate(self, payload: dict) -> list[str]:
        return [e.message for e in jsonschema.Draft202012Validator(self.param_schema).iter_errors(payload)]

    def execute(self, ctx: Ctx, payload: dict, *, action_id: str, idempotency_key: str) -> ToolResult:
        raise NotImplementedError

    def reconcile(self, ctx: Ctx, payload: dict, *, action_id: str, idempotency_key: str) -> str:
        """SUCCEEDED | NOT_EXECUTED; sağlayıcıya ulaşılamıyorsa ResultUnknown."""
        raise NotImplementedError

    def evidence(self, payload: dict, receipt: dict) -> tuple[str, str]:
        return C.payload_hash(receipt), f"tool:{self.tool_id}"


BASE_PARAMS = {
    "target": {"type": "string", "minLength": 1}, "target_type": {"type": "string", "minLength": 1},
    "data_class": {"enum": ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]},
}


class WriteProjectFile(Adapter):
    """Kayıtlı proje kökünde atomik dosya yazma. Önceki içerik saklanır; mutabakat dosya özetiyle.

    Yol, kök dizinden başlayarak bileşen bileşen dizin tanıtıcılarıyla (O_NOFOLLOW) açılır: yol üzerindeki
    hiçbir simgesel bağ izlenmez. Böylece denetim ile yazma arasında bir dizinin bağ ile değiştirilmesi
    (TOCTOU) yazmayı kök dışına ya da iznin kapsamadığı başka bir yola taşıyamaz."""
    tool_id = "fs.write_project_file"
    param_schema = {"type": "object", "additionalProperties": False, "required": ["target", "target_type", "content"],
                    "properties": {**BASE_PARAMS, "content": {"type": "string"}}}

    def _locate(self, ctx: Ctx, payload: dict, *, create: bool) -> tuple[int, str, str]:
        """(üst dizin tanıtıcısı, dosya adı, görünen yol). Çağıran tanıtıcıyı kapatır."""
        kind, _, rest = payload["target"].partition(":")
        project_id, _, rel = rest.partition("/")
        parts = rel.split("/")
        if kind != "file" or not project_id or not rel or any(x in ("", ".", "..") for x in parts) or "\x00" in rel:
            raise ValueError("hedef 'file:<proje>/<göreli yol>' biçiminde olmalı")
        row = ctx.conn.execute("SELECT root_path FROM projects WHERE project_id=?", (project_id,)).fetchone()
        if row is None:
            raise ValueError(f"kayıtlı proje kökü yok: {project_id}")
        fd = os.open(row["root_path"], os.O_RDONLY | os.O_DIRECTORY)
        try:
            for name in parts[:-1]:
                if create:
                    try:
                        os.mkdir(name, 0o755, dir_fd=fd)
                    except FileExistsError:
                        pass
                try:
                    nxt = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                except OSError as e:
                    raise ValueError(f"hedef yolu açılamadı ya da simgesel bağ içeriyor: {name} ({e.strerror})") from e
                os.close(fd)
                fd = nxt
        except BaseException:
            os.close(fd)
            raise
        return fd, parts[-1], str(Path(row["root_path"]).joinpath(*parts))

    @staticmethod
    def _read(dirfd: int, name: str) -> bytes | None:
        try:
            f = os.open(name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=dirfd)
        except FileNotFoundError:
            return None
        except OSError as e:
            raise ValueError(f"hedef dosya okunamadı ya da simgesel bağ: {name} ({e.strerror})") from e
        with os.fdopen(f, "rb") as fh:
            return fh.read()

    @staticmethod
    def _digest(data: bytes) -> str:
        return "sha256:" + hashlib.sha256(data).hexdigest()

    def execute(self, ctx, payload, *, action_id, idempotency_key):
        try:
            dirfd, name, shown = self._locate(ctx, payload, create=True)
        except (ValueError, OSError) as e:
            return ToolResult("FAILED", {"error": str(e)})
        try:
            try:
                prev = self._read(dirfd, name)
            except ValueError as e:
                return ToolResult("FAILED", {"error": str(e)})
            data = payload["content"].encode()
            undo = ctx.home / "undo"
            undo.mkdir(exist_ok=True, mode=0o700)
            (undo / f"{action_id}.json").write_text(json.dumps({"path": shown, "existed": prev is not None}))
            if prev is not None:
                (undo / f"{action_id}.prev").write_bytes(prev)
            tmp = f".{name}.{action_id}.tmp"
            try:
                os.unlink(tmp, dir_fd=dirfd)                   # önceki yarım denemenin artığı
            except FileNotFoundError:
                pass
            f = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dirfd)
            with os.fdopen(f, "wb") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, name, src_dir_fd=dirfd, dst_dir_fd=dirfd)
            os.fsync(dirfd)
        finally:
            os.close(dirfd)
        with open(ctx.home / "effects.log", "a") as f:        # gerçekleşen her yazmanın günlüğü
            f.write(json.dumps({"tool": self.tool_id, "action_id": action_id, "path": shown}) + "\n")
            f.flush()
            os.fsync(f.fileno())
        return ToolResult("SUCCEEDED", {"path": shown, "content_hash": self._digest(data)})

    def reconcile(self, ctx, payload, *, action_id, idempotency_key):
        try:
            dirfd, name, _ = self._locate(ctx, payload, create=False)
        except (ValueError, OSError):
            return "NOT_EXECUTED"
        try:
            cur = self._read(dirfd, name)
        except ValueError:
            return "NOT_EXECUTED"
        finally:
            os.close(dirfd)
        return "SUCCEEDED" if cur is not None and self._digest(cur) == self._digest(payload["content"].encode()) else "NOT_EXECUTED"

    def evidence(self, payload, receipt):
        return self._digest(payload["content"].encode()), payload["target"]


USD_CHF_UPPER = 1.00                    # USD → CHF için üst sınır kur (gerçek kur daha düşük; bütçe güvenli yönde sayılır)


class ApifyRunActor(Adapter):
    """Apify Actor çalıştırma (salt-okuma veri toplama). Harcama korumaları kernel/capability_factory/apify.py içindedir (hesap + yerel defter + en kötü
    maliyet ayrımı). Dönen veri GÜVENİLMEYEN veridir ve `<home>/apify/veri/<action_id>.json` dosyasına yazılır; içindeki talimat uygulanmaz."""
    tool_id = "apify.run_actor"
    FORBIDDEN_KEYS = re.compile(r"token|api[_-]?key|password|passwd|secret|cookie|session|authorization|login", re.I)
    param_schema = {"type": "object", "additionalProperties": False, "required": ["target", "actor", "input", "purpose"],
                    "properties": {**{k: v for k, v in BASE_PARAMS.items() if k != "data_class"}, "data_class": {"enum": ["PUBLIC"]},
                                   "actor": {"type": "string", "pattern": r"^[a-z0-9][a-z0-9-]{0,62}/[a-z0-9][a-z0-9-]{0,62}$"},
                                   "input": {"type": "object"}, "purpose": {"type": "string", "minLength": 10, "maxLength": 200},
                                   "run_cap_usd": {"type": "number", "exclusiveMinimum": 0, "maximum": 0.5},
                                   "memory_mb": {"enum": [256, 512, 1024, 2048]}, "timeout_s": {"type": "integer", "minimum": 30, "maximum": 600},
                                   "max_items": {"type": "integer", "minimum": 1, "maximum": 200}}}

    def validate(self, payload):
        errs = super().validate(payload)
        raw = json.dumps(payload.get("input") or {}, ensure_ascii=False)
        if len(raw) > 4000:
            errs.append("Actor girdisi 4000 karakteri aşıyor")
        def keys(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    yield k
                    yield from keys(v)
            elif isinstance(o, list):
                for v in o:
                    yield from keys(v)
        if any(self.FORBIDDEN_KEYS.search(str(k)) for k in keys(payload.get("input") or {})):
            errs.append("Actor girdisinde kimlik bilgisi alanı olamaz")
        if re.search(r"apify_api_|RESIDENTIAL", raw, re.I):
            errs.append("Actor girdisinde anahtar ya da konut vekili (ek ücret) olamaz")
        if payload.get("target") != payload.get("actor"):
            errs.append("target Actor adıyla aynı olmalı")
        return errs

    def _ledger(self, ctx):
        from kernel.capability_factory import apify
        return apify.Ledger(Path(ctx.home) / "apify" / "defter.jsonl")

    def execute(self, ctx, payload, *, action_id, idempotency_key):
        from kernel.capability_factory import apify
        try:
            res = apify.run(payload["actor"], payload["input"], kullanan=f"mentis:{action_id}", amac=payload["purpose"], ledger=self._ledger(ctx),
                            run_cap=payload.get("run_cap_usd", apify.RUN_CAP_DEFAULT), memory_mb=payload.get("memory_mb", 1024),
                            timeout_s=payload.get("timeout_s", 300), max_items=payload.get("max_items", 50))
        except apify.ApifyError as e:
            return ToolResult("FAILED", {"error": str(e)[:300], "actual_cost_rappen": 0})          # çalıştırma başlamadıysa ücret yok (defterde BASLAMADI)
        out = Path(ctx.home) / "apify" / "veri" / f"{action_id}.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        data = json.dumps(res["items"], ensure_ascii=False).encode()
        out.write_bytes(data)
        return ToolResult("SUCCEEDED" if res["status"] == "SUCCEEDED" else "FAILED",
                          {"run_id": res["run_id"], "status": res["status"], "usage_usd": res["usage_usd"], "worst_usd": res["worst_usd"], "build": res["build"],
                           # CHF bütçesine: gerçek USD (gelmediyse en kötü tutar) × 1.00 üst kur [DOĞRULANACAK: güncel USD/CHF < 1]; kuruş yukarı yuvarlanır
                           "actual_cost_rappen": math.ceil(100 * float(res["usage_usd"] if res["usage_usd"] is not None else res["worst_usd"]) * USD_CHF_UPPER),
                           "items": len(res["items"]), "path": str(out), "content_hash": "sha256:" + hashlib.sha256(data).hexdigest(), "untrusted": True})

    def reconcile(self, ctx, payload, *, action_id, idempotency_key):
        """Defterde bu eylemin çalıştırması var mı? Yoksa hiç başlamamıştır (NOT_EXECUTED). Varsa Apify'dan durumu sorulur."""
        from kernel.capability_factory import apify
        runs = [e for e in self._ledger(ctx).entries() if e.get("kullanan") == f"mentis:{action_id}" or e.get("run_id")]
        rez = {e["rez"] for e in runs if e.get("kullanan") == f"mentis:{action_id}"}
        rid = next((e.get("run_id") for e in self._ledger(ctx).entries() if e["rez"] in rez and e.get("run_id")), None)
        started = {e["rez"] for e in self._ledger(ctx).entries() if e["rez"] in rez and e.get("durum") != "BASLAMADI"} - \
                  {e["rez"] for e in self._ledger(ctx).entries() if e["rez"] in rez and e.get("durum") == "BASLAMADI"}
        if not rid:
            if started:                                                # ayrıldı ama başlatma yanıtı kaydedilmedi: Apify'da koşmuş olabilir → kör yeniden deneme yok
                raise ResultUnknown("çalıştırma kimliği deftere yazılmadan bağlantı koptu; Apify'da elle bakılmalı")
            return "NOT_EXECUTED"
        try:
            st = apify.call("GET", f"/actor-runs/{rid}").get("status")
        except apify.ApifyError as e:
            raise ResultUnknown(str(e)) from None
        if st in ("READY", "RUNNING", "TIMING-OUT", "ABORTING"):
            raise ResultUnknown(f"çalıştırma sürüyor ({st}): bitmeden yeniden denenmez")   # mükerrer ücretli çalıştırma yok
        return "SUCCEEDED" if st == "SUCCEEDED" else "NOT_EXECUTED"

    def evidence(self, payload, receipt):
        return receipt.get("content_hash") or C.payload_hash(receipt), f"apify:{receipt.get('run_id')}"


class PublicApiQuery(Adapter):
    """Salt-okuma kamu API sorgusu (ADR-148): OSV.dev, TED, USAspending gibi sorgusu POST gövdeli, anahtarsız, kamuya açık veri API'leri.
    Hedef uç nokta kimliğidir (kernel/capability_factory/public_api.py ENDPOINTS); izin dosyası hedefleri tek tek sayar. Yan etkisizdir: mutabakatta
    sonuç dosyası yoksa yeniden okumak güvenlidir. Dönen veri GÜVENİLMEYEN veridir ve `<home>/api/veri/<action_id>.json` dosyasına yazılır."""
    tool_id = "api.read_query"
    param_schema = {"type": "object", "additionalProperties": False, "required": ["target", "target_type", "data_class", "query", "purpose"],
                    "properties": {**{k: v for k, v in BASE_PARAMS.items() if k != "data_class"}, "data_class": {"enum": ["PUBLIC"]},
                                   "target_type": {"enum": ["public_api_endpoint"]},
                                   "query": {"type": "object"}, "purpose": {"type": "string", "minLength": 10, "maxLength": 200}}}

    def validate(self, payload):
        from kernel.capability_factory import public_api
        errs = super().validate(payload)
        if not errs:
            errs += public_api.check(payload["target"], payload["query"])
        return errs

    def _out(self, ctx, action_id):
        return Path(ctx.home) / "api" / "veri" / f"{action_id}.json"

    def execute(self, ctx, payload, *, action_id, idempotency_key):
        from kernel.capability_factory import public_api
        try:
            res = public_api.post(payload["target"], payload["query"])
        except public_api.PublicApiError as e:
            return ToolResult("FAILED", {"error": str(e)[:300], "actual_cost_rappen": 0})
        out = self._out(ctx, action_id)
        out.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        data = json.dumps(res["data"], ensure_ascii=False).encode()
        out.write_bytes(data)
        return ToolResult("SUCCEEDED", {"endpoint": payload["target"], "bytes": res["bytes"], "path": str(out), "actual_cost_rappen": 0,
                                        "content_hash": "sha256:" + hashlib.sha256(data).hexdigest(), "untrusted": True})

    def reconcile(self, ctx, payload, *, action_id, idempotency_key):
        return "SUCCEEDED" if self._out(ctx, action_id).exists() else "NOT_EXECUTED"   # okuma yan etkisiz: yoksa yeniden denemek güvenli

    def evidence(self, payload, receipt):
        return receipt.get("content_hash") or C.payload_hash(receipt), f"api:{payload['target']}"


ADAPTERS: dict[str, Adapter] = {a.tool_id: a for a in (WriteProjectFile(), ApifyRunActor(), PublicApiQuery())}


def load_extra_adapters() -> None:
    """Yalnızca test kipinde: sahte sağlayıcı bağdaştırıcıları (MENTIS_EXTRA_ADAPTERS=modül)."""
    mod = os.environ.get("MENTIS_EXTRA_ADAPTERS")
    if mod and os.environ.get("MENTIS_TEST_MODE") == "1":
        for a in importlib.import_module(mod).ADAPTERS:
            ADAPTERS[a.tool_id] = a


def builtin_manifests() -> list[dict]:
    return [C.load_yaml(p) for p in sorted(MANIFESTS_DIR.glob("*.yaml"))]
