"""Ticari kanıt değerlendirmesi (MBS-008 §3): modelin muhakemesi yapılandırılmış iddialara dönüşür; hükmü kod verir.

İlkeler:
- Her iddia bir TÜR taşır. Tür modelden gelir ama asimetrik güvenilir: model bir iddiayı yalnız kendi beyanıyla ödeme düzeyine çıkaramaz;
  ödeme düzeyindeki iddia ancak bağımsız doğrulamadan geçerse sayılır. Kod bir türü düşürebilir, yükseltemez.
- "var": false olan iddia olumsuz kanıttır; hiçbir kural onu olumluya çevirmez. "bulunamadı / doğrulanamadı / bilinmiyor" olumlu kanıt değildir.
- Bağlantı verilmiş olması sayfanın açıldığı ve iddiayı desteklediği anlamına gelmez: her iddianın doğrulama durumu ayrıdır
  (DOGRULANMADI → ya DOGRULANDI ya DOGRULANAMADI). Doğrulanmamış iddia doğrulanmış sayılmaz.
- Eksik ödeme kanıtı girişimi elemez; yalnız doğrulanmış fırsat olarak yükselmesini engeller.
- Hüküm bağlantı ya da fiyat SAYISINA değil, türlü ve kaynaklı iddiaların hangi kanıt düzeyini kurduğuna bakar.
"""
from __future__ import annotations

import hashlib
import json
import re

# Tür → (kanıt merdivenindeki düzey, açıklama). Düzeyler scoring.EVIDENCE_LADDER ile aynı adları kullanır; None: hizmet satın alma kanıtı değil.
CLAIM_TYPES = {
    "rakip_hizmet_fiyati": ("yayimlanmis_fiyat", "rakibin yayımladığı hizmet fiyatı"),
    "yazilim_abonelik_fiyati": (None, "alternatif yazılımın abonelik fiyatı (müşterinin alternatif maliyeti; rakip hizmet fiyatı değildir)"),
    "is_ilani_maas": (None, "iş ilanı ve maaş (çalışana ödenir; hizmet satın alma değildir)"),
    "satin_alma_butcesi": ("odeme_niyeti", "yayımlanmış satın alma bütçesi (niyet; gerçekleşmiş alım değil)"),
    "gerceklesmis_sozlesme": ("gerceklesmis_satin_alma", "gerçekleşmiş ticari sözleşme (ihale sonucu, sözleşme kaydı)"),
    "musteri_odeme_davranisi": ("gerceklesmis_satin_alma", "müşterinin gerçek ödeme davranışı (adı geçen ödeyen müşteri, satış/tamamlanmış iş sayısı)"),
    "kendi_teklifimiz": (None, "kendi teklifimiz (iç kayıt; dış kanıt değildir)"),
    "kendi_tahsilatimiz": ("kendi_tahsilatimiz", "kendi tahsilatımız (yalnız iç muhasebe kaydından; modelden gelemez)"),
    "musteri_problemi": (None, "müşteri problemi / karşılanmamış ihtiyaç"),
    "model_varsayimi": (None, "model varsayımı ya da tahmini (kanıt değildir)"),
}
PAYMENT_TYPES = ("gerceklesmis_sozlesme", "musteri_odeme_davranisi")
INTERNAL_ONLY = ("kendi_teklifimiz", "kendi_tahsilatimiz")          # web araştırmasından gelemez: reddedilir
PRICE_TYPE = "rakip_hizmet_fiyati"
UNTYPED_PRICE = "fiyat_turu_bilinmiyor"                              # eski biçim (MBS-007) fiyat kaydı: türü sınıflandırılmadan ölçüt saymaz
UNTYPED_PAYMENT = "odeme_iddiasi_turu_bilinmiyor"
FIELDS = ("tur", "iddia", "var", "kaynak", "tarih", "pazar", "segment", "kapsam", "para", "tutar", "donem")

