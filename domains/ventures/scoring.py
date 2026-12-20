"""Fırsat değerlendirmesi (§14.6) ve ticari deney kaydı (§14.7).

İlkeler:
- Tek skor hüküm vermez. Her boyut ayrı durur: bir skor ya da açıkça "kanıt yok", gerekçesi ve dayandığı kayıtla.
  Kanıtı olmayan boyuta sayı uydurulmaz. Sıralama anahtarı yalnızca listelemeye yardım eder; karar değildir.
- Yetenek uyumu kullanıcının kaynaklı profilinden hesaplanır: bir beceri alanı, onu destekleyen profil maddesi varsa sayılır.
- Deneyin dur/devam ölçütü başlamadan önce sabitlenir ve başladıktan sonra değiştirilemez.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3

from domains.ventures.signals import SKILLS
from kernel.clock import Clock
from kernel.ids import new_id
from kernel.storage import tx

SCORER_VERSION = 5                 # 5: sıralama talep önce (MBS-013)
# Profil metni Türkçe/Almanca olabilir: beceri alanlarının çok dilli karşılıkları.
PROFILE_TERMS = {"python": r"python|django|fastapi", "javascript": r"javascript|typescript|react|next\.?js|node|html|css|web ?site|webseite|web sitesi",
                 "ai_ml": r"yapay zek[aâ]|künstliche intelligenz|\bai\b|\bki\b|llm|claude|gpt|agent|ajan|prompt|makine öğren",
                 "data": r"\bveri\b|daten|\bsql\b|analiz|analy|dashboard|panel|rapor|excel|xlsx", "devops": r"devops|docker|kubernetes|\baws\b|sunucu|server|hosting|deploy",
                 "mobile": r"\bios\b|android|swift|mobil", "ecommerce": r"shopify|e-?ticaret|e-?commerce|mağaza|onlineshop|sipariş|stripe",
                 "automation": r"otomasyon|automat|workflow|iş akış|entegrasyon|integration|\bbot\b|pipeline", "design": r"tasarım|design|figma|3d|görsel|video",
                 "marketing": r"pazarlama|marketing|reklam|\bads\b|meta[- ]ads|\bseo\b|sosyal medya|social media|içerik|content|kampanya",
                 "backend": r"backend|arka uç|\bapi\b|veritaban|database|datenbank"}
_PROFILE_RX = {k: re.compile(v, re.I) for k, v in PROFILE_TERMS.items()}
assert set(PROFILE_TERMS) == set(SKILLS)
SKILL_FIELDS = ("yetenek", "deneyim", "proje")           # hedef/tercih/kısıt bir beceri kanıtı değildir


class ScoringError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def profile_skills(profile_items: list[dict]) -> dict[str, list[str]]:
    """Beceri alanı → onu destekleyen profil kayıtlarının kimlikleri. Girdi: [{record_id, field, text}]."""
    out: dict[str, list[str]] = {}
    for it in profile_items:
        if it["field"] not in SKILL_FIELDS:
            continue
        for k, rx in _PROFILE_RX.items():
            if rx.search(it["text"]):
                out.setdefault(k, []).append(it["record_id"])
    return out


def _dim(score, reason, evidence=None):
    return {"score": score, "reason": reason, "evidence": evidence or []}


EMPLOYMENT = re.compile(r"full[- ]?time|vollzeit|tam zamanlı|\bsalary\b|per year|/ ?yr\b|[£$€]\s?\d{2,3}\s?k\b|\b\d{2,3}\s?[-–]\s?\d{2,3}\s?k\s?[£$€]?|[£$€]\s?\d{2,3},\d{3}", re.I)


def _budget_dim(facts: dict, official: bool, ev: list) -> dict:
    """Bütçe kanıtı (MBS-006): resmî alım çağrısının ayrıştırılmış değeri gerçek bir alım bütçesidir; işe alım maaşı hizmet bütçesi değildir
    (aynı puanı almaz); saatlik/proje ücreti hizmet fiyatı sinyalidir. Sayı uydurulmaz: değer yoksa boyut bilinmez kalır."""
    b, val = facts.get("budget_mentioned"), facts.get("value")
    if official and isinstance(val, (int, float)) and not isinstance(val, bool) and val > 0:
        return _dim(70, f"resmî alım çağrısının ayrıştırılmış değeri: {b or val} (alım bütçesi; tek kişilik teslim kapasitesine uygunluğu ayrıca bakılır)", ev)
    if not b:
        return _dim(None, "kanıt yok: ilanda ücret ya da bütçe anılmıyor")
    if EMPLOYMENT.search(str(b)):
        return _dim(20, f"işe alım ücreti anılıyor ({b}): bir çalışana ödenir, hizmet satın alma bütçesi değildir", ev)
    return _dim(60, f"ilanda ücret anılıyor: {b}", ev)


# MBS-007 §5: kanıt türleri aynı puanla karşılaştırılmaz. Her aday bir kanıt TÜRÜ ve ticari kanıt merdiveninde bir DÜZEY taşır:
# pazar büyüklüğü < yayımlanmış fiyat < ödeme niyeti < gerçekleşmiş satın alma < kendi tahsilatımız. Düzey koddan gelir; model etiketi düzey yükseltmez.
EVIDENCE_LADDER = ("pazar_buyuklugu", "yayimlanmis_fiyat", "odeme_niyeti", "gerceklesmis_satin_alma", "kendi_tahsilatimiz")
FREELANCE = re.compile(r"freelanc|\bcontract(or)?\b|freiberuf|serbest çalış|\bhourly\b|per hour|/ ?h(ou)?r\b|stundensatz|fixed[- ]price|projektbasis", re.I)


def evidence_kind(rec: dict, facts: dict, *, official: bool, employment: bool) -> dict:
    """Adayın kanıt türü ve merdivendeki düzeyi (None: hizmet satın alma kanıtı değil). Bir ilan gerçekleşmiş satın alma göstermez."""
    text = f"{rec.get('problem_hypothesis') or ''} {facts.get('budget_mentioned') or ''}"
    if official:
        return {"tur": "kamu_alim_cagrisi", "duzey": "odeme_niyeti", "neden": "yayımlanmış resmî alım çağrısı: alım niyeti; ihale sonucu (gerçekleşmiş alım) ayrı kanıttır"}
    if employment:
        return {"tur": "is_ilani", "duzey": None, "neden": "işe alım ilanı: maaşlı çalışan arar; hizmet satın alma kanıtı değildir"}
    if FREELANCE.search(text):
        return {"tur": "serbest_is_talebi", "duzey": "odeme_niyeti" if facts.get("budget_mentioned") else None,
                "neden": "serbest çalışan / proje talebi" + (" ve ücret anılıyor: ödeme niyeti" if facts.get("budget_mentioned") else "; ücret anılmıyor")}
    return {"tur": "belirsiz_ilan", "duzey": None, "neden": "ilanın işe alım mı hizmet alımı mı olduğu ayrıştırılamadı"}


def assess(rec: dict, facts: dict, my_skills: dict[str, list[str]], *, now_ms: int, signal_item: str | None, proven: dict[str, list[str]] | None = None,
           active: bool = True, screen: dict | None = None) -> dict:
    """Bir fırsat adayının boyut boyut değerlendirmesi. Bilinmeyen boyutun skoru None'dır."""
    ev = [signal_item] if signal_item else []
    skills = facts.get("skills") or []
    matched = [s for s in skills if s in my_skills]
    posted = facts.get("posted_unix")
    age_days = None if not posted else max(0.0, (now_ms / 1000 - posted) / 86400)
    official = rec.get("demand_status") != "HYPOTHESIS"
    dims = {
        "talep_ve_odeme_niyeti": _dim(70 if official else 20, "yayımlanmış resmî alım çağrısı" if official else "işe alım ilanı: ücretli ihtiyacı gösterir ama hizmet satın alma talebi değildir", ev),
        "butce": _budget_dim(facts, official, ev),
        "aciliyet": _dim(None, "kanıt yok: ilan zamanı bilinmiyor") if age_days is None else _dim(max(10, round(70 - age_days * 3)), f"ilan {age_days:.0f} günlük", ev),
        "stratejik_sinerji": _dim(None, "kanıt yok: ihale konusu anahtar sözcükle profile eşlenemez") if "tender" in (facts.get("terms") or []) else
        _dim(None, "kanıt yok: ilanda tanınan beceri alanı yok") if not skills else _dim(
            round(100 * len(matched) / len(skills)), f"ilandaki {len(skills)} beceri alanının {len(matched)}'i profilde kanıtlı: {', '.join(matched) or '—'}",
            sorted({r for s in matched for r in my_skills[s][:3]})),
        "satisa_sure": _dim(60 if facts.get("remote") else 30, "uzaktan çalışma açık: coğrafi engel yok" if facts.get("remote") else "uzaktan çalışma belirtilmemiş", ev),
        "kanit_kalitesi": _dim(15, "tek kaynak, tek gözlem; bağımsız doğrulama yok", ev),
    }
    proven = proven or {}
    covered = [s for s in skills if s in proven]
    is_tender = "tender" in (facts.get("terms") or [])
    employment = not official and bool(EMPLOYMENT.search(rec.get("problem_hypothesis") or ""))   # tam zamanlı / maaşlı ilan: hizmet talebi değildir
    screened = bool(screen and screen.get("label") == "is_ilani" and (screen.get("confidence") or 0) >= 0.6)   # karar modelinin etiketi (ADR-095): yerel kuralın kaçırdığı iş ilanı
    employment = employment or (not official and screened)
    dims["teslim_edilebilirlik"] = _dim(None, "kanıt yok: ihalenin kapsamı anahtar sözcükle ölçülemez; şartnamesi okunmadan teslim edilebilirlik bilinmez") if is_tender else \
        _dim(None, "kanıt yok: ilanda tanınan beceri alanı yok") if not skills else _dim(
        min(15, round(100 * len(covered) / len(skills))) if employment else round(100 * len(covered) / len(skills)),
        ("tam zamanlı iş ilanı: bir kişinin sürekli çalışmasını ister; tek dosyalık küçük teslimat kanıtları bunu karşılamaz. " if employment else "")
        + f"ilandaki {len(skills)} beceri alanının {len(covered)}'inde kabul testinden geçmiş teslimat kanıtı var: {', '.join(covered) or '—'} (kanıtlar küçük ölçekli işlerdir)",
        sorted({r for s in covered for r in proven[s][:2]}))
    for k, why in (("rekabet", "rakip ve fiyat verisi yok"), ("marj", "fiyat ve teslimat maliyeti ölçülmedi"), ("tekrar_satilabilirlik", "teslim edilmiş iş yok"),
                   ("mrr", "yenileme verisi yok"), ("pazar_buyuklugu", "segment ölçülmedi"), ("sermaye_ve_zarar", "yükümlülük ve nakit ihtiyacı değerlendirilmedi")):
        dims[k] = _dim(None, f"kanıt yok: {why}")
    gates = {"aktif": rec.get("status") in ("CANDIDATE", "ACTIVE") and active, "uyum_denetimi": rec.get("compliance_status") == "CHECKED",
             "teslim_edilebilirlik_kanitli": bool(skills) and len(covered) == len(skills) and not is_tender and not employment,
             "hizmet_talebi": not employment}
    known = sum(1 for d in dims.values() if d["score"] is not None)
    return {"dimensions": dims, "hard_gates": gates, "kanit": evidence_kind(rec, facts, official=official, employment=employment), "known_dimensions": known, "total_dimensions": len(dims),
            # MBS-013 (20.11): sıra önce TALEP olmalı. Eski anahtar beceri eşleşmesiyle başlıyordu: ilk 15'in hepsi iş ilanı ya da "iş arıyorum" gönderisiydi,
            # resmî alım çağrıları (talep 70) beceri eşleşmesi 0 olduğu için en sona düşüyordu. İş ilanı (istihdam) hizmet talebi değildir: en alta.
            "sort_key": [0 if employment else 1, dims["talep_ve_odeme_niyeti"]["score"] or 0, 1 if facts.get("budget_mentioned") else 0, len(matched),
                         1 if facts.get("remote") else 0, -round(age_days or 999)],
            "verdict": "KARAR YOK: teslim edilebilirlik kanıtı ve uyum denetimi olmadan teklif hazırlanmaz (I-27)" if not all(gates.values()) else "ön koşullar tamam"}


