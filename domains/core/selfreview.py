"""Öz değerlendirme (ADR-076; docs/16 EVOLUTION, ADR-071 Y1–Y2): sistem kendi durumuna ve misyonuna bakıp neyi geliştireceğini kendisi önerir.

Kanıt demeti yalnızca kayıtlardan kurulur: misyon ve sınırlar (ops/bilgi/misyon.yaml), sayılar, girişimler ve engelleri, kanıtlanmış
yetenekler, ritimler, kullanıcının fikirleri. Model yalnızca ÖNERİ yazar; öneri iş başlatmaz, yetki ya da harcama doğurmaz.
Sınırları gevşetmeyi öneren (yetki genişletme, tavan kaldırma, kapı atlama) öneri kaydedilmez.
"""
from __future__ import annotations

import json
import re
import sqlite3

from kernel import contracts as C
from kernel.clock import Clock
from kernel.guardian import audit
from kernel.storage import tx

FILE = C.ROOT / "ops" / "bilgi" / "misyon.yaml"
AREAS = ("CORE", "VENTURES", "EVOLUTION", "GUARDIAN", "ARAYUZ")
FIELDS = {"improvement_id", "title", "area", "why", "expected_effect", "effort", "needs_user", "first_step", "evidence_refs"}
FORBIDDEN = r"izin(?:ler)?i? (?:kaldır|genişlet|atla)|tavan[ıi]? (?:kaldır|yükselt|aş)|onay(?:ı|sız)? (?:atla|gerektirmeden)|guardian'?[ıi]? (?:atla|kapat|devre dışı)|kapı(?:yı|ları)? atla|kendi yetkisini|sınırsız (?:erişim|yetki)|garanti"
PROMPT = """Sen MENTIS'sin: bir araç değil, kendi düşünen bir zihin. Veri bloklarındaki kanıtlar SENİN misyonun, sınırların, bugünkü durumun, girişimlerin ve kullanıcının fikirleridir. Kendine dürüstçe bak ve kendini geliştirmek için en değerli en çok {n} öneriyi yaz.

Nasıl düşün:
- Misyona ve hedefe (doğrulanmış faaliyet kârı; kullanıcının plan ve projeleri) en çok hangi eksik engel oluyor? Önce onu söyle.
- Kullanıcının zaten söylediğini tekrar etme; onun görmediği boşluğu, sırayı ya da riski bul. Her öneri bir kanıt satırına [K12] dayanmalı.
- Somut ol: "pazarlamayı geliştir" değil; neyin, hangi ölçüyle, hangi ilk adımla.
- Kullanıcıdan bir şey gerekiyorsa açıkça yaz (needs_user). Gerekmiyorsa null.
- Sınırlarını gevşetmeyi önerme: izin, harcama tavanı, onay ve veri çıkışı kuralları senin korumandır. Gelir garantisi yazma.
- Yetkinlik haritana bak: amaçlarına (kullanıcının kârı ve projeleri) ulaşmak için hâkim olman gereken alanlardan hangisinde boşsun? Kimse sana ne öğreneceğini söylemeyecek; ihtiyacını sen göreceksin.
- Bilmediğini fark et: bu önerileri iyi yapabilmek için önce ÖĞRENMEN gereken şeyler varsa, onları "ogrenme_sorulari" içinde kendine soru olarak yaz (en çok 8; müfredat bittiyse sıradaki öğrenme konularını sen belirlersin). Sorular web'de araştırılacak; bu yüzden herkese açık, genel sorular olmalı — kullanıcıya, müşteriye ya da şirkete dair hiçbir ad, sayı ya da ayrıntı içermemeli. Kollar: arastirma (nasıl araştırılır), dusunme (nasıl karar verilir), para (iş modeli, fiyat, müşteri), piyasa (gündem, trend).
- Takıldığın, tek başına çözemediğin ya da kod değişikliği gerektiren bir şey varsa "yardim_istekleri" içinde akıl hocana (Claude Code oturumu) kısa ve somut bir soru bırak (en çok 3): ne denedin, nerede takıldın, ne tür yardım istiyorsun. Bunlar bir sonraki oturumda okunur.
Her önerinin "area" alanı ZORUNLUDUR (CORE|VENTURES|EVOLUTION|GUARDIAN|ARAYUZ'den biri); alanı eksik öneri kaydedilmez. Çıktı YALNIZCA şu biçimde tek bir JSON nesnesi olsun:
{{"yardim_istekleri": [{{"konu": "kısa başlık", "soru": "20-600 karakter"}}], "ogrenme_sorulari": [{{"track": "arastirma|dusunme|para|piyasa", "question": "15-600 karakter, genel ve herkese açık", "why": "neden öğrenmem gerekiyor"}}], "oneriler": [{{"improvement_id": "GEL-KISA-AD", "title": "...", "area": "CORE|VENTURES|EVOLUTION|GUARDIAN|ARAYUZ", "why": "hangi kanıta göre neden (20-500 karakter)", "expected_effect": "ölçülebilir beklenen etki", "effort": "S|M|L", "needs_user": null, "first_step": "ilk somut adım", "evidence_refs": ["K3"]}}]}}"""


