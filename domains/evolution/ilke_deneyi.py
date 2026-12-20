"""İlke yükleme deneyinin çözümlemesi (ADR-151). YALNIZ OKUR: hiçbir şeyi değiştirmez, kolu kendiliğinden açıp kapatmaz.
Atama: `principles.arm_for` (görev başına, sha256 ile, denetim kaydına `kol` olarak yazılır). Sonuç: görevin raporunun doğruluk denetimi puanı
(`learning_evals`, set `dogruluk-v1`, `pairs_json.report` = görev kimliği). Karar kuralı ÖNCEDEN yazılıdır (aşağıdaki sabitler)."""
from __future__ import annotations

import json
import random
import sqlite3

MIN_PER_ARM = 20                # her kolda en az bu kadar puanlanmış görev; altında karar verilmez
CONFIDENCE = 0.90               # iki yönlü %90 aralık: [%5, %95] yüzdelikleri
BOOT = 4000
SEED = 20261120                 # yeniden örnekleme tohumu sabit: aynı veri aynı aralığı verir


def collect(conn: sqlite3.Connection) -> dict:
    """Deney görevleri ve puanları. Kol: `knowledge.bundle` kaydındaki `kol` (bir görevde birden çok kayıt varsa ilki). Puan: o görevin raporu için
    en son yazılmış, oranı boş olmayan doğruluk kaydı (yeniden denetim varsa sonuncusu). Oranı olmayan görev hesaba girmez ama sayılır."""
    arms: dict[str, dict] = {}
    for r in conn.execute("SELECT subject, detail_json FROM audit_log WHERE kind='knowledge.bundle' ORDER BY seq").fetchall():
        d = json.loads(r["detail_json"] or "{}")
        if d.get("kol") and r["subject"] not in arms:
            arms[r["subject"]] = {"kol": d["kol"], "altinda": d.get("altinda")}
    score: dict[str, float] = {}
    for r in conn.execute("SELECT pairs_json FROM learning_evals WHERE set_id='dogruluk-v1' AND verdict='DOGRULUK' ORDER BY created_ms, rowid").fetchall():
        j = json.loads(r["pairs_json"])
        if isinstance(j.get("oran"), (int, float)) and j.get("report") in arms:
            score[j["report"]] = float(j["oran"])
    out = {"ilgili": [], "kontrol": []}
    for tid, a in arms.items():
        if tid in score and a["kol"] in out:
            out[a["kol"]].append(score[tid])
    return {"arms": out, "atanan": {k: sum(1 for a in arms.values() if a["kol"] == k) for k in out}, "puansiz": sum(1 for t in arms if t not in score),
            "ilgili_etkili": sum(1 for a in arms.values() if a["kol"] == "ilgili" and (a["altinda"] or 0) > 0),
            "altinda_toplam": {k: sum(a["altinda"] or 0 for a in arms.values() if a["kol"] == k) for k in out}}


def _mean(x: list[float]) -> float:
    return sum(x) / len(x)


def ci_diff(ilgili: list[float], kontrol: list[float]) -> tuple[float, float]:
    """Ortalama farkın (ilgili − kontrol) %90 bootstrap aralığı; tohum sabit."""
    rng, n1, n2 = random.Random(SEED), len(ilgili), len(kontrol)
    ds = sorted(_mean([ilgili[rng.randrange(n1)] for _ in range(n1)]) - _mean([kontrol[rng.randrange(n2)] for _ in range(n2)]) for _ in range(BOOT))
    a = (1 - CONFIDENCE) / 2
    return ds[int(a * BOOT)], ds[int((1 - a) * BOOT) - 1]


def decide(ilgili: list[float], kontrol: list[float]) -> dict:
    """Önceden kayıtlı kural: her kolda ≥20 puanlı görev; fark = ort(ilgili) − ort(kontrol).
    Alt sınır > 0 → BENIMSE; üst sınır < 0 → GERI_AL; aksi halde DEVAM (süre uzar ya da bırakılır). Hiçbir şeyi kendiliğinden değiştirmez."""
    n1, n2 = len(ilgili), len(kontrol)
    if n1 < MIN_PER_ARM or n2 < MIN_PER_ARM:
        return {"karar": "DEVAM", "neden": f"yetersiz örnek: ilgili {n1}, kontrol {n2}; kural her kolda en az {MIN_PER_ARM} istiyor", "n_ilgili": n1, "n_kontrol": n2}
    diff, (lo, hi) = _mean(ilgili) - _mean(kontrol), ci_diff(ilgili, kontrol)
    k = "BENIMSE" if lo > 0 else "GERI_AL" if hi < 0 else "DEVAM"
    return {"karar": k, "neden": f"fark {diff:+.1f} puan, %90 aralık [{lo:+.1f}, {hi:+.1f}]", "n_ilgili": n1, "n_kontrol": n2, "fark": diff, "alt": lo, "ust": hi,
            "ort_ilgili": _mean(ilgili), "ort_kontrol": _mean(kontrol)}


def report(conn: sqlite3.Connection) -> str:
    from domains.core import principles
    c = collect(conn)
    d = decide(c["arms"]["ilgili"], c["arms"]["kontrol"])
    L = [f"İlke yükleme deneyi (ADR-151) — deney {'AÇIK' if principles.EXPERIMENT_ON else 'KAPALI'}, tuz {principles.SALT}, eşik oranı {principles.ESIK_ORAN}",
         f"atanan görev: ilgili {c['atanan']['ilgili']}, kontrol {c['atanan']['kontrol']}; puansız (denetim yok/oran yok): {c['puansiz']}"]
    for k in ("ilgili", "kontrol"):
        x = c["arms"][k]
        L.append(f"  {k:<8} n={len(x):>3}" + (f"  ortalama {_mean(x):.1f}" if x else ""))
    L.append(f"eşiğin altında ZAYIF ilke yüklenen görev (ilgi puanı düşük): ilgili kolunda {c['ilgili_etkili']}/{c['atanan']['ilgili']} görevde en az bir ilke elendi; "
             f"kontrol kolunda eşik altı yüklenen toplam {c['altinda_toplam']['kontrol']} ilke")
    if c["atanan"]["ilgili"] and not c["ilgili_etkili"]:
        L.append("UYARI: ilgili kolunda hiçbir görevde ilke elenmedi; iki kol fiilen aynı (ilgili kolun planında sorgu olmayabilir). Sonuç bu hâlde bir şey söylemez.")
    L.append(f"KARAR: {d['karar']} — {d['neden']}")
    L.append("Bu çıktı yalnız okuma: kolu kendiliğinden açıp kapatmaz; benimseme ayrı, kayıtlı bir karardır.")
    return "\n".join(L)