def proven_areas(conn: sqlite3.Connection) -> dict[str, list[str]]:
    """Beceri alanı → o alanda kabul testlerinden geçmiş teslimat kanıtlarının kimlikleri (I-27)."""
    out: dict[str, list[str]] = {}
    for r in conn.execute("SELECT proof_id, skill_areas_json FROM delivery_proofs WHERE passed=1 AND isolation_verified=1 ORDER BY created_ms").fetchall():
        for a in json.loads(r["skill_areas_json"]):
            out.setdefault(a, []).append(r["proof_id"])
    return out


def score_all(conn: sqlite3.Connection, clock: Clock, profile_items: list[dict]) -> dict:
    my = profile_skills(profile_items)
    proven = proven_areas(conn)
    from domains.ventures import screen as _screen
    screens = _screen.labels(conn)
    n = 0
    with tx(conn):
        for r in conn.execute("SELECT o.opp_id, o.record_json, o.closes_at_ms, f.facts_json, (SELECT item_id FROM signals s WHERE s.opp_id=o.opp_id ORDER BY seen_ms LIMIT 1) item "
                              "FROM opportunities o LEFT JOIN signal_facts f USING (opp_id)").fetchall():
            a = assess(json.loads(r["record_json"]), json.loads(r["facts_json"] or "{}"), my, now_ms=clock.now_ms(), signal_item=r["item"], proven=proven,
                       active=r["closes_at_ms"] is None or r["closes_at_ms"] > clock.now_ms(), screen=screens.get(r["opp_id"]))
            conn.execute("INSERT OR REPLACE INTO opportunity_scores VALUES (?,?,?,?)", (r["opp_id"], SCORER_VERSION, clock.now_ms(), json.dumps(a, ensure_ascii=False)))
            n += 1
    return {"scored": n, "my_skill_areas": {k: len(v) for k, v in sorted(my.items())}, "proven_delivery_areas": {k: len(v) for k, v in sorted(proven.items())}}


