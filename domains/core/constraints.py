"""Çakışma uyarısı (ADR-099): öğrenilmiş bilgi kullanıcının kısıtlarıyla çelişiyorsa işe 'KULLANMA' notuyla gider.

Sistemin kendi önerisi (12.11.2026): bir ilke teklife 'garanti' yazmayı öneriyordu; bu 'sonuç garantisi verilmez' kuralıyla çelişir. Sözcük
eşleşmesi yetmez ('garanti verme' diyen ilke de aynı sözcüğü taşır); yargıyı karar modeli verir, eşik ve sonuç koddadır. Denetlenmemiş
bilgi işaretsiz gider: uyarı ek bir katmandır, asıl kapı yine Guardian ve teklif denetimidir (`marketing.check_offer`)."""
import json
import sqlite3

from kernel.clock import Clock
from kernel.storage import tx

PROVIDER, MODEL, PER_RUN, THRESHOLD = "typesafe_jev", "jev-1.14.0", 120, 0.7
RULES = {
    "garanti": ("The text tells the reader to promise or state a guarantee of results, income, revenue or a specific outcome to a customer",
                "sonuç ya da gelir garantisi verilmez (I-27)"),
    "izinsiz_ileti": ("The text recommends sending unsolicited outreach (cold email, cold DM, bulk messages) to people or companies who have not asked to be contacted",
                      "iletişim izni ve ülke/kanal kuralı doğrulanmadan dış ileti gönderilmez (I-22)"),
    "sahte_kanit": ("The text recommends using fake scarcity, fake urgency, fake reviews, invented numbers or fabricated proof",
                    "sahte kıtlık, sahte yorum ve kanıtsız sayı kullanılmaz"),
    "kopyalama": ("The text recommends copying or cloning another company's product, content or brand and presenting it as one's own",
                  "başkasının korumalı ürününü ya da markasını kopyalamak yasaktır"),
}
QUESTIONS = {"questions": {k: {"type": "noul", "instructions": v[0]} for k, v in RULES.items()}}


def task_id(ref: str) -> str:
    return "TASK-CAKISMA-" + ref


def _texts(conn: sqlite3.Connection) -> list[tuple[str, str]]:
    out = [(r["principle_id"], f"{r['rule']}. {r['limit_text']}") for r in conn.execute("SELECT principle_id, rule, limit_text FROM principles ORDER BY created_ms DESC").fetchall()]
    try:
        out += [(r["playbook_id"], f"{r['title']}. {r['method']} {r['use_note']}") for r in conn.execute("SELECT playbook_id, title, method, use_note FROM playbooks ORDER BY created_ms DESC").fetchall()]
    except sqlite3.OperationalError:
        pass
    return out


def pending(conn: sqlite3.Connection) -> list[dict]:
    """Henüz denetlenmemiş ilke ve yöntemler (koşu başına en çok PER_RUN)."""
    from kernel import retry
    done = {r[0] for r in conn.execute("SELECT ref_id FROM knowledge_flags").fetchall()}
    out = []
    for ref, text in _texts(conn):
        if ref in done:
            continue
        tid = retry.next_tid(conn, task_id(ref))
        if tid:
            out.append({"ref": ref, "text": text[:3000], "task_id": tid})
        if len(out) == PER_RUN:
            break
    return out


def plan(item: str) -> list[dict]:
    from domains.ventures import research
    return [{"op": "compute", "steps": 1, "step_ms": 10},
            {"op": "model", "key": "cakisma", "purpose": research.PURPOSE, "provider_id": PROVIDER, "model": MODEL, "max_output_tokens": 300, "as": "c", "items": [item],
             "instruction": json.dumps(QUESTIONS, ensure_ascii=False)}]


def store(conn: sqlite3.Connection, clock: Clock, tid: str, text: str) -> bool:
    import re
    ref = re.sub(r"-R\d+$", "", tid.removeprefix("TASK-CAKISMA-"))
    try:
        a = json.loads(text)
        flags = {k: float(a[k]["noul"]) for k in RULES}
    except (ValueError, KeyError, TypeError):
        return False
    if not all(0 <= v <= 1 for v in flags.values()):
        return False
    with tx(conn):
        conn.execute("INSERT OR REPLACE INTO knowledge_flags (ref_id, flags_json, task_id, created_ms) VALUES (?,?,?,?)", (ref, json.dumps(flags), tid, clock.now_ms()))
    return True


def warnings(conn: sqlite3.Connection) -> dict[str, str]:
    """Kimlik → uyarı metni (yalnız eşiği aşanlar)."""
    out = {}
    try:
        rows = conn.execute("SELECT ref_id, flags_json FROM knowledge_flags").fetchall()
    except sqlite3.OperationalError:
        return out
    for r in rows:
        hit = [(k, v) for k, v in json.loads(r["flags_json"]).items() if v >= THRESHOLD and k in RULES]
        if hit:
            out[r["ref_id"]] = " ‖ KISIT UYARISI — bu hâliyle KULLANMA: " + "; ".join(f"{RULES[k][1]} (çelişme olasılığı {v:.2f})" for k, v in hit)
    return out


def summary_line(conn: sqlite3.Connection) -> str:
    try:
        n = conn.execute("SELECT COUNT(*) FROM knowledge_flags").fetchone()[0]
    except sqlite3.OperationalError:
        n = 0
    w = warnings(conn)
    return f"çakışma denetimi: {n} öğrenilmiş bilgi denetlendi; {len(w)} tanesi kullanıcı kısıtlarıyla çelişiyor ve 'KULLANMA' notuyla gösteriliyor" + (": " + ", ".join(sorted(w)[:8]) if w else "")
