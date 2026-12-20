"""Tekrar tespiti (ADR-115): aynı kuralı söyleyen ilkeler eşleştirilir; işe yalnız asıl kayıt gider ve kaç kaynakta geçtiği yazılır.

Adaylar yerel benzerlikle bulunur (ücretsiz); 'aynı kural mı' yargısını karar modeli verir; eşik koddadır. Birçok videonun aynı şeyi söylemesi
bağımsız kanıt değildir: aynı anlatıcının tekrarı tek kaynak sayılır; farklı kaynak gruplarında geçmesi ayrıca gösterilir ama yine 'doğrulandı' demek değildir."""
import json
import re
import sqlite3

from domains.core import retrieval
from kernel.clock import Clock
from kernel.storage import tx

PROVIDER, MODEL, PER_RUN, THRESHOLD = "typesafe_jev", "jev-1.14.0", 150, 0.85     # 0,75 iken elle okunan 8 çiftin 2'si sınırdaydı (13.11.2026); eşik yükseltildi, eski eşleşmeler de yeniden süzülür
MIN_SCORE = 2.0               # bu benzerliğin altındaki aday karar modeline sorulmaz (ortak nadir sözcük yok denecek kadar az)
LETTERS = ("A", "B", "C")


def task_id(pid: str) -> str:
    return "TASK-TEKRAR-" + pid.removeprefix("ILK-")


def pending(conn: sqlite3.Connection, clock: Clock) -> list[dict]:
    """Henüz karşılaştırılmamış ilkeler (eskiden yeniye). Kendinden eski ve benzer adayı olmayan ilke model çağrılmadan 'tekrar değil' diye işaretlenir."""
    from kernel import retry
    try:
        rows = [dict(r) for r in conn.execute("SELECT principle_id, rule, created_ms FROM principles ORDER BY created_ms, principle_id").fetchall()]
        done = {r[0] for r in conn.execute("SELECT principle_id FROM principle_links").fetchall()}
        dup = {r[0] for r in conn.execute("SELECT principle_id FROM principle_links WHERE same_as IS NOT NULL").fetchall()}
    except sqlite3.OperationalError:
        return []
    import math
    stems = [retrieval.stems(p["rule"]) for p in rows]           # kökler bir kez hesaplanır (1.000+ ilke: her ilke için yeniden hesaplamak dakikalar sürerdi)
    df: dict[str, int] = {}
    for st in stems:
        for w in st:
            df[w] = df.get(w, 0) + 1
    idf = {w: math.log(1 + len(rows) / c) for w, c in df.items()}
    out, solo = [], []
    for i, p in enumerate(rows):
        if p["principle_id"] in done:
            continue
        scored = sorted(((sum(idf[w] for w in stems[i] & stems[j]) / math.sqrt(len(stems[j]) or 1), -j) for j in range(i) if rows[j]["principle_id"] not in dup and stems[i] & stems[j]), reverse=True)[:3]
        cand = [rows[-j]["principle_id"] for sc, j in scored if sc >= MIN_SCORE]
        if not cand:
            solo.append(p["principle_id"])
            continue
        tid = retry.next_tid(conn, task_id(p["principle_id"]))
        if tid:
            rules = {r["principle_id"]: r["rule"] for r in rows}
            out.append({"principle_id": p["principle_id"], "task_id": tid, "candidates": cand,
                        "text": json.dumps({"yeni_kural": p["rule"], "adaylar": {LETTERS[k]: rules[c] for k, c in enumerate(cand)}}, ensure_ascii=False)})
        if len(out) == PER_RUN:
            break
    if solo:
        with tx(conn):
            conn.executemany("INSERT OR IGNORE INTO principle_links (principle_id, same_as, probability, task_id, created_ms) VALUES (?,NULL,NULL,NULL,?)", [(s, clock.now_ms()) for s in solo])
    return out


def plan(item: str, candidates: list[str]) -> list[dict]:
    from domains.ventures import research
    crit = {LETTERS[j]: f"Candidate {LETTERS[j]} states the same rule as 'yeni_kural': same action under the same condition" for j in range(len(candidates))}
    crit["hicbiri"] = "None of the candidates states the same rule (different action, different condition, or opposite advice)"
    q = {"questions": {"ayni": {"type": "choice", "instructions": "Which candidate, if any, states the same rule as 'yeni_kural'? Opposite advice is NOT the same rule.", "criteria": crit}}}
    return [{"op": "compute", "steps": 1, "step_ms": 10, "candidates": candidates},
            {"op": "model", "key": "tekrar", "purpose": research.PURPOSE, "provider_id": PROVIDER, "model": MODEL, "max_output_tokens": 300, "as": "t", "items": [item], "instruction": json.dumps(q, ensure_ascii=False)}]


def store(conn: sqlite3.Connection, clock: Clock, tid: str, text: str, candidates: list[str]) -> bool:
    pid = "ILK-" + re.sub(r"-R\d+$", "", tid.removeprefix("TASK-TEKRAR-"))
    try:
        a = json.loads(text)["ayni"]
        choice, prob = a["choice"], float(a["probabilities"][a["choice"]])
    except (ValueError, KeyError, TypeError):
        return False
    same = candidates[LETTERS.index(choice)] if choice in LETTERS and LETTERS.index(choice) < len(candidates) and prob >= THRESHOLD else None
    if choice != "hicbiri" and choice not in LETTERS:
        return False
    with tx(conn):
        conn.execute("INSERT OR REPLACE INTO principle_links (principle_id, same_as, probability, task_id, created_ms) VALUES (?,?,?,?,?)", (pid, same, prob, tid, clock.now_ms()))
    return True


def duplicates(conn: sqlite3.Connection) -> dict[str, list[str]]:
    """Asıl ilke → onun tekrarı sayılan ilkeler."""
    out: dict[str, list[str]] = {}
    try:
        for r in conn.execute("SELECT principle_id, same_as FROM principle_links WHERE same_as IS NOT NULL AND probability>=?", (THRESHOLD,)).fetchall():
            out.setdefault(r["same_as"], []).append(r["principle_id"])
    except sqlite3.OperationalError:
        pass
    return out


def _group(task: str) -> str:
    """Kaynak grubu: aynı çalışmanın (kanalın) bütün paketleri tek gruptur; her web araştırması ayrı gruptur."""
    m = re.match(r"TASK-CALISMA-([0-9A-F]{6})", task or "")
    return "kanal:" + m.group(1) if m else (task or "?")


def support(conn: sqlite3.Connection) -> dict[str, dict]:
    """Asıl ilke başına: kaç tekrar var ve bunlar kaç ayrı kaynak grubundan geliyor."""
    src = {r["principle_id"]: r["source_task_id"] for r in conn.execute("SELECT principle_id, source_task_id FROM principles").fetchall()}
    return {k: {"repeats": len(v), "groups": len({_group(src.get(x, "")) for x in [k, *v]})} for k, v in duplicates(conn).items()}


def summary_line(conn: sqlite3.Connection) -> str:
    try:
        n = conn.execute("SELECT COUNT(*) FROM principle_links").fetchone()[0]
        d = conn.execute("SELECT COUNT(*) FROM principle_links WHERE same_as IS NOT NULL").fetchone()[0]
    except sqlite3.OperationalError:
        n = d = 0
    multi = sum(1 for s in support(conn).values() if s["groups"] >= 2) if n else 0
    return f"ilke bakımı: {n} ilke karşılaştırıldı, {d} tanesi başka bir ilkenin tekrarı çıktı ve işlere ayrıca verilmiyor; {multi} kural birden çok kaynak grubunda geçiyor (tekrar, bağımsız doğrulama değildir)"