UNVERIFIED, VERIFIED, FAILED = "DOGRULANMADI", "DOGRULANDI", "DOGRULANAMADI"
LINK = re.compile(r"https?://[^\s)\]>\"'`,;]+")
# Yedek emniyet (birincil mekanizma değil): eski biçimde ödeme alanının yokluk beyanı. Yeni biçimde "var": false esastır.
NONE_SAID = re.compile(r"bulunamad|bulunmad|doğrulanamad|dogrulanamad|bilinmiyor|kanıt(ı)? yok|gösteren[^.]{0,80}\byok\b|^\s*yok\b|not found|"
                       r"no (independent |direct )?evidence|none found|unknown|nicht gefunden|kein(e|en)? (nachweis|beleg)", re.I)

MIN_PRICES, MIN_PRICE_DOMAINS = 3, 3
PAY_QUOTE = re.compile(r"customer|client|paid|paying|purchas|sold|sales|order|subscriber|contract|award|zuschlag|vergabe|vergeben|kunde|bezahl|verkauf|auftrag|"
                       r"müşteri|ödeyen|ödendi|satış|satıldı|sözleşme|ihale sonucu|sipariş|abone|client|achat|vendu", re.I)
VERIFY_MAX = 4                                                      # bir doğrulama görevinde en çok bu kadar iddia (en değerlisi önce)

INSTRUCTION = """

Raporun EN SONUNA, başka hiçbir şeyle karıştırmadan, tek bir JSON nesnesi ekle:
{"iddialar": [{"tur": "<tür>", "iddia": "tek cümle", "var": true|false, "kaynak": "https://...", "tarih": "YYYY-AA ya da bilinmiyor",
  "pazar": "ülke/bölge", "segment": "müşteri tipi", "kapsam": "hizmetin kapsamı", "para": "CHF|EUR|GBP|USD|", "tutar": sayı|null, "donem": "ay|proje|saat|yıl|tek sefer|"}],
 "hukum": "destekliyor|curutuyor|belirsiz"}
Tür şunlardan biri olmalı:
- rakip_hizmet_fiyati: AYNI hizmeti satan bir sağlayıcının yayımladığı fiyatı (ajans, serbest çalışan, hizmet şirketi).
- yazilim_abonelik_fiyati: müşterinin hizmet yerine kullanabileceği bir YAZILIMIN abonelik fiyatı (ör. bir planlama aracı). Bu rakip hizmet fiyatı DEĞİLDİR.
- is_ilani_maas: bir iş ilanı ya da maaş.
- satin_alma_butcesi: bir alıcının yayımladığı satın alma bütçesi (ihale ilanı, iş talebi bütçesi).
- gerceklesmis_sozlesme: gerçekleşmiş bir alım (ihale sonucu, sözleşme kaydı).
- musteri_odeme_davranisi: müşterilerin bu hizmete GERÇEKTEN ödediğini gösteren kanıt (adı geçen ödeyen müşteri, satış ya da tamamlanmış ücretli iş sayısı).
- musteri_problemi: müşterinin yaşadığı problem ya da karşılanmamış ihtiyaç (kaynaklı).
- model_varsayimi: kaynağa dayanmayan kendi tahminin.
Bir şeyi aradın ve BULAMADIYSAN onu da yaz: "var": false. Örn. ödeme kanıtı bulamadıysan {"tur": "musteri_odeme_davranisi", "iddia": "...", "var": false}.
Bir fiyat sayfası ödeme kanıtı değildir. Her "var": true iddianın kaynağı raporun anlatı kısmında bağlantısıyla geçmeli; bulamadığın şeyi yazma."""


def claim_id(c: dict) -> str:
    key = json.dumps([c.get("tur"), str(c.get("kaynak") or "").rstrip("/.,;"), c.get("tutar"), (c.get("iddia") or "")[:120]], ensure_ascii=False)
    # Yalnız harf: rakam içeren kimlik veri çıkış denetiminde IBAN/telefon örüntüsüne benzeyip istemi haksız yere durduruyordu.
    return "IDD-" + hashlib.sha256(key.encode()).hexdigest()[:12].upper().translate(str.maketrans("0123456789", "GHJKLMNPQR"))


def domain(url: str) -> str:
    m = re.match(r"https?://(?:www\.)?([^/:?#]+)", url or "")
    return m.group(1).lower() if m else ""


def _num(v) -> float | None:
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 else None


