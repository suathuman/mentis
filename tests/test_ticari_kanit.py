"""MBS-008 kabul ölçütleri: ticari kanıt türleri, olumsuz bulguların korunması, doğrulanmamış iddia, Gladsheim düzeltmesi, kendi araştırma sorusu.

Canlı vaka: tests/fixtures/ticari/gladsheim-2026-11-18.md — 18.11.2026'da RTM-OTONOMI-TICARI'nin gerçek raporu (KRR-F1CB42C9; kamuya açık web verisi).
O gün eski kural DEVAM verdi: ödeme alanı "bulunamadı" diyordu, 8 fiyatın 5'i yazılım aboneliğiydi, 3 rakip hizmet fiyatı tek alan adındandı."""
import json
from pathlib import Path

from domains.core import autonomy, focus
from domains.ventures import evidence as E
from tests.test_otonomi import DAY, FOCUS_ITEMS, focus_row, seed, venture

LIVE = (Path(__file__).parent / "fixtures" / "ticari" / "gladsheim-2026-11-18.md").read_text()


def _rep(claims, body_links=()):
    return "Rapor. " + " ".join(body_links) + "\n" + json.dumps({"iddialar": claims, "hukum": "destekliyor"})


def _ev(claims, links=()):
    return E.evaluate(E.parse(_rep(claims, links)), ok=True)


def _price(h, n=500, t="rakip_hizmet_fiyati"):
    return {"tur": t, "iddia": f"{h} paket", "var": True, "kaynak": f"https://{h}.example/p", "para": "CHF", "tutar": n, "donem": "ay"}


THREE = [_price(h) for h in ("a", "b", "c")]
LINKS = [f"https://{h}.example/p" for h in "abc"]


# ---------------------------------------------------------------- canlı vaka
def test_live_gladsheim_report_never_reproduces_devam_and_classification_shows_one_competitor_domain():
    p = E.parse(LIVE)
    assert p["legacy"] and len(p["claims"]) == 9
    ev = E.evaluate(p, ok=True)
    assert ev["verdict"] == "SINIFLANDIRMA" and ev["verified_payment"] == 0
    neg = [c for c in p["claims"] if not c["var"]]
    assert len(neg) == 1 and "bulunamadı" in neg[0]["iddia"]                         # olumsuz bulgu fiyatların yanında olumsuz kalır
    m = {c["id"]: ("rakip_hizmet_fiyati" if "sidora" in (c.get("kaynak") or "") else "yazilim_abonelik_fiyati") for c in p["claims"] if c["tur"] == E.UNTYPED_PRICE}
    cl, bad = E.apply_classification(p["claims"], m)
    ev2 = E.evaluate({"claims": cl, "links": p["links"]}, ok=True)
    assert not bad and ev2["prices"] == 3 and ev2["price_domains"] == 1 and not ev2["price_met"]
    assert ev2["verdict"] == "YENI_ARASTIRMA" and ev2["odak"] == "fiyat" and ev2["by_type"]["yazilim_abonelik_fiyati"] == 5


# ---------------------------------------------------------------- türler: olumlu ve olumsuz denetimler
def test_software_and_salary_prices_never_satisfy_the_competitor_price_criterion():
    soft = [_price(h, t="yazilim_abonelik_fiyati") for h in "abc"]
    sal = [_price(h, 90000, t="is_ilani_maas") for h in "abc"]
    assert not _ev(soft, LINKS)["price_met"] and not _ev(sal, LINKS)["price_met"]
    assert _ev(THREE, LINKS)["price_met"]                                                 # olumlu kontrol


def test_published_budget_is_intent_not_payment_and_never_gives_devam():
    budget = {"tur": "satin_alma_butcesi", "iddia": "ihale bütçesi", "var": True, "kaynak": "https://ted.example/n", "para": "EUR", "tutar": 20000}
    ev = _ev(THREE + [budget], LINKS + ["https://ted.example/n"])
    assert ev["verdict"] == "YENI_ARASTIRMA" and ev["odak"] == "odeme" and ev["payment_claims"] == 0


