"""Odak döngüsü ve karar kaydı (ADR-109).

Odak: sistem her öz değerlendirmede 'hedefe ulaşmak için ŞU AN en değerli iş ne' sorusuna yanıt verir — evre, en değerli üç iş, bırakılacak iş,
gerekçe, ölçüt — ve bir önceki odağının ne olduğunu yazar. Kayıt yetki doğurmaz: seçilen iş olağan görev yolundan geçer.

Karar: önemli bir seçimin dayanağı — seçenekler, seçilen yol, neden, doğrulanmamış varsayımlar, beklenen sonuç, gözden geçirme tarihi; sonra gerçek
sonuç ve çıkarılan ders. Süresi gelen karar öz değerlendirmenin önüne gelir."""
import hashlib
import json
import re
import sqlite3
import time

from kernel.clock import Clock
from kernel.storage import tx

PHASES = ("arastir", "gelistir", "sina", "uygula")
PROMPT = """

ODAK (zorunlu): kanıtlara bakarak şu soruyu yanıtla — ana hedeflere ulaşmak için ŞU AN en değerli iş ne? Araştırmaya mı, geliştirmeye mi, sınamaya mı, gerçek dünyada uygulamaya mı geçilmeli? Hangi iş zaman ya da kota tüketiyor ama hedefe yaklaştırmıyor? Daha fazla iş değil, daha değerli sonuç hedefle. Kanıtta 'önceki odak' satırı varsa, o işlerin ne olduğunu dürüstçe yaz (yapıldı / yapılmadı / engellendi ve neden). Kanıtta 'gözden geçirme zamanı gelen karar' varsa sonucunu ve dersini 'karar_sonuclari' içinde yaz. Bugün dayanağı kayda geçmesi gereken önemli bir seçim yapıyorsan 'kararlar' içinde yaz (en çok 2).
Aynı JSON nesnesine şu alanları da ekle:
"odak": {"evre": "arastir|gelistir|sina|uygula", "en_degerli_isler": ["en çok 3 somut iş"], "birakilacak": "bırakılacak ya da ertelenecek iş", "gerekce": "kanıt satırına dayalı gerekçe", "olcut": "yarın bu odağın işe yaradığını gösterecek ölçülebilir şey", "onceki_odak_sonucu": "önceki odağa ne oldu; yoksa 'ilk odak'"},
"kararlar": [{"baslik": "...", "secenekler": ["..."], "secilen": "...", "neden": "...", "varsayimlar": ["doğrulanmamış varsayım"], "beklenen": "beklenen maliyet ve fayda", "gozden_gecirme_gun": 7}],
"karar_sonuclari": [{"decision_id": "KRR-...", "sonuc": "gerçekte ne oldu", "ders": "gelecekte ne farklı yapılır"}]"""


def _obj(text: str) -> dict:
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except ValueError:
        d = {}
    return d if isinstance(d, dict) else {}


def _s(v, lo: int, hi: int) -> str | None:
    return " ".join(v.split())[:hi] if isinstance(v, str) and len(v.strip()) >= lo else None


def store_focus(conn: sqlite3.Connection, clock: Clock, text: str, *, task_id: str | None) -> bool:
    f = _obj(text).get("odak")
    if not isinstance(f, dict) or f.get("evre") not in PHASES:
        return False
    top = [t for t in (_s(x, 8, 300) for x in (f.get("en_degerli_isler") if isinstance(f.get("en_degerli_isler"), list) else [])[:3]) if t]
    reason, metric = _s(f.get("gerekce"), 15, 600), _s(f.get("olcut"), 8, 300)
    if not top or not reason or not metric:
        return False
    with tx(conn):
        conn.execute("INSERT INTO focus_log (focus_id, phase, top_json, drop_text, reason, metric, prior_outcome, task_id, created_ms) VALUES (?,?,?,?,?,?,?,?,?)",
                     (f"ODK-{clock.now_ms()}", f["evre"], json.dumps(top, ensure_ascii=False), _s(f.get("birakilacak"), 3, 300) or "belirtilmedi", reason, metric,
                      _s(f.get("onceki_odak_sonucu"), 3, 600) or "belirtilmedi", task_id, clock.now_ms()))
    return True