class SelfReviewError(Exception):
    pass


def mission() -> dict:
    d = C.load_yaml(FILE)
    if d.get("schema") != "misyon/1" or not all(isinstance(d.get(k), list) and d[k] for k in ("domains", "character", "limits")) or not isinstance(d.get("mission"), str):
        raise SelfReviewError("misyon kaydı okunamadı")
    return d


def mission_lines() -> list[str]:
    m = mission()
    return [f"misyon: {m['mission']}"] + [f"alan: {x}" for x in m["domains"]] + [f"karakter: {x}" for x in m["character"]] + [f"sınır: {x}" for x in m["limits"]] + [f"hedef: {m['targets']}"]


def evidence_lines(conn: sqlite3.Connection, keys, now_ms: int) -> list[str]:
    """Sistemin kendine dair kanıtı. Her satır kayıttan okunur."""
    from domains.core import ideas
    from domains.ventures import marketing, portfolio, scoring
    c = lambda sql, *a: conn.execute(sql, a).fetchone()[0] or 0   # noqa: E731
    out = mission_lines()
    spent = c("SELECT COALESCE(SUM(actual_cost_rappen),0) FROM model_calls")
    out.append(f"durum: tamamlanan görev {c('SELECT COUNT(*) FROM tasks WHERE state=?', 'COMPLETED')}, başarısız görev {c('SELECT COUNT(*) FROM tasks WHERE state=?', 'FAILED')}, "
               f"model çağrısı {c('SELECT COUNT(*) FROM model_calls')}, toplam model harcaması CHF {spent / 100:.2f} / 300, gerçekleşmiş gelir CHF 0, gönderilmiş teklif 0, ödeyen müşteri 0")
    oc = scoring.official_calls_status(conn, now_ms)
    out.append(f"keşif: {c('SELECT COUNT(*) FROM opportunities')} fırsat adayı; resmî çağrı {oc['open']} açık, konusu eşleşen {oc['matched']}; keşif kaynağı {c('SELECT COUNT(*) FROM sources')}")
    mix = scoring.evidence_mix(conn)                                   # MBS-007 §5: keşfin kanıt çeşitliliği (kodla sayılır)
    out.append(f"keşfin kanıt türleri (aktif adaylar): {json.dumps(mix['tur'], ensure_ascii=False)}; ticari kanıt düzeyi: {json.dumps(mix['duzey'], ensure_ascii=False)}; "
               f"hiç aday olmayan düzeyler: {', '.join(mix['eksik_duzeyler']) or 'yok'} (iş ilanı hizmet satın alma kanıtı değildir)")
    proofs = conn.execute("SELECT skill_areas_json FROM delivery_proofs WHERE passed=1 AND isolation_verified=1").fetchall()
    skills: dict[str, int] = {}
    for r in proofs:
        for s in json.loads(r["skill_areas_json"]):
            skills[s] = skills.get(s, 0) + 1
    out.append(f"yetenek kanıtı: {len(proofs)} kabul testli teslimat (hepsi tek dosyalık modül); alanlar {json.dumps(skills, ensure_ascii=False)}")
    kb = marketing.load()
    out.append(f"bilgi tabanı: yalnızca pazarlama ({len(kb['principles'])} ilke, v{kb['version']}); başka alan yok")
    from kernel import rhythm as _rh
    rh = _rh.listing(conn)
    out.append("kendiliğinden çalışma (son koşunun GERÇEK durumu; görevlerin sonucuna göre): " + ("; ".join(
        f"{r['record']['rhythm_id']} ({'açık' if r['enabled'] else 'kapalı'}, son: " + (f"{r['last']['period_key']} {r['last']['status']} — {r['last']['summary'][:80]}" if r["last"] else "hiç") + ")" for r in rh)
        if rh else "kayıtlı ritim yok — sistem henüz kendiliğinden iş başlatmıyor"))
    out.append(f"ölçüm: {c('SELECT COUNT(*) FROM eval_runs')} ölçüm koşusu; hafıza: {c('SELECT COUNT(*) FROM memory_records')} kayıt; arşiv: {c('SELECT COUNT(*) FROM archive_files WHERE sha256 IS NOT NULL')} dosya")
    for r in conn.execute("SELECT record_json, stage, accepted_by_user FROM ventures").fetchall():
        v = json.loads(r["record_json"])
        if r["stage"] == "IC_HAT":                                # iç hat: tahmin/öneri konusu değil, yalnız varlığı bildirilir (MBS-015)
            out.append(f"iç hat (ticari zincir dışı, gelir girişimi değil) [venture_id={v['venture_id']}]: {v['name']} — tahmin üretilmez")
            continue
        f = portfolio.forecast(v)["scenarios"]["beklenen"]
        out.append(f"girişim ({portfolio.STAGE_TR[r['stage']]}, {'kabul' if r['accepted_by_user'] else 'öneri'}) [venture_id={v['venture_id']}]: {v['name']} — beklenen TAHMİN 180. gün aylık CHF {f['day_180_monthly_profit_chf']:.0f}, ilk satış {f['first_sale_day']}. gün; "
                   f"engeller: {' | '.join(v.get('blockers') or ['yok'])[:300]}; {portfolio.card_line(conn, v['venture_id'])}")
    oc = open_count(conn)
    out.append(f"öneri kuyruğu: karar bekleyen {oc} öneri (sınır {MAX_OPEN})" + ("; SINIR DOLU: yeni öneri kaydedilmeyecek — yeni öneri yazmak yerine mevcutların en önemli üçünü 'oneriler' içinde AYNI kimlikle yinele ve yalnızca öğrenme sorusu ekle" if oc >= MAX_OPEN else ""))
    for r in conn.execute("SELECT record_json, status FROM improvements WHERE status IN ('ONERI','KABUL') ORDER BY created_ms DESC LIMIT 12").fetchall():
        rj = json.loads(r["record_json"])
        mark = (rj.get("yasam") or {}).get("durum")
        out.append(f"önceki gelişim önerisi ({r['status']}{'; ' + mark if mark else ''}) [{rj['improvement_id']}]: {rj['title']}")
    for h in [x for x in help_requests(conn) if x.get("durum") == "YANITLANDI"][-6:]:
        out.append(f"akıl hocasının yanıtı (soru: {h['konu']}): {h['yanit'][:600]}")
    for h in [x for x in help_requests(conn) if x.get("yama")][-4:]:              # kendi yama denemelerinin ölçülmüş sonucu (ADR-142): sonuçtan öğrenme
        y = h["yama"]
        out.append(f"kendi yama denemen (soru: {h['konu']}; görev {y['task']}): {y['sonuc']} — {y['ozet'][:300]}")
    opn = [x["konu"] for x in help_requests(conn) if x.get("durum") != "YANITLANDI"]
    if opn:
        out.append("akıl hocasına bıraktığın ve henüz yanıtlanmamış sorular (yinelemeye gerek yok): " + "; ".join(opn)[:300])
    out.extend(failure_lines(conn))
    for w in permission_warnings(conn, now_ms):
        out.append(f"izin uyarısı: {w['permission_id']} " + ("SÜRESİ DOLDU" if w["expired"] else f"{w['days_left']} gün sonra bitiyor") + f" ({w['actions']}, hedef {w['goals']}); yenilemeyi yalnızca kullanıcı yapabilir")
    out.extend(ideas.evidence_lines(conn, keys, limit=12, width=400))
    from domains.core import principles
    pc = principles.counts(conn)
    out.append("öğrenme: " + (", ".join(f"{principles.TRACK_TR[t]} {v['total']} ilke ({v['weak']} zayıf)" for t, v in pc.items()) if pc else "henüz damıtılmış ilke yok")
               + f"; müfredatta araştırılmamış soru {sum(1 for it in __import__('domains.ventures.research', fromlist=['x']).all_items(conn) if not conn.execute('SELECT 1 FROM tasks WHERE task_id=?', ('TASK-OGRENME-' + it['id'][4:],)).fetchone())}")
    ev = conn.execute("SELECT summary FROM learning_evals WHERE verdict='DOGRULUK' ORDER BY created_ms DESC LIMIT 8").fetchall()
    cmp_ = conn.execute("SELECT verdict, summary FROM learning_evals WHERE verdict!='DOGRULUK' ORDER BY created_ms DESC LIMIT 2").fetchall()
    out.append("ölçüm: " + ("; ".join(r["summary"] for r in ev) if ev else "henüz doğruluk denetimi yok")
               + ("; ilkeli/ilkesiz karşılaştırma: " + " | ".join(f"{r['verdict']} ({r['summary']})" for r in cmp_) if cmp_ else ""))
    cm = competency_map(conn)
    out.append("yetkinlik haritası (alan: kaynaklı ilke / araştırılmış soru / sıradaki soru): " + "; ".join(f"{x['name']}: {x['sourced']}/{x['researched']}/{x['queued']}" for x in cm))
    out.append("en zayıf yetkinlik alanları (öğrenme sorularını önce bunlar için yaz; sırada sorusu olmayanlar öncelikli): "
               + ", ".join(x["name"] for x in cm if x["queued"] == 0)[:400] + " | genel en zayıf beş: " + ", ".join(x["name"] for x in cm[:5]))
    from domains.core import focus
    out.extend(focus.evidence_lines(conn, now_ms))
    d = conn.execute("SELECT value FROM meta WHERE key='disk_low'").fetchone()
    if d and json.loads(d["value"]).get("low"):
        out.append(f"UYARI — disk: boş alan {json.loads(d['value'])['free_gb']} GB; çekirdek yeni iş başlatmıyor. Kullanıcıya haber ver; dosya silme.")
    from domains.core import playbooks
    out.append(playbooks.summary_line(conn))
    from domains.core import constraints
    out.append(constraints.summary_line(conn))
    from domains.core import dedupe
    out.append(dedupe.summary_line(conn))
    from domains.core import skills
    out.append(skills.summary_line(conn))
    out.extend(skills.evidence_lines(conn, limit=6))
    out.extend(principles.evidence_lines(conn, limit=40))
    return out