def test_contract_or_paying_customer_counts_only_after_independent_verification():
    pay = {"tur": "gerceklesmis_sozlesme", "iddia": "ihale sonucu: X AG'ye verildi", "var": True, "kaynak": "https://ted.example/award"}
    p = E.parse(_rep(THREE + [pay], LINKS + ["https://ted.example/award"]))
    assert E.evaluate(p, ok=True)["verdict"] == "DOGRULAMA"                               # beyan yetmez
    pid = next(c["id"] for c in p["claims"] if c["tur"] == "gerceklesmis_sozlesme")
    ok = E.apply_verification(p["claims"], {pid: {"durum": "var", "alinti": "Contract award notice: awarded to X AG on 2026-10-01"}})
    assert E.evaluate({"claims": ok, "links": p["links"]}, ok=True)["verdict"] == "DEVAM"
    no = E.apply_verification(p["claims"], {pid: {"durum": "var", "alinti": "Our prices start at 500 CHF per month"}})   # alıntı alımı söylemiyor
    assert E.evaluate({"claims": no, "links": p["links"]}, ok=True)["verdict"] == "YENI_ARASTIRMA"


def test_negative_statement_inside_a_true_claim_becomes_negative_and_model_cannot_claim_our_own_revenue():
    lie = {"tur": "musteri_odeme_davranisi", "iddia": "ödeme kanıtı bulunamadı, yalnız fiyat sayfası", "var": True, "kaynak": "https://a.example/p"}
    own = {"tur": "kendi_tahsilatimiz", "iddia": "10.000 CHF tahsil edildi", "var": True, "kaynak": "https://a.example/p"}
    p = E.parse(_rep(THREE + [lie, own], LINKS))
    assert any("iç kayıttan" in r for r in p["rejected"]) and not any(c["tur"] == "kendi_tahsilatimiz" for c in p["claims"])
    assert E.evaluate(p, ok=True)["payment_claims"] == 0


def test_link_only_in_json_or_unknown_type_is_rejected_and_assumptions_are_not_evidence():
    ghost = _price("z")                                                                  # bağlantısı anlatıda yok
    guess = {"tur": "model_varsayimi", "iddia": "pazar büyük olabilir", "var": True}
    odd = {"tur": "pazar_buyuklugu_tahmini", "iddia": "x", "var": True}
    p = E.parse(_rep(THREE + [ghost, guess, odd], LINKS))
    assert any("anlatısında yok" in r for r in p["rejected"]) and any("bilinmeyen tür" in r for r in p["rejected"])
    assert E.evaluate(p, ok=True)["prices"] == 3


def test_classification_cannot_lift_a_price_to_payment_and_unknown_labels_fall_to_assumption():
    p = E.parse(LIVE)
    ids = [c["id"] for c in p["claims"] if c["tur"] == E.UNTYPED_PRICE]
    cl, bad = E.apply_classification(p["claims"], {ids[0]: "musteri_odeme_davranisi", ids[1]: "rakip_hizmet_fiyati"})
    assert any(ids[0] in b and "musteri_odeme" in b for b in bad) and {c["tur"] for c in cl if c["id"] == ids[0]} == {"model_varsayimi"}
    assert {c["tur"] for c in cl if c["id"] == ids[1]} == {"rakip_hizmet_fiyati"}
    assert not any(c["tur"] in E.PAYMENT_TYPES and c["var"] for c in cl)                # olumsuz ödeme bulgusu olumlu olmadı


# ---------------------------------------------------------------- akış: düzeltme ve sonraki iş
def _live_devam_item(env):
    seed(env, n=5)
    venture(env)
    focus_row(env, FOCUS_ITEMS, n=2)
    autonomy.route_focus(env.conn, env.clock)
    w = autonomy.pick_ticari(env.conn)
    did, tid, q, plan = autonomy.plan_ticari(env.conn, env.clock, w)
    nd = focus.add_decision(env.conn, env.clock, {"baslik": "eski takip: farklılaşma", "secenekler": ["devam", "dur"], "secilen": "devam",
                                                  "neden": "eski kuralın DEVAM hükmü sonrası takip kararı", "beklenen": "x"}, actor="test")
    focus.close_decision(env.conn, env.clock, did, "DEVAM (eski kural): 8 kaynaklı fiyat", "eski ders metni")
    items = autonomy.work_items(env.conn)
    for x in items:
        if x["id"] == w["id"]:
            x.update(durum="TAMAM", sonuc="DEVAM", sonraki_karar=nd)
    items.append({"id": "OTI-B-ESKI", "sinif": "B", "durum": "ACIK", "metin": "farklılaşma", "kaynak_karar": did, "eksik": True, "odaklar": [], "at_ms": 0})
    autonomy._save(env.conn, autonomy.WORK_KEY, items)
    return w, did, tid, nd