def official_calls_status(conn: sqlite3.Connection, now_ms: int) -> dict:
    """Resmî alım çağrılarının dürüst sayımı: süresi geçmemiş olanlar ve bunlardan konusu profile/teslimat kanıtına eşlenebilenler.
    Süresi geçmiş ya da konusu eşlenemeyen çağrı "fırsat" diye sayılmaz (I-27: teslim edilebilirliği kanıtsız iş teklif edilmez)."""
    rows = conn.execute("SELECT o.opp_id, o.closes_at_ms, (SELECT s.assessment_json FROM opportunity_scores s WHERE s.opp_id=o.opp_id ORDER BY s.scored_ms DESC LIMIT 1) a "
                        "FROM opportunities o WHERE json_extract(o.record_json,'$.demand_status')='INTENT_EVIDENCED' AND json_extract(o.record_json,'$.status')!='DISCARDED'").fetchall()
    live = [r for r in rows if r["closes_at_ms"] is None or r["closes_at_ms"] > now_ms]
    matched = [r for r in live if r["a"] and (json.loads(r["a"])["dimensions"].get("stratejik_sinerji") or {}).get("score") is not None]
    return {"recorded": len(rows), "open": len(live), "expired": len(rows) - len(live), "matched": len(matched)}


def demand_map(conn: sqlite3.Connection, profile_items: list[dict]) -> list[dict]:
    """Beceri alanı başına: kaç ilan istiyor, kaçında ücret anılıyor, profilde kaç kanıt var. Hizmet alanı seçiminin ham verisi."""
    my = profile_skills(profile_items)
    rows: dict[str, dict] = {}
    for r in conn.execute("SELECT facts_json FROM signal_facts").fetchall():
        f = json.loads(r["facts_json"])
        for s in f.get("skills") or []:
            d = rows.setdefault(s, {"skill": s, "demand": 0, "with_budget": 0, "remote": 0})
            d["demand"] += 1
            d["with_budget"] += 1 if f.get("budget_mentioned") else 0
            d["remote"] += 1 if f.get("remote") else 0
    for s, d in rows.items():
        d["profile_evidence"] = len(my.get(s, []))
        d["delivery_proofs"] = len(proven_areas(conn).get(s, []))
        d["fit"] = "talep var, profilde kanıt var" if d["profile_evidence"] else "talep var, profilde kanıt YOK"
    return sorted(rows.values(), key=lambda d: (d["profile_evidence"] > 0, d["demand"]), reverse=True)


