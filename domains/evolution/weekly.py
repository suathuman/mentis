"""Yedi günlük ölçüm (ADR-128): kart sayısı değil kalite; beceri sınaması; bilgi şişmesi; kaynak verimi; disk. Hepsi kayıtlardan hesaplanır."""
import json
import sqlite3

DAY = 86_400_000
# Küresel kapsam (kullanıcı, 14.11.2026): bölge → örnek ülke kodları. Kapsam ölçümüdür; araştırma yönünü kendisi belirlemez.
REGIONS = {"Kuzey Amerika": ("US", "CA"), "Latin Amerika": ("MX", "BR", "AR", "CL", "CO"), "Birleşik Krallık ve İrlanda": ("GB", "UK", "IE"),
           "DACH": ("DE", "AT", "CH"), "Batı ve Güney Avrupa": ("FR", "NL", "BE", "ES", "IT", "PT", "LU"), "Kuzey Avrupa": ("SE", "NO", "DK", "FI", "IS"),
           "Orta ve Doğu Avrupa": ("PL", "CZ", "RO", "HU", "SK", "BG", "UA"), "Türkiye ve Orta Doğu": ("TR", "AE", "SA", "IL", "QA"),
           "Afrika": ("ZA", "NG", "KE", "EG", "MA"), "Güney Asya": ("IN", "PK", "BD"), "Doğu Asya": ("JP", "KR", "CN", "TW", "HK"),
           "Güneydoğu Asya": ("SG", "ID", "MY", "TH", "VN", "PH"), "Okyanusya": ("AU", "NZ")}


