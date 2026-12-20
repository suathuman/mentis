"""Salt-okuma kamu API sorgusu (MBS-012 §3, ADR-148): sorgusu POST gövdesiyle yapılan ücretsiz, anahtarsız, kamuya açık veri API'leri.

Fetch Gateway yalnız GET yapar; gövdeli istek Action Gateway'den geçer (CLAUDE.md §5). Bu modül yalnız İSTEMCİDİR: izin, risk, bütçe ve kayıt Action
Gateway'dedir. Sınırlar kodda sabittir ve yalnız bu dosyada genişletilir (yeni uç nokta = yeni satır + test + manifest/izin imzası):
  - yalnız izin listesindeki (uç nokta kimliği → https alan adı + tam yol) adreslere; yönlendirme izlenmez
  - gövde uç noktanın JSON şemasına uymalı; kimlik bilgisi, çerez, özel başlık yok (yalnız Content-Type/Accept/User-Agent)
  - gövdede kişisel veri kalıbı (e-posta, telefon, IBAN) varsa istek gönderilmez
  - yanıt en çok 2 MB, en çok 20 sn; yanıt GÜVENİLMEYEN veridir (içindeki talimat uygulanmaz)
"""
from __future__ import annotations

import http.client
import json
import re
import ssl

import jsonschema

MAX_BYTES = 2_000_000
TIMEOUT_S = 20
MAX_BODY_CHARS = 4000
PERSONAL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}|\+?\d[\d ()/-]{8,}\d|\b[A-Z]{2}\d{2}[A-Z0-9 ]{11,30}\b")
SECRETISH = re.compile(r"token|api[_-]?key|password|passwd|secret|cookie|session|authorization|login|bearer", re.I)

_STR = {"type": "string", "minLength": 1, "maxLength": 300}
_OSV_ONE = {"type": "object", "additionalProperties": False, "required": ["package"],
            "properties": {"package": {"type": "object", "additionalProperties": False, "required": ["name", "ecosystem"],
                                       "properties": {"name": _STR, "ecosystem": {"enum": ["PyPI", "npm", "Go", "crates.io", "Maven", "RubyGems", "NuGet", "Packagist"]}}},
                           "version": {"type": "string", "maxLength": 80}}}
# Uç nokta kimliği → (alan adı, tam yol, gövde şeması, amaç, örnek gövde). Kimlik izin dosyasının hedefidir (resource.targets).
# 'amac' ve 'ornek' aracın BELGESİDİR (v21 araç kataloğu, ADR-149): model hangi aracı seçeceğine bunlarla karar verir; örnek kod tarafından çağrılmaz.
# Alan adları doğrulandı (20.11.2026): TED — canlı API'ye genel bir kamu sözcüğüyle ("software") deneme isteği; her ad 200 döndü, bilinmeyen ad 400 döner.
# USAspending — birincil sözleşme belgesi (usaspending-api api_contracts/v2/search/spending_by_award.md) ve deneme isteği. Yalnız bu adlar kabul edilir:
# model bilinmeyen bir alan uydurursa istek gönderilmeden reddedilir (4xx iddia başına deneme hakkı yakmaz).
TED_FIELDS = ["publication-number", "notice-title", "buyer-name", "winner-name", "publication-date", "buyer-country", "notice-type",
              "deadline-receipt-tender-date-lot", "total-value", "classification-cpv"]
USA_FIELDS = ["Award ID", "Recipient Name", "Awarding Agency", "Funding Agency", "Description", "Base Obligation Date", "Last Modified Date",
              "Start Date", "End Date", "Award Amount", "Total Outlays", "Contract Award Type", "NAICS", "PSC"]
