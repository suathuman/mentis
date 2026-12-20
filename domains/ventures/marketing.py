"""Pazarlama bilgisi ve teklif denetimi (ADR-070; docs/14 VENTURES, docs/16 EVOLUTION).

Bilgi tabanı `ops/bilgi/pazarlama.yaml` tek kaynaktır: her ilkenin uygulanışı, kanıt düzeyi ve etik sınırı vardır.
Görevler ilkeleri KANIT olarak alır (talimat olarak değil). CURUTULMUS ve TARTISMALI ilkeler "kullanılmaz" diye geçer:
sistemin neyi kullanmayacağını da bilmesi gerekir.

`check_offer` kaba bir denetçidir: yasak iddiaları (vaat, sahte aciliyet, sahte kanıt) HATA, eksik teklif bileşenlerini UYARI
olarak döndürür. Sözcük eşleştirmesine dayanır; metnin gerçekten ikna edici ya da doğru olduğunu ÖLÇMEZ.
"""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

from kernel import contracts as C

FILE = C.ROOT / "ops" / "bilgi" / "pazarlama.yaml"
LEVELS = ("GUCLU", "ORTA", "TARTISMALI", "CURUTULMUS", "CERCEVE", "KURAL")
AREAS = ("temel", "konumlandirma", "teklif", "fiyat", "mesaj", "davranis", "noro", "kanal", "arastirma", "olcum", "etik")
UNUSABLE = ("TARTISMALI", "CURUTULMUS")
FIELDS = {"id", "area", "name", "core", "apply", "evidence", "source", "limit"}


class KnowledgeError(Exception):
    pass


@lru_cache(maxsize=4)
def _load(path: str, mtime: float) -> dict:
    d = C.load_yaml(Path(path))
    if d.get("schema") != "pazarlama-bilgi/1" or not isinstance(d.get("principles"), list):
        raise KnowledgeError("pazarlama bilgi tabanı okunamadı")
    seen = set()
    for p in d["principles"]:
        if set(p) - FIELDS or not {"id", "area", "name", "core", "apply", "evidence", "source"} <= set(p):
            raise KnowledgeError(f"ilke alanları hatalı: {p.get('id')}")
        if p["id"] in seen or not re.fullmatch(r"PZ-[A-Z]{3}-\d{2}", p["id"]) or p["area"] not in AREAS or p["evidence"] not in LEVELS:
            raise KnowledgeError(f"ilke kaydı hatalı: {p['id']}")
        if p["evidence"] in UNUSABLE and "limit" not in p and "ullanılmaz" not in p["apply"]:
            raise KnowledgeError(f"kullanılmayacak ilke açıkça işaretlenmeli: {p['id']}")
        seen.add(p["id"])
    return d


def load(path: Path = FILE) -> dict:
    return _load(str(path), path.stat().st_mtime)


def evidence_lines(areas: tuple[str, ...] | None = None) -> list[str]:
    """Model görevine kanıt olarak verilecek satırlar. Kanıt düzeyi ve sınır her satırda taşınır."""
    d, out = load(), []
    for p in d["principles"]:
        if areas and p["area"] not in areas:
            continue
        head = f"{p['id']} [{p['area']}; kanıt düzeyi: {p['evidence']}] {p['name']}"
        if p["evidence"] in UNUSABLE:
            out.append(f"{head} — KULLANILMAZ. {p['core']} Neden: {p['source']}.")
        else:
            out.append(f"{head} — {p['core']} Uygulama: {p['apply']}" + (f" Sınır: {p['limit']}" if p.get("limit") else "") + f" (kaynak: {p['source']})")
    return out


# ---------------------------------------------------------------- teklif denetimi
_FORBIDDEN = (
    ("vaat", "PZ-ETK-01", r"garanti(?!si (?:ver(?:il)?me|yok|değil))|guarantee|garantiert|kesin (?:sonuç|kazanç|gelir|başarı)|risksiz|%\s?100|yüzde yüz"),
    ("sahte_aciliyet", "PZ-DAV-03", r"sadece bugün|yalnızca bugün|son \d+ (?:kişi|yer|kontenjan)|only today|nur heute|kaçırma(?:yın)?!"),
    ("curutulmus_model", "PZ-NOR-05", r"sürüngen beyin|reptil(?:ian)? brain|satın alma düğmesi|buy button|bilinçaltına (?:mesaj|hitap)|subliminal"),
    ("kanitsiz_oran", "PZ-NOR-07", r"kararların %\s?9\d|9\d% of (?:all )?decisions"),
)
_REQUIRED = (
    ("hedef_kitle", "PZ-TEM-01", r"kimin için|kimler için|hedef (?:kitle|müşteri)|için uygun|for whom|zielgruppe"),
    ("sorun", "PZ-MES-02", r"sorun|problem|zorluk|elle |vakit|zaman alıyor"),
    ("sonuc", "PZ-MES-03", r"sonuç|çıktı|elde ed|teslim edilen|ne alırsınız|ne alırsın"),
    ("kanit", "PZ-TEK-04", r"kanıt|kabul test|test(?:ler)?(?:i|den)? geç|çalışan örnek|örnek çıktı"),
    ("kapsam", "PZ-TEK-03", r"dahil değil|kapsam dışı|kapsamda olmayan"),
    ("sure", "PZ-TEK-01", r"\d+\s*(?:iş )?gün|\d+\s*hafta|süre|teslim tarihi"),
    ("fiyat", "PZ-FIY-05", r"fiyat|ücret|chf|eur|gbp|try|\[sahibi belirleyecek\]"),
    ("cagri", "PZ-MES-05", r"sonraki adım|görüşme|yanıtla|iletişim|randevu|başlamak için"),
)


def check_offer(text: str) -> list[dict]:
    """Teklif metnini bilgi tabanındaki kurallara göre tarar. HATA varsa metin gönderime hazır sayılmaz."""
    low, out = text.lower(), []
    for rule, pid, pat in _FORBIDDEN:
        for m in re.finditer(pat, low):
            s = max(0, m.start() - 40)
            out.append({"level": "HATA", "rule": rule, "principle": pid, "message": f"yasak ifade: «…{' '.join(text[s:m.end() + 30].split())}…»"})
    for rule, pid, pat in _REQUIRED:
        if not re.search(pat, low):
            out.append({"level": "UYARI", "rule": f"eksik_{rule}", "principle": pid, "message": f"teklif bileşeni bulunamadı: {rule}"})
    if re.search(r"\[sahibi belirleyecek\]|\[doğrulanacak\]", low):
        out.append({"level": "UYARI", "rule": "acik_alan", "principle": "PZ-FIY-05", "message": "doldurulmamış alan var; kullanıcı kararı bekliyor"})
    return out
