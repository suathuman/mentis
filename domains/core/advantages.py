"""Avantaj envanteri (ADR-127): MENTIS'in izinli kayıtlarından KODLA çıkarılır; model çağrılmaz, uydurma yoktur.

Üç sınıf:
- DOGRULANMIS: sistemin kendi ölçtüğü ya da çalıştırdığı (kabul testli teslimat, çalışan sağlayıcı ve araç, geri yükleme tatbikatı, sınanmış beceri).
- GELISTIRILEBILIR: belgeden kaynaklı ama sistemce sınanmamış yetenek, deneyim, proje ve varlık; ya da sınanmayı bekleyen beceri taslağı.
- VARSAYIM: kaynağı gösterilmemiş beyan ya da bağımsız doğrulanmamış yetki.
Envanter fırsat keşfini DARALTMAZ: önce müşteri problemi bulunur, sonra bu envanterle rekabet avantajı değerlendirilir (ADR-124).
İçerik kullanıcı profilinden geldiği için CONFIDENTIAL'dır; yalnız yerel ekrana ve SSD'ye yazılır, dış modele gitmez."""
import json
import sqlite3

CLASSES = ("DOGRULANMIS", "GELISTIRILEBILIR", "VARSAYIM")
PROFILE_KINDS = {"yetenek": "yetenek", "deneyim": "deneyim", "proje": "proje", "varlik": "varlık", "sonuc": "geçmiş sonuç"}
NOT_ADVANTAGE = ("Interessen", "İlgi alan", "hobi")
TUR_TR = {"musteri": "müşteri değeri", "altyapi": "iç altyapı", "varlik": "varlık"}


def _q(conn, sql, *a):
    try:
        return conn.execute(sql, a).fetchall()
    except sqlite3.OperationalError:
        return []


