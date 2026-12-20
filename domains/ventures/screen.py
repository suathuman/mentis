"""Fırsat eleme (ADR-095): her ilanın herkese açık metni karar modeline (Jev) sorulur — iş ilanı mı, hizmet talebi mi, resmî ihale mi.
Yargıyı model verir; eşik ve sonuç koddadır: yeterince emin 'iş ilanı' etiketi, yerel kuralın kaçırdığı ilanı kısa listeden çıkarır.
Sağlayıcı kaydı ya da izni yoksa hiçbir şey yapmaz; eleme olmadan da puanlama yerel kuralla çalışır (iş durmaz)."""
import json
import sqlite3

from kernel.clock import Clock
from kernel.storage import tx

PROVIDER, MODEL = "typesafe_jev", "jev-1.14.0"
PER_RUN = 40
PREFIX = "TASK-ELEME2-"       # v2: durum fırsatın kendi metni (ADR-103). v1 görevleri (TASK-ELEME-) yanlış metinle koştu; kimlikleri yeniden kullanılmaz
MIN_CONFIDENCE = 0.6          # bu güvenin altındaki etiket puanlamayı değiştirmez
LABELS = ("is_ilani", "hizmet_talebi", "resmi_ihale", "diger")
QUESTIONS = {"questions": {
    "tur": {"type": "choice", "instructions": "What kind of posting is this?", "criteria": {
        "is_ilani": "An employer hiring an employee (full-time or part-time job, salary, benefits, team member role)",
        "hizmet_talebi": "A buyer looking to purchase a defined service, project or contract deliverable from an outside provider, freelancer or agency",
        "resmi_ihale": "A public-sector tender or procurement notice",
        "diger": "None of the above or not enough information"}},
    "tek_kisi_yapar": {"type": "noul", "instructions": "A single skilled person with AI tools could deliver this work remotely within a few weeks"},
    "butce_var": {"type": "noul", "instructions": "The posting states a concrete budget, price, contract value or rate"}}}


def task_id(opp_id: str) -> str:
    return PREFIX + opp_id.removeprefix("OPP-")[:16]


def enabled(conn: sqlite3.Connection) -> bool:
    """Sağlayıcı kayıtlı ve kullanıcı izni verilmiş mi? (Sistem kendine sağlayıcı ya da izin veremez.)"""
    from kernel.guardian import registry
    return bool(conn.execute("SELECT 1 FROM model_providers WHERE provider_id=?", (PROVIDER,)).fetchone()) and any(
        (p.get("resource") or {}).get("provider") == PROVIDER for p in registry.active_permissions(conn))


def pending(conn: sqlite3.Connection) -> list[dict]:
    """Etiketlenmemiş fırsatlar. Durum, fırsatın KENDİ metnidir (`problem_hypothesis`): çekilen sayfanın tamamı değil (ilk sürüm 100 ilanlık liste
    sayfasını gönderiyordu; etiketler geçersizdi ve silindi — ADR-103)."""
    import json as _json

    from kernel import retry
    rows = conn.execute("SELECT o.opp_id, o.record_json FROM opportunities o WHERE json_extract(o.record_json,'$.status')!='DISCARDED' "
                        "AND NOT EXISTS (SELECT 1 FROM opportunity_screens x WHERE x.opp_id=o.opp_id) ORDER BY o.created_ms DESC").fetchall()
    out = []
    for r in rows:
        text = str(_json.loads(r["record_json"]).get("problem_hypothesis") or "").strip()
        tid = retry.next_tid(conn, task_id(r["opp_id"]), attempts=6) if len(text) >= 20 else None
        if tid:
            out.append({"opp_id": r["opp_id"], "text": text[:6000], "task_id": tid})
        if len(out) == PER_RUN:
            break
    return out


def plan(item: str) -> list[dict]:
    from domains.ventures import research
    return [{"op": "compute", "steps": 1, "step_ms": 10},
            {"op": "model", "key": "eleme", "purpose": research.PURPOSE, "provider_id": PROVIDER, "model": MODEL, "max_output_tokens": 500, "as": "e", "items": [item],
             "instruction": json.dumps(QUESTIONS, ensure_ascii=False)}]


def store(conn: sqlite3.Connection, clock: Clock, tid: str, text: str) -> bool:
    """Model yanıtını doğrulayıp kaydeder. Beklenen biçimde değilse kaydetmez (uydurma etiket yok)."""
    import re
    r = conn.execute("SELECT opp_id FROM opportunities WHERE opp_id LIKE ?", ("OPP-" + re.sub(r"-R\d+$", "", tid.removeprefix(PREFIX)) + "%",)).fetchone()
    try:
        a = json.loads(text)
        label, conf, solo, budget = a["tur"]["choice"], a["tur"].get("confidence"), a["tek_kisi_yapar"]["noul"], a["butce_var"]["noul"]
    except (ValueError, KeyError, TypeError):
        return False
    if r is None or label not in LABELS or not all(isinstance(x, (int, float)) and 0 <= x <= 1 for x in (conf, solo, budget)):
        return False
    with tx(conn):
        conn.execute("INSERT OR REPLACE INTO opportunity_screens (opp_id, label, confidence, solo, budget, task_id, created_ms) VALUES (?,?,?,?,?,?,?)",
                     (r["opp_id"], label, conf, solo, budget, tid, clock.now_ms()))
    return True


def labels(conn: sqlite3.Connection) -> dict[str, dict]:
    try:
        return {r["opp_id"]: dict(r) for r in conn.execute("SELECT * FROM opportunity_screens").fetchall()}
    except sqlite3.OperationalError:                           # eski şema
        return {}


def demand_lines(conn: sqlite3.Connection, limit: int = 40) -> list[str]:
    """Karar modelinin 'hizmet talebi' ya da 'resmî ihale' dediği ilanların KENDİ metinleri (PUBLIC; herkese açık panolardan). İş ilanı dahil edilmez."""
    import json as _json
    out = []
    try:
        rows = conn.execute("SELECT o.opp_id, o.record_json, s.label FROM opportunity_screens s JOIN opportunities o USING (opp_id) "
                            "WHERE s.label IN ('hizmet_talebi','resmi_ihale') ORDER BY s.created_ms DESC LIMIT ?", (limit,)).fetchall()
    except sqlite3.OperationalError:
        return out
    for r in rows:
        text = " ".join(str(_json.loads(r["record_json"]).get("problem_hypothesis") or "").split())
        if text:
            out.append(f"satın alma talebi ({r['label']}, {r['opp_id']}): {text[:400]}")
    return out
