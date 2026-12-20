import statistics

LEVELS = ("gerceklesmis_odeme", "kazanilmis_sozlesme", "dogrulanabilir_musteri", "odeyen_musteri_beyani", "ayrilmis_butce", "satici_fiyati", "ihale_duyurusu", "is_ilani")
STRONG = LEVELS[:3]


def build_offer(problem, costs, evidence):
    for e in evidence:
        if e.get("kind") not in LEVELS:
            raise ValueError("kind")
    value = problem["hours_saved_per_month"] * problem["hourly_cost"]
    vp = [e["value"] for e in evidence if e["kind"] == "satici_fiyati" and e.get("value") is not None]
    price, basis = (statistics.median(vp), "VENDOR_PRICE") if vp else (round(0.2 * value, 2), "ASSUMPTION")
    run = costs["monthly_run_cost"]
    gm = round((price - run) / price, 4) if price > 0 else None
    build = costs["build_hours"] * costs["internal_hourly_rate"]
    pb = round(build / (price - run), 2) if price - run > 0 else None
    lvl = min((e["kind"] for e in evidence), key=LEVELS.index) if evidence else "yok"
    go = lvl in STRONG and gm is not None and gm >= 0.5 and pb is not None and pb <= 6
    tag = " [VARSAYIM]" if basis == "ASSUMPTION" else ""
    text = f"{problem['segment']} için {problem['pain']} sorununa pilot teklifi: aylık {price} CHF{tag}."
    return {"value_per_month": value, "price_hypothesis": {"monthly": price, "basis": basis}, "gross_margin": gm, "build_cost": build, "payback_months": pb,
            "evidence_level": lvl, "go": go, "offer_text": text}