def metrics(conn: sqlite3.Connection, keys, now_ms: int, days: int = 7) -> dict:
    from domains.ventures import portfolio
    from kernel import content
    since = now_ms - days * DAY
    cards = []
    for r in conn.execute("SELECT output_item_id FROM model_calls WHERE task_id LIKE 'TASK-KASIF-%' AND state='SUCCEEDED' AND output_item_id IS NOT NULL AND created_ms>?", (since,)).fetchall():
        cards += portfolio.parse_problems(content.read_internal(conn, keys, r["output_item_id"]))
    q = [portfolio.card_quality(c) for c in cards]
    dims = {k: sum(1 for x in q if x[k]) for k in (q[0] if q else portfolio.card_quality({}))}
    full = sum(1 for x in q if x["cok_alici"] and x["odeme_kaniti_guclu"] and x["tekrarlayan"])
    st = conn.execute("SELECT COUNT(*) n, SUM(passed) p FROM skill_tests WHERE task_id LIKE 'TASK-SINAMA-V%' AND created_ms>?", (since,)).fetchone()
    pr = conn.execute("SELECT COUNT(*) FROM principles WHERE created_ms>?", (since,)).fetchone()[0]
    used = conn.execute("SELECT COUNT(DISTINCT task_id) FROM knowledge_use WHERE created_ms>?", (since,)).fetchone()[0] if _has(conn, "knowledge_use") else None
    prov = {}
    for r in conn.execute("SELECT provider_id p, COUNT(*) n, SUM(state='SUCCEEDED') s, SUM(state='UNKNOWN') u FROM model_calls WHERE created_ms>? GROUP BY 1", (since,)).fetchall():
        prov[r["p"] or "?"] = {"cagri": r["n"], "basari_pct": round(100 * (r["s"] or 0) / r["n"]) if r["n"] else None, "islenmemis": r["u"] or 0}
    import datetime as _dt
    since_iso = _dt.datetime.fromtimestamp(since / 1000, _dt.UTC).isoformat()
    dg = conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='disk.guard' AND at>?", (since_iso,)).fetchone()[0] if _has(conn, "audit_log") else None
    motors = {}
    for c in cards:
        m = motors.setdefault(c.get("motor", "BELIRSIZ"), {"kart": 0, "ilk_satisa_yakinlik_ort": 0.0, "uzun_vade_potansiyel_ort": 0.0})
        sc = portfolio.motor_scores(c)
        m["kart"] += 1
        m["ilk_satisa_yakinlik_ort"] += sc["ilk_satisa_yakinlik"]
        m["uzun_vade_potansiyel_ort"] += sc["uzun_vade_potansiyel"]
    for m in motors.values():
        m["ilk_satisa_yakinlik_ort"] = round(m["ilk_satisa_yakinlik_ort"] / m["kart"], 2)
        m["uzun_vade_potansiyel_ort"] = round(m["uzun_vade_potansiyel_ort"] / m["kart"], 2)
    from domains.core import skills as _sk
    ladder = {   # bilginin kanıt merdiveni (kullanıcı, 14.11): anlatıcı iddiası → bağımsız kaynak → teknik test → müşteri davranışı → kendi ölçümümüz
        "anlatici_iddiasi_yontem": conn.execute("SELECT COUNT(*) FROM playbooks").fetchone()[0],
        "tek_anlatici_ilke": conn.execute("SELECT COUNT(*) FROM principles WHERE strength='ZAYIF'").fetchone()[0],
        "kaynakli_ilke": conn.execute("SELECT COUNT(*) FROM principles WHERE strength='KAYNAKLI'").fetchone()[0],
        "tek_vaka_gecen_beceri": sum(1 for r in _sk.listing(conn) if _sk.stage(conn, r) == "VAKA_GECTI"),
        "tam_olcek_beceri": conn.execute("SELECT COUNT(*) FROM skills WHERE status='BECERI'").fetchone()[0],
        "musteri_davranisi_kaniti": 0, "kendi_olcumumuz_ticari": 0,
        "not": "Kaynaklı ilkelerin bir kısmı eski kuralla video notundan 'kaynaklı' yazıldı (14.11 öncesi); müşteri davranışı ve ticari ölçüm henüz yok (dış iletişim izni yok)."}
    geo = {}
    for c in cards:
        for m in c.get("pazarlar") or []:
            g = geo.setdefault(m["ulke"], {"kart": 0, "kanitli": 0, "duzeyler": {}, "arastirilmadi": 0, "kanit_bulunamadi": 0})
            g["kart"] += 1
            if m["kanit"] in ("arastirilmadi", "kanit_bulunamadi"):
                g[m["kanit"]] += 1
            if m["kanit"] not in ("yok", "arastirilmadi", "kanit_bulunamadi"):
                g["kanitli"] += 1
                g["duzeyler"][m["kanit"]] = g["duzeyler"].get(m["kanit"], 0) + 1
    if conn.execute("SELECT 1 FROM fetch_log WHERE task_id LIKE 'TASK-TALEP-%' AND state='DONE' LIMIT 1").fetchone():
        geo.setdefault("GB", {"kart": 0, "kanitli": 0, "duzeyler": {}})["toplu_talep_verisi"] = "UK Contracts Finder (kazanılmış sözleşme)"
    with_ev = {k for k, v in geo.items() if v["kanitli"] or v.get("toplu_talep_verisi")}
    regions = {r: sorted(set(cs) & with_ev) for r, cs in REGIONS.items()}
    kuresel = {"kanitli_ulkeler": sorted(with_ev), "ulkeler": geo, "arastirilmamis_bolgeler": [r for r, v in regions.items() if not v],
               "bolge_kapsami": f"{sum(1 for v in regions.values() if v)}/{len(REGIONS)}",
               "cok_ulkede_tekrarlayan_kart": sum(1 for c in cards if c.get("kuresel_tekrar") == "cok_ulke"),
               "cok_pazarda_kanitli_kart": sum(1 for c in cards if portfolio.card_quality(c).get("cok_pazarda_kanit"))}
    return {"gun": days, "problem_karti": len(cards), "kuresel": kuresel, "motorlar": motors, "kanit_merdiveni": ladder, "yetenek_zinciri": _sk.chain_coverage(conn), "kalite_boyutlari": dims, "tam_nitelikli_kart": full,
            "beceri_sinamasi_yeni_hakem": {"sinanan": st["n"], "gecen": st["p"] or 0}, "yeni_ilke_gunluk": round(pr / days, 1), "bilgi_kullanan_is": used,
            "saglayicilar": prov, "disk_korumasi_olayi": dg,
            "not": "Tam nitelikli kart: ≥3 farklı alıcı + kazanılmış sözleşme ya da gerçekleşmiş ödeme + tekrarlayan. Beceri sınaması geçmek gerçek kullanım faydası değildir; fayda, beceri bir işte kullanılıp sonucu ölçülünce sayılır."}


def _has(conn, table: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone() is not None


def text(m: dict) -> str:
    return json.dumps(m, ensure_ascii=False, indent=2)