def test_wrong_devam_is_superseded_through_a_decision_reusing_the_same_report(env):
    w, did, tid, nd = _live_devam_item(env)
    old = dict(env.conn.execute("SELECT outcome, lesson, closed_ms FROM decisions WHERE decision_id=?", (did,)).fetchone())
    reads = []
    done = autonomy.reassess_ticari(env.conn, env.clock, lambda t: reads.append(t) or LIVE)
    assert reads == [tid] and len(done) == 1 and "SINIFLANDIRMA" in done[0]               # aynı rapor okundu; araştırma görevi açılmadı
    assert dict(env.conn.execute("SELECT outcome, lesson, closed_ms FROM decisions WHERE decision_id=?", (did,)).fetchone()) == old   # eski karar değişmedi
    cid = done[0].split("→ ")[1].split(":")[0]
    c = env.conn.execute("SELECT title, reason, outcome, closed_ms FROM decisions WHERE decision_id=?", (cid,)).fetchone()
    assert did in c["title"] and "geçersiz" in c["title"] and "bulunamadı" in c["reason"] and c["closed_ms"]
    assert "geçersiz kılındı" in env.conn.execute("SELECT outcome FROM decisions WHERE decision_id=?", (nd,)).fetchone()[0]
    items = {x["id"]: x for x in autonomy.work_items(env.conn)}
    assert items[w["id"]]["sonuc"] == "GECERSIZ_DEVAM" and items[w["id"]]["gecersiz_kilan"] == cid
    assert items["OTI-B-ESKI"]["durum"] == "IPTAL"
    nxt = autonomy.pick_ticari(env.conn)
    assert nxt["is"] == "siniflandirma" and nxt["kaynak_karar"] == cid and len(nxt["iddialar"]) == 9
    assert autonomy.reassess_ticari(env.conn, env.clock, lambda t: LIVE) == []           # idempotent
    assert env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_classification_and_question_steps_use_codex_with_the_ventures_public_purpose_and_no_urls(env):
    from domains.ventures import research
    w, did, tid, nd = _live_devam_item(env)
    autonomy.reassess_ticari(env.conn, env.clock, lambda t: LIVE)
    env.clock.advance(DAY)
    w2 = autonomy.pick_ticari(env.conn)
    did2, tid2, q2, plan = autonomy.plan_ticari(env.conn, env.clock, w2)
    op = plan[-1]
    assert op["provider_id"] == "openai_codex_cli" and op["purpose"] == research.PURPOSE and "https://" not in op["instruction"]
    m = {c["id"]: ("rakip_hizmet_fiyati" if c.get("kaynak", "").find("sidora") >= 0 else "yazilim_abonelik_fiyati") for c in w2["iddialar"] if c["tur"] == E.UNTYPED_PRICE}
    out = json.dumps({"siniflar": [{"id": k, "tur": v} for k, v in m.items()]})
    r = autonomy.apply_ticari(env.conn, env.clock, did2, out, task_state="COMPLETED")
    assert r["verdict"] == "YENI_ARASTIRMA" and r["evidence"]["odak"] == "fiyat"         # Gladsheim: rakip fiyatı tek alan adı
    assert env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_mentis_writes_its_own_research_question_validated_by_code_then_researches_it(env):
    w, did, tid, nd = _live_devam_item(env)
    items = autonomy.work_items(env.conn)
    q_item = {"id": "OTI-SORU", "sinif": "A", "tur": autonomy.TICARI, "hedef": "VEN-DENEME-SAAS", "is": "soru_taslagi", "bilinmeyen": "farklilasma",
              "odaklar": ["o", "p", "q"], "durum": "ACIK", "at_ms": 0, "sira": -5, "durum_ozeti": "3 rakip hizmet fiyatı; ödeme doğrulandı 1"}
    for x in items:
        if x["id"] == w["id"]:
            x["sonuc"] = "TAMAM"                                                          # yeniden değerlendirme dışı
    autonomy._save(env.conn, autonomy.WORK_KEY, items + [q_item])
    wq = autonomy.pick_ticari(env.conn)
    assert wq["id"] == "OTI-SORU"
    dq, _, _, plan = autonomy.plan_ticari(env.conn, env.clock, wq)
    assert plan[-1]["provider_id"] == "openai_codex_cli" and "farklılaşma" not in plan[-1]["instruction"] or "rakipler" in plan[-1]["instruction"]
    good = {"soru": "Küçük SaaS şirketleri dış kaynaklı regresyon testi hizmetlerinde en çok neden şikâyet ediyor ve mevcut sağlayıcılar hangi ihtiyaçları karşılamıyor?",
            "kanit_turleri": ["musteri_problemi"], "min_kaynak": 3, "neden": "farklılaşma kanıtı yok"}
    r = autonomy.apply_ticari(env.conn, env.clock, dq, json.dumps(good), task_state="COMPLETED")
    assert r["verdict"] == "SORU_HAZIR"
    env.clock.advance(DAY)
    wr = autonomy.pick_ticari(env.conn)
    assert wr["is"] == "arastirma" and wr["soru_ozel"] == good["soru"] and wr["kabul"]["min_kaynak"] == 3
    dr, _, qr, planr = autonomy.plan_ticari(env.conn, env.clock, wr)
    assert qr == good["soru"] and planr[-1]["provider_id"] == "claude_code_research" and '"iddialar"' in planr[-1]["instruction"]
    probs = [{"tur": "musteri_problemi", "iddia": f"şikâyet {h}", "var": True, "kaynak": f"https://{h}.example/t"} for h in "xyz"]
    r2 = autonomy.apply_ticari(env.conn, env.clock, dr, _rep(probs, [f"https://{h}.example/t" for h in "xyz"]), task_state="COMPLETED")
    assert r2["verdict"] == "BILGI_KAZANILDI"
    nxt = next(x for x in autonomy.work_items(env.conn) if x.get("kaynak_karar") == dr)
    assert nxt["is"] == "soru_taslagi" and nxt["bilinmeyen"] == "kanal"                   # ikinci kendi sorusu: insan görevi yok