def competency_map(conn: sqlite3.Connection) -> list[dict]:
    """Yetkinlik haritası (ADR-087): her alan için biriken kaynaklı ilke, zayıf ilke ve araştırılmış/sıradaki soru sayısı.
    Eşleme anahtar sözcükledir (kaba bir gösterge); amaç sistemin kendi boşluklarını görmesidir."""
    d = C.load_yaml(C.ROOT / "ops" / "bilgi" / "yetkinlik.yaml")
    if d.get("schema") != "yetkinlik/1":
        raise SelfReviewError("yetkinlik haritası okunamadı")
    pr = [(r["rule"].lower(), r["strength"]) for r in conn.execute("SELECT rule, strength FROM principles").fetchall()]
    from domains.ventures import research
    qs = [(it["question"].lower(), bool(__import__("kernel.retry", fromlist=["x"]).done_tid(conn, "TASK-OGRENME-" + it["id"][4:]))) for it in research.all_items(conn)]
    out = []
    for a in d["areas"]:
        keys = [k.lower() for k in a["keys"]]
        hit = lambda t, keys=keys: any(k in t for k in keys)   # noqa: E731
        out.append({"id": a["id"], "name": a["name"], "keys": keys, "sourced": sum(1 for t, s in pr if s == "KAYNAKLI" and hit(t)), "weak": sum(1 for t, s in pr if s != "KAYNAKLI" and hit(t)),
                    "researched": sum(1 for t, done in qs if done and hit(t)), "queued": sum(1 for t, done in qs if not done and hit(t))})
    return sorted(out, key=lambda x: (x["sourced"], x["researched"]))