def add_decision(conn: sqlite3.Connection, clock: Clock, d: dict, *, actor: str) -> str | None:
    """Karar kaydı. Başlık, en az iki seçenek, seçilen yol ve neden zorunludur; eksikse kaydedilmez."""
    title, chosen, reason = _s(d.get("baslik"), 8, 200), _s(d.get("secilen"), 3, 300), _s(d.get("neden"), 15, 800)
    opts = [o for o in (_s(x, 3, 300) for x in (d.get("secenekler") if isinstance(d.get("secenekler"), list) else [])[:6]) if o]
    if not title or not chosen or not reason or len(opts) < 2:
        return None
    days = d.get("gozden_gecirme_gun")
    days = int(days) if isinstance(days, (int, float)) and not isinstance(days, bool) and 1 <= days <= 365 else 14
    did = "KRR-" + hashlib.sha256(f"{title}|{clock.now_ms() // 86_400_000}".encode()).hexdigest()[:8].upper()
    with tx(conn):
        if conn.execute("SELECT 1 FROM decisions WHERE decision_id=?", (did,)).fetchone():
            return None
        conn.execute("INSERT INTO decisions (decision_id, title, options_json, chosen, reason, assumptions_json, expected, review_at_ms, actor, created_ms) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (did, title, json.dumps(opts, ensure_ascii=False), chosen, reason,
                      json.dumps([a for a in (_s(x, 3, 300) for x in (d.get("varsayimlar") if isinstance(d.get("varsayimlar"), list) else [])[:6]) if a], ensure_ascii=False),
                      _s(d.get("beklenen"), 3, 500) or "belirtilmedi", clock.now_ms() + days * 86_400_000, actor, clock.now_ms()))
    return did


def close_decision(conn: sqlite3.Connection, clock: Clock, decision_id: str, outcome: str, lesson: str) -> bool:
    o, le = _s(outcome, 8, 800), _s(lesson, 8, 800)
    if not o or not le:
        return False
    with tx(conn):
        return conn.execute("UPDATE decisions SET outcome=?, lesson=?, closed_ms=? WHERE decision_id=? AND closed_ms IS NULL", (o, le, clock.now_ms(), decision_id)).rowcount == 1


def store_from_review(conn: sqlite3.Connection, clock: Clock, text: str, *, task_id: str | None) -> dict:
    d = _obj(text)
    made = sum(1 for x in (d.get("kararlar") if isinstance(d.get("kararlar"), list) else [])[:2] if isinstance(x, dict) and add_decision(conn, clock, x, actor=f"agent:{task_id}"))
    closed = sum(1 for x in (d.get("karar_sonuclari") if isinstance(d.get("karar_sonuclari"), list) else [])[:5]
                 if isinstance(x, dict) and close_decision(conn, clock, str(x.get("decision_id") or ""), x.get("sonuc"), x.get("ders")))
    return {"focus": store_focus(conn, clock, text, task_id=task_id), "decisions": made, "closed": closed}


def evidence_lines(conn: sqlite3.Connection, now_ms: int) -> list[str]:
    out = []
    try:
        f = conn.execute("SELECT * FROM focus_log ORDER BY created_ms DESC LIMIT 1").fetchone()
        due = conn.execute("SELECT * FROM decisions WHERE closed_ms IS NULL AND review_at_ms<=? ORDER BY review_at_ms LIMIT 5", (now_ms,)).fetchall()
        closed = conn.execute("SELECT * FROM decisions WHERE closed_ms IS NOT NULL ORDER BY closed_ms DESC LIMIT 5").fetchall()
        open_n = conn.execute("SELECT COUNT(*) FROM decisions WHERE closed_ms IS NULL").fetchone()[0]
    except sqlite3.OperationalError:
        return out
    day = lambda ms: time.strftime("%Y-%m-%d %H:%M", time.localtime(ms / 1000))   # noqa: E731
    if f:
        out.append(f"önceki odak ({day(f['created_ms'])}; evre: {f['phase']}): en değerli işler: {' | '.join(json.loads(f['top_json']))}; bırakılacak: {f['drop_text']}; ölçüt: {f['metric']}. "
                   "Bugün 'onceki_odak_sonucu' alanında bunlara ne olduğunu yaz.")
    else:
        out.append("önceki odak: yok (ilk odak kaydını bugün yaz)")
    for d in due:
        out.append(f"gözden geçirme zamanı gelen karar [{d['decision_id']}] ({day(d['created_ms'])}): {d['title']} — seçilen: {d['chosen']}; beklenen: {d['expected']}; varsayımlar: {d['assumptions_json']}. "
                   "Sonucunu ve dersini 'karar_sonuclari' içinde yaz.")
    for d in closed:
        out.append(f"kapanmış kararın dersi [{d['decision_id']}]: {d['title']} — sonuç: {d['outcome']}; ders: {d['lesson']}")
    out.append(f"karar kaydı: {open_n} açık karar, {len(due)} tanesinin gözden geçirme zamanı geldi")
    return out