def _block(text: str) -> tuple[dict, str]:
    """Raporun sonundaki JSON nesnesi ve ondan önceki anlatı. JSON anlatıya sayılmaz (bağlantıyı yalnız JSON'a yazmak yetmez)."""
    for m in reversed(list(re.finditer(r"\{", text or ""))):
        try:
            d = json.loads(text[m.start():text.rindex("}") + 1])
        except ValueError:
            continue
        if isinstance(d, dict) and ("iddialar" in d or "fiyatlar" in d):
            return d, text[:m.start()]
    return {}, text or ""


def parse(text: str) -> dict:
    """Rapor → iddialar. Yeni biçim ("iddialar") birincildir; eski biçim ("fiyatlar" + "odeme_kaniti") türsüz iddiaya çevrilir."""
    d, body = _block(text)
    links = {u.rstrip("/.,;") for u in LINK.findall(body)}
    claims, rejected = [], []
    raw = d.get("iddialar") if isinstance(d.get("iddialar"), list) else None
    legacy = raw is None
    if legacy:
        raw = []
        for p in (d.get("fiyatlar") if isinstance(d.get("fiyatlar"), list) else [])[:30]:
            if isinstance(p, dict):
                raw.append({"tur": UNTYPED_PRICE, "iddia": str(p.get("saglayici") or "")[:120], "var": True, "kaynak": p.get("kaynak"),
                            "para": p.get("para"), "tutar": p.get("fiyat"), "donem": p.get("birim")})
        pay = str(d.get("odeme_kaniti") or "").strip()
        if pay:
            urls = LINK.findall(pay)
            raw.append({"tur": UNTYPED_PAYMENT, "iddia": pay[:200], "var": not NONE_SAID.search(pay), "kaynak": urls[0] if urls else None})
    for c in raw[:40]:
        if not isinstance(c, dict):
            continue
        c = {k: c.get(k) for k in FIELDS}
        t = c["tur"]
        if t not in CLAIM_TYPES and t not in (UNTYPED_PRICE, UNTYPED_PAYMENT):
            rejected.append(f"bilinmeyen tür: {str(t)[:30]}")
            continue
        if t in INTERNAL_ONLY:
            rejected.append(f"{t}: iç kayıttan gelir, web araştırması bunu beyan edemez")
            continue
        if not isinstance(c["var"], bool):
            rejected.append("var alanı true/false değil")
            continue
        src = str(c["kaynak"] or "").rstrip("/.,;")
        if c["var"] and t != "model_varsayimi" and src not in links:
            rejected.append(f"kaynak raporun anlatısında yok: {src[:60] or '—'}")
            continue
        if c["var"] and t in (PRICE_TYPE, UNTYPED_PRICE, "yazilim_abonelik_fiyati", "satin_alma_butcesi", "is_ilani_maas") and _num(c["tutar"]) is None:
            rejected.append(f"{t}: tutar sayı değil")
            continue
        if c["var"] and NONE_SAID.search(str(c["iddia"] or "")) and t in PAYMENT_TYPES + (UNTYPED_PAYMENT,):
            c["var"] = False                                         # "var": true ama metin yokluk söylüyor: olumsuz sayılır (düşürme yönünde)
        c["kaynak"], c["id"], c["dogrulama"] = src or None, claim_id(c), UNVERIFIED
        claims.append(c)
    return {"claims": claims, "rejected": rejected, "legacy": legacy, "links": sorted(links), "model_hukum": d.get("hukum")}


def _norm(t: str) -> str:
    return re.sub(r"\s+", " ", (t or "").replace("\u00a0", " ")).strip().casefold()