def test_draft_question_checks_schema_egress_types_and_duplicates(env):
    seed(env, n=1)
    venture(env)
    ok = {"soru": "Küçük SaaS şirketleri dış kaynaklı test hizmetinde hangi sorunları yaşıyor ve neden sağlayıcı değiştiriyor?", "kanit_turleri": ["musteri_problemi"], "min_kaynak": 3}
    assert autonomy.draft_question(env.conn, json.dumps(ok), {})["ok"]
    for bad, why in ((dict(ok, soru=ok["soru"] + " https://x.example"), "bağlantı"), (dict(ok, kanit_turleri=["kendi_tahsilatimiz"]), "kabul türleri"),
                     (dict(ok, min_kaynak=40), "min_kaynak"), (dict(ok, soru="kısa"), "uzunluğu"), (dict(ok, soru=ok["soru"] + " VEN-DENEME-SAAS"), "iç işaret")):
        r = autonomy.draft_question(env.conn, json.dumps(bad), {})
        assert not r["ok"] and any(why in x for x in r["rejected"]), (why, r["rejected"])
    items = autonomy.work_items(env.conn) + [{"id": "OTI-Q", "sinif": "A", "durum": "ACIK", "soru_hash": autonomy.draft_question(env.conn, json.dumps(ok), {})["soru_hash"],
                                               "odaklar": [], "at_ms": 0, "metin": "x"}]
    autonomy._save(env.conn, autonomy.WORK_KEY, items)
    assert "aynı soru daha önce soruldu" in autonomy.draft_question(env.conn, json.dumps(ok), {})["rejected"]


def test_step_cap_stops_endless_research_on_one_venture(env):
    w, did, tid, nd = _live_devam_item(env)
    w2 = dict(w, adim_no=autonomy.MAX_VENTURE_STEPS, iddialar=[])
    add = autonomy._next_item(w2, "YENI_ARASTIRMA", {"odak": "fiyat"}, [], [], did, env.clock, "x", "s")
    assert add["sinif"] == "C" and "adım" in add["metin"]


def test_blocked_step_is_surfaced_to_the_user_instead_of_stalling_silently(env):
    w, did, tid, nd = _live_devam_item(env)
    autonomy.reassess_ticari(env.conn, env.clock, lambda t: LIVE)
    w2 = autonomy.pick_ticari(env.conn)
    import domains.core.autonomy as mod
    orig = mod.guardian_egress
    mod.guardian_egress = lambda conn, text: "kişisel veri"
    try:
        assert autonomy.plan_ticari(env.conn, env.clock, w2) is None
    finally:
        mod.guardian_egress = orig
    assert any("gönderilmedi" in c["metin"] for c in autonomy.decision_packet(env.conn))


def test_devam_is_labelled_provisional_because_verification_is_a_second_model_reading():
    pay = {"tur": "musteri_odeme_davranisi", "iddia": "40 ödeyen müşteri", "var": True, "kaynak": "https://a.example/c"}
    p = E.parse(_rep(THREE + [pay], LINKS + ["https://a.example/c"]))
    pid = next(c["id"] for c in p["claims"] if c["tur"] == "musteri_odeme_davranisi")
    cl = E.apply_verification(p["claims"], {pid: {"durum": "var", "alinti": "Trusted by 40 paying customers worldwide"}})
    ev = E.evaluate({"claims": cl, "links": p["links"]}, ok=True)
    assert ev["verdict"] == "DEVAM" and "GEÇİCİ" in E.summary(ev)


