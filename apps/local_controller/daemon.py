"""mentisd — kontrol süreci (ADR-046). Veritabanının sahibi; işçiler yalnızca soketten konuşur.

İşçi yüzeyi aşağıdaki METHODS sözlüğünden ibarettir: burada olmayan şey işçiden yapılamaz
(ör. izin yazma, onay verme, durdurmayı kaldırma yoktur).
"""
from __future__ import annotations

import argparse
import fcntl
import json
import os
import signal
import socketserver
import sqlite3
import sys
import threading
import time
from pathlib import Path

from infrastructure.backup import tombstones
from kernel import content, disk, notifications, research, rhythm
from kernel.capability_factory import admission, tools
from kernel.clock import Clock
from kernel.gateways import claude_cli
from kernel.gateways.action import ActionGateway, GatewayError
from kernel.gateways.fetch import FetchGateway
from kernel.gateways.model import ModelError, ModelGateway
from kernel.guardian import audit, payloads, registry, stop, taint
from kernel.guardian.keys import Keys, keystore_for
from kernel.memory import Memory, MemoryError_
from kernel.pulse import Pulse, PulseError, events, evidence
from kernel.rpc import sock_path
from kernel.storage import check_integrity, connect, tx
from kernel.storage.migrate import discover, schema_version


class Refused(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


class Core:
    """Bir veritabanı bağlantısına bağlı çekirdek nesneleri (iş parçacığı başına bir tane)."""

    def __init__(self, home: Path, clock: Clock):
        self.home, self.clock = home, clock
        self.conn = connect(home / "control.db")
        self.pulse = Pulse(self.conn, clock, lease_ttl_ms=int(os.environ.get("MENTIS_LEASE_TTL_MS", "15000")))
        self.keys = Keys(self.conn, clock, keystore_for(home))
        self.gateway = ActionGateway(self.conn, clock, self.keys, self.pulse, home)
        self.model = ModelGateway(self.conn, clock, self.keys, self.pulse, home)
        self.fetch = FetchGateway(self.conn, clock, self.keys, self.pulse, home)
        self.memory = Memory(self.conn, clock, self.keys, home)

    def close(self):
        self.conn.close()


METHODS = {}
UNSCOPED = {"ping", "task.claim"}                       # bunların dışındaki her yöntem task_id + lease_secret ister


def method(name):
    def deco(fn):
        METHODS[name] = fn
        return fn
    return deco


@method("ping")
def _ping(core: Core, p: dict):
    return {"pong": True, "pid": os.getpid(), "now_ms": core.clock.now_ms()}


@method("task.claim")
def _claim(core: Core, p: dict):
    return core.pulse.claim_next(p["worker_id"], p.get("agent_id"))


@method("lease.renew")
def _renew(core: Core, p: dict):
    exp = core.pulse.renew_lease(p["task_id"], p["worker_id"], p["token"])
    r = core.pulse._row(p["task_id"])
    return {"lease_expires_ms": exp,
            "stop": stop.blocking(core.conn, task_id=p["task_id"], agent_id=r["agent_id"], project_id=r["project_id"])}


@method("task.pause")
def _pause(core: Core, p: dict):
    """İşçi, durdurma kaydı gördüğünde checkpoint alıp görevi bırakır. Durdurma yoksa reddedilir."""
    r = core.pulse._row(p["task_id"])
    b = stop.blocking(core.conn, task_id=p["task_id"], agent_id=r["agent_id"], project_id=r["project_id"])
    if not b:
        raise Refused("no_stop", "geçerli bir durdurma kaydı yok")
    return core.pulse.transition(p["task_id"], "PAUSED", actor=f"worker:{p['worker_id']}", worker_id=p["worker_id"],
                                 token=p["token"], reason=f"durduruldu ({b})")


@method("task.fail")
def _fail(core: Core, p: dict):
    # inceleme M2: dış sonucu belirsiz eylemi (DISPATCHED/UNKNOWN) olan görev FAILED olmaz; önce mutabakat (yeniden deneme dış etkiyi tekrarlamasın)
    to = "RECONCILING" if core.pulse._has_unknown_outcome(p["task_id"]) else "FAILED"
    return core.pulse.transition(p["task_id"], to, actor=f"worker:{p['worker_id']}", worker_id=p["worker_id"],
                                 token=p["token"], reason=str(p.get("reason", ""))[:300] + (" (dış sonucu belirsiz eylem var: mutabakat)" if to == "RECONCILING" else ""))


@method("task.checkpoint")
def _checkpoint(core: Core, p: dict):
    return {"checkpoint_seq": core.pulse.checkpoint(p["task_id"], p["worker_id"], p["token"], p["data"])}


@method("task.finish")
def _finish(core: Core, p: dict):
    return core.pulse.transition(p["task_id"], "VERIFYING", actor=f"worker:{p['worker_id']}",
                                 worker_id=p["worker_id"], token=p["token"])


@method("evidence.add")
def _evidence(core: Core, p: dict):
    with tx(core.conn):
        core.pulse._check_token(core.pulse._row(p["task_id"]), p["worker_id"], p["token"])
        rec = evidence.add(core.conn, core.clock, task_id=p["task_id"], kind=p["kind"], content_hash=p["content_hash"],
                           location=p["location"], source_ref=f"worker:{p['worker_id']}")
    return {"evidence_id": rec["evidence_id"]}


def check_action_evidence(core: Core, ev: dict) -> bool | None:
    """Eylem kanıtını bağımsız doğrular: eylem defteri + sağlayıcıdan/dosyadan yeniden gözlem. None: şimdi doğrulanamıyor."""
    aid = ev["source_ref"].split(":", 1)[1]
    r = core.conn.execute("SELECT * FROM actions WHERE action_id=?", (aid,)).fetchone()
    if r is None or r["state"] != "FINALIZED" or r["outcome"] != "SUCCEEDED":
        return False
    rec = json.loads(r["record_json"])
    try:
        payload = payloads.get(core.conn, core.keys, rec["operation"]["encrypted_payload_ref"])
        return tools.ADAPTERS[r["tool"]].reconcile(core.gateway.ctx, payload, action_id=aid,
                                                   idempotency_key=r["idempotency_key"]) == "SUCCEEDED"
    except tools.ResultUnknown:
        return None


def evaluate_verifying(core: Core) -> None:
    """VERIFYING görevleri bağımsız değerlendirir: kanıt tamsa COMPLETED, değilse FAILED."""
    for row in core.conn.execute("SELECT task_id FROM tasks WHERE state='VERIFYING'").fetchall():
        with tx(core.conn):
            ok, why = evidence.evaluate(core.conn, core.clock, core.pulse.get_task(row["task_id"]),
                                        action_check=lambda ev: check_action_evidence(core, ev))
            if ok is None:
                continue
            core.pulse.transition(row["task_id"], "COMPLETED" if ok else "FAILED", actor="evaluator", system=True, reason=why)


MIN_FREE_BYTES = disk.GUARD_MIN_FREE      # 2,5 GiB (ADR-153; önce 3 GiB)


def disk_guard(core: Core) -> bool:
    """Disk koruması (ADR-107; 13.11.2026 olayı: disk doldu, testler ve indirme durdu, veritabanı riske girdi). Boş alan bekçi eşiğinin (2,5 GiB, ADR-153) altındaysa True döner:
    çekirdek yeni iş başlatmaz. Durum değişince bir kez kayda düşer. Sistem dosya silmez; yalnız durur ve haber verir."""
    free = disk.free_bytes(core.home)
    if free is None:                                              # ölçülemedi: durum değişmez (sıfır kabul edilmez)
        return getattr(core, "_disk_low", False)
    low = free < disk.guard_min_free()
    if low != getattr(core, "_disk_low", False):
        core._disk_low = low
        with tx(core.conn):
            core.conn.execute("INSERT INTO meta (key, value) VALUES ('disk_low', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps({"low": low, "free_gb": round(free / 1024 ** 3, 1), "at_ms": core.clock.now_ms()}),))
            audit.append(core.conn, core.clock, actor="daemon", kind="disk.guard", subject="home", decision="DENY" if low else "RECORDED",
                         reason=f"boş disk alanı {free / 1024 ** 3:.1f} GB: " + ("yeni iş başlatılmıyor" if low else "olağan çalışmaya dönüldü"))
    return low


def relocate_snapshots(home: Path, target: Path, keep: int = 1) -> int:
    """Göç öncesi anlık kopyaların en yeni `keep` tanesi dışındakiler yedek hedefinin yanına KOPYALANIR, özeti doğrulanır ve yerinde bağlantı bırakılır
    (kullanıcının 'kopyala + doğrula, hiçbir şey kaybolmasın' kuralı). Bir günde 18 göç 4,8 GB anlık kopya biriktirmişti."""
    import hashlib

    def sha(p: Path) -> str:
        h = hashlib.sha256()
        with p.open("rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()
    src, dst, n = Path(home) / "snapshots", Path(target).parent / "control-snapshots", 0
    if not src.is_dir() or not Path(target).is_dir():
        return 0
    dst.mkdir(parents=True, exist_ok=True)
    for f in sorted(p for p in src.glob("control.pre-migration-*.db") if not p.is_symlink())[:-keep or None]:
        out = dst / f.name
        if not out.exists():
            import shutil
            shutil.copy2(f, out)
        if sha(f) == sha(out):
            f.unlink()
            f.symlink_to(out)
            n += 1
    return n


BACKUP_EVERY_MS = 6 * 3_600_000


def auto_backup(core: Core) -> str | None:
    """Kendiliğinden yedek (ADR-102): öğrenilenler (ilkeler, yöntemler, notların kaynağı olan kayıtlar) kontrol veritabanındadır; yedek yalnız elle
    alınıyordu. Hedef tanımlı ve erişilebilirse, son yedek altı saatten eskiyse ve uçuşta iş yoksa şifreli yedek alınır. Hata işi durdurmaz; kayda düşer."""
    from infrastructure import backup
    if getattr(core, "_backup_block_until", 0) > core.clock.now_ms():       # hata sonrası bir saat yeniden denenmez (kayıt fırtınası olmasın)
        return None
    try:
        r = core.conn.execute("SELECT value FROM meta WHERE key='last_backup'").fetchone()
        last = clock_ms(json.loads(r["value"])["at"]) if r else 0
        if core.clock.now_ms() - last < BACKUP_EVERY_MS or not backup.target_dir(core.conn).is_dir():
            return None
        dbf = next((r[2] for r in core.conn.execute("PRAGMA database_list") if r[1] == "main"), "")   # gerçek veritabanı dosyası (adı sabit varsayılmaz)
        db_bytes = Path(dbf).stat().st_size if dbf and Path(dbf).exists() else 0
        if not disk.backup_room(disk.free_bytes(core.home), db_bytes):   # ADR-153: yedekten sonra taban üstünde kalınmalı
            with tx(core.conn):
                audit.append(core.conn, core.clock, actor="daemon", kind="backup.auto", subject="disk", decision="DENY",
                             reason="boş disk yedek için yetersiz (geçici kopya + bellek payı + salt okuma tabanı); yedek ertelendi")
            core._backup_block_until = core.clock.now_ms() + 3_600_000     # saatte en çok bir kayıt
            return None
        # Çalışan iş yedeği engellemez (13.11.2026: işler hiç durmadığı için kendiliğinden yedek hiç alınmadı). VACUUM INTO tutarlı bir anlık kopya üretir.
        out = backup.create(core.conn, core.clock, core.keys, core.home)
        relocate_snapshots(core.home, backup.target_dir(core.conn))
        with tx(core.conn):
            audit.append(core.conn, core.clock, actor="daemon", kind="backup.auto", subject=out.name, decision="RECORDED", reason="kendiliğinden yedek alındı ve doğrulandı")
        return out.name
    except Exception as e:  # noqa: BLE001 — yedek hatası çekirdeği durdurmaz; görünür kalır
        with tx(core.conn):
            audit.append(core.conn, core.clock, actor="daemon", kind="backup.auto", subject="hata", decision="DENY", reason=f"{type(e).__name__}: {e}"[:200])
        core._backup_block_until = core.clock.now_ms() + 3_600_000
        return None


def clock_ms(iso: str) -> int:
    import datetime
    return int(datetime.datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000)


PLAN_OPS = ("compute", "action", "memory_query", "fetch", "model", "remember", "archive_excerpts", "remember_cited", "fetch_each", "pick_item", "ingest_signals", "deliver", "strategy_bundle", "knowledge_bundle", "self_bundle", "patch_propose")


def plan_created(core: Core) -> None:
    """Deterministik planlayıcı (Faz 1): görevin planı tanınan adımlardan oluşuyorsa PLANNED → READY."""
    for row in core.conn.execute("SELECT task_id FROM tasks WHERE state='CREATED'").fetchall():
        task = core.pulse.get_task(row["task_id"])
        plan = task["inputs"].get("plan", [{"op": "compute"}])
        ok = isinstance(plan, list) and all(isinstance(o, dict) and o.get("op") in PLAN_OPS for o in plan)
        with tx(core.conn):
            if not ok:
                core.pulse.transition(row["task_id"], "CANCELLED", actor="planner", system=True, reason="plan tanınmıyor")
                continue
            core.pulse.transition(row["task_id"], "PLANNED", actor="planner", system=True, reason=f"{len(plan)} adım")
            core.pulse.transition(row["task_id"], "READY", actor="planner", system=True, reason="bağımlılık yok")


AGENT_FIELDS = ("task_id", "worker_id", "token", "tool", "payload", "logical_key", "target_ref", "external_account_ref", "risk_hint")


@method("action.propose")
def _propose(core: Core, p: dict):
    """Ajan yalnızca istek alanlarını verebilir; fazlası (değerlendirme, yetki, durum) yok sayılır ve kaydedilir."""
    extra = [k for k in p if k not in AGENT_FIELDS]
    return core.gateway.propose(**{k: p[k] for k in AGENT_FIELDS if k in p}, ignored_fields=extra or None)


def _taint_result(core: Core, task_id: str, v: dict) -> dict:
    """Okuma sınıfı aracın sonucu işçiye veri verir: görevin sınıfı aracın taşıyabildiği en yüksek sınıfa yükselir."""
    if v.get("result"):
        m = registry.manifest(core.conn, v["tool"])
        if m and m["effect_class"] == "READ":
            with tx(core.conn):
                taint.raise_to(core.conn, task_id, m["max_data_class"])
    return v


@method("action.execute")
def _execute(core: Core, p: dict):
    return _taint_result(core, p["task_id"], core.gateway.execute(p["action_id"], worker_id=p["worker_id"], token=p["token"]))


READ_RESULT_DIRS = {"apify.run_actor": "apify", "api.read_query": "api"}     # okuma aracı → sonuç dosyalarının kökü (bağdaştırıcının yazdığı yer)


@method("action.result_item")
def _action_result_item(core: Core, p: dict):
    """Okuma aracının (apify.run_actor, api.read_query) sonuç dosyasını içerik deposuna GÜVENİLMEYEN ve aracın en yüksek sınıfıyla (PUBLIC) alır; sonraki
    adım onu öğe olarak kullanır. İdempotent: aynı eylem için aynı öğe. Dosya yalnız aracın kendi <home>/<araç>/veri dizininden okunur; eylem bu göreve ait olmalı."""
    core.pulse._check_token(core.pulse._row(p["task_id"]), p["worker_id"], p["token"])
    v = core.gateway.view(p["action_id"])
    if v.get("task_id") != p["task_id"] or v.get("tool") not in READ_RESULT_DIRS or v.get("state") != "FINALIZED" or v.get("outcome") != "SUCCEEDED":
        raise ValueError("sonuç yalnız bu görevin başarıyla biten okuma aracı eyleminden (apify.run_actor, api.read_query) alınır")
    root = (core.home / READ_RESULT_DIRS[v["tool"]] / "veri").resolve()
    f = (root / f"{p['action_id']}.json").resolve()
    side = root / f"{p['action_id']}.oge"
    if side.exists():
        return {"item_id": side.read_text().strip()}
    if f.parent != root or not f.exists():
        raise ValueError("sonuç dosyası yok")
    task = core.pulse.get_task(p["task_id"])
    trow = core.pulse._row(p["task_id"])
    with tx(core.conn):
        item = content.put(core.conn, core.clock, core.keys, f.read_text()[:400_000], data_class="PUBLIC", domain=task["owner_domain"], project_id=trow["project_id"],
                           origin="FETCH", trusted=False,
                           source_ref=f"apify:{(v.get('result') or {}).get('run_id')}" if v["tool"] == "apify.run_actor" else f"api:{(v.get('result') or {}).get('endpoint')}")
        taint.raise_to(core.conn, p["task_id"], "PUBLIC")
    side.write_text(item)
    return {"item_id": item}


@method("action.get")
def _action_get(core: Core, p: dict):
    return _taint_result(core, p["task_id"], core.gateway.view(p["action_id"]))


@method("content.read")
def _content_read(core: Core, p: dict):
    """İşçiye içerik verir: kapsam görev kaydından denetlenir; görevin bulaşma sınıfı yükselir."""
    r = core.pulse._row(p["task_id"])
    return content.read_for_task(core.conn, core.clock, core.keys, p["item_id"], p["task_id"], actor=f"agent:{r['agent_id']}")


@method("memory.query")
def _memory_query(core: Core, p: dict):
    """Kapsam görev kaydından alınır; istekteki kapsam beyanları yok sayılır (G09-S3)."""
    return core.memory.query(p["task_id"], text=p.get("text"), subject_key=p.get("subject_key"), as_of_ms=p.get("as_of_ms"),
                             include_past=bool(p.get("include_past")))


@method("memory.get")
def _memory_get(core: Core, p: dict):
    return core.memory.get(p["task_id"], p["record_id"], actor=f"agent:{core.pulse._row(p['task_id'])['agent_id']}")


@method("memory.remember")
def _memory_remember(core: Core, p: dict):
    """Ajanın hafıza yazması: kapsam görevden; iddia türü kısıtları Memory'de (ajan talimat ya da karar yazamaz)."""
    r = core.pulse._row(p["task_id"])
    task = core.pulse.get_task(p["task_id"])
    content.check_scope(core.conn, core.clock, p["source_item_id"], p["task_id"], actor=f"agent:{r['agent_id']}")
    return core.memory.remember(domain=task["owner_domain"], project_id=r["project_id"], data_class=taint.of_task(core.conn, p["task_id"]),
                                claim_type=p["claim_type"], kind=p.get("kind", "NOTE"), subject_key=p["subject_key"], text=p["text"],
                                source_item_id=p["source_item_id"], actor=f"agent:{r['agent_id']}", supersedes=p.get("supersedes"),
                                task_id=p["task_id"])              # kök başvurusu (bağımsızlık grubu) ajandan alınmaz


def _json_of(core: Core, p: dict, item_id: str):
    """Görev kapsamındaki bir içerik öğesini JSON olarak okur. İçerik işçiye verilmez; yalnızca kontrol süreci yorumlar."""
    r = core.pulse._row(p["task_id"])
    core.pulse._check_token(r, p["worker_id"], p["token"])
    content.check_scope(core.conn, core.clock, item_id, p["task_id"], actor=f"agent:{r['agent_id']}")
    try:
        return json.loads(content.read_internal(core.conn, core.keys, item_id))
    except ValueError:
        return None


@method("content.json_ints")
def _content_json_ints(core: Core, p: dict):
    """Bir JSON öğesinin adı verilen alanındaki TAM SAYI listesini döner (ör. alt öğe kimlikleri). Başka hiçbir şey dönmez:
    çekilen içerik güvenilmeyen veridir ve işçiye yalnızca doğrulanmış sayılar geçer."""
    d = _json_of(core, p, p["item_id"])
    v = d.get(str(p["field"])) if isinstance(d, dict) else None
    limit = max(1, min(int(p.get("limit", 50)), 400))
    return [x for x in (v if isinstance(v, list) else []) if isinstance(x, int) and not isinstance(x, bool) and 0 < x < 10 ** 12][:limit]


@method("content.pick_item")
def _content_pick_item(core: Core, p: dict):
    """Verilen öğelerden, adı verilen metin alanı aranan ifadeyi içeren İLK öğenin kimliğini döner (yoksa null)."""
    needle = str(p["contains"]).lower()
    for item_id in list(p["item_ids"])[:60]:
        d = _json_of(core, p, item_id)
        v = d.get(str(p["field"])) if isinstance(d, dict) else None
        if isinstance(v, str) and needle in v.lower():
            return {"item_id": item_id}
    return {"item_id": None}


@method("ventures.ingest_signals")
def _ventures_ingest_signals(core: Core, p: dict):
    """Çekilmiş öğeleri kayıtlı bir ayrıştırıcıyla fırsat adayına çevirir. Kanıt kuralları hatta (pipeline) uygulanır:
    öğe gerçekten o kaynaktan çekilmiş olmalı; kaynak kullanılabilir olmalı. Fırsat HYPOTHESIS olarak doğar."""
    from domains.ventures import signals
    from domains.ventures.pipeline import Pipeline, PipelineError
    r = core.pulse._row(p["task_id"])
    core.pulse._check_token(r, p["worker_id"], p["token"])
    task = core.pulse.get_task(p["task_id"])
    if task["owner_domain"] != "VENTURES":
        raise Refused("scope", "fırsat kaydı yalnızca VENTURES görevinden yazılır")
    parser = signals.PARSERS.get(str(p["parser"]))
    if parser is None:
        raise Refused("bad_request", f"kayıtlı ayrıştırıcı değil: {p['parser']}")
    pipe, st = Pipeline(core.conn, core.clock, core.keys), {"items": 0, "signals": 0, "new": 0, "duplicate": 0, "not_a_signal": 0, "rejected": 0}
    for item_id in list(p["item_ids"])[:400]:
        st["items"] += 1
        content.check_scope(core.conn, core.clock, item_id, p["task_id"], actor=f"agent:{r['agent_id']}")
        parsed = parser(content.read_internal(core.conn, core.keys, item_id))
        notices = (parsed if isinstance(parsed, list) else [parsed] if parsed else [])[:500]      # bir öğe birden çok sinyal taşıyabilir
        if not notices:
            st["not_a_signal"] += 1
            continue
        for notice in notices:
            try:
                out = pipe.ingest_notice(source_id=str(p["source_id"]), notice=notice, item_id=item_id, venture_id=str(p.get("venture_id", "VEN-KESIF")))
            except PipelineError:
                st["rejected"] += 1
                continue
            st["signals"] += 1
            st["new" if out["new"] else "duplicate"] += 1
            if out["new"]:
                with tx(core.conn):
                    core.conn.execute("INSERT OR REPLACE INTO signal_facts (opp_id, parser, facts_json, created_ms) VALUES (?,?,?,?)",
                                      (out["opp_id"], str(p["parser"]), json.dumps(notice["facts"]), core.clock.now_ms()))
    with tx(core.conn):
        audit.append(core.conn, core.clock, actor=f"agent:{r['agent_id']}", kind="ventures.ingest_signals", subject=p["task_id"], decision="RECORDED",
                     reason=f"{st['items']} öğe, {st['signals']} sinyal, {st['new']} yeni fırsat adayı", detail=st | {"parser": p["parser"], "source_id": p["source_id"]})
    return st


@method("delivery.verify")
def _delivery_verify(core: Core, p: dict):
    """Model çıktısındaki kodu, görev kaydında sabitlenmiş kabul testleriyle yalıtılmış ortamda sınar ve kanıt kaydı yazar.
    Testler modele ve işçiye verilmez; başarısızlıkta yalnızca test çıktısı (güvenilmeyen veri) geri bildirim olur."""
    from kernel import delivery
    from kernel.ids import new_id
    r = core.pulse._row(p["task_id"])
    core.pulse._check_token(r, p["worker_id"], p["token"])
    task = core.pulse.get_task(p["task_id"])
    spec = (task["inputs"] or {}).get("delivery") or {}
    tests, attempt = spec.get("acceptance_tests"), int(p["attempt"])
    if not isinstance(tests, str) or not tests.strip() or not isinstance(spec.get("spec"), str):
        raise Refused("bad_request", "görev kaydında teslimat tanımı ve kabul testleri yok")
    if not 1 <= attempt <= delivery.MAX_ATTEMPTS:
        raise Refused("bad_request", "deneme sayısı sınır dışında")
    actor = f"agent:{r['agent_id']}"
    content.check_scope(core.conn, core.clock, p["output_item_id"], p["task_id"], actor=actor)
    code = delivery.extract_code(content.read_internal(core.conn, core.keys, p["output_item_id"]))
    cls = taint.of_task(core.conn, p["task_id"])
    if code is None:
        res = {"passed": False, "isolation_verified": False, "summary": "çıktıda python kod bloğu yok", "output_tail": "Yanıtta tek bir ```python kod bloğu bekleniyordu."}
        code = ""
    else:
        res = delivery.run_acceptance(core.home, code, tests)
    code_item = content.put(core.conn, core.clock, core.keys, code or "(kod yok)", data_class=cls, domain=task["owner_domain"], project_id=r["project_id"],
                            origin="MODEL", trusted=False, source_ref=f"delivery:{p['task_id']}#{attempt}")
    feedback = None
    if not res["passed"]:
        feedback = content.put(core.conn, core.clock, core.keys, "Önceki denemenin test çıktısı:\n" + res["output_tail"], data_class=cls, domain=task["owner_domain"],
                               project_id=r["project_id"], origin="TOOL", trusted=False, source_ref=f"delivery-feedback:{p['task_id']}#{attempt}", root_origin="MODEL")
    pid = new_id("DPRF")
    with tx(core.conn):
        core.conn.execute("INSERT INTO delivery_proofs VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                          (pid, p["task_id"], json.dumps(spec.get("skill_areas") or []), delivery.sha(spec["spec"]), delivery.sha(tests), delivery.sha(code), code_item,
                           attempt, int(res["passed"]), int(res["isolation_verified"]), res["summary"], core.clock.now_ms()))
        audit.append(core.conn, core.clock, actor=actor, kind="delivery.verify", subject=p["task_id"], decision="ALLOW" if res["passed"] else "DENY",
                     reason=f"deneme {attempt}: {'kabul testleri geçti' if res['passed'] else 'kabul testleri geçmedi'} — {res['summary']}",
                     detail={"proof_id": pid, "isolation_verified": res["isolation_verified"], "tests_sha256": delivery.sha(tests)[:16]})
    return {"passed": res["passed"], "proof_id": pid, "code_item_id": code_item, "feedback_item_id": feedback, "summary": res["summary"]}


def _repo_root() -> Path:
    """Çalışan kodun deposu: yama önerisinin anlık kopyası buradan alınır. Başka depo yalnız test kipinde verilebilir."""
    if os.environ.get("MENTIS_TEST_MODE") == "1" and os.environ.get("MENTIS_PATCH_REPO"):
        return Path(os.environ["MENTIS_PATCH_REPO"])
    return Path(__file__).resolve().parents[2]


def _patch_task(core: Core, p: dict):
    """Yama önerisi görevinin tanımı (ADR-142). Tanım görev kaydındadır; işçinin ya da modelin verdiği hiçbir alan kullanılmaz."""
    from domains.evolution import patchwork as P
    r = core.pulse._row(p["task_id"])
    core.pulse._check_token(r, p["worker_id"], p["token"])
    task = core.pulse.get_task(p["task_id"])
    spec = (task["inputs"] or {}).get("patch") or {}
    if "model_call" not in (task.get("requested_effects") or []) or not all(isinstance(spec.get(k), str) and spec[k] for k in ("problem", "base_rev", "hidden_ref", "hidden_sha256")):
        raise Refused("bad_request", "görev kaydında yama tanımı (sorun, taban sürüm, gizli test kümesi ve özeti) yok")
    return r, task, spec, P, P.task_dir(core.home, p["task_id"])


def _patch_declassify(conn, text: str) -> str | None:
    """Sınıf düşürme ön denetimi (ADR-140'taki ile aynı ilke): INTERNAL'a inecek metinde kişisel veri, kullanıcının özel adları ve proje/marka
    etiketleri olamaz. Sistemin kendi adı ('mentis') bu metinde özel değildir: deponun tamamı zaten INTERNAL'dır. Örüntü ve listedir; her şeyi yakalamaz."""
    import re as _re

    from domains.core import autonomy
    from domains.ventures import research
    if research.personal(text):
        return "kişisel veri"
    low = text.lower()
    terms = (set(research.private_terms(conn)) | set(autonomy._labels(conn))) - {"mentis"}
    hit = next((t for t in sorted(terms) if t and _re.search(rf"\b{_re.escape(t)}\b", low)), None)
    return f"özel ad ya da proje etiketi ({hit})" if hit else None


def _patch_item(d: Path, name: str, make) -> str:
    """Yeniden alışta AYNI içerik öğesi döner (MBS-006 canlı bulgu): model isteğinin özeti öğe kimliklerini içerir; her alışta yeni öğe üretilirse
    aynı mantıksal anahtar farklı istek sayılır (idempotency_conflict), görev düşer ve lease dolar. Kimlik görev dizininde saklanır."""
    f = d / f"{name}.oge"
    if f.exists():
        return f.read_text().strip()
    item = make()
    f.write_text(item)
    return item


def _patch_head(spec: dict) -> str:
    """Modele giden sorun bölümü: MENTIS'in kendi sözü + (varsa) akıl hocasının sözle kabul ölçütü (ADR-089: şartname verilir, teşhis verilmez)."""
    out = f"SORUN (MENTIS'in kendi kaydı):\n{spec['problem']}"
    if isinstance(spec.get("criterion"), str) and spec["criterion"].strip():
        out += f"\n\nKABUL ÖLÇÜTÜ (akıl hocasının şartnamesi; teşhis değildir):\n{spec['criterion'].strip()}"
    return out


def _patch_put(core: Core, r, task, text: str, ref: str, origin: str = "DERIVED", root: str = "USER") -> str:
    """Kopya ve bağlam kullanıcının deposundan türer (kök USER); model yanıtından türeyen her şeyin kökü MODEL'dir. Hiçbiri güvenilir işaretlenmez."""
    return content.put(core.conn, core.clock, core.keys, text, data_class="INTERNAL", domain=task["owner_domain"], project_id=r["project_id"], origin=origin,
                       trusted=False, source_ref=ref, root_origin=root)


@method("patch.prepare")
def _patch_prepare(core: Core, p: dict):
    """Anlık kopya (yalnız izlenen dosyalar, teşhis notları hariç, sır taramalı) + yamasız taban ölçümü + sorunun ve dizinin içerik öğesi.
    Gizli testler ev dizinindedir; işçiye ve modele yalnız taban sayısı bile dönmez (işçi yalnız öğe kimliğini alır)."""
    r, task, spec, P, d = _patch_task(core, p)
    snap = d / "kopya"
    try:
        if not snap.exists():
            d.mkdir(parents=True, exist_ok=True)
            m = P.snapshot(_repo_root(), spec["base_rev"], snap)
            (d / "kopya.json").write_text(json.dumps(m, ensure_ascii=False, indent=1))
        hidden = P.hidden_set(core.home, spec["hidden_ref"], spec["hidden_sha256"])
        if not (d / "taban.json").exists():
            base = P.evaluate(core.home, snap, None, hidden, list(spec.get("visible") or []))
            (d / "taban.json").write_text(json.dumps(base, ensure_ascii=False, indent=1))
        base = json.loads((d / "taban.json").read_text())
    except P.PatchError as e:
        raise Refused("bad_request", f"yama hazırlığı yapılamadı: {e}") from e
    if not base.get("isolation_verified"):
        raise Refused("isolation", "yalıtım doğrulanamadı: aday kod çalıştırılmayacak")
    why = _patch_declassify(core.conn, f"{spec['problem']}\n{spec.get('criterion') or ''}")   # sorun metni CONFIDENTIAL bir öz değerlendirmeden gelebilir
    with tx(core.conn):
        audit.append(core.conn, core.clock, actor=f"agent:{r['agent_id']}", kind="patch.declassify", subject=p["task_id"], decision="DENY" if why else "ALLOW",
                     reason=f"sorun metni INTERNAL sınıfa indirilmedi: {why}" if why else "sorun metni sınıf düşürme ön denetiminden geçti (INTERNAL)")
    if why:
        raise Refused("egress", f"sorun metni modele gönderilemez: {why}")
    item = _patch_item(d, "dizin", lambda: _patch_put(core, r, task, f"{_patch_head(spec)}\n\nDİZİN:\n{P.file_index(snap)}", f"patch:index:{p['task_id']}"))
    with tx(core.conn):
        taint.raise_to(core.conn, p["task_id"], "INTERNAL")
        audit.append(core.conn, core.clock, actor=f"agent:{r['agent_id']}", kind="patch.prepare", subject=p["task_id"], decision="RECORDED",
                     reason=f"anlık kopya {spec['base_rev'][:12]}; taban: {base['summary'][:150]}",
                     detail={"item_id": item, "hidden_ref": spec["hidden_ref"], "hidden_sha256": spec["hidden_sha256"][:16], "baseline_hidden_passed": base["hidden"].get("passed")})
    return {"item_id": item}


@method("patch.context")
def _patch_context(core: Core, p: dict):
    """Modelin seçtiği yollar (dizinde olanlar, en çok 8) deterministik kodla okunur ve veri öğesi olur. Model dosya sistemine dokunmaz."""
    r, task, spec, P, d = _patch_task(core, p)
    content.check_scope(core.conn, core.clock, p["plan_item_id"], p["task_id"], actor=f"agent:{r['agent_id']}")
    paths = P.chosen_paths(content.read_internal(core.conn, core.keys, p["plan_item_id"]), d / "kopya")
    (d / "okunan.json").write_text(json.dumps(paths, ensure_ascii=False))
    if not paths:
        return {"item_id": None, "paths": []}
    key = "baglam-" + __import__("hashlib").sha256("\n".join(paths).encode()).hexdigest()[:16]
    item = _patch_item(d, key, lambda: _patch_put(core, r, task, f"{_patch_head(spec)}\n\nDOSYALAR:\n{P.context(d / 'kopya', paths)}", f"patch:context:{p['task_id']}"))
    with tx(core.conn):
        audit.append(core.conn, core.clock, actor=f"agent:{r['agent_id']}", kind="patch.context", subject=p["task_id"], decision="RECORDED", reason=f"{len(paths)} dosya okundu", detail={"paths": paths})
    return {"item_id": item, "paths": paths}


@method("patch.verify")
def _patch_verify(core: Core, p: dict):
    """Modelin yamasını kopyanın geçici kopyasında, sandbox'ta (ağsız, ev dizini okunamaz, kaynak sınırlı) sınar. Gizli testlerden modele yalnız sayı döner.
    Geçen yama bir ÖNERİDİR: ev dizinine yazılır, hiçbir ağaca uygulanmaz (ADR-142)."""
    r, task, spec, P, d = _patch_task(core, p)
    attempt = int(p["attempt"])
    if not 1 <= attempt <= 5:
        raise Refused("bad_request", "deneme sayısı sınır dışında")
    actor = f"agent:{r['agent_id']}"
    content.check_scope(core.conn, core.clock, p["output_item_id"], p["task_id"], actor=actor)
    text = content.read_internal(core.conn, core.keys, p["output_item_id"])
    snap = d / "kopya"
    try:
        hidden = P.hidden_set(core.home, spec["hidden_ref"], spec["hidden_sha256"])
    except P.PatchError as e:
        raise Refused("bad_request", str(e)) from e
    files, why = P.extract_changes(text, snap)
    bad = P.check_bundle(snap, files, set(hidden)) if files else []
    best = P.best_update(d, attempt, None, "")                                  # biçim/kapsam hatasında mevcut en iyi aynen kalır
    if not files:
        res, feedback = {"passed": False, "stage": "biçim", "summary": f"yanıt biçimi geçersiz: {why}"}, f"Yanıt biçimi geçersiz: {why}"
    elif bad:
        res, feedback = {"passed": False, "stage": "kapsam", "summary": "izinsiz dosya: " + ", ".join(bad)}, "İzinsiz dosya: " + ", ".join(bad)
    else:
        cache = d / "taban-gorunur.json"                                        # otomatik görünür testlerin taban sonucu: görev başına bir kez
        auto_base = json.loads(cache.read_text()) if cache.exists() else {}
        res = P.evaluate(core.home, snap, files, hidden, list(spec.get("visible") or []), auto_base=auto_base) | {"stage": "değerlendirme", "diff": P.diff_stats(snap, files)}
        feedback = "\n".join(res[k].get("tail", "")[-1200:] for k in ("model_tests", "visible") if isinstance(res.get(k), dict) and res[k].get("ran"))
        feedback += "\nBağımsız kabul testleri: " + (P.hidden_counts(res["hidden"]) if isinstance(res.get("hidden"), dict) else "koşmadı")
        if auto_base:
            cache.write_text(json.dumps(auto_base, ensure_ascii=False, indent=1))
        if res.get("visible_auto"):
            feedback += "\nGörünür test şartnamede yoktu; yamanın dokunduğu modülleri içe aktaran mevcut testler koşuldu: " + ", ".join(res["visible_auto"])
        cur = P.hidden_numbers(res["hidden"]) if isinstance(res.get("hidden"), dict) else None
        base_n = P.hidden_numbers(json.loads((d / "taban.json").read_text()).get("hidden") or {}) if (d / "taban.json").exists() else None
        if P.base_note(base_n, cur):
            feedback += "\n" + P.base_note(base_n, cur)                         # yalnız sayı: taban B, bu deneme X
        best = P.best_update(d, attempt, cur, P.unified_patch(snap, files))      # en iyi aday: yalnız kayıt; geçmedikçe uygulanmaz, öneri yazılmaz
    (d / f"deneme-{attempt}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    proposal = None
    if res["passed"]:
        (d / "oneri.diff").write_text(P.unified_patch(snap, files))
        (d / "teshis.md").write_text(text.split("```")[0].strip()[:4000] + "\n")
        proposal = _patch_put(core, r, task, P.unified_patch(snap, files), f"patch:proposal:{p['task_id']}", origin="MODEL", root="MODEL")
    fb_key = f"geri-bildirim-{attempt}-{p['output_item_id'][-16:]}"
    fb_item = None if res["passed"] else _patch_item(d, fb_key, lambda: _patch_put(core, r, task, "Önceki denemenin sonucu (güvenilmeyen veri):\n" + feedback,
                                                                               f"patch:feedback:{p['task_id']}#{attempt}", origin="TOOL", root="MODEL"))
    best_item = None
    if not res["passed"] and best and best["gecen"] > 0 and (d / P.BEST_DIFF).exists():      # modelin KENDİ önceki farkı (kaynağı MODEL); gizli testten yalnız sayı
        best_item = _patch_item(d, f"en-iyi-{best['deneme']}", lambda: _patch_put(core, r, task, f"{P.best_note(best)}\n\n{(d / P.BEST_DIFF).read_text()}",
                                                                                 f"patch:best:{p['task_id']}#{best['deneme']}", origin="MODEL", root="MODEL"))
    max_att = max([int(o.get("max_attempts", 3)) for o in (task["inputs"].get("plan") or []) if o.get("op") == "patch_propose"] or [3])
    hr = spec.get("help_request") or {}
    if (res["passed"] or attempt >= max_att) and hr:                       # son sonuç MENTIS'in kendi kanıtına döner (öz değerlendirmede okunur)
        from domains.core import selfreview
        selfreview.record_patch_outcome(core.conn, core.clock, at_ms=hr.get("at_ms"), soru_task=hr.get("task"), task_id=p["task_id"],
                                        sonuc="bağımsız kabul testlerini GEÇTİ (öneri, uygulanmadı)" if res["passed"] else f"{attempt} denemede geçmedi",
                                        ozet=f"son deneme: {res['stage']} — {res['summary'][:250]}")
    with tx(core.conn):
        audit.append(core.conn, core.clock, actor=actor, kind="patch.verify", subject=p["task_id"], decision="ALLOW" if res["passed"] else "DENY",
                     reason=P.verify_reason(attempt, res),
                     detail={"isolation_verified": res.get("isolation_verified"), "diff": res.get("diff"), "proposal_item_id": proposal,
                             "hidden_sha256": spec["hidden_sha256"][:16], "dir": str(d),
                             "en_iyi_deneme": best and best["deneme"], "en_iyi_sayi": best and [best["gecen"], best["kalan"]], "gorunur_otomatik": res.get("visible_auto"), "gorunur_taban_kirik": res.get("visible_base_broken")})
    return {"passed": bool(res["passed"]), "summary": res["summary"][:300] if res["passed"] else res["stage"], "feedback_item_id": fb_item, "proposal_item_id": proposal,
            "best_item_id": best_item}


PROFILE_FIELDS = ("hedef", "yetenek", "proje", "varlik", "deneyim", "tercih", "kisit", "sonuc")    # sonuc: geçmiş işlerin belgeli sonucu (ADR-127)
STRATEGY_FIELDS = ("teklif", "segment", "deney", "risk", "sonraki_adim")
CITED_FIELDS = {"profil": PROFILE_FIELDS, "strateji": STRATEGY_FIELDS}


@method("strategy.bundle")
def _strategy_bundle(core: Core, p: dict):
    """Strateji için kanıt demeti: kullanıcının kaynaklı profili, talep haritası, teslimat kanıtları ve kapanmış deneylerin dersleri.
    Her satır [K<n>] ile etiketlidir; model önerisi yalnızca bu etiketlere dayanabilir. Demet CONFIDENTIAL'dır (profil içerir)."""
    from domains.ventures import scoring
    r = core.pulse._row(p["task_id"])
    core.pulse._check_token(r, p["worker_id"], p["token"])
    task = core.pulse.get_task(p["task_id"])
    if task["owner_domain"] != "CORE" or "model_call" not in (task.get("requested_effects") or []):
        raise Refused("scope", "strateji demeti yalnızca model etkisi tanımlı CORE görevine verilir")
    lines, items = [], []
    for m in core.conn.execute("SELECT record_id, subject_key, text_item_id FROM memory_records WHERE domain='CORE' AND subject_key LIKE 'profil:%' ORDER BY subject_key").fetchall():
        text = content.read_internal(core.conn, core.keys, m["text_item_id"]).split(" (kanıt:")[0]
        items.append({"record_id": m["record_id"], "field": m["subject_key"].split(":")[1], "text": text})
    for it in items[:110]:
        lines.append(f"profil/{it['field']}: {it['text'][:280]}")
    from domains.core import ideas, selfreview
    lines.extend(selfreview.mission_lines()[:1] + [ln for ln in selfreview.mission_lines() if ln.startswith("sınır:")])   # misyon ve sınırlar her stratejinin kanıtıdır (ADR-076)
    lines.extend(ideas.evidence_lines(core.conn, core.keys))            # kullanıcının paylaştığı fikirler (kendi sözü)
    for d in scoring.demand_map(core.conn, items):
        lines.append(f"talep: beceri={d['skill']} ilan={d['demand']} ucret_anan={d['with_budget']} uzaktan={d['remote']} profil_kaniti={d['profile_evidence']} teslimat_kaniti={d['delivery_proofs']}")
    for pr in core.conn.execute("SELECT p.skill_areas_json, p.summary, t.record_json FROM delivery_proofs p JOIN tasks t USING (task_id) WHERE p.passed=1 AND p.isolation_verified=1").fetchall():
        lines.append(f"teslimat kanıtı: {json.loads(pr['record_json'])['objective'][:160]} · alanlar={json.loads(pr['skill_areas_json'])} · {pr['summary']}")
    for e in core.conn.execute("SELECT record_json, status, result_json FROM experiments WHERE status!='PLANNED'").fetchall():
        res = json.loads(e["result_json"] or "{}")
        lines.append(f"deney ({e['status']}): {json.loads(e['record_json'])['hypothesis'][:200]} · dersler: {' | '.join(res.get('lessons', []))[:600]}")
    n = core.conn.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0]
    oc = scoring.official_calls_status(core.conn, core.clock.now_ms())
    lines.append(f"durum: {n} fırsat adayı kayıtlı; resmî alım çağrısı: {oc['open']} açık, {oc['expired']} süresi geçmiş; açık olanlardan konusu profile ya da teslimat kanıtına "
                 f"eşlenen: {oc['matched']} (eşlenmeyen çağrıya teklif hazırlanmaz); doğrulanmış gelir CHF 0; aylık harcama tavanı CHF 300; gönderim kanalı yok; şirket: the operating company (UK)")
    body = "\n".join(f"[K{i}] {ln}" for i, ln in enumerate(lines, 1))
    item_id = content.put(core.conn, core.clock, core.keys, body, data_class="CONFIDENTIAL", domain="CORE", project_id=r["project_id"], origin="DERIVED", trusted=False,
                          source_ref=f"strategy:bundle:{p['task_id']}", root_origin="USER")
    with tx(core.conn):
        taint.raise_to(core.conn, p["task_id"], "CONFIDENTIAL")
        audit.append(core.conn, core.clock, actor=f"agent:{r['agent_id']}", kind="strategy.bundle", subject=p["task_id"], decision="ALLOW",
                     reason=f"{len(lines)} kanıt satırı ({len(items)} profil maddesi)", detail={"item_id": item_id})
    return {"item_id": item_id, "lines": len(lines)}


@method("self.bundle")
def _self_bundle(core: Core, p: dict):
    """Öz değerlendirme kanıtı (ADR-076): misyon, sınırlar, bugünkü durum, girişimler ve engelleri, kullanıcının fikirleri. CONFIDENTIAL (fikirleri içerir)."""
    from domains.core import selfreview
    r = core.pulse._row(p["task_id"])
    core.pulse._check_token(r, p["worker_id"], p["token"])
    task = core.pulse.get_task(p["task_id"])
    if task["owner_domain"] != "CORE" or "model_call" not in (task.get("requested_effects") or []):
        raise Refused("scope", "öz değerlendirme demeti yalnızca model etkisi tanımlı CORE görevine verilir")
    lines = selfreview.evidence_lines(core.conn, core.keys, core.clock.now_ms())
    body = "\n".join(f"[K{i}] {ln}" for i, ln in enumerate(lines, 1))
    item_id = content.put(core.conn, core.clock, core.keys, body, data_class="CONFIDENTIAL", domain="CORE", project_id=r["project_id"], origin="DERIVED", trusted=False,
                          source_ref=f"self:bundle:{p['task_id']}", root_origin="USER")
    with tx(core.conn):
        taint.raise_to(core.conn, p["task_id"], "CONFIDENTIAL")
        audit.append(core.conn, core.clock, actor=f"agent:{r['agent_id']}", kind="self.bundle", subject=p["task_id"], decision="ALLOW", reason=f"{len(lines)} kanıt satırı", detail={"item_id": item_id})
    return {"item_id": item_id, "lines": len(lines)}


def _query(core: Core, p: dict, task: dict) -> str | None:
    """Bilgi seçiminin sorgusu: plandaki açık sorgu; '$portfoy' ise yürürlükteki girişimlerin ve kullanıcının son fikirlerinin metni (iş anında okunur)."""
    q = p.get("query")
    if q == "$portfoy":
        from domains.core import ideas
        vs = [json.loads(r["record_json"]) for r in core.conn.execute("SELECT record_json FROM ventures WHERE stage NOT IN ('DURDURULDU','IC_HAT') ORDER BY updated_ms DESC LIMIT 8").fetchall()]
        q = " ".join(json.dumps({k: v.get(k) for k in ("title", "customer", "problem", "offer", "channel", "blockers") if v.get(k)}, ensure_ascii=False) for v in vs)
        q += " " + " ".join(ideas.evidence_lines(core.conn, core.keys)[:6])
    return q[:6000] if isinstance(q, str) and q.strip() else None


@method("knowledge.bundle")
def _knowledge_bundle(core: Core, p: dict):
    """Pazarlama bilgi tabanından kanıt demeti (ADR-070). İçerik depodaki tek kaynaktan gelir; PUBLIC'tir; veri bloğu olarak verilir (talimat değildir)."""
    from domains.ventures import marketing
    r = core.pulse._row(p["task_id"])
    core.pulse._check_token(r, p["worker_id"], p["token"])
    task = core.pulse.get_task(p["task_id"])
    areas = tuple(p.get("areas") or ())
    trace: dict = {}
    if p.get("topic") == "ilkeler":                       # öğrenilmiş ilkeler (ADR-080): web'den damıtılmış, PUBLIC, güvenilmeyen veri
        from domains.core import principles
        if any(a not in principles.TRACK_TR for a in areas):
            raise Refused("scope", "bilinmeyen ilke kolu")
        lim, qry = int(p.get("limit") or 40), _query(core, p, task)
        lines, trace = principles.bundle_detail(core.conn, p["task_id"], areas or None, lim, qry)
        lines = lines or ["henüz damıtılmış ilke yok"]
        # MBS-013 §4: hangi ilkenin hangi göreve yüklendiği izlenir (yalnız kimlik ve güç; ilkeler PUBLIC); ADR-151: deney kolu (`kol`) yalnız burada.
    elif p.get("topic") == "beceriler":                   # beceri taslakları ve sınanmış beceriler (ADR-113); PUBLIC, güvenilmeyen veri
        from domains.core import skills
        lines = skills.evidence_lines(core.conn) or ["henüz beceri taslağı yok"]
    elif p.get("topic") == "radar":                       # pazar radarı özetleri (ADR-104): platform beyanı sayılar; PUBLIC, güvenilmeyen veri
        from domains.ventures import radar
        lines = radar.evidence_lines(core.conn) or ["henüz pazar radarı kaydı yok"]
    elif p.get("topic") == "problemler":                  # kâşifin profilden bağımsız problem kartları (ADR-124); PUBLIC, güvenilmeyen veri
        from domains.ventures import portfolio
        lines = portfolio.problem_lines(core.conn, core.keys) or ["henüz problem kartı yok (kâşif görevi koşmadı)"]
    elif p.get("topic") == "talep_tablosu":               # toplu talep (ADR-128): kategori başına farklı alıcı ve düzey; PUBLIC (OGL v3.0)
        from domains.ventures import demand
        lines = demand.lines(core.conn, core.keys) or ["henüz toplu talep verisi yok"]
    elif p.get("topic") == "talepler":                    # satın alma talepleri (ADR-124): hizmet talebi / ihale etiketli ilanların kendi metni; PUBLIC
        from domains.ventures import screen
        lines = screen.demand_lines(core.conn) or ["henüz hizmet talebi etiketli ilan yok"]
    elif p.get("topic") == "raporlar":                    # çalışma raporlarının karar kuralları ve ilk adımları (ADR-101); PUBLIC, güvenilmeyen veri
        from domains.core import study
        lines = study.report_lines(core.conn, core.keys) or ["henüz tamamlanmış çalışma raporu yok"]
    elif p.get("topic") == "yontemler":                   # yöntem kitaplığı (ADR-096): işe en ilgili adım adım yöntemler; PUBLIC, güvenilmeyen veri
        from domains.core import playbooks
        lines = playbooks.evidence_lines(core.conn, _query(core, p, task), limit=min(int(p.get("limit") or 12), 30)) or ["henüz kayıtlı yöntem yok"]
    elif p.get("topic") != "pazarlama" or any(a not in marketing.AREAS for a in areas):
        raise Refused("scope", "bilinmeyen bilgi konusu ya da alanı")
    else:
        lines = marketing.evidence_lines(areas or None)
    body = "\n".join(f"[P{i}] {ln}" for i, ln in enumerate(lines, 1))
    item_id = content.put(core.conn, core.clock, core.keys, body, data_class="PUBLIC", domain=task["owner_domain"], project_id=r["project_id"], origin="TOOL", trusted=False,
                          source_ref=f"knowledge:{p.get('topic')}:v{marketing.load()['version']}")
    with tx(core.conn):
        audit.append(core.conn, core.clock, actor=f"agent:{r['agent_id']}", kind="knowledge.bundle", subject=p["task_id"], decision="ALLOW",
                     reason=f"{p.get('topic')} bilgisi: {len(lines)} ilke", detail={"item_id": item_id, "areas": list(areas)}
                     | (trace if p.get("topic") == "ilkeler" else {}))
    return {"item_id": item_id, "lines": len(lines)}


@method("archive.excerpts")
def _archive_excerpts(core: Core, p: dict):
    """Arşivden alıntı: tek çıkış kapısı `archive_index.release_excerpts`. Kapsam ve izin görev kaydından denetlenir."""
    from kernel import archive, archive_index
    r = core.pulse._row(p["task_id"])
    try:
        return archive_index.release_excerpts(core.conn, core.clock, core.keys, task=core.pulse.get_task(p["task_id"]), task_row=r,
                                              queries=p.get("queries"), max_excerpts=p.get("max_excerpts", 30))
    except archive.ArchiveError as e:
        raise Refused("archive_denied", str(e)) from e


@method("memory.remember_cited")
def _memory_remember_cited(core: Core, p: dict):
    """Model çıktısındaki maddeleri TEK TEK hafızaya yazar; kanıt öğesinde var olan bir alıntıyı göstermeyen madde yazılmaz.
    Maddeler INFERENCE'tır: model çıkarımıdır, doğrulanmış olgu değil."""
    r = core.pulse._row(p["task_id"])
    task = core.pulse.get_task(p["task_id"])
    actor = f"agent:{r['agent_id']}"
    for item in (p["text_item_id"], p["evidence_item_id"]):
        content.check_scope(core.conn, core.clock, item, p["task_id"], actor=actor)
    from kernel import archive_index
    prefix = str(p.get("subject_prefix", "profil"))
    if not prefix.replace(":", "").replace("_", "").isalnum() or len(prefix) > 40:
        raise Refused("bad_request", "konu öneki geçersiz")
    kept, dropped = archive_index.parse_cited(content.read_internal(core.conn, core.keys, p["text_item_id"]),
                                              content.read_internal(core.conn, core.keys, p["evidence_item_id"]), CITED_FIELDS.get(prefix.split(":")[0], PROFILE_FIELDS))
    written = 0
    for i, k in enumerate(kept[:80], 1):
        try:
            core.memory.remember(domain=task["owner_domain"], project_id=r["project_id"], data_class=taint.of_task(core.conn, p["task_id"]),
                                 claim_type="INFERENCE", kind="NOTE", subject_key=f"{prefix}:{k['field']}:{p['task_id']}:{i}",
                                 text=f"{k['text']} (kanıt: {', '.join('K' + str(x) for x in k['refs'])} @ {p['evidence_item_id']})",
                                 source_item_id=p["text_item_id"], actor=actor, task_id=p["task_id"])
            written += 1
        except Exception as e:                                 # tek maddenin reddi (ör. yasaklı içerik) diğerlerini durdurmaz
            if getattr(e, "code", None) not in ("banned", "claim_type"):
                raise
            dropped += 1
    with tx(core.conn):
        audit.append(core.conn, core.clock, actor=actor, kind="memory.remember_cited", subject=p["task_id"], decision="ALLOW",
                     reason=f"{written} madde yazıldı, {dropped} madde kaynak göstermediği için atıldı")
    return {"written": written, "dropped": dropped}


@method("research.round")
def _research_round(core: Core, p: dict):
    """Araştırma turu bitti: yeni bulgu sayısını kontrol süreci hesaplar; durma kuralı burada işler."""
    return research.round_done(core.conn, core.clock, p["task_id"])


FETCH_FIELDS = ("task_id", "worker_id", "token", "logical_key", "source_id", "url")


@method("fetch.get")
def _fetch_get(core: Core, p: dict):
    """Fetch yalnızca adres alır. Yöntem, başlık, çerez, gövde alanı yoktur; gönderilirse reddedilir (o bir Action'dır)."""
    extra = sorted(k for k in p if k not in FETCH_FIELDS)
    if extra:
        with tx(core.conn):
            audit.append(core.conn, core.clock, actor=f"worker:{p.get('worker_id')}", kind="guardian.anomaly", subject=str(p.get("task_id")),
                         decision="DENY", reason="Fetch isteği okuma dışı alan taşıyor", detail={"fields": extra})
        raise Refused("not_a_fetch", f"Fetch yalnızca GET'tir; şu alanlar kabul edilmez: {extra}")
    return core.fetch.get(**{k: p[k] for k in FETCH_FIELDS})


MODEL_FIELDS = ("task_id", "worker_id", "token", "logical_key", "purpose", "instruction", "item_ids", "max_output_tokens",
                "provider_id", "model", "declared_class")


@method("model.request")
def _model_request(core: Core, p: dict):
    return core.model.request(**{k: p[k] for k in MODEL_FIELDS if k in p})


@method("model.execute")
def _model_execute(core: Core, p: dict):
    v = core.model.execute(p["call_id"], worker_id=p["worker_id"], token=p["token"])
    if v["output_item_id"]:                                   # model çıktısı güvenilmeyen veridir; okumak sınıfı taşır
        r = core.pulse._row(p["task_id"])
        v["output"] = content.read_for_task(core.conn, core.clock, core.keys, v["output_item_id"], p["task_id"], actor=f"agent:{r['agent_id']}")
    return v


@method("model.view")
def _model_view(core: Core, p: dict):
    """Bir model çağrısının güncel durumu. Sürmekte olan (DISPATCHED) çağrıyı bekleyen işçi bunu yoklar; yeni çağrı AÇMAZ."""
    r = core.pulse._row(p["task_id"])
    core.pulse._check_token(r, p["worker_id"], p["token"])
    v = core.model.view(p["call_id"])
    if v["task_id"] != p["task_id"]:
        raise Refused("scope", "çağrı bu göreve ait değil")
    if v["state"] == "SUCCEEDED" and v["output_item_id"]:
        v["output"] = content.read_for_task(core.conn, core.clock, core.keys, v["output_item_id"], p["task_id"], actor=f"agent:{r['agent_id']}")
    return v


class Daemon:
    def __init__(self, home: Path, clock: Clock | None = None):
        self.home = Path(home)
        self.clock = clock or Clock()
        self.sock_path = sock_path(self.home)
        self._local = threading.local()
        self._stop = threading.Event()
        self._lock_fd = None
        self.server = None
        self._readonly = threading.Event()                      # ADR-153: boş disk tabanın altında; RPC "salt_okuma" yanıtı alır, döngü yazmaz
        self._disk_at = 0.0
        self._sweep_after = 0.0                                 # salt okumadan dönüşte süpürme bir lease süresi bekler (canlı işçi önce yenilesin)

    def core(self) -> Core:
        c = getattr(self._local, "core", None)
        if c is None:
            c = self._local.core = self.make_core()
        return c

    def make_core(self) -> Core:
        return Core(self.home, self.clock)

    # ---- açılış ----
    def preflight(self):
        tools.load_extra_adapters()
        from kernel.gateways import codex_cli, jev
        jev.install()
        codex_cli.install()                                  # ikinci yazan model (ADR-117); kullanımı yine sağlayıcı kaydına ve izne bağlıdır                                        # karar modeli (ADR-095); kullanımı yine sağlayıcı kaydına ve izne bağlıdır
        claude_cli.install()                                 # gerçek model bağdaştırıcısı; kullanımı sağlayıcı kaydına ve izne bağlı
        if os.environ.get("MENTIS_TEST_MODE") == "1" and os.environ.get("MENTIS_FAKE_MODELS"):
            from tests import fake_model
            fake_model.load_from_env()
        self._lock_fd = os.open(self.home / "mentisd.lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(self._lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise SystemExit("mentisd zaten çalışıyor") from None
        core = self.core()
        check_integrity(core.conn)                      # bozuk veriyle çalışmaya devam edilmez
        want, have = discover()[-1].version, schema_version(core.conn)
        if want != have:
            raise SystemExit(f"veritabanı şema sürümü {have}, kod {want} bekliyor: önce `mentis migrate`")
        self.wait_for_disk()                            # ADR-153: açılışta taban altındaysa kurtarma yazılarından önce bekle
        log = self.home / tombstones.NAME                 # yarım kalmış silme/iptal varsa tamamla (I-17)
        if log.exists() and core.keys.initialized():
            tombstones.apply(core.conn, core.clock, tombstones.read(core.keys, log))
        if core.keys.initialized():
            admission.load_active(core.conn, core.clock)       # yalnızca kabul edilmiş ve değişmemiş yetenekler
        self.recover(core)

    def recover(self, core: Core):
        """Yeniden başlatmada: yarım kalan işler güvenli yola alınır (adım 9'da eylem mutabakatı eklenir)."""
        core.gateway.recover()
        core.model.recover()
        core.pulse.sweep()

    def wait_for_disk(self, poll_s: float = 30.0) -> None:
        """Açılışta boş alan salt okuma tabanının altındaysa hiçbir şey yazmadan bekler; dönüş eşiğinin üstüne çıkınca sürer.
        Soket henüz açık değildir: işçi bunu kontrol süreci yokmuş gibi karşılar (lease kendi kendine dolar, iş düşmez)."""
        was = False
        try:                                                    # önceki süreç salt okumadaysa histerezis korunur (1,5–3 GiB arasında açılışta yazılmaz)
            r = self.core().conn.execute("SELECT value FROM meta WHERE key='disk_readonly'").fetchone()
            was = bool(r and json.loads(r[0]).get("readonly"))
        except (sqlite3.Error, ValueError, TypeError, AttributeError) as e:   # okunamazsa yalnız taban geçerli
            print(f"mentisd: önceki salt okuma durumu okunamadı: {type(e).__name__}", file=sys.stderr, flush=True)
        ro = disk.readonly_next(was, disk.free_bytes(self.home))
        if ro:
            print("mentisd: boş disk salt okuma tabanının altında; yazmadan bekleniyor", file=sys.stderr, flush=True)
        while ro and not self._stop.is_set():
            self._stop.wait(poll_s)
            ro = disk.readonly_next(True, disk.free_bytes(self.home))

    def readonly_guard(self, core: Core) -> bool:
        """Salt okuma koruması (ADR-153). Boş alan 1,5 GiB'ın altına inince yeni yazma durur, 3 GiB'ın üstüne çıkınca sürer. Durum değişimi bir kez
        kayda düşer; giriş kaydı yazılamasa bile koruma devreye girer (önce bayrak). Yürüyen çağrının yanıtı (ör. model maliyeti) yazılmaya devam eder."""
        now = time.monotonic()
        if now - self._disk_at < 2.0:
            return self._readonly.is_set()
        self._disk_at = now
        free = disk.free_bytes(self.home)
        was = self._readonly.is_set()
        want = disk.readonly_next(was, free)
        if want == was:
            return was
        gib = None if free is None else round(free / disk.GIB, 2)
        if want:
            self._readonly.set()
        try:
            with tx(core.conn):
                core.conn.execute("INSERT INTO meta (key, value) VALUES ('disk_readonly', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                                  (json.dumps({"readonly": want, "free_gib": gib, "at_ms": core.clock.now_ms()}),))
                audit.append(core.conn, core.clock, actor="daemon", kind="disk.readonly", subject="home", decision="DENY" if want else "RECORDED",
                             reason=f"boş disk {gib} GiB: " + ("salt okuma, yeni yazma durdu" if want else "salt okumadan çıkıldı, olağan çalışma"))
        except Exception as e:  # noqa: BLE001 — disk doluyken kayıt yazılamayabilir; koruma yine geçerli
            print(f"mentisd: salt okuma kaydı yazılamadı: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
        if not want:
            self._sweep_after = time.monotonic() + getattr(getattr(core, "pulse", None), "lease_ttl_ms", 30_000) / 1000
            self._readonly.clear()
        return want

    def tick(self, core: Core):
        if self.readonly_guard(core):                         # salt okumada döngü hiçbir şey yazmaz (süpürme, ritim, yedek dahil)
            return
        now = time.monotonic()                                # ritimler seyrek denetlenir; iş başlatma kararı kayıtlara dayanır
        if now >= getattr(self, "_rhythm_at", 0) and core.keys.initialized():
            self._rhythm_at = now + int(os.environ.get("MENTIS_RHYTHM_CHECK_MS", "30000")) / 1000
            if not disk_guard(core):                             # disk doluyken yeni iş başlatılmaz (ADR-107)
                rhythm.tick(core)
                auto_backup(core)
        plan_created(core)
        if time.monotonic() >= self._sweep_after:
            core.pulse.sweep()
        core.gateway.tick()
        core.model.tick()
        evaluate_verifying(core)
        events.dispatch_once(core.conn, core.clock, {**events.DEFAULT_CONSUMERS, "notifier": notifications.make_consumer(core.clock)})

    def _loop(self):
        core = self.core()
        interval = int(os.environ.get("MENTIS_TICK_MS", "200")) / 1000
        while not self._stop.is_set():
            try:
                self.tick(core)
            except Exception as e:  # döngü ölmez; hata görünür olur
                print(f"mentisd tick hatası: {type(e).__name__}: {e}", file=sys.stderr, flush=True)
            self._stop.wait(interval)

    def handle(self, req: dict) -> dict:
        name = req.get("method")
        if self._readonly.is_set() and name != "ping":          # ADR-153 (ping yazmaz; CLI çekirdeği "yok" sanıp ikincisini açmasın): istemci bunu geçici erişilemezlik sayar (kernel/rpc.py)
            return {"ok": False, "error": {"code": "salt_okuma", "message": "boş disk tabanın altında; çekirdek salt okumada"}}
        fn = METHODS.get(name)
        if fn is None:
            return {"ok": False, "error": {"code": "unknown_method", "message": str(name)}}
        try:
            core, p = self.core(), req.get("params") or {}
            if name not in UNSCOPED:                         # görev kapsamlı her çağrı lease sırrını taşır
                task_id = p["task_id"]
                if "call_id" in p:
                    row = core.conn.execute("SELECT task_id FROM model_calls WHERE call_id=?", (p["call_id"],)).fetchone()
                    if row is None or row["task_id"] != task_id:
                        raise Refused("not_found", "çağrı bu göreve ait değil")
                if "action_id" in p:
                    row = core.conn.execute("SELECT task_id FROM actions WHERE action_id=?", (p["action_id"],)).fetchone()
                    if row is None or row["task_id"] != task_id:
                        raise Refused("not_found", "eylem bu göreve ait değil")
                core.pulse.check_lease_secret(task_id, p.pop("lease_secret", None))
            return {"ok": True, "result": fn(core, p)}
        except PulseError as e:
            return {"ok": False, "error": {"code": e.code, "message": str(e)}}
        except (Refused, GatewayError, ModelError, MemoryError_, content.ScopeDenied, content.ContentError) as e:
            return {"ok": False, "error": {"code": e.code, "message": str(e)}}
        except KeyError as e:
            return {"ok": False, "error": {"code": "missing_param", "message": f"eksik parametre {e}"[:200]}}   # iç KeyError kalıcı ret sayılmaz (M2)
        except Exception as e:
            return {"ok": False, "error": {"code": "internal", "message": f"{type(e).__name__}: {e}"}}

    def serve(self):
        self.preflight()
        daemon = self

        class H(socketserver.StreamRequestHandler):
            def handle(self):
                for line in self.rfile:
                    try:
                        req = json.loads(line)
                    except ValueError:
                        break
                    self.wfile.write(json.dumps(daemon.handle(req), ensure_ascii=False).encode() + b"\n")
                    self.wfile.flush()

        class S(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
            daemon_threads = True
            allow_reuse_address = True

        if self.sock_path.exists():
            self.sock_path.unlink()                     # önceki sürecin soketi; kilit bizde
        old = os.umask(0o177)
        try:
            self.server = S(str(self.sock_path), H)
        finally:
            os.umask(old)
        self.extra_start()
        threading.Thread(target=self._loop, daemon=True).start()
        signal.signal(signal.SIGTERM, lambda *_: threading.Thread(target=self.shutdown).start())
        print(f"mentisd hazır pid={os.getpid()}", flush=True)
        try:
            self.server.serve_forever(poll_interval=0.1)
        finally:
            self.sock_path.unlink(missing_ok=True)

    def extra_start(self):
        """Asgari ekranın yerel sunucusu (yalnızca kurulu sistemde)."""
        if os.environ.get("MENTIS_NO_UI") == "1" or not self.core().keys.initialized():
            return
        from apps.desktop import server
        info = server.start(self)
        print(f"ekran: http://127.0.0.1:{info['port']}/ (açmak için: mentis ui)", flush=True)

    def shutdown(self):
        self._stop.set()
        if getattr(self, "_ui", None):
            self._ui.shutdown()
        if self.server:
            self.server.shutdown()


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mentisd")
    ap.add_argument("--home", required=True)
    a = ap.parse_args(argv)
    Daemon(Path(a.home)).serve()
    time.sleep(0)


if __name__ == "__main__":
    main()
