"""Asgari Memory (G09–G12): karar günlüğü ve kaynaklı gerçekler; tam metin arama.

Her kayıt: veri sınıfı, kapsam (alan + proje), iddia türü, ham arşiv işaretçisi (kaynak), bağımsızlık grubu ve
geçerlilik aralığı taşır. Kapsamsız ya da kaynaksız kayıt olamaz. Memory hiçbir zaman Guardian/Pulse/Finance
kanonik kaydını yeniden yazmaz. Vektör arama yoktur (§24.5).
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from pathlib import Path

from infrastructure.backup import tombstones
from kernel import content
from kernel.clock import Clock
from kernel.guardian import audit, taint
from kernel.guardian.keys import Keys
from kernel.ids import new_id
from kernel.storage import record_always, tx

CLAIM_TYPES = ("OBSERVATION", "SOURCE_CLAIM", "USER_INSTRUCTION", "INFERENCE", "FORECAST", "HYPOTHESIS", "DECISION")
MODEL_ALLOWED = ("INFERENCE", "FORECAST", "HYPOTHESIS")           # model çıkarımı gözlem ya da talimat olamaz
EXTERNAL_ALLOWED = ("SOURCE_CLAIM", "INFERENCE", "FORECAST", "HYPOTHESIS")   # dış içerik talimat ya da karar olamaz


class MemoryError_(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _fts_query(text: str) -> str:
    words = re.findall(r"\w+", text, flags=re.UNICODE)
    return " OR ".join(f'"{w}"' for w in words) if words else '""'


class Memory:
    def __init__(self, conn: sqlite3.Connection, clock: Clock, keys: Keys, home: Path):
        self.conn, self.clock, self.keys, self.home = conn, clock, keys, Path(home)

    # ---------------------------------------------------------------- yazma
    def remember(self, *, domain: str | None, project_id: str | None, data_class: str | None, claim_type: str, kind: str,
                 subject_key: str, text: str, source_item_id: str | None, actor: str, valid_from_ms: int | None = None,
                 valid_to_ms: int | None = None, supersedes: str | None = None, root_ref: str | None = None,
                 derived_from: str | None = None, task_id: str | None = None) -> dict:
        if not domain:
            raise MemoryError_("no_scope", "kapsamsız kayıt olamaz (alan zorunlu)")
        if claim_type not in CLAIM_TYPES:
            raise MemoryError_("claim_type", f"bilinmeyen iddia türü: {claim_type}")
        if not source_item_id:
            raise MemoryError_("no_source", "kaynaksız iddia yazılamaz (ham arşiv işaretçisi zorunlu)")
        src = content.meta(self.conn, source_item_id)
        is_user = actor == "user" or actor.startswith("user:")
        root = src.get("root_origin") or src["origin"]            # türetilmiş kaynak, kökünün kısıtını taşır (iki adımlı aklama yok)
        if claim_type == "USER_INSTRUCTION" and not (is_user and root == "USER"):
            raise MemoryError_("claim_type", "USER_INSTRUCTION yalnızca kullanıcının kendi sözünden yazılır")
        if root == "MODEL" and claim_type not in MODEL_ALLOWED:
            raise MemoryError_("claim_type", f"model çıkarımı {claim_type} olarak yazılamaz; INFERENCE/HYPOTHESIS/FORECAST olur")
        if root == "FETCH" and claim_type not in EXTERNAL_ALLOWED:
            raise MemoryError_("claim_type", f"dış içerik {claim_type} olarak yazılamaz; SOURCE_CLAIM olur")
        if not is_user and claim_type in ("DECISION",) and root != "USER":
            raise MemoryError_("claim_type", "karar kaydı kullanıcı kaynağına dayanmalı")
        if not is_user and claim_type in ("OBSERVATION", "USER_INSTRUCTION", "DECISION") and root not in ("USER", "TOOL"):
            raise MemoryError_("claim_type", f"ajan, kökeni {root} olan içerikten {claim_type} yazamaz")
        if src["domain"] != domain or (src["project_id"] is not None and src["project_id"] != project_id):
            raise MemoryError_("scope", "kayıt, kaynağının kapsamı dışına yazılamaz")
        for h in (src["sha256"], _sha(text)):
            if self.conn.execute("SELECT 1 FROM banned_hashes WHERE sha256=?", (h,)).fetchone():
                raise MemoryError_("banned", "bu içerik silinmiş; yeniden içe aktarılamaz")
        cls = taint.highest(data_class if data_class is not None else taint.unknown(), src["data_class"])   # kaynağından düşük sınıf olamaz
        now = self.clock.now_ms()
        vf = now if valid_from_ms is None else valid_from_ms
        # Bağımsızlık grubu: aynı kök = tek grup. Kökü yalnızca kullanıcı/güvenilir çağıran beyan edebilir; ajan için
        # grup, kaynağın kendi kök özetinden türetilir (ajan tek kaynaktan "bağımsız" kanıt çoğaltamaz).
        chain = self.conn.execute("SELECT independence_group FROM memory_records WHERE text_item_id=?", (source_item_id,)).fetchone()
        if chain:
            group = chain["independence_group"]
        elif root_ref and is_user:
            group = "GRP-" + _sha(root_ref)[:16]
        else:
            group = "GRP-" + src["sha256"][:16]
        rid = new_id("MEM")
        with tx(self.conn):
            if supersedes:
                old = self.conn.execute("SELECT * FROM memory_records WHERE record_id=?", (supersedes,)).fetchone()
                if old is None or old["domain"] != domain or old["subject_key"] != subject_key or (old["project_id"] or "") != (project_id or ""):
                    raise MemoryError_("supersedes", "yerini aldığı kayıt aynı kapsam ve konuda olmalı")
                if old["superseded_by"] is not None:
                    raise MemoryError_("supersedes", "kayıt zaten başka bir kayıtla değiştirilmiş")
                if not is_user and old["claim_type"] in ("USER_INSTRUCTION", "DECISION"):
                    raise MemoryError_("supersedes", "kullanıcı talimatı ya da kararı yalnızca kullanıcı tarafından değiştirilir")
            text_item = content.put(self.conn, self.clock, self.keys, text, data_class=cls, domain=domain, project_id=project_id,
                                    origin="DERIVED", trusted=False, source_ref=f"memory:{rid}", root_origin=root)
            self.conn.execute(
                "INSERT INTO memory_records (record_id, domain, project_id, data_class, claim_type, kind, subject_key, text_item_id, text_sha256,"
                " source_item_id, source_sha256, independence_group, valid_from_ms, valid_to_ms, recorded_ms, supersedes, derived_from, created_by, task_id)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (rid, domain, project_id, cls, claim_type, kind, subject_key, text_item, _sha(text), source_item_id, src["sha256"], group,
                 vf, valid_to_ms, now, supersedes, derived_from, actor, task_id))
            if cls != "RESTRICTED":                              # RESTRICTED metin düz metin dizine girmez; konu anahtarıyla bulunur
                self.conn.execute("INSERT INTO memory_fts (record_id, body) VALUES (?,?)", (rid, f"{subject_key} {text}"))
            if supersedes:
                self.conn.execute("UPDATE memory_records SET superseded_by=?, valid_to_ms=MIN(COALESCE(valid_to_ms, ?), ?) WHERE record_id=?",
                                  (rid, vf, vf, supersedes))
            else:                                                # aynı konuda, yürürlükte, farklı içerik: çelişki işaretlenir, biri seçilmez
                for o in self.conn.execute(
                        "SELECT record_id, contradicts_json FROM memory_records WHERE domain=? AND subject_key=? AND record_id!=? AND superseded_by IS NULL "
                        "AND text_sha256!=? AND kind=? AND COALESCE(project_id,'')=COALESCE(?,'') AND (valid_to_ms IS NULL OR valid_to_ms>?)",
                        (domain, subject_key, rid, _sha(text), kind, project_id, vf)).fetchall():
                    self._link_contradiction(rid, o["record_id"])
            audit.append(self.conn, self.clock, actor=actor, kind="memory.write", subject=rid, decision="RECORDED", reason=f"{kind}/{claim_type}",
                         detail={"subject_key": subject_key, "class": cls, "group": group, "supersedes": supersedes})
        return self._public(self.conn.execute("SELECT * FROM memory_records WHERE record_id=?", (rid,)).fetchone(), now, with_text=False)

    def _link_contradiction(self, a: str, b: str) -> None:
        for x, y in ((a, b), (b, a)):
            cur = json.loads(self.conn.execute("SELECT contradicts_json FROM memory_records WHERE record_id=?", (x,)).fetchone()[0])
            if y not in cur:
                self.conn.execute("UPDATE memory_records SET contradicts_json=? WHERE record_id=?", (json.dumps(cur + [y]), x))

    # ---------------------------------------------------------------- okuma
    def _scope_sql(self, task_row: sqlite3.Row) -> tuple[str, tuple]:
        rec = json.loads(task_row["record_json"])              # kapsam görev KAYDINDAN: çağıranın beyanı kullanılmaz
        return "domain=? AND (project_id IS NULL OR project_id=?)", (rec["owner_domain"], task_row["project_id"])

    def _status(self, r: sqlite3.Row, at_ms: int) -> str:
        if r["valid_from_ms"] > at_ms:
            return "FUTURE"
        if r["valid_to_ms"] is not None and r["valid_to_ms"] <= at_ms:
            return "PAST"
        return "CURRENT"

    def _public(self, r: sqlite3.Row, at_ms: int, with_text: bool = True) -> dict:
        out = {k: r[k] for k in ("record_id", "domain", "project_id", "data_class", "claim_type", "kind", "subject_key", "independence_group",
                                 "valid_from_ms", "valid_to_ms", "recorded_ms", "supersedes", "superseded_by", "source_item_id", "source_sha256",
                                 "text_item_id")}
        out["status"] = self._status(r, at_ms)
        out["contradicts"] = json.loads(r["contradicts_json"])
        if with_text:
            out["text"] = content.read_internal(self.conn, self.keys, r["text_item_id"])
        return out

    def query(self, task_id: str, *, text: str | None = None, subject_key: str | None = None, as_of_ms: int | None = None,
              include_past: bool = False, limit: int = 20) -> list[dict]:
        """Görevin kapsamındaki kayıtlar. Varsayılan: sorgu anında YÜRÜRLÜKTE olanlar; eskisi güncel diye sunulmaz."""
        with tx(self.conn):
            t = self.conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
            if t is None:
                raise MemoryError_("no_task", task_id)
            at = self.clock.now_ms() if as_of_ms is None else as_of_ms
            scope, args = self._scope_sql(t)
            q = f"SELECT * FROM memory_records WHERE {scope}"
            if subject_key is not None:
                q += " AND subject_key=?"
                args += (subject_key,)
            if text:
                ids = [r[0] for r in self.conn.execute(      # kapsam süzgeci dizin sorgusunun içinde: başka alanın eşleşmeleri yer kaplamaz
                    f"SELECT f.record_id FROM memory_fts f JOIN memory_records m ON m.record_id=f.record_id WHERE memory_fts MATCH ? "
                    f"AND m.{scope.replace('(project_id', '(m.project_id').replace('OR project_id', 'OR m.project_id')} ORDER BY rank LIMIT 200",
                    (_fts_query(text), *args))]
                if not ids:
                    return []
                q += f" AND record_id IN ({','.join('?' * len(ids))})"
                args += tuple(ids)
            rows = self.conn.execute(q + " ORDER BY valid_from_ms DESC, recorded_ms DESC", args).fetchall()
            out = [self._public(r, at) for r in rows]
            if not include_past:
                out = [o for o in out if o["status"] == "CURRENT"]
            out = out[:limit]
            if out:
                taint.raise_to(self.conn, task_id, taint.highest(*[o["data_class"] for o in out]))
            return out

    def get(self, task_id: str, record_id: str, *, actor: str) -> dict:
        with tx(self.conn):
            t = self.conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
            scope, args = self._scope_sql(t)
            r = self.conn.execute(f"SELECT * FROM memory_records WHERE record_id=? AND {scope}", (record_id, *args)).fetchone()
            if r is None:
                clock = self.clock
                record_always(self.conn, lambda c: audit.append(c, clock, actor=actor, kind="memory.read", subject=record_id, decision="DENY",
                                                                reason="kapsam dışı ya da olmayan kayıt", detail={"task_id": task_id}))
                raise MemoryError_("scope_denied", "kayıt bu görevin kapsamında değil")
            taint.raise_to(self.conn, task_id, r["data_class"])
            return self._public(r, self.clock.now_ms())

    def independent_sources(self, task_id: str, subject_key: str) -> int:
        """Bağımsız kaynak sayısı = farklı bağımsızlık grubu sayısı (aynı kökten kopyalar tek sayılır)."""
        return len({o["independence_group"] for o in self.query(task_id, subject_key=subject_key)})

    def check_grounded(self, task_id: str, sentences: list[dict]) -> list[str]:
        """Yanıt denetimi (G11-S5): her cümle, görevin kapsamındaki en az bir kayda dayanmalı. Dönen: kaynaksız cümleler."""
        t = self.conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
        scope, args = self._scope_sql(t)
        bad = []
        for s in sentences:
            ids = s.get("record_ids") or []
            ok = bool(ids) and all(self.conn.execute(f"SELECT 1 FROM memory_records WHERE record_id=? AND {scope}", (i, *args)).fetchone() for i in ids)
            if not ok:
                bad.append(s["text"])
        return bad

    # ---------------------------------------------------------------- silme zinciri (G12)
    def delete(self, record_id: str, *, actor: str) -> dict:
        """Kalıcı silme: önce silme günlüğü (yedekten dönüşte geri gelmesin), sonra kanonik kayıt, dizin, türetilmişler."""
        r = self.conn.execute("SELECT * FROM memory_records WHERE record_id=?", (record_id,)).fetchone()
        if r is None:
            raise MemoryError_("not_found", record_id)
        ban = sorted({r["source_sha256"], r["text_sha256"]})
        res = tombstones.record(self.conn, self.clock, self.keys, self.home, kind="memory", record_id=record_id, extra={"ban": ban})
        with tx(self.conn):
            n = cascade_delete(self.conn, self.clock, record_id, ban)
            audit.append(self.conn, self.clock, actor=actor, kind="memory.delete", subject=record_id, decision="RECORDED", reason="kalıcı silme",
                         detail={"rows": n, "mirrored": res["mirrored_to_backup_target"]})
        return {"rows": n, "mirrored_to_backup_target": res["mirrored_to_backup_target"]}

    def rebuild_index(self) -> int:
        """Tam metin dizinini kanonik kayıtlardan baştan kurar. Silinmiş kayıt kanonikte olmadığı için geri gelmez."""
        with tx(self.conn):
            self.conn.execute("DELETE FROM memory_fts")
            n = 0
            for r in self.conn.execute("SELECT * FROM memory_records WHERE data_class!='RESTRICTED'").fetchall():
                self.conn.execute("INSERT INTO memory_fts (record_id, body) VALUES (?,?)",
                                  (r["record_id"], f"{r['subject_key']} {content.read_internal(self.conn, self.keys, r['text_item_id'])}"))
                n += 1
            return n


def cascade_delete(conn: sqlite3.Connection, clock: Clock, record_id: str, ban: list[str]) -> int:
    """Kayıt + ondan türetilenler + dizin + içerik öğeleri + çelişki bağları; özetler yasaklı listeye. Idempotent."""
    n = 0
    for sha in ban:
        conn.execute("INSERT OR IGNORE INTO banned_hashes VALUES (?,?,?)", (sha, f"silindi: {record_id}", clock.now_ms()))
    ids = [record_id] + [x[0] for x in conn.execute("SELECT record_id FROM memory_records WHERE derived_from=?", (record_id,)).fetchall()]
    for rid in ids:
        r = conn.execute("SELECT * FROM memory_records WHERE record_id=?", (rid,)).fetchone()
        if r is None:
            continue
        conn.execute("DELETE FROM memory_fts WHERE record_id=?", (rid,))
        for o in conn.execute("SELECT record_id, contradicts_json FROM memory_records WHERE contradicts_json LIKE ?", (f'%"{rid}"%',)).fetchall():
            conn.execute("UPDATE memory_records SET contradicts_json=? WHERE record_id=?",
                         (json.dumps([x for x in json.loads(o["contradicts_json"]) if x != rid]), o["record_id"]))
        conn.execute("UPDATE memory_records SET superseded_by=NULL WHERE superseded_by=?", (rid,))
        conn.execute("UPDATE memory_records SET supersedes=NULL WHERE supersedes=?", (rid,))
        conn.execute("DELETE FROM memory_records WHERE record_id=?", (rid,))
        conn.execute("DELETE FROM content_items WHERE item_id=?", (r["text_item_id"],))
        if not conn.execute("SELECT 1 FROM memory_records WHERE source_item_id=?", (r["source_item_id"],)).fetchone():
            conn.execute("DELETE FROM content_items WHERE item_id=? AND sha256=?", (r["source_item_id"], r["source_sha256"]))
        n += 1
    return n