def inventory(conn: sqlite3.Connection, keys) -> dict:
    out = {k: [] for k in CLASSES}
    ask = []
    proofs = _q(conn, "SELECT passed, isolation_verified, skill_areas_json FROM delivery_proofs")
    ok = [p for p in proofs if p["passed"] and p["isolation_verified"]]
    if ok:
        areas = sorted({a for p in ok for a in json.loads(p["skill_areas_json"] or "[]")})
        out["DOGRULANMIS"].append({"kalem": f"Kabul testli yalıtılmış teslimat: {len(ok)}/{len(proofs)} geçti; alanlar: {', '.join(areas)}",
                                   "tur": "musteri", "dayanak": "delivery_proofs tablosu", "sinir": "hepsi tek dosyalık küçük görevler; canlı ortam, CI ve müşteri teslimatı kanıtı yok"})
    for r in _q(conn, "SELECT provider_id FROM model_providers WHERE json_extract(record_json,'$.status')='ACTIVE'"):
        n = _q(conn, "SELECT COUNT(*) n, SUM(state='SUCCEEDED') s FROM model_calls WHERE provider_id=?", r["provider_id"])[0]
        out["DOGRULANMIS"].append({"tur": "altyapi", "kalem": f"Çalışan model sağlayıcısı: {r['provider_id']} ({n['s'] or 0}/{n['n']} çağrı başarılı)", "dayanak": "model_calls",
                                   "sinir": "abonelik kotasıyla sınırlı; Codex web'e erişemez"})
    d = _q(conn, "SELECT COUNT(*) n FROM audit_log WHERE kind='backup.drill' AND decision='RECORDED'")
    if d and d[0]["n"]:
        out["DOGRULANMIS"].append({"tur": "altyapi", "kalem": "Şifreli yedek ve geri yükleme tatbikatı geçti", "dayanak": "audit_log backup.drill", "sinir": "iç altyapı; müşteriye satılabilir bir yetenek olduğu sınanmadı"})
    for s in _q(conn, "SELECT skill_id, title, status FROM skills"):
        cls = "DOGRULANMIS" if s["status"] == "BECERI" else "GELISTIRILEBILIR"
        out[cls].append({"tur": "musteri", "kalem": f"Beceri ({s['status'].lower()}): {s['title']}", "dayanak": s["skill_id"],
                         "sinir": "masa başı sınama; gerçek müşteri sonucu değil" if cls == "DOGRULANMIS" else "sınanmadı ya da sınamadan geçemedi"})
    from kernel import content
    for m in _q(conn, "SELECT subject_key, text_item_id FROM memory_records WHERE domain='CORE' AND subject_key LIKE 'profil:%' ORDER BY subject_key"):
        kind = m["subject_key"].split(":")[1]
        if kind not in PROFILE_KINDS:
            continue
        try:
            text = content.read_internal(conn, keys, m["text_item_id"])
        except Exception as e:                                    # silinmiş ya da okunamayan kayıt envanteri durdurmaz; kalem atlanır ve not düşülür
            ask.append(f"okunamayan profil kaydı atlandı: {m['subject_key']} ({type(e).__name__})")
            continue
        claim, _, ev = text.partition(" (kanıt:")
        if any(w.lower() in claim.lower() for w in NOT_ADVANTAGE):
            continue
        cls = "GELISTIRILEBILIR" if ev and not claim.strip().startswith("PLAN:") else "VARSAYIM"       # plan/tahmin sonuç değildir
        out[cls].append({"tur": "musteri" if kind in ("yetenek", "proje", "deneyim", "sonuc") else "varlik", "kalem": f"{PROFILE_KINDS[kind]}: {claim[:240]}", "dayanak": ("belge " + ev.rstrip(")").strip()) if ev else "kaynak yok",
                         "sinir": "kullanıcının belgesinden; sistem bunu bir işte sınamadı"})
    out["VARSAYIM"].append({"tur": "varlik", "kalem": "the operating company adına işlem yetkisi", "dayanak": "11.11.2026 yetki belgeleri",
                            "sinir": "belgenin kendi notu: imzalayanın kimliği ve onayı bağımsız doğrulanmadı"})
    ask.append("Şirket adına işlem yetkisinin bağımsız doğrulaması (ör. Companies House kaydı ve imzalı onay) — senin kararın")
    ask.append("Geçmiş işlerin gerçek sonuçları (müşteri, ciro, kampanya metrikleri): erişim izni gerekiyor; bunlar olmadan yetenekler 'geliştirilebilir' kalır")
    counts = {k: len(v) for k, v in out.items()}
    by_kind = {t: sum(1 for v in out.values() for x in v if x.get("tur") == t) for t in ("musteri", "altyapi", "varlik")}
    paid = [x for x in out["DOGRULANMIS"] if x.get("tur") == "musteri"]
    return {"siniflar": out, "sayilar": counts, "turler": by_kind, "musteri_avantaji_kanitli": len(paid), "sorular": ask}


def markdown(inv: dict) -> str:
    title = {"DOGRULANMIS": "Doğrulanmış (sistem ölçtü)", "GELISTIRILEBILIR": "Geliştirilebilir potansiyel (kaynaklı, sınanmadı)", "VARSAYIM": "Varsayım"}
    lines = ["# Avantaj envanteri", "", "> Kodla çıkarıldı; model çağrılmadı. Gizli: yalnız yerel. Fırsat keşfini daraltmaz.", "",
             f"**İç altyapı müşteri avantajı değildir.** Müşteriye dönük ve sistemce doğrulanmış kalem: {inv['musteri_avantaji_kanitli']} "
             f"(müşteri {inv['turler']['musteri']}, altyapı {inv['turler']['altyapi']}, varlık {inv['turler']['varlik']}).", ""]
    for k in CLASSES:
        lines += [f"## {title[k]} ({inv['sayilar'][k]})", ""] + [f"- [{TUR_TR.get(x.get('tur'), '?')}] {x['kalem']} — *{x['dayanak']}*; sınır: {x['sinir']}" for x in inv["siniflar"][k]] + [""]
    lines += ["## Senden gereken", ""] + [f"- {q}" for q in inv["sorular"]]
    return "\n".join(lines) + "\n"