def demand_by_source_month(conn: sqlite3.Connection, skills: tuple[str, ...]) -> list[dict]:
    """Kaynak ve ay başına: verilen beceri alanlarından en az birini isteyen sinyal sayısı ve ücret anan sayısı. Deney ölçümü."""
    rows: dict[tuple[str, str], dict] = {}
    q = ("SELECT s.source_id, f.facts_json FROM signal_facts f JOIN signals s ON s.opp_id=f.opp_id "
         "WHERE s.signal_id=(SELECT MIN(signal_id) FROM signals WHERE opp_id=f.opp_id)")
    for r in conn.execute(q).fetchall():
        f = json.loads(r["facts_json"])
        if not set(f.get("skills") or []) & set(skills) or not f.get("posted_unix"):
            continue
        import time as _t
        month = _t.strftime("%Y-%m", _t.gmtime(f["posted_unix"]))
        d = rows.setdefault((r["source_id"], month), {"source_id": r["source_id"], "month": month, "signals": 0, "with_budget": 0})
        d["signals"] += 1
        d["with_budget"] += 1 if f.get("budget_mentioned") else 0
    return sorted(rows.values(), key=lambda d: (d["source_id"], d["month"]))


EXPERIMENT_FIELDS = ("hypothesis", "segment", "offer", "channel", "budget_chf", "max_days", "metric", "go_criterion", "stop_criterion", "loss_limit_chf", "evidence_to_collect")
CRITERIA = ("metric", "go_criterion", "stop_criterion", "loss_limit_chf", "budget_chf", "max_days")