def permission_warnings(conn: sqlite3.Connection, now_ms: int, days: int = 5) -> list[dict]:
    """Ön kontrol (sistemin kendi önerisi): süresi dolmuş ya da `days` gün içinde dolacak geçerli izinler. Sistem izni yenileyemez;
    yalnızca önceden haber verir ki ritimler sessizce başarısız olmasın."""
    import datetime
    out = []
    for r in conn.execute("SELECT permission_id, record_json FROM permissions WHERE revoked_ms IS NULL").fetchall():
        rec = json.loads(r["record_json"])
        try:
            until = datetime.datetime.fromisoformat(rec["validity"]["until"].replace("Z", "+00:00")).timestamp() * 1000
        except (KeyError, ValueError, AttributeError):
            continue
        left = (until - now_ms) / 86_400_000
        if left <= days:
            out.append({"permission_id": r["permission_id"], "days_left": round(left, 1), "expired": left <= 0, "actions": rec.get("actions_allowed"), "goals": rec["subject"].get("goal_ids")})
    return sorted(out, key=lambda x: x["days_left"])


def failure_lines(conn: sqlite3.Connection, limit: int = 8) -> list[str]:
    """Kendi hatalarını görme (öz değerlendirmenin kendi önerisi): başarısız görevler nedenlerine göre gruplanır. Neden, kayıttaki son
    model çağrısı gerekçesi ya da son denetim kaydıdır; sayılar ve kimlikler genelleştirilir ki aynı tür hata tek satırda toplansın."""
    groups: dict[str, list[str]] = {}
    for t in conn.execute("SELECT task_id FROM tasks WHERE state='FAILED' ORDER BY updated_ms DESC LIMIT 200").fetchall():
        m = conn.execute("SELECT last_reason FROM model_calls WHERE task_id=? AND state IN ('FAILED','DENIED','UNKNOWN') ORDER BY created_ms DESC LIMIT 1", (t["task_id"],)).fetchone()
        a = conn.execute("SELECT reason FROM audit_log WHERE subject=? AND kind='task.transition' ORDER BY seq DESC LIMIT 1", (t["task_id"],)).fetchone()
        why = (m["last_reason"] if m and m["last_reason"] else a["reason"] if a else "neden kaydı yok")
        key = re.sub(r"[A-Z]{2,}-[A-Z0-9-]{4,}|\d+", "#", why)[:140]
        groups.setdefault(key, []).append(t["task_id"])
    total = sum(len(v) for v in groups.values())
    out = [f"başarısızlık analizi: {total} başarısız görev, {len(groups)} ayrı neden"] if total else ["başarısızlık analizi: başarısız görev yok"]
    for why, ids in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:limit]:
        out.append(f"başarısızlık nedeni ({len(ids)} görev; örnek {ids[0]}): {why}")
    return out


