"""İşe göre bilgi seçimi (ADR-096): yerel, ücretsiz, deterministik. Sorgu ile belge arasında ortak sözcük köklerinin nadirlik ağırlıklı toplamı.
Türkçe ekler için kaba kök: sözcüğün ilk altı harfi. Model çağrısı yoktur; sınırı anlam değil sözcük eşleşmesidir."""
import math
import re

STOP = frozenset("bir ve ile için bu şu da de ki mi mı mu mü ne nasıl olarak olan gibi daha çok en her ama veya ya hem ise değil var yok kadar sonra önce the and for with that this from are was you your"
                 .split())


def stems(text: str) -> set[str]:
    return {t[:6] for t in re.findall(r"[a-zçğıöşü0-9]{3,}", (text or "").lower()) if t not in STOP}


def rank_scored(query: str, docs: list[tuple[str, str]], k: int) -> list[tuple[str, float]]:
    """`rank` ile aynı sıralama, ama (kimlik, puan) döner. Puan: ortak köklerin nadirlik ağırlıklı toplamı / sqrt(belge kök sayısı). Puan KORPUSA göredir
    (nadirlik df'den gelir): mutlak bir eşik anlamsızdır, eşik en iyi puana oranla konur (ADR-151)."""
    q = stems(query)
    if not q or not docs:
        return []
    ds = [(i, stems(t)) for i, t in docs]
    df: dict[str, int] = {}
    for _, s in ds:
        for w in s:
            df[w] = df.get(w, 0) + 1
    n = len(ds)
    scored = [(sum(math.log(1 + n / df[w]) for w in q & s) / math.sqrt(len(s) or 1), -pos, i) for pos, (i, s) in enumerate(ds) if q & s]
    return [(i, sc) for sc, _, i in sorted(scored, reverse=True)[:k]]


def rank(query: str, docs: list[tuple[str, str]], k: int) -> list[str]:
    """`docs`: (kimlik, metin). Sorguyla en ilgili en çok `k` belgenin kimliği; hiç ortak kökü olmayan belge dönmez. Eşitlikte girdi sırası korunur."""
    return [i for i, _ in rank_scored(query, docs, k)]
