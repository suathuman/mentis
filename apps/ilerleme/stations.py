"""İstasyonlar: 3B evrendeki iki ayrıntı bölmesinin verisi. Yalnızca OKUR; her sayı kayıttan gelir.

- Kazanç istasyonu: girişimler, varsayımlardan hesaplanan TAHMİNLER, gerçekleşen (ayrı alan), harcama, hedefe uzaklık (I-12).
- Gelişim istasyonu: fazlar ve adımlar, yetenek kanıtları, bilgi tabanları, ritimler, ölçümler, hafıza ve açık işler.
"""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from apps.ilerleme import durum
from apps.ilerleme.graph import HOME


def _has(conn, table: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone() is not None


def _count(conn, sql: str, *a) -> int:
    try:
        return conn.execute(sql, a).fetchone()[0] or 0
    except sqlite3.Error:
        return 0


def _earnings(conn, now_ms: int) -> dict:
    from domains.ventures import portfolio
    if not _has(conn, "ventures"):
        return {"error": "girişim tablosu yok (şema eski)"}
    o = portfolio.overview(conn, now_ms)
    o["experiments"] = []
    if _has(conn, "experiments"):
        for e in conn.execute("SELECT record_json, status, result_json FROM experiments ORDER BY rowid DESC LIMIT 6").fetchall():
            rec, res = json.loads(e["record_json"]), json.loads(e["result_json"] or "{}")
            o["experiments"].append({"hypothesis": rec.get("hypothesis", "")[:240], "status": e["status"], "lessons": (res.get("lessons") or [])[:3]})
    o["pipeline"] = {"opportunities": _count(conn, "SELECT COUNT(*) FROM opportunities"), "proposals": _count(conn, "SELECT COUNT(*) FROM proposals") + _count(conn, "SELECT COUNT(*) FROM tasks WHERE task_id LIKE 'TASK-TEKLIF-%' AND state='COMPLETED'"),   # iç teklif taslağı görevleri de sayılır
                     "delivery_proofs": _count(conn, "SELECT COUNT(*) FROM delivery_proofs WHERE passed=1"), "sent_offers": 0, "paying_customers": 0}
    return o


def _talep(conn, now_ms: int) -> dict | None:
    """MBS-015: talep hattı (iç fırsat kartları, haftalık en iyi 5). Salt okuma."""
    if not _has(conn, "talep_kartlari"):
        return None
    from domains.ventures import talep_hatti
    try:
        return talep_hatti.panel(conn, now_ms)
    except Exception as e:                                    # panel asla çökmez
        return {"etkin": False, "neden": f"okunamadı: {type(e).__name__}: {e}"[:200]}


def _creator(conn, task_id: str | None) -> str | None:
    """Görevi kimin açtığı: denetim kaydındaki task.create aktörü (rhythm:… = MENTIS'in ritmi; user:… = insan). Kayıt yoksa None."""
    if not task_id:
        return None
    r = conn.execute("SELECT actor FROM audit_log WHERE subject=? AND kind='task.create' ORDER BY seq LIMIT 1", (task_id,)).fetchone()
    return r["actor"] if r else None


def _ticari(conn) -> dict:
    """MBS-007 §13: otonom ticari doğrulama döngüsünün gerçek kayıtları (iş kalemi → karar → görev → kod hükmü → sonraki iş) ve keşfin kanıt türleri."""
    from domains.core import autonomy
    from domains.ventures import scoring
    rows = []
    for w in autonomy.work_items(conn):
        if w.get("tur") != autonomy.TICARI and not (w.get("sinif") == "C" and w.get("kaynak_karar")):
            continue
        st = conn.execute("SELECT state FROM tasks WHERE task_id=?", (w["task_id"],)).fetchone() if w.get("task_id") else None
        rows.append({"hedef": w.get("hedef") or w["metin"][:60], "sinif": w["sinif"], "durum": w["durum"], "tur_no": w.get("tur_no", 1), "odak": w.get("odak"),
                     "karar": w.get("decision_id"), "gorev": w.get("task_id"), "gorev_durumu": st["state"] if st else None, "sonuc": w.get("sonuc"),
                     "ozet": (w.get("sonuc_ozeti") or w.get("engel") or w["metin"])[:300], "sonraki_karar": w.get("sonraki_karar"), "baslatan": _creator(conn, w.get("task_id")),
                     "adim": w.get("is", "arastirma"), "gecersiz_kilan": w.get("gecersiz_kilan"),
                     "dogrulanmis_odeme": sum(1 for c in (w.get("iddialar") or []) if c.get("tur") in ("gerceklesmis_sozlesme", "musteri_odeme_davranisi")
                                              and c.get("var") and c.get("dogrulama") == "DOGRULANDI"),
                     # aşamalar ayrı: fikir → araştırma → kanıt (doğrulanmış) → prototip → ürün → gerçekleşmiş değer (I-12: tahmin ≠ gerçekleşen)
                     "kanit_durumu": ("geçersiz kılındı" if w.get("gecersiz_kilan") else
                                      "ödeme kanıtı alıntılandı (geçici: ikinci model okuması, sayfa kodla açılmadı)" if any(c.get("dogrulama") == "DOGRULANDI" and c.get("tur") in ("gerceklesmis_sozlesme", "musteri_odeme_davranisi")
                                                                       for c in (w.get("iddialar") or [])) else "doğrulanmamış")})
    return {"dongu": rows[-12:], "kanit": scoring.evidence_mix(conn) if _has(conn, "opportunity_scores") else None}


CRASH_REASON = "çökme döngüsü"


def _uyarilar(conn, now_ms: int, days: int = 7) -> list[dict]:
    """C1: Pulse süpürücüsünün 'çökme döngüsü' nedeniyle FAILED yaptığı görevler (son `days` gün). Panelde görünür uyarı; nedeni olduğu gibi gösterilir."""
    if not _has(conn, "audit_log"):
        return []
    out = []
    for r in conn.execute("SELECT a.subject, a.reason, a.at FROM audit_log a JOIN tasks t ON t.task_id=a.subject AND t.state='FAILED' "
                          "WHERE a.kind='task.transition' AND a.actor='pulse:sweeper' AND a.reason LIKE ? AND t.updated_ms>? ORDER BY a.seq DESC LIMIT 20",
                          (CRASH_REASON + "%", now_ms - days * 86_400_000)).fetchall():
        out.append({"gorev": r["subject"], "neden": r["reason"], "zaman": r["at"],
                    "metin": f"UYARI: {r['subject']} görevi FAILED — {r['reason']}"})
    return out


def _otomasyon(conn, home: Path) -> list[dict]:
    """MBS-007 §13: MENTIS'in kendi ürettiği yazılım (yama önerileri). Hiçbiri canlıya kendiliğinden uygulanmaz; Claude Code'un geliştirmeleri burada sayılmaz."""
    import hashlib
    out = []
    root = Path(home) / "patchwork" / "is"
    for d in sorted(root.glob("TASK-YAMA-*")) if root.exists() else []:
        tries = sorted(d.glob("deneme-*.json"), key=lambda p: int(p.stem.split("-")[1]))
        last = json.loads(tries[-1].read_text()) if tries else {}
        st = conn.execute("SELECT state FROM tasks WHERE task_id=?", (d.name,)).fetchone()
        who = _creator(conn, d.name)
        tok = conn.execute("SELECT COUNT(*), COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0) FROM model_calls WHERE task_id=?", (d.name,)).fetchone()
        diff = d / "oneri.diff"
        out.append({"gorev": d.name, "durum": st["state"] if st else None, "baslatan": who or "?",
                    "otonom_baslatma": bool(who and who.startswith("rhythm:")), "deneme": len(tries), "gecti": bool(last.get("passed")),
                    "ozet": last.get("summary", "")[:200], "dosyalar": (last.get("diff") or {}).get("files", []),
                    "oneri_sha": hashlib.sha256(diff.read_bytes()).hexdigest()[:16] if diff.exists() else None,
                    "uygulandi": None,                                 # uygulama kaydı tutulmuyor: bilinmiyor (canlıya otomatik uygulama yolu yok)
                    "cagri": tok[0], "girdi": tok[1], "cikti": tok[2], "manuel": "kabul ve birleştirme kullanıcı onayı ister (canlıya otomatik yama yetkisi yok)"})
    return out


def _competency(conn) -> list[dict]:
    if conn is None or not _has(conn, "principles") or not _has(conn, "learning_items"):
        return []
    from domains.core import selfreview
    return selfreview.competency_map(conn)


def _learned(conn) -> list[dict]:
    if conn is None or not _has(conn, "principles"):
        return []
    from domains.core import principles
    return [{"name": "Öğrenilen: " + principles.TRACK_TR[t], "principles": v["total"], "version": 1, "updated": ""} for t, v in principles.counts(conn).items()]


def _perm_waiting(conn) -> list[dict]:
    if conn is None or not _has(conn, "permissions"):
        return []
    import time

    from domains.core import selfreview
    return [{"title": f"İzin {'süresi doldu' if w['expired'] else str(w['days_left']) + ' gün sonra bitiyor'}: {w['permission_id']}",
             "detail": "Yenilenmezse bu izne bağlı ritimler ve komutlar durur. Yenilemeyi yalnızca sen yapabilirsin."} for w in selfreview.permission_warnings(conn, int(time.time() * 1000))]


def _improvements(conn) -> list[dict]:
    if conn is None or not _has(conn, "improvements"):
        return []
    from domains.core import selfreview
    return [{"id": r["record"]["improvement_id"], "title": r["record"]["title"], "area": r["record"]["area"], "effort": r["record"]["effort"], "why": r["record"]["why"],
             "effect": r["record"]["expected_effect"], "first_step": r["record"]["first_step"], "needs_user": r["record"].get("needs_user"), "status": r["status"]} for r in selfreview.listing(conn)[:20]]


def _development(conn, state: dict) -> dict:
    from domains.ventures import marketing
    phases = []
    for ph in state.get("phases", []):
        st = ph.get("steps", [])
        phases.append({"id": ph.get("id"), "title": ph.get("title"), "done": sum(1 for s in st if s["status"] == "done"), "total": len(st),
                       "steps": [{"id": s["id"], "title": s["title"], "status": s["status"], "tier": s.get("tier"), "note": s.get("note", "")} for s in st]})
    rhythms = []
    if conn is not None and _has(conn, "rhythms"):
        from kernel import rhythm
        for r in rhythm.listing(conn):
            rec, last = r["record"], r["last"]
            rhythms.append({"id": rec["rhythm_id"], "purpose": rec["purpose"], "every": rec["cadence"]["every"], "enabled": r["enabled"],
                            "cap_chf": rec["max_cost_rappen_per_run"] / 100, "last": f"{last['period_key']} · {last['status']}" if last else None})
    kb = marketing.load()
    skills: dict[str, int] = {}
    if conn is not None and _has(conn, "delivery_proofs"):
        for r in conn.execute("SELECT skill_areas_json FROM delivery_proofs WHERE passed=1 AND isolation_verified=1").fetchall():
            for s in json.loads(r["skill_areas_json"]):
                skills[s] = skills.get(s, 0) + 1
    c = (lambda sql, *a: _count(conn, sql, *a)) if conn is not None else (lambda *a: 0)
    checks = state.get("checks", {})
    return {"now": (state.get("now") or {}).get("text"), "phases": phases, "rhythms": rhythms,
            "core_running": bool(rhythms) and any(r["last"] for r in rhythms),
            "knowledge": [{"name": "Pazarlama", "principles": len(kb["principles"]), "version": kb["version"], "updated": kb["updated"]}] + _learned(conn),
            "knowledge_planned": ["Satış ve müzakere", "Fiyatlandırma ve finans", "Ürün ve teklif tasarımı", "Yazılım mimarisi", "Otomasyon (n8n)", "Hukuk ve uyum", "Veri analizi"],
            "capabilities": {"proofs": c("SELECT COUNT(*) FROM delivery_proofs WHERE passed=1"), "skills": dict(sorted(skills.items(), key=lambda kv: -kv[1]))},
            "mind": {"profile_items": c("SELECT COUNT(*) FROM memory_records WHERE subject_key LIKE 'profil:%'"), "ideas": c("SELECT COUNT(*) FROM memory_records WHERE subject_key LIKE 'fikir:%'"),
                     "archive_files": c("SELECT COUNT(*) FROM archive_files WHERE sha256 IS NOT NULL"), "goals": c("SELECT COUNT(*) FROM goals"),
                     "tasks_done": c("SELECT COUNT(*) FROM tasks WHERE state='COMPLETED'"), "model_calls": c("SELECT COUNT(*) FROM model_calls WHERE state='SUCCEEDED'"),
                     "eval_runs": c("SELECT COUNT(*) FROM eval_runs")},
            "quality": {k: {"ok": v.get("ok"), "detail": v.get("detail", "")[:90], "at": v.get("at")} for k, v in checks.items()},
            "competency": _competency(conn), "improvements": _improvements(conn), "waiting_user": _perm_waiting(conn) + list(state.get("waiting_user", []))}


def _araclar(conn, now_ms: int) -> list[dict]:
    """K12: MENTIS'in kullanabileceği araçların durumu (ADR-149 kataloğu) — izin geçerliliği, ilk kullanım onayı, gerçek kullanım.
    Salt okuma; katalog çalışma anında canlı kayıtlardan türetilir (araç tanımı × etkin izin × onaylı kaynak)."""
    from domains.core import tool_choice
    try:
        cat = tool_choice.catalog(conn, now_ms)
    except Exception as e:                                   # panel asla çökmez: katalog okunamazsa nedenini gösterir
        return [{"id": "katalog", "durum": "okunamadı", "neden": f"{type(e).__name__}: {e}"[:200]}]
    out = []
    for e in cat:
        if e.get("tur") == "action":
            tool, target = e.get("tool"), e.get("target")
            rows = conn.execute("SELECT state, count(*) n, max(updated_ms) son FROM actions WHERE tool=? AND target_ref=? GROUP BY state", (tool, target)).fetchall() if _has(conn, "actions") else []
            by = {r["state"]: r["n"] for r in rows}
            son = max([r["son"] or 0 for r in rows] or [0])
            ok = sum(n for st, n in by.items() if st in ("SUCCEEDED", "RECONCILED"))
            if by.get("WAITING_APPROVAL"):
                durum = "onay bekliyor"
            elif ok:
                durum = "kullanıldı"
            else:
                durum = "hiç kullanılmadı (ilk kullanım senin onayını ister: R4)"
            out.append({"id": e["id"], "tur": "eylem", "durum": durum, "basarili": ok, "bekleyen": by.get("WAITING_APPROVAL", 0),
                        "reddedilen": sum(n for st, n in by.items() if st in ("DENIED", "REJECTED", "EXPIRED", "FAILED")), "son_ms": son or None,
                        "izin": e.get("_permission_id"), "maliyet_chf": e.get("maliyet_chf")})
        else:
            sid = e.get("source_id")
            rows = conn.execute("SELECT state, count(*) n, max(created_ms) son FROM fetch_log WHERE source_id=? GROUP BY state", (sid,)).fetchall() if _has(conn, "fetch_log") else []
            by = {r["state"]: r["n"] for r in rows}
            son = max([r["son"] or 0 for r in rows] or [0])
            out.append({"id": e["id"], "tur": "kaynak", "durum": "kullanıldı" if by.get("DONE") else "hiç kullanılmadı", "basarili": by.get("DONE", 0),
                        "bekleyen": 0, "reddedilen": by.get("DENIED", 0), "son_ms": son or None, "izin": e.get("_permission_id"), "maliyet_chf": 0})
    return sorted(out, key=lambda x: (x["durum"] != "onay bekliyor", -x["basarili"], x["id"]))


def build(home: Path = HOME, state: dict | None = None) -> dict:
    state = state or durum.load()
    db = Path(home) / "control.db"
    conn = None
    try:
        if db.exists():
            conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
        import time
        earn = _earnings(conn, int(time.time() * 1000)) if conn is not None else {"error": "kurulum bulunamadı"}
        dev = _development(conn, state)
        if conn is not None:
            earn["ticari"] = _ticari(conn) if not earn.get("error") else None
            earn["talep_hatti"] = _talep(conn, int(time.time() * 1000))
            dev["uyarilar"] = _uyarilar(conn, int(time.time() * 1000))
            dev["otomasyon"] = _otomasyon(conn, home) if _has(conn, "audit_log") else []
            dev["araclar"] = _araclar(conn, int(time.time() * 1000)) if _has(conn, "tool_manifests") else []
        return {"kazanc": earn, "gelisim": dev, "generated_at": durum.now_iso()}
    finally:
        if conn is not None:
            conn.close()
