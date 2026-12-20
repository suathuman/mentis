"""Deterministik örnek işçi (Faz 1). Veritabanını AÇMAZ; kontrol süreciyle yalnızca soketten konuşur.

İş planı task.inputs.plan içindedir (yoksa {"steps": N} tek hesap adımıdır):
  {"op": "compute", "steps": N, "step_ms": M}   özet zincirini ilerletir; sonuç çökme sayısından bağımsızdır
  {"op": "action", "key": ..., "tool": ..., "target": ..., "payload": {...}}   Action Gateway'e eylem isteği
Her adımdan sonra checkpoint alınır; yeniden başlatmada kaldığı adımdan sürer. İşçi eylemi kendisi yapmaz:
yalnızca ister; doğrulama, risk, onay ve gönderim kontrol sürecindedir.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys
import threading
import time
from pathlib import Path

from kernel.crashpoints import crashpoint
from kernel.rpc import Client, RpcError, Unreachable, sock_path


class LeaseLost(Exception):
    pass


class Parked(Exception):
    """Görev artık bu işçide değil: onay, mutabakat ya da durdurma bekliyor."""


PERMANENT_RPC = frozenset({"bad_request", "scope", "idempotency_conflict", "not_found"})   # yeniden denemeyle düzelmeyen ret kodları
MODEL_WAIT_S = float(os.environ.get("MENTIS_MODEL_WAIT_S", "600"))
MODEL_RPC_TIMEOUT_S = float(os.environ.get("MENTIS_MODEL_RPC_TIMEOUT_S", "600"))


def plan_of(inputs: dict) -> list[dict]:
    return inputs.get("plan") or [{"op": "compute", "steps": int(inputs.get("steps", 0)), "step_ms": int(inputs.get("step_ms", 0))}]


class Worker:
    def __init__(self, home: Path, worker_id: str, agent_id: str | None = None):
        self.sock = sock_path(home)
        self.worker_id, self.agent_id = worker_id, agent_id
        self.rpc = Client(self.sock)
        self.secret = None

    def _heartbeat(self, task_id: str, token: int, done: threading.Event, lost: threading.Event,
                   stop_req: threading.Event, ttl_ms: int):
        rpc = Client(self.sock)
        while not done.wait(max(0.05, ttl_ms / 3000)):
            if os.environ.get("MENTIS_WORKER_NO_HEARTBEAT") == "1":
                continue
            try:
                r = rpc.call("lease.renew", task_id=task_id, worker_id=self.worker_id, token=token, lease_secret=self.secret)
                if r.get("stop"):
                    stop_req.set()
            except Unreachable:
                continue                                   # kontrol süreci yok: lease kendi kendine dolar
            except RpcError:
                lost.set()
                return

    def call(self, method: str, **p):
        return self.rpc.call(method, worker_id=self.worker_id, lease_secret=self.secret, **p)

    def call_long(self, method: str, **p):
        """Uzun süren çağrılar (model yanıtı) için ayrı, uzun zaman aşımlı bağlantı; olağan çağrıların 30 saniyelik sınırı değişmez."""
        c = Client(self.sock, timeout=MODEL_RPC_TIMEOUT_S)
        try:
            return c.call(method, worker_id=self.worker_id, lease_secret=self.secret, **p)
        finally:
            c.close()

    def run_task(self, claim: dict) -> None:
        tid, token, task = claim["task_id"], claim["token"], claim["task"]
        self.secret = claim["lease_secret"]
        cp = claim["checkpoint"] or {}
        cp.setdefault("op_index", 0)
        cp.setdefault("next_step", 0)
        cp.setdefault("digest", hashlib.sha256(tid.encode()).hexdigest())
        cp.setdefault("log", [])
        ttl = max(100, claim["lease_expires_ms"] - int(time.time() * 1000))
        done, lost, stop_req = threading.Event(), threading.Event(), threading.Event()
        threading.Thread(target=self._heartbeat, args=(tid, token, done, lost, stop_req, ttl), daemon=True).start()
        try:
            plan = plan_of(task["inputs"])
            for idx in range(cp["op_index"], len(plan)):
                op = plan[idx]
                self._guard(tid, token, lost, stop_req)
                v = cp.setdefault("vars", {})
                if op["op"] == "compute":
                    self.compute(tid, token, op, cp, lost, stop_req)
                elif op["op"] == "action":
                    acted = self.action(tid, token, op, lost, stop_req, v)
                    if op.get("as") and acted:                   # okuma aracının sonucu sonraki adıma güvenilmeyen öğe olarak verilir
                        v[op["as"]] = {"item": self.call("action.result_item", task_id=tid, token=token, action_id=acted["action_id"])["item_id"]}
                elif op["op"] == "memory_query":
                    self.memory_query(tid, token, op, v)
                elif op["op"] == "fetch":
                    self.fetch(tid, token, op, v)
                elif op["op"] == "model":
                    self.model(tid, token, op, v)
                elif op["op"] == "remember":
                    self.remember(tid, token, op, v)
                elif op["op"] == "strategy_bundle":
                    v[op["as"]] = {"item": self.call("strategy.bundle", task_id=tid, token=token)["item_id"]}
                elif op["op"] == "self_bundle":
                    v[op["as"]] = {"item": self.call("self.bundle", task_id=tid, token=token)["item_id"]}
                elif op["op"] == "knowledge_bundle":
                    v[op["as"]] = {"item": self.call("knowledge.bundle", task_id=tid, token=token, topic=op["topic"], areas=op.get("areas") or [], limit=op.get("limit"), query=op.get("query"))["item_id"]}
                elif op["op"] == "deliver":
                    self.deliver(tid, token, op, v)
                elif op["op"] == "fetch_each":
                    self.fetch_each(tid, token, op, v)
                elif op["op"] == "pick_item":
                    self.pick_item(tid, token, op, v)
                elif op["op"] == "ingest_signals":
                    self.ingest_signals(tid, token, op, v)
                elif op["op"] == "archive_excerpts":
                    self.archive_excerpts(tid, token, op, v)
                elif op["op"] == "remember_cited":
                    self.remember_cited(tid, token, op, v)
                elif op["op"] == "patch_propose":
                    self.patch_propose(tid, token, op, v)
                else:
                    self.call("task.fail", task_id=tid, token=token, reason=f"bilinmeyen plan adımı: {op['op']}")
                    raise Parked(tid)
                cp["op_index"], cp["next_step"] = idx + 1, 0
                self.call("task.checkpoint", task_id=tid, token=token, data=cp)
                crashpoint(f"worker.op.{idx}.after_checkpoint")
            self.finish(tid, token, task, cp)
        finally:
            done.set()

    def _guard(self, tid: str, token: int, lost: threading.Event, stop_req: threading.Event) -> None:
        if lost.is_set():
            raise LeaseLost(tid)
        if stop_req.is_set():                              # durdurma: checkpoint zaten alındı; görevi bırak
            try:
                self.call("task.pause", task_id=tid, token=token)
            except RpcError:
                pass
            raise Parked(tid)

    def compute(self, tid, token, op, cp, lost, stop_req) -> None:
        for i in range(cp["next_step"], int(op.get("steps", 0))):
            self._guard(tid, token, lost, stop_req)
            time.sleep(int(op.get("step_ms", 0)) / 1000)
            cp["digest"] = hashlib.sha256(f"{cp['digest']}:{len(cp['log'])}".encode()).hexdigest()
            cp["log"].append({"step": len(cp["log"]), "pid": os.getpid()})
            cp["next_step"] = i + 1
            crashpoint(f"worker.step.{i}.before_checkpoint")
            self.call("task.checkpoint", task_id=tid, token=token, data=cp)
            crashpoint(f"worker.step.{i}.after_checkpoint")

    # ---- Faz 2 adımları: hepsi kontrol sürecinin geçitlerinden; işçi ağa, veritabanına, modele doğrudan dokunmaz ----
    def _fail(self, tid, token, reason):
        self.call("task.fail", task_id=tid, token=token, reason=reason)
        raise Parked(tid)

    def memory_query(self, tid, token, op, v) -> None:
        recs = self.call("memory.query", task_id=tid, token=token, subject_key=op.get("subject_key"), text=op.get("text"))
        if not recs:
            self._fail(tid, token, f"hafızada kayıt bulunamadı: {op.get('subject_key') or op.get('text')}")
        r = recs[0]                                            # yürürlükteki kayıt; eskisi güncel diye dönmez
        v[op["as"]] = {"text": r["text"], "record_id": r["record_id"], "item": r["text_item_id"], "contradicts": r["contradicts"]}

    def fetch(self, tid, token, op, v) -> None:
        r = self.call("fetch.get", task_id=tid, token=token, logical_key=op["key"], source_id=op["source_id"], url=op["url"])
        if r["state"] != "DONE":
            self._fail(tid, token, f"kaynak okunamadı: {r['reason']}")
        v[op["as"]] = {"item": r["item_id"]}

    def model(self, tid, token, op, v) -> None:
        items = [v[i[1:]]["item"] if i.startswith("$") else i for i in op.get("items", [])]   # "$ad": önceki adımın çıktısı; yoksa içerik kimliği (kapsamı geçit denetler)
        for attempt in (1, 2):                                 # yanıtı kaybolan çağrı körlemesine yinelenmez: en çok bir yeni kayıt
            r = self.call("model.request", task_id=tid, token=token, logical_key=f"{op['key']}#{attempt}", purpose=op.get("purpose", "core"),
                          instruction=op["instruction"], item_ids=items, max_output_tokens=int(op.get("max_output_tokens", 256)),
                          **{k: op[k] for k in ("provider_id", "model") if op.get(k)})
            crashpoint("worker.model.after_request")
            if r["state"] == "AUTHORIZED":
                try:
                    r = self.call_long("model.execute", task_id=tid, token=token, call_id=r["call_id"])
                except Unreachable:                            # bağlantı koptu; çağrı kontrol sürecinde sürüyor olabilir: durumunu sor
                    r = self.call("model.view", task_id=tid, token=token, call_id=r["call_id"])
                if r.get("deferred"):                          # ADR-139: pay dolu, çağrı gönderilmedi; görev sırada bekler, deneme hakkı harcanmaz
                    raise Parked(tid)
            # Çağrı zaten sürüyorsa (önceki bağlantı koptu ama sağlayıcı çalışıyor) BEKLE: ikinci, ücretli bir çağrı açma.
            waited = time.monotonic() + MODEL_WAIT_S
            while r["state"] in ("DISPATCHED", "RESERVED") and time.monotonic() < waited:
                time.sleep(1.0)
                r = self.call("model.view", task_id=tid, token=token, call_id=r["call_id"])
            if r["state"] in ("DISPATCHED", "RESERVED"):
                self._fail(tid, token, "model çağrısı beklenen sürede sonuçlanmadı; yeni çağrı açılmadı")
            if r["state"] == "SUCCEEDED":
                out = r.get("output") or self.call("content.read", task_id=tid, token=token, item_id=r["output_item_id"])
                v[op["as"]] = {"text": out["text"], "item": r["output_item_id"]}
                return
            if r["state"] == "WAITING_APPROVAL":
                raise Parked(tid)
            if r["state"] in ("DENIED", "EXPIRED", "CANCELLED"):
                self._fail(tid, token, f"model çağrısı reddedildi: {r['reason']}")
        self._fail(tid, token, "model çağrısı iki denemede sonuç vermedi")

    def deliver(self, tid, token, op, v) -> None:
        """İş üret → kabul testlerini kontrol sürecine koştur → geçmediyse test çıktısıyla yeniden dene (sınırlı).
        İşçi testleri görmez; yalnızca geçti/kaldı ve bir geri bildirim öğesi kimliği alır."""
        feedback, last = None, "deneme yapılmadı"
        for attempt in range(1, int(op.get("max_attempts", 3)) + 1):
            if feedback:
                v["_geri_bildirim"] = {"item": feedback}
            ladder = op.get("model_ladder") or []                 # önce ucuz model; geçmezse bir üst basamak (EVOLUTION ölçümüne dayanır)
            pick = {"provider_id": op.get("provider_id"), "model": ladder[min(attempt, len(ladder)) - 1]} if ladder else {}
            self.model(tid, token, {**pick, "key": f"{op['key']}:a{attempt}", "purpose": op.get("purpose", "core"), "instruction": op["instruction"],
                                    "items": list(op.get("items", [])) + (["$_geri_bildirim"] if feedback else []),
                                    "max_output_tokens": int(op.get("max_output_tokens", 3000)), "as": "_uretim"}, v)
            r = self.call("delivery.verify", task_id=tid, token=token, output_item_id=v["_uretim"]["item"], attempt=attempt)
            last = r["summary"]
            if r["passed"]:
                v[op["as"]] = {"item": r["code_item_id"], "proof": r["proof_id"]}
                return
            feedback = r["feedback_item_id"]
        self._fail(tid, token, f"kabul testleri geçmedi: {last}")

    def patch_propose(self, tid, token, op, v) -> None:
        """Yama önerisi (ADR-142): dizin → modelin dosya seçimi → bağlam → yama → bağımsız değerlendirme, sınırlı deneme.
        Her model çağrısı Model Gateway'den geçer (pay denetimi, ADR-139); işçi kopyaya, gizli testlere ve ev dizinine dokunmaz."""
        pick = {k: op[k] for k in ("provider_id", "model") if op.get(k)}
        try:
            prep = self.call_long("patch.prepare", task_id=tid, token=token)
        except Unreachable:                                    # ADR-153: çekirdek geçici yok / salt okumada; görev düşürülmez
            raise
        except RpcError as e:                                  # gizli test değişmiş, yalıtım doğrulanamadı, kopya kurulamadı: dürüstçe başarısız
            self._fail(tid, token, f"yama değerlendirmesi kurulamadı: {e}")
        self.model(tid, token, {**pick, "key": f"{op['key']}:plan", "purpose": op.get("purpose", "core"), "instruction": op["plan_instruction"],
                                "items": [prep["item_id"]], "max_output_tokens": 1500, "as": "_yama_plan"}, v)
        ctx = self.call("patch.context", task_id=tid, token=token, plan_item_id=v["_yama_plan"]["item"])
        if not ctx["item_id"]:
            self._fail(tid, token, "model dizinden geçerli dosya seçmedi")
        feedback, best, last = None, None, "deneme yapılmadı"
        for attempt in range(1, int(op.get("max_attempts", 3)) + 1):
            self.model(tid, token, {**pick, "key": f"{op['key']}:a{attempt}", "purpose": op.get("purpose", "core"), "instruction": op["patch_instruction"],
                                    "items": [ctx["item_id"]] + ([best] if best else []) + ([feedback] if feedback else []), "max_output_tokens": int(op.get("max_output_tokens", 8000)), "as": "_yama"}, v)
            r = self.call_long("patch.verify", task_id=tid, token=token, output_item_id=v["_yama"]["item"], attempt=attempt)
            last = r["summary"]
            if r["passed"]:
                v[op["as"]] = {"item": r["proposal_item_id"]}
                return
            feedback, best = r["feedback_item_id"], r.get("best_item_id")       # sonraki deneme: bağlam + modelin kendi en iyi adayı + son geri bildirim
        self._fail(tid, token, f"yama bağımsız kabul testlerinden geçmedi ({last})")

    def fetch_each(self, tid, token, op, v) -> None:
        """Bir JSON öğesindeki kimlik listesini açar ve her kimlik için kaynaktan okur. Kimlikler kontrol sürecinden gelir
        (yalnızca tam sayılar); adres şablonu plandan gelir. Kaynağın dakikalık sınırının altında kalacak hızda ilerler."""
        ids = self.call("content.json_ints", task_id=tid, token=token, item_id=v[op["from"][1:]]["item"], field=op["field"], limit=int(op.get("max", 50)))
        pause, items, failed = float(op.get("pause_s", 0)), [], 0
        for i in ids:
            r = self.call("fetch.get", task_id=tid, token=token, logical_key=f"{op['key']}:{i}", source_id=op["source_id"], url=op["url_template"].format(id=i))
            if r["state"] == "DONE":
                items.append(r["item_id"])
            else:
                failed += 1
                if r["state"] == "DENIED" and ("research_limit" in r["reason"] or "stopped" in r["reason"]):
                    break                                      # sınır doldu ya da durduruldu: eldekiyle devam
            if pause:
                time.sleep(pause)
        if not items:
            self._fail(tid, token, f"listeden hiçbir öğe okunamadı ({failed} başarısız)")
        v[op["as"]] = {"items": items, "item": items[0]}

    def pick_item(self, tid, token, op, v) -> None:
        r = self.call("content.pick_item", task_id=tid, token=token, item_ids=v[op["from"][1:]]["items"], field=op["field"], contains=op["contains"])
        if not r["item_id"]:
            self._fail(tid, token, f"aranan öğe bulunamadı: {op['contains']}")
        v[op["as"]] = {"item": r["item_id"]}

    def ingest_signals(self, tid, token, op, v) -> None:
        r = self.call("ventures.ingest_signals", task_id=tid, token=token, item_ids=v[op["from"][1:]].get("items") or [v[op["from"][1:]]["item"]], parser=op["parser"],
                      source_id=op["source_id"], venture_id=op.get("venture_id", "VEN-KESIF"))
        v[op.get("as", "sinyaller")] = {"stats": r}

    def archive_excerpts(self, tid, token, op, v) -> None:
        try:
            r = self.call("archive.excerpts", task_id=tid, token=token, queries=op["queries"], max_excerpts=int(op.get("max", 30)))
        except Unreachable:
            raise
        except RpcError as e:
            self._fail(tid, token, f"arşiv alıntısı verilmedi: {e}")
        v[op["as"]] = {"item": r["item_id"]}

    def remember_cited(self, tid, token, op, v) -> None:
        r = self.call("memory.remember_cited", task_id=tid, token=token, text_item_id=v[op["text_from"][1:]]["item"],
                      evidence_item_id=v[op["evidence"][1:]]["item"], subject_prefix=op.get("subject_prefix", "profil"))
        if not r["written"]:
            self._fail(tid, token, "model çıktısında kaynak gösteren tek madde yok")

    def remember(self, tid, token, op, v) -> None:
        src = v[op["source"][1:]]
        try:
            self.call("memory.remember", task_id=tid, token=token, claim_type=op["claim_type"], kind=op.get("kind", "NOTE"),
                      subject_key=op["subject_key"], text=v[op["text_from"][1:]]["text"], source_item_id=src["item"])
        except RpcError as e:
            if e.code != "banned":
                raise

    def action(self, tid, token, op, lost, stop_req, v=None) -> None:
        payload = dict(op.get("payload") or {})
        if "content_template" in payload:                      # içerik önceki adımların çıktısından kurulur
            payload["content"] = payload.pop("content_template").format(**{k: x.get("text", "") for k, x in (v or {}).items()})
        if op.get("target") is not None:
            payload.setdefault("target", op["target"])
        req = {"task_id": tid, "token": token, "tool": op["tool"], "payload": payload, "logical_key": op["key"],
               "target_ref": op.get("target"), "external_account_ref": op.get("account"), "risk_hint": op.get("risk_hint")}
        while True:
            self._guard(tid, token, lost, stop_req)
            try:
                v = self.call("action.propose", **req)
                crashpoint("worker.action.after_propose")
                if v["state"] in ("AUTHORIZED", "RESERVED"):
                    v = self.call("action.execute", task_id=tid, token=token, action_id=v["action_id"])
                    crashpoint("worker.action.after_execute")
            except RpcError as e:
                if e.code == "max_attempts":
                    self.call("task.fail", task_id=tid, token=token, reason=str(e))
                    raise Parked(tid) from e
                raise
            st = v["state"]
            if st == "FINALIZED" and v["outcome"] == "SUCCEEDED":
                return v
            if st in ("FINALIZED", "EXPIRED", "CANCELLED"):   # etki yok: yeni deneme yeni kayıttır
                continue
            if st == "DENIED":
                self.call("task.fail", task_id=tid, token=token, reason=f"eylem reddedildi: {v['reason']}")
                raise Parked(tid)
            if st == "PAUSED":
                stop_req.set()
                time.sleep(0.1)
                continue
            raise Parked(tid)                                 # WAITING_APPROVAL, UNKNOWN: görev başka durumda bekliyor

    def finish(self, tid: str, token: int, task: dict, cp: dict) -> None:
        if "result_artifact" in task["evidence_required"]:
            self.call("evidence.add", task_id=tid, token=token, kind="result_artifact",
                      content_hash="sha256:" + cp["digest"], location=f"checkpoint:{len(cp['log'])}")
        self.call("task.finish", task_id=tid, token=token)

    def loop(self, max_tasks: int | None = None, idle_exit: bool = False) -> int:
        done = 0
        while max_tasks is None or done < max_tasks:
            try:
                claim = self.rpc.call("task.claim", worker_id=self.worker_id, agent_id=self.agent_id)
            except Unreachable:
                time.sleep(0.2)
                continue
            if not claim:
                if idle_exit:
                    return done
                time.sleep(0.1)
                continue
            try:
                self.run_task(claim)
                done += 1
            except (LeaseLost, Unreachable, Parked):
                time.sleep(0.1)                            # görev başka bir denemeyle ya da olaydan sonra sürer
            except RpcError as e:
                print(f"işçi: {claim['task_id']} bırakıldı: {e.code}: {str(e.message)[:200]}", file=sys.stderr, flush=True)
                if e.code in PERMANENT_RPC:                     # 20.11.2026: kalıcı ret (ör. talimat sınırı aşıldı) görevi bırakıyordu; görev RUNNING kalıp
                    try:                                        # lease dolunca yeniden alınıyor, sonsuz döngüye giriyordu. Kalıcı ret görevi dürüstçe düşürür.
                        self.call("task.fail", task_id=claim["task_id"], token=claim["token"], reason=f"kalıcı ret: {e}"[:300])
                    except RpcError:
                        pass                                    # lease zaten gitmişse süpürücü sınırı (MAX_IDLE_RECOVERIES) devreye girer
                time.sleep(0.2)
        return done


def main(argv=None):
    ap = argparse.ArgumentParser(prog="mentis-worker")
    ap.add_argument("--home", required=True)
    ap.add_argument("--worker-id", default=f"mac-local-{os.getpid()}")
    ap.add_argument("--agent-id")
    ap.add_argument("--max-tasks", type=int)
    ap.add_argument("--idle-exit", action="store_true")
    a = ap.parse_args(argv)
    Worker(Path(a.home), a.worker_id, a.agent_id).loop(a.max_tasks, a.idle_exit)


if __name__ == "__main__":
    main()
