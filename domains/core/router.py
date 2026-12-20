"""Araç yönlendirici, ilk dikey dilim (MBS-010 §7): bir işin her parçası için EN UCUZ YETERLİ yol, kodla ve kayıtla seçilir.

Sıra (ilk uyan kazanır; her karar nedeniyle birlikte kaydedilir):
  gerek_yok       kanıt gerektirmeyen parça (olumsuz bulgu, model varsayımı): hiçbir çağrı yapılmaz
  hafiza          aynı iddia son N günde bir yolla doğrulanmış/çürütülmüşse sonuç yeniden kullanılır (model ve araç yok)
  ucretsiz_kaynak kaynak, Fetch Gateway'de imzalı bir kaynağın alan adındaysa: ücretsiz, deterministik okuma
  arac_yok        iddianın açılabilecek bir kaynak bağlantısı yok: hiçbir sayfa aracı ya da model okuması onu doğrulayamaz (v21 ihtiyaç sinyali)
  apify           imzalı Apify izni varsa: kaynak sayfa kodla açılır (ücretli, ortak bütçe)
  model_okuma     başka yol yoksa: ikinci model okuması (geçici kanıt)
Yönlendirici kendisi model çağırmaz ve araç şeması yüklemez: yalnız kayıtlara bakar. Yeni yol eklemek bu listeye kural eklemektir.
"""
from __future__ import annotations

import json
import re
import sqlite3

MEMORY_DAYS = 30
ROUTES = ("gerek_yok", "hafiza", "ucretsiz_kaynak", "arac_yok", "apify", "model_okuma")


def signed_sources(conn: sqlite3.Connection) -> dict[str, list[tuple[str, str, list[str]]]]:
    """Kullanılabilir Fetch kaynakları: alan adı → [(kaynak kimliği, şema, yol önekleri)]. Yalnız onaylı durumdakiler; önek listesi kaynağın sınırıdır."""
    out: dict[str, list] = {}
    try:
        for r in conn.execute("SELECT source_id, record_json FROM sources").fetchall():
            rec = json.loads(r[1])
            if rec.get("status") in ("APPROVED_FOR_SCOPE", "MONITORED", "REVIEWED"):
                for h in rec.get("allowed_hosts") or []:
                    out.setdefault(h.lower(), []).append((r[0], rec.get("scheme") or "https", list(rec.get("path_prefixes") or [])))
    except sqlite3.Error:
        return {}
    return out


def source_for(url: str, sources: dict) -> str | None:
    """Bağlantı imzalı bir kaynağın alan adı, şeması VE yol öneki içindeyse kaynak kimliği; değilse None (Fetch Gateway da reddederdi)."""
    m = re.match(r"(https?)://([^/:?#]+)([^?#]*)", url or "")
    if not m:
        return None
    for sid, scheme, prefixes in sources.get(m.group(2).lower(), []):
        if m.group(1) == scheme and (not prefixes or any((m.group(3) or "/").startswith(p) for p in prefixes)):
            return sid
    return None


def remembered(work_items: list[dict], now_ms: int) -> dict[str, dict]:
    """İş kalemlerinde son MEMORY_DAYS günde sonucu belli olmuş iddialar (kimlik → iddia)."""
    out = {}
    for w in work_items:
        if now_ms - int(w.get("at_ms") or 0) > MEMORY_DAYS * 86_400_000:
            continue
        for c in w.get("iddialar") or []:
            if c.get("dogrulama") in ("DOGRULANDI", "DOGRULANAMADI") and c.get("id"):
                out[c["id"]] = c
    return out


