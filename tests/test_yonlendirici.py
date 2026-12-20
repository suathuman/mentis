"""MBS-010 §7: araç yönlendirici — gerek yoksa çağrı yok; hafızadaki sonuç yeniden kullanılır; imzalı ücretsiz kaynak Apify/model'den önce gelir."""
import json

from domains.core import autonomy, router
from domains.ventures import evidence as E
from tests.test_otonomi import DAY, _ticari_setup, typed


def test_route_order_is_cheapest_sufficient_first():
    mem = {"IDD-A": {"id": "IDD-A", "dogrulama": "DOGRULANDI", "dogrulama_kaynagi": "kod (sayfa açıldı)"}}
    src = {"www.contractsfinder.service.gov.uk": [("SRC-UK-CF", "https", ["/Notice/"])]}
    r = lambda c, a=False: router.route(c, memory=mem, sources=src, apify_ok=a)["yol"]  # noqa: E731
    assert r({"id": "X", "var": False}) == "gerek_yok" and r({"id": "X", "var": True, "tur": "model_varsayimi"}) == "gerek_yok"
    assert r({"id": "IDD-A", "var": True, "kaynak": "https://a.example/p"}) == "hafiza"
    assert r({"id": "Y", "var": True, "kaynak": "https://www.contractsfinder.service.gov.uk/Notice/1"}, True) == "ucretsiz_kaynak"
    assert r({"id": "Z", "var": True, "kaynak": "https://a.example/p"}, True) == "apify"
    assert r({"id": "Z", "var": True, "kaynak": "https://a.example/p"}) == "model_okuma"
    assert r({"id": "W", "var": True, "kaynak": "https://www.contractsfinder.service.gov.uk/Search/x"}, True) == "apify"   # önek dışı: ücretsiz kaynak sayılmaz
    assert r({"id": "V", "var": True, "kaynak": "http://www.contractsfinder.service.gov.uk/Notice/1"}, True) == "apify"    # şema farklı


def test_verification_fully_answered_from_memory_makes_no_model_or_tool_call(env):
    w, did, tid, q, plan = _ticari_setup(env)
    autonomy.apply_ticari(env.conn, env.clock, did, typed(), task_state="COMPLETED")
    env.clock.advance(DAY)
    w2 = autonomy.pick_ticari(env.conn)
    items = autonomy.work_items(env.conn)                                 # daha önceki bir işte aynı iddialar kodla doğrulanmış olsun
    prior = [dict(c, dogrulama=E.VERIFIED, dogrulama_kaynagi="kod (sayfa açıldı)", alinti="Trusted by 40 paying companies") for c in w2["iddialar"]]
    items.append({"id": "OTI-ONCEKI", "sinif": "A", "durum": "TAMAM", "at_ms": env.clock.now_ms(), "odaklar": [], "metin": "önceki", "iddialar": prior})
    autonomy._save(env.conn, autonomy.WORK_KEY, items)
    did2, _, _, plan2 = autonomy.plan_ticari(env.conn, env.clock, w2)
    assert [o["op"] for o in plan2] == ["compute"]                        # model yok, araç yok
    r = autonomy.apply_ticari(env.conn, env.clock, did2, "", task_state="COMPLETED")
    assert r["verdict"] == "DEVAM" and r["evidence"]["verified_payment"] == 1
    yon = next(x for x in autonomy.work_items(env.conn) if x["id"] == w2["id"])["yonlendirme"]
    assert yon and all(v["yol"] == "hafiza" for v in yon.values())


def test_claim_on_a_signed_free_source_is_fetched_not_sent_to_apify_or_a_model(env):
    env.source_setup("www.contractsfinder.service.gov.uk", source_id="SRC-UK-CF", scheme="https", path_prefixes=["/Notice/"])
    w, did, tid, q, plan = _ticari_setup(env)
    u = "https://www.contractsfinder.service.gov.uk/Notice/abc"
    rep = typed().replace("müşteriler https://alfa-qa.example/customers", f"müşteriler {u}").replace('"kaynak": "https://alfa-qa.example/customers"', f'"kaynak": "{u}"')
    rep = rep.replace('"tur": "musteri_odeme_davranisi"', '"tur": "gerceklesmis_sozlesme"')   # json.dumps Türkçe harfleri kaçışlar: yalnız tür değişir
    autonomy.apply_ticari(env.conn, env.clock, did, rep, task_state="COMPLETED")
    env.clock.advance(DAY)
    w2 = autonomy.pick_ticari(env.conn)
    _, _, _, plan2 = autonomy.plan_ticari(env.conn, env.clock, w2)
    fetches = [o for o in plan2 if o["op"] == "fetch"]
    assert fetches and fetches[0]["source_id"] == "SRC-UK-CF" and fetches[0]["url"] == u
    assert not any(o["op"] == "action" for o in plan2) and plan2[-1]["provider_id"] == "openai_codex_cli"
    item = next(x for x in autonomy.work_items(env.conn) if x["id"] == w2["id"])
    assert item["dogrulama_yolu"] == "kod" and u in item["sayfalar"]
    pid = next(c["id"] for c in item["iddialar"] if c["tur"] == "gerceklesmis_sozlesme")
    did2 = item["decision_id"]
    out = json.dumps({"sonuclar": [{"id": pid, "durum": "var", "alinti": "Awarded to X Ltd on 1 October 2026, contract value 20,000"}]})
    r = autonomy.apply_ticari(env.conn, env.clock, did2, out, task_state="COMPLETED", pages=["Notice. Awarded to X Ltd on 1 October 2026, contract value 20,000. End."])
    assert r["evidence"]["verified_payment"] == 1


def test_page_tool_that_returned_nothing_cannot_verify_a_quote(env):
    env.source_setup("www.contractsfinder.service.gov.uk", source_id="SRC-UK-CF", scheme="https", path_prefixes=["/Notice/"])
    w, did, tid, q, plan = _ticari_setup(env)
    u = "https://www.contractsfinder.service.gov.uk/Notice/abc"
    rep = typed().replace("https://alfa-qa.example/customers", u).replace('"tur": "musteri_odeme_davranisi"', '"tur": "gerceklesmis_sozlesme"')
    autonomy.apply_ticari(env.conn, env.clock, did, rep, task_state="COMPLETED")
    env.clock.advance(DAY)
    w2 = autonomy.pick_ticari(env.conn)
    autonomy.plan_ticari(env.conn, env.clock, w2)
    item = next(x for x in autonomy.work_items(env.conn) if x["id"] == w2["id"])
    pid = next(c["id"] for c in item["iddialar"] if c["tur"] == "gerceklesmis_sozlesme")
    out = json.dumps({"sonuclar": [{"id": pid, "durum": "var", "alinti": "Awarded to X Ltd on 1 October 2026"}]})
    r = autonomy.apply_ticari(env.conn, env.clock, item["decision_id"], out, task_state="COMPLETED", pages=None)
    assert r["evidence"]["verified_payment"] == 0                         # sayfa okunamadı: model 'var' dese de doğrulanmış sayılmaz