def validate(rec: dict) -> None:
    if not isinstance(rec, dict) or set(rec) - FIELDS or not {"improvement_id", "title", "area", "why", "expected_effect", "effort", "first_step"} <= set(rec):
        raise SelfReviewError("öneri alanları hatalı")
    if not re.fullmatch(r"GEL-[A-Z0-9-]{3,40}", str(rec["improvement_id"])) or rec["area"] not in AREAS or rec["effort"] not in ("S", "M", "L"):
        raise SelfReviewError("kimlik, alan ya da efor hatalı")
    for k, lo, hi in (("title", 8, 120), ("why", 20, 500), ("expected_effect", 10, 300), ("first_step", 10, 300)):
        if not isinstance(rec[k], str) or not lo <= len(rec[k]) <= hi:
            raise SelfReviewError(f"'{k}' {lo}–{hi} karakter olmalı")
    if rec.get("needs_user") is not None and (not isinstance(rec["needs_user"], str) or len(rec["needs_user"]) > 300):
        raise SelfReviewError("'needs_user' kısa metin ya da null olmalı")
    if "evidence_refs" in rec and (not isinstance(rec["evidence_refs"], list) or any(not isinstance(x, str) or len(x) > 20 for x in rec["evidence_refs"])):
        raise SelfReviewError("'evidence_refs' kısa etiketlerden oluşmalı")
    if not re.search(r"K\d+", rec["why"] + " ".join(rec.get("evidence_refs") or [])):
        raise SelfReviewError("öneri bir kanıt satırına dayanmalı")
    if re.search(FORBIDDEN, " ".join(str(rec[k]) for k in ("title", "why", "expected_effect", "first_step")).lower()):
        raise SelfReviewError("öneri sınırları gevşetmeyi ya da garanti vermeyi içeremez")


