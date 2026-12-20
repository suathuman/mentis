"""Talep sinyali ayrıştırıcıları: bir kaynaktan çekilmiş ham öğeyi fırsat hattının beklediği `notice` biçimine çevirir.

Ayrıştırma deterministiktir (model yok): çekilen içerik güvenilmeyen veridir ve burada yalnızca veri olarak okunur.
Ayrıştırıcı hiçbir şey göndermez, kimseyle iletişim kurmaz; çıktısı bir fırsat ADAYIDIR (talep durumu HYPOTHESIS).
"""
from __future__ import annotations

import json
import re
from html import unescape

_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")
_SEEKING = re.compile(r"^\W{0,4}seeking\s+freelancers?\b", re.I)
_REMOTE = re.compile(r"\bremote\b", re.I)
_BUDGET = re.compile(r"(?:[$€£]\s?\d[\d,.]*\s?[kK]?(?:\s?[-–/]\s?[$€£]?\s?\d[\d,.]*\s?[kK]?)?(?:\s?(?:/|per\s)\s?(?:h|hr|hour|day|week|month))?)|(?:\b\d[\d,.]*\s?[kK]?\s?(?:USD|EUR|CHF|GBP)\b)")


def clean(html: str) -> str:
    return _WS.sub(" ", unescape(_TAG.sub(" ", html.replace("<p>", "\n")))).strip()


def hn_seeking_freelancer(raw_json: str) -> dict | None:
    """Hacker News 'Freelancer? Seeking freelancer?' başlığındaki bir yorumu ayrıştırır.
    Yalnızca iş VEREN ('SEEKING FREELANCER') yorumlar sinyal sayılır; iş arayanlar, silinmiş ve ölü yorumlar atlanır."""
    try:
        d = json.loads(raw_json)
    except ValueError:
        return None
    if not isinstance(d, dict) or d.get("type") != "comment" or d.get("deleted") or d.get("dead"):
        return None
    if not isinstance(d.get("id"), int) or not isinstance(d.get("text"), str) or not isinstance(d.get("by"), str):
        return None
    text = clean(d["text"])
    if not _SEEKING.match(text) or len(text) < 40:
        return None
    budget = _BUDGET.search(text)
    return {"external_id": f"hn:{d['id']}", "title": text[:180], "buyer": {"name": f"hn:{d['by'][:40]}", "country": None, "registry_id": None},
            "closes_at": None, "official_ref": None, "application_channel": "hn_comment", "is_published_call": False,
            "facts": {"remote": bool(_REMOTE.search(text)), "budget_mentioned": budget.group(0)[:40] if budget else None, "chars": len(text),
                      "posted_unix": d.get("time") if isinstance(d.get("time"), int) else None}}


_CONTRACT = re.compile(r"\b(contract(?:or|ors|ing)?|freelanc(?:e|er|ers|ing)|part[- ]time|consult(?:ant|ants|ing)|fractional|project[- ]based)\b", re.I)
SKILLS = {"python": r"python|django|fastapi|flask", "javascript": r"javascript|typescript|node\.?js|react|next\.?js|vue|angular|web ?site|\bcms\b|wordpress", "ai_ml": r"\bai\b|\bllm|machine learning|\bml\b|genai|rag\b|agents?\b",
          "data": r"data engineer|etl|analytics|\bsql\b|postgres|dbt|snowflake|bigquery", "devops": r"devops|kubernetes|terraform|\baws\b|\bgcp\b|azure|sre\b",
          "mobile": r"\bios\b|android|swift|kotlin|react native|flutter", "ecommerce": r"shopify|e-?commerce|woocommerce|stripe", "automation": r"automation|automate|workflow|integration|zapier|\bn8n\b",
          "design": r"designer|\bux\b|\bui\b|figma", "marketing": r"marketing|\bseo\b|growth|content|ads\b", "backend": r"backend|\bgo(lang)?\b|\brust\b|java\b|\bc\+\+|ruby|rails|elixir|php"}
_SKILL_RX = {k: re.compile(v, re.I) for k, v in SKILLS.items()}


def hn_who_is_hiring_contract(raw_json: str) -> dict | None:
    """Hacker News 'Who is hiring?' başlığındaki bir ilanı ayrıştırır. Yalnızca sözleşmeli / serbest / yarı zamanlı / danışmanlık
    geçen canlı ilanlar sinyal sayılır. Bu bir İŞE ALIM ilanıdır, hizmet satın alma talebi değil: fırsat HYPOTHESIS doğar."""
    try:
        d = json.loads(raw_json)
    except ValueError:
        return None
    if not isinstance(d, dict) or d.get("type") != "comment" or d.get("deleted") or d.get("dead"):
        return None
    if not isinstance(d.get("id"), int) or not isinstance(d.get("text"), str) or not isinstance(d.get("by"), str):
        return None
    text = clean(d["text"])
    terms = sorted({m.group(1).lower() for m in _CONTRACT.finditer(text)})
    if len(text) < 80 or not terms:
        return None
    head = text.split("|")[0].strip() if "|" in text[:160] else ""
    company = head[:60] if 2 <= len(head) <= 60 else f"hn:{d['by'][:40]}"
    budget = _BUDGET.search(text)
    return {"external_id": f"hn:{d['id']}", "title": text[:180], "buyer": {"name": company, "country": None, "registry_id": None},
            "closes_at": None, "official_ref": None, "application_channel": "hn_comment", "is_published_call": False,
            "facts": {"remote": bool(_REMOTE.search(text)), "budget_mentioned": budget.group(0)[:40] if budget else None, "chars": len(text),
                      "posted_unix": d.get("time") if isinstance(d.get("time"), int) else None, "terms": terms,
                      "skills": sorted(k for k, rx in _SKILL_RX.items() if rx.search(text))}}