def route(claim: dict, *, memory: dict[str, dict], sources: dict[str, str], apify_ok: bool) -> dict:
    if not claim.get("var") or claim.get("tur") == "model_varsayimi":
        return {"yol": "gerek_yok", "neden": "olumsuz bulgu ya da varsayım: doğrulanacak olumlu iddia yok"}
    if claim.get("id") in memory:
        m = memory[claim["id"]]
        return {"yol": "hafiza", "neden": f"aynı iddia daha önce {m.get('dogrulama')} ({m.get('dogrulama_kaynagi') or 'kayıt'})", "sonuc": m}
    sid = source_for(claim.get("kaynak") or "", sources)
    if sid:
        return {"yol": "ucretsiz_kaynak", "neden": f"kaynak imzalı ücretsiz Fetch kaynağının kapsamında ({sid})", "source_id": sid}
    if not re.match(r"https?://", claim.get("kaynak") or ""):        # v21: Apify hazırken bağlantısız iddia sessizce "apify"ya düşüyor, hiç açılmıyordu
        return {"yol": "arac_yok", "neden": "iddianın açılabilecek kaynak bağlantısı yok: doğrulayacak araç bulunamadı"}
    if apify_ok:
        return {"yol": "apify", "neden": "imzalı Apify izni: kaynak sayfa kodla açılır"}
    return {"yol": "model_okuma", "neden": "araç yok: ikinci model okuması (geçici)"}


# ---------------------------------------------------------------- ADR-146: araştırma ve öğrenme için "gerek yoksa çağırma"
# Ticari doğrulama diliminin ötesi (MBS-012 §5): aynı (normalleştirilmiş) soru son REUSE_DAYS günde bir araştırma ya da öğrenme görevinde
# başarıyla yanıtlanmışsa yeni model çağrısı yapılmaz; önceki yanıt KAYNAĞI (görev kimliği) ve YAŞI gösterilerek kullanılır.
# Kalite düşmez: yalnız tamamlanmış görev, yalnız birebir aynı soru (normalleştirme: küçük harf, noktalama); kullanıcı --yenile ile her zaman taze ister.
REUSE_DAYS = 14
_PREFIX = {"TASK-ARASTIRMA-": "Pazar araştırması: ", "TASK-OGRENME-": "]: "}


def norm_question(q: str) -> str:
    return re.sub(r"[^a-z0-9çğıöşü]+", " ", (q or "").lower()).strip()


def _question_of(task_id: str, objective: str) -> str | None:
    for p, sep in _PREFIX.items():
        if task_id.startswith(p) and sep in (objective or ""):
            return objective.split(sep, 1)[1]
    return None


def prior_answer(conn: sqlite3.Connection, question: str, now_ms: int, *, days: int = REUSE_DAYS) -> dict | None:
    """Aynı soruyu son `days` günde yanıtlamış en yeni tamamlanmış görev (kimlik, yaş) ya da None."""
    want = norm_question(question)
    if not want:
        return None
    since = now_ms - days * 86_400_000
    rows = conn.execute("SELECT task_id, record_json, updated_ms FROM tasks WHERE state='COMPLETED' AND updated_ms>=? AND "
                        "(task_id LIKE 'TASK-ARASTIRMA-%' OR task_id LIKE 'TASK-OGRENME-%') ORDER BY updated_ms DESC", (since,)).fetchall()
    for r in rows:
        try:
            obj = json.loads(r["record_json"]).get("objective") or ""
        except (ValueError, TypeError):
            continue
        q = _question_of(r["task_id"], obj)
        if q is not None and norm_question(q) == want:
            return {"task_id": r["task_id"], "tamamlandi_ms": r["updated_ms"], "yas_gun": round((now_ms - r["updated_ms"]) / 86_400_000, 1)}
    return None


def note_reuse(conn: sqlite3.Connection, clock, subject: str, prior: dict, *, actor: str) -> None:
    from kernel.guardian import audit
    audit.append(conn, clock, actor=actor, kind="router.reuse", subject=subject, decision="RECORDED",
                 reason=f"yol=hafiza: aynı soru {prior['yas_gun']} gün önce {prior['task_id']} ile yanıtlandı; model çağrısı yapılmadı", detail=prior)