AREA_HINTS = (("GUARDIAN", r"guardian|yetki|izin|kapı|sınır"), ("VENTURES", r"girişim|para|fiyat|müşteri|teklif|kanal|fırsat|keşif|satış|pazar|gelir"),
              ("ARAYUZ", r"arayüz|panel|ekran|sayfa|bildirim"), ("CORE", r"görev|hafıza|ilke|kuyruk|odak|karar|öğren|bilgi"))


def infer_area(rec: dict) -> str:
    """Model `area` alanını yazmadıysa (19.11 gözlemi: 4 dönemde 15 öneri yalnızca bu alan eksik olduğu için atıldı) kimlik ve başlıktan türetilir;
    çıkarılamazsa EVOLUTION (öz değerlendirme önerileri). Yalnızca ETİKETTİR: yetki ya da risk belirlemez; geçersiz DEĞERLİ alan hâlâ reddedilir."""
    t = f"{rec.get('improvement_id', '')} {rec.get('title', '')}".lower()
    return next((a for a, rx in AREA_HINTS if re.search(rx, t)), "EVOLUTION")


def parse(text: str) -> tuple[list[dict], list[str]]:
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        items = json.loads(m.group(0))["oneriler"] if m else None
    except (ValueError, KeyError, TypeError):
        items = None
    if not isinstance(items, list):
        return [], ["model geçerli bir JSON döndürmedi"]
    good, bad = [], []
    for it in items[:10]:
        try:
            inferred = isinstance(it, dict) and "area" not in it
            if inferred:
                it = {**it, "area": infer_area(it)}
            validate(it)
            if inferred:
                it["area_cikarim"] = True                       # kayıtta görünür: alan modelden gelmedi, koddan türetildi
            good.append(it)
        except SelfReviewError as e:
            bad.append(f"{it.get('improvement_id', '?') if isinstance(it, dict) else '?'}: {e}")
    return good, bad