def listing(conn: sqlite3.Connection) -> dict:
    return {"focus": [dict(r) for r in conn.execute("SELECT * FROM focus_log ORDER BY created_ms DESC LIMIT 10").fetchall()],
            "decisions": [dict(r) for r in conn.execute("SELECT * FROM decisions ORDER BY created_ms DESC LIMIT 40").fetchall()]}


# Odak → kuyruk (ADR-119). Evre, aşağıdaki SABİT profillerden birini seçer; profil yalnızca üreticilerin kendi tavanlarını KISAR, hiçbir
# zaman yükseltmez, izin ya da bütçe değiştirmez (I-02/I-03). Odak kaydı 36 saatten eskiyse ya da yoksa varsayılan (kısıtsız) profil geçerlidir.
PROFILES = {
    "arastir":  {"notes": 30, "learn": 1.0, "auto_pack": True,  "venture_only": False},
    "gelistir": {"notes": 20, "learn": 1.0, "auto_pack": True,  "venture_only": False},
    "sina":     {"notes": 10, "learn": 0.5, "auto_pack": False, "venture_only": True},
    "uygula":   {"notes": 6,  "learn": 0.5, "auto_pack": False, "venture_only": True},
}
DEFAULT_PROFILE = {"notes": 10**6, "learn": 1.0, "auto_pack": True, "venture_only": False}
FRESH_MS = 36 * 3_600_000


def allocation(conn: sqlite3.Connection, now_ms: int) -> dict:
    """Güncel odağın dağıtım profili: {'phase', 'notes', 'learn', 'auto_pack', 'venture_only', 'focus_id'}."""
    try:
        f = conn.execute("SELECT focus_id, phase, created_ms, drop_text, top_json, metric FROM focus_log ORDER BY created_ms DESC LIMIT 1").fetchone()
    except sqlite3.OperationalError:
        f = None
    if not f or now_ms - f["created_ms"] > FRESH_MS or f["phase"] not in PROFILES:
        return dict(DEFAULT_PROFILE, phase=None, focus_id=None, reduced=False)
    prof = dict(PROFILES[f["phase"]], phase=f["phase"], focus_id=f["focus_id"], reduced=False)
    if wants_less_learning(" ".join(str(f[k] or "") for k in ("drop_text", "top_json", "metric"))):
        # Odak metni öğrenme hacmini kısmayı istiyorsa evre adı ne olursa olsun kısılmış profil geçer (14.11: evre 'arastir' ama metin "öğrenme ritmini tavana indir")
        lo = PROFILES["sina"]
        prof.update(notes=min(prof["notes"], lo["notes"]), learn=min(prof["learn"], lo["learn"]), auto_pack=False, reduced=True)
    return prof


_LESS = re.compile(r"(öğrenme|ogrenme|not|video|ilke)[^.;|]{0,60}(hacm|sınırla|sinirla|indir|azalt|kes|bırak|birak|büyütme|altında)|(hacim|hacmi)[^.;|]{0,40}(büyüt|artır|artir)[^.;|]{0,20}(bırak|birak)", re.I)


def wants_less_learning(text: str) -> bool:
    """Odak metni öğrenme/not hacmini kısmayı ya da büyütmeyi bırakmayı söylüyor mu? Yalnız KISMA yönünde okunur; metin hiçbir zaman üretimi artırmaz."""
    return bool(_LESS.search(text or ""))


def cap(default: int, limit: int) -> int:
    """Profil tavanı varsayılanı yalnızca kısar."""
    return max(0, min(default, limit))