def _criteria_hash(rec: dict) -> str:
    return hashlib.sha256(json.dumps({k: rec[k] for k in CRITERIA}, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def create_experiment(conn: sqlite3.Connection, clock: Clock, rec: dict) -> str:
    missing = [k for k in EXPERIMENT_FIELDS if rec.get(k) in (None, "", [])]
    if missing:
        raise ScoringError("incomplete", f"deney kaydı eksik: {missing}")
    if not isinstance(rec["budget_chf"], (int, float)) or not isinstance(rec["loss_limit_chf"], (int, float)) or rec["budget_chf"] < 0 or rec["loss_limit_chf"] < 0:
        raise ScoringError("bad_budget", "bütçe ve zarar sınırı negatif olmayan sayı olmalı")
    if rec["loss_limit_chf"] > 300 or rec["budget_chf"] > 300:
        raise ScoringError("over_cap", "deney bütçesi ve zarar sınırı aylık CHF 300 tavanını aşamaz")
    if not isinstance(rec["max_days"], int) or not 1 <= rec["max_days"] <= 90:
        raise ScoringError("unbounded", "deney süresi 1–90 gün olmalı (sınırsız deney yok)")
    eid = new_id("EXP")
    with tx(conn):
        conn.execute("INSERT INTO experiments (experiment_id, record_json, criteria_sha256, status, created_ms) VALUES (?,?,?,'PLANNED',?)",
                     (eid, json.dumps(rec, ensure_ascii=False), _criteria_hash(rec), clock.now_ms()))
    return eid


def start_experiment(conn: sqlite3.Connection, clock: Clock, eid: str) -> None:
    with tx(conn):
        r = conn.execute("SELECT * FROM experiments WHERE experiment_id=?", (eid,)).fetchone()
        if r is None or r["status"] != "PLANNED":
            raise ScoringError("state", "yalnızca planlanmış deney başlatılır")
        if _criteria_hash(json.loads(r["record_json"])) != r["criteria_sha256"]:
            raise ScoringError("criteria_changed", "ölçütler kayıttan sonra değişmiş")
        conn.execute("UPDATE experiments SET status='RUNNING', started_ms=? WHERE experiment_id=?", (clock.now_ms(), eid))


def close_experiment(conn: sqlite3.Connection, clock: Clock, eid: str, *, outcome: str, result: dict) -> None:
    """Sonuç: DONE (ölçüt karşılandı/karşılanmadı, result'ta), STOPPED (dur ölçütü ya da zarar sınırı), INSUFFICIENT_EVIDENCE."""
    if outcome not in ("DONE", "STOPPED", "INSUFFICIENT_EVIDENCE"):
        raise ScoringError("outcome", f"bilinmeyen sonuç: {outcome}")
    if not result.get("measured") and outcome == "DONE":
        raise ScoringError("no_measurement", "ölçüm olmadan deney 'tamamlandı' kapatılamaz; 'kanıt yetersiz' kullan")
    with tx(conn):
        r = conn.execute("SELECT * FROM experiments WHERE experiment_id=?", (eid,)).fetchone()
        if r is None or r["status"] != "RUNNING":
            raise ScoringError("state", "yalnızca yürüyen deney kapatılır")
        if _criteria_hash(json.loads(r["record_json"])) != r["criteria_sha256"]:
            raise ScoringError("criteria_changed", "ölçütler deney sırasında değiştirilmiş: sonuç geçersiz")
        conn.execute("UPDATE experiments SET status=?, result_json=?, closed_ms=? WHERE experiment_id=?", (outcome, json.dumps(result, ensure_ascii=False), clock.now_ms(), eid))


def revalidate_signals(conn: sqlite3.Connection, clock: Clock, keys, parser_name: str) -> dict:
    """Ayrıştırıcı sıkılaştırıldığında eski sinyalleri yeniden sınar: kanıt öğesi bugünkü ayrıştırıcıdan artık sinyal olarak
    çıkmıyorsa fırsat KAPATILIR (silinmez; nedeni kayda yazılır). Kanıt öğesi ve sinyal kaydı yerinde kalır."""
    from domains.ventures.signals import PARSERS
    from kernel import content
    parser, st, cache = PARSERS[parser_name], {"checked": 0, "kept": 0, "closed": 0}, {}
    rows = conn.execute("SELECT s.opp_id, s.external_id, s.item_id FROM signals s JOIN signal_facts f USING (opp_id) WHERE f.parser=?", (parser_name,)).fetchall()
    with tx(conn):
        for r in rows:
            st["checked"] += 1
            if r["item_id"] not in cache:
                out = parser(content.read_internal(conn, keys, r["item_id"]))
                cache[r["item_id"]] = {n["external_id"] for n in (out if isinstance(out, list) else [out] if out else [])}
            if r["external_id"] in cache[r["item_id"]]:
                st["kept"] += 1
                continue
            rec = json.loads(conn.execute("SELECT record_json FROM opportunities WHERE opp_id=?", (r["opp_id"],)).fetchone()[0])
            if rec["status"] != "DISCARDED":
                rec["status"] = "DISCARDED"
                conn.execute("UPDATE opportunities SET record_json=?, updated_ms=? WHERE opp_id=?", (json.dumps(rec, ensure_ascii=False), clock.now_ms(), r["opp_id"]))
                st["closed"] += 1
    return st


def triage(conn: sqlite3.Connection, clock: Clock, keep: int = 5) -> dict:
    """Fırsat adaylarını teklif kısa listesi için sıralar (sistemin kendi önerisi). Yalnız süresi geçmiş aday 'DISCARDED' olur (kayıt silinmez; neden
    denetim kaydına yazılır). Konusu profile ve teslimat kanıtına eşlenemeyen aday ATILMAZ: 'yetenek açığı' sayılır, değeri problem önce keşifte
    ölçülür, yalnız teklif kısa listesine girmez (ADR-124; I-27 kesin vaat teklifinde aynen geçerlidir). Eşleşenlerden en güçlü `keep` tanesi kısa listeye alınır:
    sıra teslim edilebilirlik, sonra stratejik uyum, sonra bütçe kanıtı. Kısa liste bir karar değildir; I-27 kapısı aynen geçerlidir."""
    from kernel.guardian import audit
    ranked, dropped, jobs, gaps = [], 0, 0, 0
    with tx(conn):
        for r in conn.execute("SELECT o.opp_id, o.record_json, o.closes_at_ms, (SELECT assessment_json FROM opportunity_scores s WHERE s.opp_id=o.opp_id ORDER BY s.scored_ms DESC LIMIT 1) a "
                              "FROM opportunities o").fetchall():
            rec = json.loads(r["record_json"])
            if rec["status"] == "DISCARDED" or not r["a"]:
                continue
            d = json.loads(r["a"])["dimensions"]
            def sc(k, d=d):
                return (d.get(k) or {}).get("score")
            expired = r["closes_at_ms"] is not None and r["closes_at_ms"] <= clock.now_ms()
            if expired:
                rec["status"] = "DISCARDED"
                conn.execute("UPDATE opportunities SET record_json=?, updated_ms=? WHERE opp_id=?", (json.dumps(rec, ensure_ascii=False), clock.now_ms(), r["opp_id"]))
                audit.append(conn, clock, actor="ventures:triage", kind="opportunity.discard", subject=r["opp_id"], decision="RECORDED", reason="süresi geçmiş")
                dropped += 1
                continue
            if sc("stratejik_sinerji") is None and sc("teslim_edilebilirlik") is None:
                gaps += 1                                     # profile eşlenemiyor: ATILMAZ (ADR-124); değeri ayrıca ölçülür, teklif kısa listesine girmez (I-27)
                continue
            if json.loads(r["a"]).get("hard_gates", {}).get("hizmet_talebi") is False:
                jobs += 1                                     # işe alım ilanı: kayıt durur ama kısa listeye girmez
                continue
            ranked.append({"opp_id": r["opp_id"], "title": rec["problem_hypothesis"][:140], "demand_status": rec["demand_status"],
                           "kanit_turu": (json.loads(r["a"]).get("kanit") or {}).get("tur"), "kanit_duzeyi": (json.loads(r["a"]).get("kanit") or {}).get("duzey"),
                           "teslim": sc("teslim_edilebilirlik") or 0, "uyum": sc("stratejik_sinerji") or 0, "butce": sc("butce") or 0})
        ranked.sort(key=lambda x: (-x["teslim"], -x["uyum"], -x["butce"], x["opp_id"]))
        short = ranked[:keep]
        conn.execute("INSERT INTO meta (key, value) VALUES ('opportunity_shortlist', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(short, ensure_ascii=False),))
    return {"shortlist": short, "discarded": dropped, "remaining": len(ranked), "employment_ads": jobs, "capability_gap": gaps}


def evidence_mix(conn: sqlite3.Connection) -> dict:
    """Aktif adayların kanıt türü ve düzey dağılımı (keşif çeşitliliğinin ölçüsü). En yüksek düzey yoksa keşif yalnız ilan topluyor demektir."""
    kinds: dict[str, int] = {}
    levels: dict[str, int] = {}
    for r in conn.execute("SELECT o.record_json, (SELECT assessment_json FROM opportunity_scores s WHERE s.opp_id=o.opp_id ORDER BY s.scored_ms DESC LIMIT 1) a FROM opportunities o").fetchall():
        if json.loads(r["record_json"]).get("status") == "DISCARDED" or not r["a"]:
            continue
        k = json.loads(r["a"]).get("kanit")
        if k is None:                                                  # eski sürümle puanlanmış: türü bilinmiyor, düzeye sayılmaz
            kinds["puanlanmamis (sürüm < 4)"] = kinds.get("puanlanmamis (sürüm < 4)", 0) + 1
            continue
        kinds[k["tur"]] = kinds.get(k["tur"], 0) + 1
        levels[k["duzey"] or "hizmet_alimi_kaniti_degil"] = levels.get(k["duzey"] or "hizmet_alimi_kaniti_degil", 0) + 1
    top = max((EVIDENCE_LADDER.index(lv) for lv in levels if lv in EVIDENCE_LADDER), default=None)
    return {"tur": kinds, "duzey": levels, "en_yuksek_duzey": EVIDENCE_LADDER[top] if top is not None else None,
            "eksik_duzeyler": [lv for lv in EVIDENCE_LADDER if lv not in levels]}


def reopen_capability_gaps(conn: sqlite3.Connection, clock: Clock) -> int:
    """ADR-124 öncesi 'profile eşlenemiyor' diye atılan adaylar yeniden aday olur (yalnız o nedenle atılanlar; süresi geçenler atılı kalır). İki kez koşmak zararsız."""
    from kernel.guardian import audit
    n = 0
    with tx(conn):
        ids = [r[0] for r in conn.execute("SELECT DISTINCT subject FROM audit_log WHERE kind='opportunity.discard' AND reason='konusu profile ve teslimat kanıtına eşlenemiyor'").fetchall()]
        for oid in ids:
            r = conn.execute("SELECT record_json, closes_at_ms FROM opportunities WHERE opp_id=?", (oid,)).fetchone()
            if not r:
                continue
            rec = json.loads(r["record_json"])
            if rec["status"] != "DISCARDED" or (r["closes_at_ms"] is not None and r["closes_at_ms"] <= clock.now_ms()):
                continue
            rec["status"] = "CANDIDATE"
            conn.execute("UPDATE opportunities SET record_json=?, updated_ms=? WHERE opp_id=?", (json.dumps(rec, ensure_ascii=False), clock.now_ms(), oid))
            audit.append(conn, clock, actor="ventures:triage", kind="opportunity.reopen", subject=oid, decision="RECORDED", reason="profile eşlenmediği için atılmıştı; yetenek açığı olarak yeniden aday (ADR-124)")
            n += 1
    return n