def apply_verification(claims: list[dict], results: dict[str, dict], *, pages: list[str] | None = None) -> list[dict]:
    """Doğrulama görevinin sonucu: {claim_id: {"durum": "var|yok|acilamadi", "alinti": "..."}}. Kod kuralı: birebir alıntı olmalı; parasal iddiada
    tutar alıntıda geçmeli. Model 'var' dese de alıntı tutmazsa DOGRULANAMADI. Sonuç yalnız düzeyi düşürebilir; doğrulama türü değiştirmez."""
    out = []
    for c in claims:
        r = results.get(c["id"])
        c = dict(c)
        if r is not None:
            q = str(r.get("alinti") or "")
            ok = r.get("durum") == "var" and len(q.strip()) >= 12
            n = _num(c.get("tutar"))
            if ok and c.get("tur") in PAYMENT_TYPES + (UNTYPED_PAYMENT,):   # ödeme iddiasının alıntısı ödeme/müşteri/alım ifadesi içermeli (asgari emniyet)
                ok = bool(PAY_QUOTE.search(q))
            if ok and n is not None:
                ok = any(abs(float(x.replace("'", "").replace(",", "")) - n) < 0.01 for x in re.findall(r"\d[\d',]*(?:\.\d+)?", q) if x.strip("',"))
            if pages is not None:                                   # sayfa KODLA açıldı: alıntı sayfa metninde birebir geçmeli
                ok = ok and any(_norm(q) in _norm(pg) for pg in pages if pg)
                c["dogrulama_kaynagi"] = "kod (sayfa açıldı)"
            else:
                c["dogrulama_kaynagi"] = "ikinci model okuması"
            c["dogrulama"], c["alinti"] = (VERIFIED if ok else FAILED), q[:300]
        out.append(c)
    return out


def evaluate(parsed: dict, *, ok: bool) -> dict:
    """Hüküm (kod). Dönen 'verdict':
    BAŞARISIZ        — görev sonuçlanmadı.
    SINIFLANDIRMA    — eski biçim: fiyatların türü bilinmiyor; aynı rapor yeniden kullanılarak türlere ayrılmalı (yeni araştırma yok).
    DOGRULAMA        — rakip hizmet fiyatı ölçütü tuttu ve ödeme iddiası var ama doğrulanmadı: en değerli iddialar bağımsız doğrulanmalı.
    DEVAM            — ölçüt tuttu ve en az bir ödeme düzeyi iddiası DOĞRULANDI (doğrulanmış fırsat adayı; yine de gelir değildir).
    YENI_ARASTIRMA   — soru düşen ölçüte daralır (odak: fiyat | odeme).
    DURDURMA_ONERISI — 3+ bağımsız kaynakta hiç fiyat yok."""
    cl = parsed["claims"]
    pos = [c for c in cl if c["var"]]
    prices = [c for c in pos if c["tur"] == PRICE_TYPE and c["dogrulama"] != FAILED]
    untyped = [c for c in pos if c["tur"] == UNTYPED_PRICE]
    pay = [c for c in pos if c["tur"] in PAYMENT_TYPES and c["dogrulama"] != FAILED]
    pay_untyped = [c for c in pos if c["tur"] == UNTYPED_PAYMENT]
    price_domains = {domain(c["kaynak"]) for c in prices} - {""}
    price_met = len(prices) >= MIN_PRICES and len(price_domains) >= MIN_PRICE_DOMAINS
    verified_pay = [c for c in pay if c["dogrulama"] == VERIFIED]
    code_verified = bool(verified_pay) and all(c.get("dogrulama_kaynagi", "").startswith("kod") for c in verified_pay)
    domains = {domain(u) for u in parsed["links"]} - {""}
    negatives = [c for c in cl if not c["var"]]
    if not ok:
        verdict, odak = "BAŞARISIZ", None
    elif untyped and not price_met:
        verdict, odak = "SINIFLANDIRMA", None
    elif price_met and verified_pay:
        verdict, odak = "DEVAM", None
    elif price_met and (pay or pay_untyped):
        verdict, odak = "DOGRULAMA", None
    elif price_met:
        verdict, odak = "YENI_ARASTIRMA", "odeme"
    elif not pos and len(domains) >= 3:
        verdict, odak = "DURDURMA_ONERISI", None
    else:
        verdict, odak = "YENI_ARASTIRMA", "fiyat"
    by_type: dict[str, int] = {}
    for c in pos:
        by_type[c["tur"]] = by_type.get(c["tur"], 0) + 1
    return {"verdict": verdict, "odak": odak, "code_verified": code_verified, "price_met": price_met, "prices": len(prices), "price_domains": len(price_domains),
            "payment_claims": len(pay) + len(pay_untyped), "verified_payment": len(verified_pay), "untyped_prices": len(untyped),
            "negatives": [f"{c['tur']}: {str(c.get('iddia') or '')[:100]}" for c in negatives][:6], "by_type": by_type, "domains": len(domains),
            "to_verify": [c["id"] for c in sorted(pay + pay_untyped, key=lambda c: 0) + sorted(prices, key=lambda c: -(_num(c.get("tutar")) or 0))
                          if c["dogrulama"] == UNVERIFIED][:VERIFY_MAX]}