def _apify_signed(env):
    from pathlib import Path

    from kernel import contracts as C
    root = Path(__file__).resolve().parents[1]
    from kernel.guardian import registry
    if registry.manifest(env.conn, "apify.run_actor") is None:                 # yeni kurulumda yerleşik manifest olarak zaten kayıtlı
        env.control("tool.register", {"record": C.load_yaml(root / "kernel/capability_factory/manifests/apify.run_actor.yaml")})
    rec = C.load_yaml(root / "ops/apify/PERM-VENTURES-APIFY.yaml")
    rec["validity"] = {"from": "2000-01-01T00:00:00Z", "until": "2100-01-01T00:00:00Z", "revocable": True, "require_recheck": True}
    env.control("permission.grant", {"record": rec})


def _dogrulama_item(env):
    from tests.test_otonomi import _ticari_setup, typed
    w, did, tid, q, plan = _ticari_setup(env)
    autonomy.apply_ticari(env.conn, env.clock, did, typed(), task_state="COMPLETED")
    env.clock.advance(DAY)
    return autonomy.pick_ticari(env.conn)


def test_without_signed_apify_verification_stays_a_provisional_second_reading(env):
    w2 = _dogrulama_item(env)
    assert not autonomy.apify_ready(env.conn, env.clock.now_ms())
    _, _, _, plan = autonomy.plan_ticari(env.conn, env.clock, w2)
    assert not any(o["op"] == "action" for o in plan) and plan[-1]["provider_id"] == "claude_code_research"


def test_mentis_chooses_apify_to_open_the_source_page_and_code_checks_the_quote_on_the_page(env):
    _apify_signed(env)
    w2 = _dogrulama_item(env)
    assert autonomy.apify_ready(env.conn, env.clock.now_ms())
    did2, tid2, _, plan = autonomy.plan_ticari(env.conn, env.clock, w2)
    acts = [o for o in plan if o["op"] == "action"]
    assert acts and all(o["tool"] == "apify.run_actor" and o["payload"]["data_class"] == "PUBLIC" and o["payload"]["run_cap_usd"] <= 0.05 for o in acts)
    assert plan[-1]["provider_id"] == "openai_codex_cli" and plan[-1]["items"] == [f"$s{i}" for i in range(len(acts))]
    from kernel.capability_factory import tools as T
    assert all(T.ADAPTERS["apify.run_actor"].validate(dict(o["payload"], target=o["target"])) == [] for o in acts)
    by = {c["id"]: c for c in w2["iddialar"]}
    pay = next(i for i in w2["dogrulanacak"] if by[i]["tur"] == "musteri_odeme_davranisi")
    page = "Unsere Kunden: Trusted by 40 paying companies including Example AG. " + " ".join(f"Preise ab {by[i]['tutar']} CHF pro Monat."
                                                                                              for i in w2["dogrulanacak"] if i != pay)
    good = json.dumps({"sonuclar": [{"id": pay, "durum": "var", "alinti": "Trusted by 40 paying companies including Example AG."}]
                       + [{"id": i, "durum": "var", "alinti": f"Preise ab {by[i]['tutar']} CHF pro Monat."} for i in w2["dogrulanacak"] if i != pay]})
    r = autonomy.apply_ticari(env.conn, env.clock, did2, good, task_state="COMPLETED", pages=[page])
    assert r["verdict"] == "DEVAM" and r["evidence"]["verified_payment"] == 1
    d = env.conn.execute("SELECT outcome FROM decisions WHERE decision_id=?", (did2,)).fetchone()[0]
    assert "kaynağında kodla doğrulandı" in d and "GEÇİCİ" not in d


def test_invented_quote_that_is_not_on_the_opened_page_fails(env):
    _apify_signed(env)
    w2 = _dogrulama_item(env)
    did2, *_ = autonomy.plan_ticari(env.conn, env.clock, w2)
    by = {c["id"]: c for c in w2["iddialar"]}
    pay = next(i for i in w2["dogrulanacak"] if by[i]["tur"] == "musteri_odeme_davranisi")
    fake = json.dumps({"sonuclar": [{"id": pay, "durum": "var", "alinti": "Trusted by 40 paying customers worldwide"}]})
    r = autonomy.apply_ticari(env.conn, env.clock, did2, fake, task_state="COMPLETED", pages=["Bu sayfada müşteri listesi yok; yalnız fiyatlar var."])
    assert r["verdict"] == "YENI_ARASTIRMA" and r["evidence"]["verified_payment"] == 0