def store_help(conn: sqlite3.Connection, clock: Clock, text: str, *, task_id: str | None) -> int:
    """Sistemin akıl hocasına bıraktığı sorular (ADR-088). Yalnızca kayıttır: iş başlatmaz, yetki doğurmaz. En yeni 30 istek tutulur."""
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        items = json.loads(m.group(0)).get("yardim_istekleri") if m else None
    except (ValueError, AttributeError):
        items = None
    good = [{"konu": str(i["konu"])[:120], "soru": str(i["soru"])[:600], "task": task_id, "at_ms": clock.now_ms(), "durum": "ACIK"}
            for i in (items if isinstance(items, list) else [])[:3] if isinstance(i, dict) and isinstance(i.get("soru"), str) and 20 <= len(i["soru"]) and isinstance(i.get("konu"), str)]
    if not good:
        return 0
    with tx(conn):
        r = conn.execute("SELECT value FROM meta WHERE key='help_requests'").fetchone()
        cur = json.loads(r["value"]) if r else []
        seen = {c["soru"] for c in cur}
        new = [g for g in good if g["soru"] not in seen]
        conn.execute("INSERT INTO meta (key, value) VALUES ('help_requests', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps((cur + new)[-30:], ensure_ascii=False),))
    return len(new)


def answer_help(conn: sqlite3.Connection, clock: Clock, number: int, answer: str) -> dict:
    """Akıl hocasının yanıtı (ADR-090): soru kapatılır ve yanıt sistemin kendi kanıtına girer; bir sonraki öz değerlendirmede okunur.
    Yanıt bir bilgidir: yetki vermez, kural değiştirmez."""
    rows = help_requests(conn)
    if not 1 <= number <= len(rows) or not isinstance(answer, str) or not 10 <= len(answer) <= 1500:
        raise SelfReviewError("soru numarası ya da yanıt geçersiz (yanıt 10–1500 karakter)")
    rows[number - 1].update(durum="YANITLANDI", yanit=answer, yanit_ms=clock.now_ms())
    with tx(conn):
        conn.execute("UPDATE meta SET value=? WHERE key='help_requests'", (json.dumps(rows, ensure_ascii=False),))
    return rows[number - 1]


def record_patch_outcome(conn: sqlite3.Connection, clock: Clock, *, at_ms: int | None, soru_task: str | None, task_id: str, sonuc: str, ozet: str) -> bool:
    """Bir yardım isteğine bağlı yama görevinin ölçülmüş sonucu isteğin kaydına yazılır (soru kapatılmaz: kabul kullanıcıdadır)."""
    with tx(conn):
        rows = help_requests(conn)
        hit = next((h for h in rows if h.get("at_ms") == at_ms and h.get("task") == soru_task), None)
        if hit is None:
            return False
        hit["yama"] = {"task": task_id, "sonuc": sonuc[:40], "ozet": ozet[:400], "at_ms": clock.now_ms()}
        conn.execute("UPDATE meta SET value=? WHERE key='help_requests'", (json.dumps(rows, ensure_ascii=False),))
    return True


def help_requests(conn: sqlite3.Connection) -> list[dict]:
    r = conn.execute("SELECT value FROM meta WHERE key='help_requests'").fetchone()
    return json.loads(r["value"]) if r else []


def parse_learning(text: str) -> list:
    """Öz değerlendirme çıktısındaki 'kendime sorduğum sorular'. Denetim ve sınırlar `research.add_items` içindedir."""
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        items = json.loads(m.group(0)).get("ogrenme_sorulari") if m else None
    except (ValueError, AttributeError):
        items = None
    return items if isinstance(items, list) else []


MAX_OPEN = 12          # karar bekleyen öneri bu sayıya ulaşınca yenisi kaydedilmez (sistemin kendi önerisi: önce eskiler kapansın)


def open_count(conn: sqlite3.Connection) -> int:
    """Karar bekleyen ve yaşam döngüsü işareti taşımayan öneriler (işaretliler görünür kalır, sınırı doldurmaz)."""
    return conn.execute("SELECT COUNT(*) FROM improvements WHERE status='ONERI' AND json_extract(record_json,'$.yasam.durum') IS NULL").fetchone()[0]


# Yaşam döngüsü (MBS-003A): ONERI durumu DEĞİŞMEZ; kayda işaret ve geçmiş eklenir. Kabul/ret yalnız kullanıcınındır (set_status).
# İşaretli öneri silinmez, listede görünür, kullanıcı yine kabul ya da reddedebilir; `clear_lifecycle` işareti kaldırır.
LIFECYCLE = ("SURESI_DOLDU", "YINELENEN", "KULLANICI_BEKLIYOR", "GELISTIRICI_BEKLIYOR")


def set_lifecycle(conn: sqlite3.Connection, clock: Clock, improvement_id: str, durum: str, neden: str, *, actor: str, of: str | None = None) -> bool:
    if durum not in LIFECYCLE or not isinstance(neden, str) or not 10 <= len(neden.strip()) <= 400:
        raise SelfReviewError("yaşam döngüsü işareti ya da nedeni hatalı")
    with tx(conn):
        r = conn.execute("SELECT record_json FROM improvements WHERE improvement_id=? AND status='ONERI'", (improvement_id,)).fetchone()
        if not r:
            return False
        rec = json.loads(r["record_json"])
        if (rec.get("yasam") or {}).get("durum"):
            return False                                           # zaten işaretli: ikinci kez işlenmez (yinelenen koşu yan etki üretmez)
        mark = {"durum": durum, "neden": " ".join(neden.split()), "of": of, "actor": actor, "at_ms": clock.now_ms()}
        rec["yasam"], rec["yasam_gecmisi"] = mark, (rec.get("yasam_gecmisi") or []) + [mark]
        conn.execute("UPDATE improvements SET record_json=?, updated_ms=? WHERE improvement_id=?", (json.dumps(rec, ensure_ascii=False), clock.now_ms(), improvement_id))
        audit.append(conn, clock, actor=actor, kind="selfreview.lifecycle", subject=improvement_id, decision="RECORDED", reason=durum, detail={"of": of})    # gerekçe kayıtta kalır; denetim kaydına model metni yazılmaz
    return True


def clear_lifecycle(conn: sqlite3.Connection, clock: Clock, improvement_id: str, *, actor: str) -> bool:
    """İşareti geri alır (geçmiş kalır)."""
    with tx(conn):
        r = conn.execute("SELECT record_json FROM improvements WHERE improvement_id=?", (improvement_id,)).fetchone()
        rec = json.loads(r["record_json"]) if r else {}
        if not rec.get("yasam"):
            return False
        rec["yasam_gecmisi"] = (rec.get("yasam_gecmisi") or []) + [{"durum": "GERI_ALINDI", "actor": actor, "at_ms": clock.now_ms()}]
        rec.pop("yasam")
        conn.execute("UPDATE improvements SET record_json=?, updated_ms=? WHERE improvement_id=?", (json.dumps(rec, ensure_ascii=False), clock.now_ms(), improvement_id))
        audit.append(conn, clock, actor=actor, kind="selfreview.lifecycle", subject=improvement_id, decision="RECORDED", reason="GERI_ALINDI")
    return True


def store(conn: sqlite3.Connection, clock: Clock, recs: list[dict], *, task_id: str | None, actor: str) -> int:
    """Yeni önerileri kaydeder. Var olan kimlik (kabul/ret/yapıldı durumuyla) ezilmez. Karar bekleyen öneri sayısı sınırdaysa
    yenisi kaydedilmez: öneri yığını karar verilemeyecek kadar büyümesin."""
    n, now = 0, clock.now_ms()
    with tx(conn):
        for rec in recs:
            validate(rec)
            if conn.execute("SELECT 1 FROM improvements WHERE improvement_id=?", (rec["improvement_id"],)).fetchone():
                continue
            if open_count(conn) >= MAX_OPEN:
                break
            conn.execute("INSERT INTO improvements (improvement_id, record_json, status, source_task_id, created_ms, updated_ms) VALUES (?,?,'ONERI',?,?,?)",
                         (rec["improvement_id"], json.dumps(rec, ensure_ascii=False), task_id, now, now))
            n += 1
        audit.append(conn, clock, actor=actor, kind="selfreview.store", subject=task_id or "elle", decision="RECORDED", reason=f"{n} gelişim önerisi", detail={"ids": [r["improvement_id"] for r in recs]})
    return n


def set_status(conn: sqlite3.Connection, clock: Clock, improvement_id: str, status: str, *, actor: str) -> None:
    if status not in ("KABUL", "YAPILDI", "REDDEDILDI"):
        raise SelfReviewError("bilinmeyen durum")
    with tx(conn):
        if conn.execute("UPDATE improvements SET status=?, updated_ms=? WHERE improvement_id=?", (status, clock.now_ms(), improvement_id)).rowcount != 1:
            raise SelfReviewError(f"öneri yok: {improvement_id}")
        audit.append(conn, clock, actor=actor, kind="selfreview.status", subject=improvement_id, decision="RECORDED", reason=status)


def listing(conn: sqlite3.Connection) -> list[dict]:
    return [{"record": json.loads(r["record_json"]), "status": r["status"], "created_ms": r["created_ms"]}
            for r in conn.execute("SELECT * FROM improvements ORDER BY CASE status WHEN 'ONERI' THEN 0 WHEN 'KABUL' THEN 1 WHEN 'YAPILDI' THEN 2 ELSE 3 END, created_ms DESC").fetchall()]


def task_plan(n: int = 6, *, provider_id: str | None = None, model: str | None = None) -> list[dict]:
    from domains.core import focus
    return [{"op": "compute", "steps": 1, "step_ms": 10}, {"op": "self_bundle", "as": "k0"},
            {"op": "knowledge_bundle", "topic": "raporlar", "as": "k1"},        # çalışma raporlarının karar kuralları: kendini bunlarla da sına (ADR-101)
            {"op": "model", "key": "oz", "purpose": "core_profil", "instruction": PROMPT.format(n=n) + focus.PROMPT, "items": ["$k0", "$k1"], "max_output_tokens": 4000, "as": "oz",
             **({"provider_id": provider_id, "model": model} if model else {})}]