def summary(ev: dict) -> str:
    t = ", ".join(f"{k} {v}" for k, v in sorted(ev["by_type"].items())) or "yok"
    gecici = (" (ödeme kanıtı kaynağında kodla doğrulandı)" if ev.get("code_verified") else " (GEÇİCİ: doğrulama ikinci model okumasıdır, sayfa kodla açılmadı)") \
        if ev["verdict"] == "DEVAM" else ""
    return (f"{ev['verdict']}{gecici}: rakip hizmet fiyatı {ev['prices']} ({ev['price_domains']} alan adı; ölçüt {'tuttu' if ev['price_met'] else 'tutmadı'}); "
            f"türlere göre olumlu iddia: {t}; ödeme iddiası {ev['payment_claims']}, doğrulanmış {ev['verified_payment']}"
            + (f"; türü bilinmeyen fiyat {ev['untyped_prices']}" if ev["untyped_prices"] else "")
            + (f"; olumsuz bulgular: {' | '.join(ev['negatives'])}" if ev["negatives"] else ""))


CLASSIFY_TARGETS = ("rakip_hizmet_fiyati", "yazilim_abonelik_fiyati", "is_ilani_maas", "satin_alma_butcesi", "model_varsayimi")


def apply_classification(claims: list[dict], mapping: dict[str, str]) -> tuple[list[dict], list[str]]:
    """Türsüz (eski biçim) fiyat kayıtlarına modelin verdiği tür. Asimetrik: fiyat kaydı ödeme türüne çıkarılamaz; izinsiz ya da eksik tür
    'model_varsayimi'na düşer (ölçüte sayılmaz). Türü belli iddialar ve doğrulama durumu değişmez."""
    out, bad = [], []
    for c in claims:
        c = dict(c)
        if c.get("tur") == UNTYPED_PRICE:
            t = mapping.get(c["id"])
            if t not in CLASSIFY_TARGETS:
                bad.append(f"{c['id']}: tür {str(t)[:30]} kabul edilmedi")
                t = "model_varsayimi"
            c["tur"], c["siniflandiran"] = t, "model (aynı rapordan; doğrulanmadı)"
        elif c.get("tur") == UNTYPED_PAYMENT and c.get("var"):
            c["tur"] = "musteri_odeme_davranisi"                    # yalnız bağımsız doğrulamadan geçerse sayılır (DOGRULANMADI kalır)
        out.append(c)
    return out, bad


def evaluate_custom(parsed: dict, kabul: dict) -> dict:
    """MENTIS'in kendi sorusunun ölçütü: istenen türlerden en az min_kaynak olumlu iddia, bağımsız alan adlarından. Karşılanırsa BILGI_KAZANILDI
    (iddialar doğrulanmamış bilgi olarak kalır; fırsat doğrulanmış sayılmaz), karşılanmazsa YENI_ARASTIRMA."""
    want = set(kabul.get("kanit_turleri") or [])
    pos = [c for c in parsed["claims"] if c["var"] and c["tur"] in want]
    doms = {domain(c.get("kaynak") or "") for c in pos} - {""}
    met = len(doms) >= int(kabul.get("min_kaynak") or 2)
    by_type: dict[str, int] = {}
    for c in parsed["claims"]:
        if c["var"]:
            by_type[c["tur"]] = by_type.get(c["tur"], 0) + 1
    return {"verdict": "BILGI_KAZANILDI" if met else "YENI_ARASTIRMA", "odak": None if met else "fiyat", "price_met": False, "prices": 0, "price_domains": 0,
            "payment_claims": 0, "verified_payment": 0, "untyped_prices": 0, "by_type": by_type, "domains": len(doms),
            "negatives": [f"{c['tur']}: {str(c.get('iddia') or '')[:100]}" for c in parsed["claims"] if not c["var"]][:6], "to_verify": []}