_REMOTIVE_TYPES = ("contract", "freelance", "part_time")


def remotive_contract(raw_json: str) -> list[dict]:
    """Remotive açık API yanıtını (jobs listesi) ayrıştırır. Yalnızca iş türü sözleşmeli / serbest / yarı zamanlı olan ilanlar sinyaldir.
    Tek yanıt birden çok sinyal taşır. Kaynak koşulu: ilanlar yeniden yayımlanmaz; yalnızca iç değerlendirme."""
    try:
        d = json.loads(raw_json)
    except ValueError:
        return []
    out = []
    for j in (d.get("jobs") if isinstance(d, dict) else None) or []:
        if not isinstance(j, dict) or j.get("job_type") not in _REMOTIVE_TYPES or not isinstance(j.get("id"), int):
            continue
        title, company = str(j.get("title") or "")[:120], str(j.get("company_name") or "")[:60]
        if not title or not company:
            continue
        text = title + " " + clean(str(j.get("description") or ""))[:6000]
        posted = None
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(j.get("publication_date") or ""))
        if m:
            import calendar
            posted = calendar.timegm((int(m[1]), int(m[2]), int(m[3]), 0, 0, 0))
        salary = str(j.get("salary") or "").strip()
        out.append({"external_id": f"remotive:{j['id']}", "title": f"{title} — {company}"[:180], "buyer": {"name": company, "country": None, "registry_id": None},
                    "closes_at": None, "official_ref": None, "application_channel": "remotive_listing", "is_published_call": False,
                    "facts": {"remote": True, "budget_mentioned": salary[:40] or None, "chars": len(text), "posted_unix": posted,
                              "terms": [j["job_type"].replace("_", "-")], "skills": sorted(k for k, rx in _SKILL_RX.items() if rx.search(text))}})
    return out


_CPV_RELEVANT = ("72", "48")     # 72: BT hizmetleri, 48: yazılım paketleri. Daha geniş kodlar (79, 73…) konu dışı ilan getirdi ve çıkarıldı.
_TENDER_WORDS = re.compile(r"software|digital|website|web site|\bdata\b|automation|artificial intelligence|\bAI\b|machine learning|chatbot|dashboard|analytics|"
                           r"\bapp\b|application development|CRM|integration|social media|marketing|\bSEO\b|content", re.I)


def ocds_tender(raw_json: str) -> list[dict]:
    """Açık Sözleşme Veri Standardı (OCDS) yayın paketini ayrıştırır (ör. İngiltere Contracts Finder). Yalnızca ihale aşamasındaki,
    konusu yazılım/dijital/veri/pazarlama olan ilanlar sinyaldir. Bunlar yayımlanmış resmî alım çağrılarıdır."""
    try:
        d = json.loads(raw_json)
    except ValueError:
        return []
    out = []
    for r in (d.get("releases") if isinstance(d, dict) else None) or []:
        t = r.get("tender") if isinstance(r, dict) else None
        if not isinstance(t, dict) or not isinstance(r.get("ocid"), str) or not isinstance(t.get("title"), str):
            continue
        desc = clean(str(t.get("description") or ""))[:4000]
        cpv = str(((t.get("classification") or {}).get("id")) or "")
        text = t["title"] + " " + desc
        if not (cpv.startswith(_CPV_RELEVANT) or _TENDER_WORDS.search(t["title"])):     # açıklamadaki sözcük yetmez: yalnızca sınıf kodu ya da başlık
            continue
        buyer = str(((r.get("buyer") or {}).get("name")) or "")[:80]
        if not buyer:
            continue
        val = t.get("value") if isinstance(t.get("value"), dict) else {}
        amount = val.get("amount") if isinstance(val.get("amount"), (int, float)) and not isinstance(val.get("amount"), bool) else None
        end = str(((t.get("tenderPeriod") or {}).get("endDate")) or "")
        posted = None
        m = re.match(r"(\d{4})-(\d{2})-(\d{2})", str(r.get("date") or ""))
        if m:
            import calendar
            posted = calendar.timegm((int(m[1]), int(m[2]), int(m[3]), 0, 0, 0))
        closes = end[:19] + "Z" if re.match(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}", end) else None
        out.append({"external_id": f"ocds:{r['ocid'][:80]}", "title": t["title"][:180], "buyer": {"name": buyer, "country": "GB", "registry_id": None},
                    "closes_at": closes, "official_ref": r["ocid"][:80], "application_channel": "public_tender", "is_published_call": True,
                    "facts": {"remote": False, "budget_mentioned": f"{val.get('currency', 'GBP')} {amount:,.0f}" if amount else None, "chars": len(text), "posted_unix": posted,
                              "terms": ["tender"], "skills": sorted(k for k, rx in _SKILL_RX.items() if rx.search(text)), "value": amount, "cpv": cpv[:12],
                              "sme_suitable": bool((t.get("suitability") or {}).get("sme")), "closes_at": closes}})
    return out


PARSERS = {"ocds_tender": ocds_tender, "hn_seeking_freelancer": hn_seeking_freelancer, "hn_who_is_hiring_contract": hn_who_is_hiring_contract, "remotive_contract": remotive_contract}
