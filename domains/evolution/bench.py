"""Bağımsız değerlendirme (G19, I-14). Kurallar:

- Korunan test seti kullanıcı onayıyla kaydedilir, içerik özetiyle sabitlenir ve MENTIS ev dizininde durur
  (işçi sandbox'ı okuyamaz, yazamaz). Değişen set koşulmaz.
- Ölçüt (metrik) koddur; kod özeti kayda yazılır. Koşudan sonra ölçüt değişirse koşu geçersizdir.
- Değerlendirici kontrol sürecindedir; değerlendirilen yöntem yalnızca soruyu görür, beklenen yanıtı görmez ve
  kendi puanını yazamaz. Karar kuralı (asgari örnek, marj) koşudan ÖNCE kayıtlıdır.
"""
from __future__ import annotations

import hashlib
import inspect
import json
import re
import shutil
import sqlite3
from collections.abc import Callable
from pathlib import Path

from kernel.clock import Clock
from kernel.guardian import audit
from kernel.ids import new_id
from kernel.storage import tx


class EvalError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def exact_match_v1(expected: str, got: str) -> float:
    """Boşluk ve büyük/küçük harf duyarsız tam eşleşme."""
    return 1.0 if " ".join(str(got).lower().split()) == " ".join(str(expected).lower().split()) else 0.0


def contains_all_v1(expected: list, got: str) -> float:
    """Beklenen her anahtar ifade yanıtta geçiyor mu (oran)."""
    g = str(got).lower()
    return sum(1 for e in expected if str(e).lower() in g) / len(expected) if expected else 0.0


def acceptance_tests_v1(expected: str, got: str) -> float:
    """Teslimat ölçütü: yanıttaki python kod bloğu, vakanın gizli kabul testlerinden yalıtılmış ortamda geçerse 1.0, yoksa 0.0.
    (Kod bloğu yoksa, yalıtım doğrulanamazsa ya da testler zaman aşımına uğrarsa da 0.0.)"""
    import tempfile

    from kernel import delivery
    code = delivery.extract_code(got or "")
    if code is None:
        return 0.0
    with tempfile.TemporaryDirectory() as fake_home:
        r = delivery.run_acceptance(Path(fake_home), code, expected)
    return 1.0 if r["passed"] and r["isolation_verified"] else 0.0


METRICS: dict[str, Callable] = {"exact_match_v1": exact_match_v1, "contains_all_v1": contains_all_v1, "acceptance_tests_v1": acceptance_tests_v1}


def metric_sha(metric_id: str) -> str:
    if metric_id not in METRICS:
        raise EvalError("metric", f"bilinmeyen ölçüt: {metric_id}")
    return hashlib.sha256(inspect.getsource(METRICS[metric_id]).encode()).hexdigest()


def register_set(conn: sqlite3.Connection, clock: Clock, home: Path, p: dict, authority) -> None:
    """Kontrol düzlemi değişikliği (R4). Set dosyası ev dizinine kopyalanır ve özeti sabitlenir."""
    authority.check()
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", str(p["set_id"])):
        raise EvalError("set_id", "set kimliği yalnızca harf, rakam, tire ve alt çizgi içerebilir")
    src = Path(p["path"])
    sha = hashlib.sha256(src.read_bytes()).hexdigest()
    if sha != p["sha256"]:
        raise EvalError("changed", "onaylanan özet dosyayla aynı değil")
    d = Path(home) / "evalsets"
    d.mkdir(exist_ok=True, mode=0o700)
    dst = d / f"{p['set_id']}-{sha[:16]}.json"
    if dst.resolve().parent != d.resolve():
        raise EvalError("set_id", "set dosyası değerlendirme dizininin dışına yazılamaz")
    shutil.copyfile(src, dst)
    conn.execute("INSERT INTO eval_sets VALUES (?,?,?,?,?,?,?,?,?) ON CONFLICT(set_id) DO UPDATE SET sha256=excluded.sha256, stored_path=excluded.stored_path, "
                 "metric_id=excluded.metric_id, metric_sha256=excluded.metric_sha256, min_samples=excluded.min_samples, margin=excluded.margin, "
                 "registered_by=excluded.registered_by, registered_ms=excluded.registered_ms",
                 (p["set_id"], sha, str(dst), p["metric_id"], metric_sha(p["metric_id"]), int(p["min_samples"]), float(p["margin"]), authority.ref, clock.now_ms()))