ENDPOINTS: dict[str, dict] = {
    "osv:/v1/query": {"host": "api.osv.dev", "path": "/v1/query", "schema": _OSV_ONE,
                      "amac": "bağımlılık güvenlik açığı sorgusu (OSV.dev; açık veri, anahtarsız)",
                      "ornek": {"package": {"name": "jinja2", "ecosystem": "PyPI"}, "version": "2.10"}},
    "osv:/v1/querybatch": {"host": "api.osv.dev", "path": "/v1/querybatch",
                           "schema": {"type": "object", "additionalProperties": False, "required": ["queries"],
                                      "properties": {"queries": {"type": "array", "minItems": 1, "maxItems": 100, "items": _OSV_ONE}}},
                           "amac": "toplu bağımlılık açığı sorgusu"},
    "ted:/v3/notices/search": {"host": "api.ted.europa.eu", "path": "/v3/notices/search",
                               "schema": {"type": "object", "additionalProperties": False, "required": ["query", "fields"],
                                          "properties": {"query": {"type": "string", "minLength": 3, "maxLength": 1000},
                                                         "fields": {"type": "array", "minItems": 1, "maxItems": 10, "items": {"enum": TED_FIELDS}},
                                                         "limit": {"type": "integer", "minimum": 1, "maximum": 50}, "page": {"type": "integer", "minimum": 1, "maximum": 20},
                                                         "scope": {"enum": ["ACTIVE", "LATEST", "ALL"]}}},
                               "amac": "AB kamu alım ilanları ve sözleşme verme bildirimleri (TED arama API v3)",
                               "ornek": {"query": "FT~\"<iddiadan anahtar sözcük>\"", "fields": ["publication-number", "notice-title", "buyer-name", "winner-name"], "limit": 10}},
    "usaspending:/api/v2/search/spending_by_award/": {
        "host": "api.usaspending.gov", "path": "/api/v2/search/spending_by_award/",
        "schema": {"type": "object", "additionalProperties": False, "required": ["filters", "fields"],
                   "properties": {"filters": {"type": "object", "additionalProperties": False, "required": ["award_type_codes"],   # birincil belge: zorunlu
                                              "properties": {"keywords": {"type": "array", "minItems": 1, "maxItems": 10, "items": {"type": "string", "minLength": 3, "maxLength": 100}},
                                                             "award_type_codes": {"type": "array", "minItems": 1, "maxItems": 12, "items": {"type": "string", "pattern": r"^[A-Z0-9-]{1,4}$"}},
                                                             "time_period": {"type": "array", "maxItems": 4, "items": {"type": "object", "additionalProperties": False, "required": ["start_date", "end_date"],
                                                                                                                       "properties": {"start_date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"},
                                                                                                                                      "end_date": {"type": "string", "pattern": r"^\d{4}-\d{2}-\d{2}$"}}}}}},
                                  "fields": {"type": "array", "minItems": 1, "maxItems": 14, "items": {"enum": USA_FIELDS}},
                                  "limit": {"type": "integer", "minimum": 1, "maximum": 50}, "page": {"type": "integer", "minimum": 1, "maximum": 20},
                                  "sort": {"enum": USA_FIELDS}, "order": {"enum": ["asc", "desc"]}}},
        "amac": "ABD federal sözleşme ödülleri (gerçekleşmiş kamu harcaması; USAspending API v2)",
        "ornek": {"filters": {"keywords": ["<iddiadan anahtar sözcük>"], "award_type_codes": ["A", "B", "C", "D"]}, "fields": ["Award ID", "Recipient Name", "Award Amount"], "limit": 10}},
}


class PublicApiError(Exception):
    pass


def check(endpoint: str, query: dict) -> list[str]:
    """Gönderimden önceki bütün denetimler; boş liste = gönderilebilir."""
    ep = ENDPOINTS.get(endpoint)
    if ep is None:
        return [f"izin listesinde olmayan uç nokta: {endpoint!r}"]
    errs = [e.message for e in jsonschema.Draft202012Validator(ep["schema"]).iter_errors(query)]
    raw = json.dumps(query, ensure_ascii=False)
    if len(raw) > MAX_BODY_CHARS:
        errs.append(f"sorgu gövdesi {MAX_BODY_CHARS} karakteri aşıyor")
    if PERSONAL.search(raw):
        errs.append("sorgu gövdesinde kişisel veri kalıbı (e-posta, telefon, IBAN) var: gönderilmez")
    if SECRETISH.search(raw):
        errs.append("sorgu gövdesinde kimlik bilgisi benzeri alan ya da değer var: gönderilmez")
    return errs


def post(endpoint: str, query: dict, *, _conn_factory=None) -> dict:
    """Denetlenmiş sorguyu gönderir; {'status', 'bytes', 'data'}. Ağ hatası PublicApiError (sonuç bilinmiyor değildir: okuma yan etkisizdir)."""
    errs = check(endpoint, query)
    if errs:
        raise PublicApiError("; ".join(errs[:3]))
    ep = ENDPOINTS[endpoint]
    body = json.dumps(query, ensure_ascii=False).encode()
    factory = _conn_factory or (lambda host: http.client.HTTPSConnection(host, timeout=TIMEOUT_S, context=ssl.create_default_context()))
    c = factory(ep["host"])
    try:
        c.request("POST", ep["path"], body=body, headers={"Content-Type": "application/json", "Accept": "application/json", "User-Agent": "MENTIS/1 (salt-okuma)"})
        r = c.getresponse()
        if 300 <= r.status < 400:
            raise PublicApiError(f"yönlendirme izlenmez (HTTP {r.status})")
        data = r.read(MAX_BYTES + 1)
    except (OSError, http.client.HTTPException) as e:
        raise PublicApiError(f"ağ hatası: {type(e).__name__}") from None
    finally:
        c.close()
    if len(data) > MAX_BYTES:
        raise PublicApiError("yanıt 2 MB sınırını aşıyor")
    if r.status != 200:
        raise PublicApiError(f"HTTP {r.status}")
    try:
        parsed = json.loads(data)
    except ValueError:
        raise PublicApiError("yanıt JSON değil") from None
    return {"status": r.status, "bytes": len(data), "data": parsed}