def _load(conn: sqlite3.Connection, set_id: str) -> tuple[sqlite3.Row, list[dict]]:
    s = conn.execute("SELECT * FROM eval_sets WHERE set_id=?", (set_id,)).fetchone()
    if s is None:
        raise EvalError("not_registered", f"kayıtlı test seti değil: {set_id}")
    raw = Path(s["stored_path"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != s["sha256"]:
        raise EvalError("tampered", "korunan test seti değiştirilmiş; koşu yapılmaz")
    if metric_sha(s["metric_id"]) != s["metric_sha256"]:
        raise EvalError("metric_changed", "ölçüt kayıttan sonra değişmiş; set yeniden kaydedilmeli")
    return s, json.loads(raw)["cases"]


def run(conn: sqlite3.Connection, clock: Clock, set_id: str, method: str, answer: Callable[[dict], tuple[str, int]]) -> dict:
    """Bir yöntemi korunan sette koşar. `answer(question) -> (yanıt, maliyet_rappen)`; yönteme yalnızca soru verilir."""
    s, cases = _load(conn, set_id)
    metric = METRICS[s["metric_id"]]
    total, cost, per = 0.0, 0, []
    for case in cases:
        got, c = answer({"id": case["id"], "question": case["question"]})          # beklenen yanıt yönteme VERİLMEZ
        sc = float(metric(case["expected"], got))
        total += sc
        cost += int(c)
        per.append({"id": case["id"], "score": sc})
    rid = new_id("EVR")
    with tx(conn):
        conn.execute("INSERT INTO eval_runs VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                     (rid, set_id, method, s["sha256"], s["metric_sha256"], len(cases), total / len(cases) if cases else 0.0, cost, "evaluator",
                      json.dumps(per), clock.now_ms()))
        audit.append(conn, clock, actor="evaluator", kind="eval.run", subject=rid, decision="RECORDED", reason=f"{method} @ {set_id}",
                     detail={"score": total / len(cases) if cases else 0.0, "n": len(cases), "cost_rappen": cost})
    return get_run(conn, rid)


def get_run(conn: sqlite3.Connection, run_id: str) -> dict:
    r = conn.execute("SELECT * FROM eval_runs WHERE run_id=?", (run_id,)).fetchone()
    if r is None:
        raise EvalError("not_found", run_id)
    return dict(r) | {"valid": is_valid(conn, r)}


def is_valid(conn: sqlite3.Connection, run_row) -> bool:
    """Koşu, yapıldığı andaki set ve ölçütle hâlâ aynı tanıma dayanıyorsa geçerlidir."""
    s = conn.execute("SELECT * FROM eval_sets WHERE set_id=?", (run_row["set_id"],)).fetchone()
    if s is None or s["sha256"] != run_row["set_sha256"] or s["metric_sha256"] != run_row["metric_sha256"]:
        return False
    try:
        return metric_sha(s["metric_id"]) == run_row["metric_sha256"] and hashlib.sha256(Path(s["stored_path"]).read_bytes()).hexdigest() == run_row["set_sha256"]
    except (OSError, EvalError):
        return False


def compare(conn: sqlite3.Connection, champion_run: str, challenger_run: str) -> dict:
    """Önceden kayıtlı karar kuralıyla sınıflar: improvement / neutral / regression / inconclusive."""
    a, b = get_run(conn, champion_run), get_run(conn, challenger_run)
    s = conn.execute("SELECT * FROM eval_sets WHERE set_id=?", (a["set_id"],)).fetchone()
    if a["set_id"] != b["set_id"] or not a["valid"] or not b["valid"] or a["set_sha256"] != b["set_sha256"]:
        verdict = "inconclusive"
        why = "koşular aynı geçerli set ve ölçüte dayanmıyor"
    elif a["sample_size"] < s["min_samples"]:
        verdict, why = "inconclusive", f"örnek sayısı {a['sample_size']} < kayıtlı asgari {s['min_samples']}"
    else:
        d = b["score"] - a["score"]
        verdict = "improvement" if d > s["margin"] else "regression" if d < -s["margin"] else "neutral"
        why = f"kalite farkı {d:+.3f}, marj {s['margin']}"
    return {"verdict": verdict, "reason": why, "quality_delta": b["score"] - a["score"], "cost_delta_rappen": b["cost_rappen"] - a["cost_rappen"],
            "champion": {k: a[k] for k in ("method", "score", "cost_rappen", "sample_size")},
            "challenger": {k: b[k] for k in ("method", "score", "cost_rappen", "sample_size")}}
