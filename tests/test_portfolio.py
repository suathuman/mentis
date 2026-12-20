"""Girişim portföyü (ADR-075): tahmin yalnızca yazılı varsayımlardan hesaplanır, gerçekleşenle karışmaz (I-12); garanti içeren kayıt reddedilir."""
import json
import subprocess
import sys

import pytest

from apps.cli import girisim, yap
from domains.ventures import portfolio
from kernel import contracts as C
from tests.fake_model import provider_record


def rng(lo, mid, hi, basis="ASSUMPTION", note="kanıt yok; temkinli aralık seçildi"):
    return {"low": lo, "expected": mid, "high": hi, "basis": basis, "note": note}


def ven(vid="VEN-KAR-RAPORU", **over):
    r = {"venture_id": vid, "version": 1, "name": "Günlük net kâr raporu", "goal_id": "GOAL-VENTURES-KESIF", "stage": "DOGRULAMA", "origin": "MODEL", "recurring": False,
         "summary": "Shopify kullanan küçük mağazalar için sipariş dökümünden günlük net kâr raporu.", "earns_by": "Sabit kapsamlı kurulum ücreti.",
         "assumptions": {"price_chf": rng(200, 400, 800), "first_sale_day": rng(30, 60, 120), "new_customers_per_month": rng(0, 1, 3),
                         "delivery_cost_chf_per_sale": rng(1, 5, 20), "fixed_cost_chf_per_month": rng(0, 10, 30)},
         "blockers": ["gönderim kanalı yok"], "next_step": "Beş mağaza sahibine geçmişte bu sorunu nasıl çözdüklerini sor."}
    r.update(over)
    return r


def test_forecast_is_pure_arithmetic_on_written_assumptions_and_labelled():
    f = portfolio.forecast(ven())
    b = f["scenarios"]["beklenen"]
    assert "TAHMİN" in f["label"] and "gerçekleşmiş gelir değildir" in f["label"]
    assert [m["revenue_chf"] for m in b["months"]] == [0, 0, 400, 400, 400, 400]            # ilk satış 60. gün: 3. aydan itibaren ayda 1 müşteri × 400
    assert b["months"][0]["profit_chf"] == -10 and b["months"][2]["profit_chf"] == 400 - 5 - 10 and b["day_180_monthly_profit_chf"] == 385
    k, i = f["scenarios"]["kotumser"], f["scenarios"]["iyimser"]
    assert k["day_180_monthly_profit_chf"] == -30 and k["first_sale_day"] == 120             # kötümser: müşteri yok, yalnızca sabit gider
    assert i["months"][1]["revenue_chf"] == 2400 and i["first_sale_day"] == 30               # iyimser: 30. günden itibaren ayda 3 × 800
    assert f["confidence"] == "COK_DUSUK" and "satış yok" in f["confidence_reason"] and f["evidence_backed_assumptions"] == 0
    rec = ven(recurring=True)
    assert [m["revenue_chf"] for m in portfolio.forecast(rec)["scenarios"]["beklenen"]["months"]] == [0, 0, 400, 800, 1200, 1600]   # abonelik birikir
    assert portfolio.forecast(ven(), realized_sales=4)["confidence"] == "DUSUK"              # satış var ama varsayımlar kanıtsız


@pytest.mark.parametrize("bad", [
    ven(summary="Kesin kazanç sağlayan, risksiz bir hizmet; gelir garantisi veriyoruz."),
    ven(assumptions={**ven()["assumptions"], "price_chf": rng(500, 400, 800)}),
    ven(assumptions={**ven()["assumptions"], "price_chf": rng(200, 400, 800, "EVIDENCE", "piyasa böyle diyorlar")}),          # kanıt göstermeyen EVIDENCE
    ven(assumptions={**ven()["assumptions"], "fixed_cost_chf_per_month": rng(0, 100, 301)}),                                  # CHF 300 tavanı
    ven(assumptions={k: v for k, v in ven()["assumptions"].items() if k != "first_sale_day"}),
    ven(assumptions={**ven()["assumptions"], "price_chf": rng(200, 400, 800, note="x")}),
    ven(stage="KESIN"), ven(izin="hepsi"), ven(vid="kotu")])
def test_invalid_or_misleading_ventures_are_rejected(bad):
    with pytest.raises(portfolio.PortfolioError):
        portfolio.validate(bad)


def test_overview_keeps_realized_and_forecast_apart_and_proposals_grant_nothing(env):
    portfolio.upsert(env.conn, env.clock, ven(), actor="agent:test")
    portfolio.upsert(env.conn, env.clock, ven("VEN-DURAN", stage="DURDURULDU"), actor="agent:test")
    with pytest.raises(portfolio.PortfolioError, match="sürümü artmalı"):
        portfolio.upsert(env.conn, env.clock, ven(), actor="agent:test")
    with pytest.raises(portfolio.PortfolioError, match="VENTURES hedefine"):
        portfolio.upsert(env.conn, env.clock, ven("VEN-YANLIS", goal_id="GOAL-CORE-DEMO"), actor="agent:test")
    o = portfolio.overview(env.conn, env.clock.now_ms())
    assert o["realized"]["revenue_chf"] == 0 and o["realized"]["sales"] == 0 and "gerçekleşmiş gelir değildir" in o["label"]
    assert o["forecast_total"]["beklenen"] == {"day_90": 385.0, "day_180": 385.0}                  # durdurulan girişim toplamda sayılmaz
    assert [v["accepted_by_user"] for v in o["ventures"]] == [False, False]
    portfolio.accept(env.conn, env.clock, "VEN-KAR-RAPORU", actor="user")
    portfolio.upsert(env.conn, env.clock, ven(version=2), actor="agent:test")                      # içerik değişti: kabul düşer
    assert not portfolio.overview(env.conn, env.clock.now_ms())["ventures"][0]["accepted_by_user"]
    assert env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0 and env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0] == 0
    assert env.conn.execute("SELECT COUNT(*) FROM actions").fetchone()[0] == 0


def test_parse_drops_invalid_proposals_with_reasons():
    ok = {k: v for k, v in ven().items() if k not in ("version", "goal_id", "origin")}
    text = "İşte öneriler:\n" + json.dumps({"girisimler": [ok, {**ok, "venture_id": "VEN-VAAT", "summary": "Kesin gelir garantisi veren, hiçbir riski olmayan bir hizmet paketi."}, "çöp"]}, ensure_ascii=False)
    good, bad = girisim.parse(text)
    assert [g["venture_id"] for g in good] == ["VEN-KAR-RAPORU"] and good[0]["goal_id"] == "GOAL-VENTURES-PROFIT" and good[0]["origin"] == "MODEL"
    assert len(bad) == 2 and any("garanti" in b for b in bad)
    assert girisim.parse("düz metin") == ([], ["model geçerli bir JSON döndürmedi"])


def test_propose_end_to_end_stores_model_proposals_as_unaccepted_suggestions(renv, tmp_path):
    env = renv
    for f in ("GOAL-CORE", "GOAL-VENTURES-PROFIT"):
        env.control("goal.register", {"record": C.load_yaml(C.ROOT / f"ops/hedefler/{f}.yaml") | ({"version": 9} if f.endswith("PROFIT") else {})})
    # Kanıt demeti CONFIDENTIAL'dır: yalnızca adı sözleşmede yazılı sağlayıcıya gidebilir. Testte o adın yerinde sahte bağdaştırıcı çalışır (ağ ve ücret yok).
    env.control("model_provider.register", {"record": provider_record("claude_code_cli", allowed_data_classes=["PUBLIC", "INTERNAL", "CONFIDENTIAL"], models=[
        {"model_id": "fake-1", "pinned_version": "2026-11-01", "input_chf_per_million_tokens": 0, "output_chf_per_million_tokens": 0, "max_output_tokens": 8000}])})
    env.grant("PERM-MODEL", subject={"domain": "CORE", "roles": ["sample_agent"], "goal_ids": [yap.GOAL_ID]},
              resource={"provider": "claude_code_cli", "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]}, actions_allowed=["model_call"],
              data={"maximum_sensitivity": "CONFIDENTIAL", "purpose": "core_profil", "external_transfer": True})
    ok = {k: v for k, v in ven().items() if k not in ("version", "goal_id", "origin")}
    script = tmp_path / "script.json"
    out = json.dumps({"girisimler": [ok, {**ok, "venture_id": "VEN-BOZUK", "stage": "HAYAL"}]}, ensure_ascii=False)
    kart = json.dumps({"kartlar": {"VEN-KAR-RAPORU": {"sepet": "yakin_nakit", "en_ucuz_deney": "x", "olcutler": {"odeme_istegi": ["bilinmiyor", "BILINMIYOR", ""]}}}})
    script.write_text(json.dumps([out, out, kart]))                             # üç rol: kurucu, eleştirmen (burada aynısını döndürüyor) ve analist (fırsat kartı)
    penv = {**env.proc_env(), "MENTIS_TEST_MODE": "1", "MENTIS_FAKE_MODELS": "claude_code_cli", "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_NO_UI": "1"}
    env.conn.commit()

    def run(*args):
        return subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(env.home), "ventures", *args], capture_output=True, text=True, env=penv, timeout=120)
    p = run("propose", "--model", "fake-1")
    assert p.returncode == 0, p.stderr[-800:] + p.stdout[-300:]
    assert "1 girişim önerisi kaydedildi, 1 atıldı" in p.stdout and "VEN-BOZUK" in p.stdout
    row = env.conn.execute("SELECT origin, accepted_by_user, json_extract(record_json,'$.task_refs[0]') t FROM ventures").fetchone()
    assert (row["origin"], row["accepted_by_user"]) == ("MODEL", 0) and row["t"].startswith("TASK-GIRISIM-")
    p = run("portfolio")
    assert "TAHMİN" in p.stdout and "Gerçekleşen: gelir CHF 0.00" in p.stdout and "öneri" in p.stdout and "COK_DUSUK" in p.stdout
    assert run("accept", "VEN-KAR-RAPORU").returncode == 0 and "kabul edildi" in run("portfolio").stdout


def test_stopping_a_venture_keeps_the_record_and_removes_it_from_totals(env):
    portfolio.upsert(env.conn, env.clock, ven(), actor="agent:test")
    portfolio.upsert(env.conn, env.clock, ven("VEN-KOPYA"), actor="agent:test")
    with pytest.raises(portfolio.PortfolioError):
        portfolio.stop(env.conn, env.clock, "VEN-KOPYA", "kısa", actor="user")
    portfolio.stop(env.conn, env.clock, "VEN-KOPYA", "VEN-KAR-RAPORU ile aynı iş; birleştirildi", actor="user")
    o = portfolio.overview(env.conn, env.clock.now_ms())
    stopped = next(v for v in o["ventures"] if v["record"]["venture_id"] == "VEN-KOPYA")
    assert stopped["record"]["stage"] == "DURDURULDU" and stopped["record"]["version"] == 2 and stopped["record"]["blockers"][0].startswith("durduruldu: VEN-KAR-RAPORU")
    assert o["forecast_total"]["beklenen"]["day_180"] == 385.0 and len(o["ventures"]) == 2


def test_venture_proposals_are_tested_against_all_learned_principles():
    """ADR-087: bir iş düşünürken öğrenilen her şey birlikte kullanılır; sınama sonuçları kayıtta durur."""
    plan = portfolio.task_plan()
    kb = [o for o in plan if o["op"] == "knowledge_bundle" and o["topic"] == "ilkeler"]
    assert len(kb) == 1 and kb[0]["areas"] == [] and kb[0]["limit"] >= 150 and "$" + kb[0]["as"] in plan[-1]["items"]
    assert "BÜTÜN ÖĞRENDİKLERİNLE SINA" in portfolio.PROMPT and "sınamayı geçemeyen girişimi önerme" in portfolio.PROMPT
    portfolio.validate(ven(checks=["arz-talep: kalabalık pazar, fiyat tabanı düşük (ILK-PAR-AAAAAA)", "katma değer: belirsiz"]))
    with pytest.raises(portfolio.PortfolioError):
        portfolio.validate(ven(checks=["x" * 301]))


def test_venture_review_has_two_roles_and_the_critic_has_the_last_word():
    """ADR-090: kurucu önerir, eleştirmen çürütmeye çalışır. Kaydedilen sürüm eleştirmenden geçendir (planın son model adımı)."""
    plan = portfolio.task_plan()
    models = [o for o in plan if o["op"] == "model"]
    assert [m["key"] for m in models] == ["g", "e", "a"] and models[1]["items"][0] == "$g" and models[2]["items"][0] == "$e" and plan[-1] is models[2]
    assert "çürütmeye çalışmak" in portfolio.CRITIC and "Yeni girişim ekleme" in portfolio.CRITIC and "kanıta sadıksın" in portfolio.CRITIC


def test_overlong_lists_are_trimmed_but_bad_numbers_still_reject():
    """Gerileme (12.11.2026): eleştirmen rolünün uzun engel satırları ve 0 fiyatı yüzünden üç öneri de atıldı (CHF 0,56 boşa gitti)."""
    ok = {k: v for k, v in ven().items() if k not in ("version", "goal_id", "origin")}
    long = {**ok, "blockers": ["eleştirmen: " + "x" * 600] * 30, "checks": ["arz-talep: " + "y" * 500]}
    zero = {**ok, "venture_id": "VEN-SIFIR", "assumptions": {**ok["assumptions"], "price_chf": rng(0, 100, 200)}}
    good, bad = girisim.parse(json.dumps({"girisimler": [long, zero]}))
    assert [g["venture_id"] for g in good] == ["VEN-KAR-RAPORU"] and len(good[0]["blockers"]) == 20 and all(len(b) <= 280 for b in good[0]["blockers"] + good[0]["checks"])
    assert len(bad) == 1 and "VEN-SIFIR" in bad[0]                                  # sayı hatası düzeltilmez, reddedilir
    assert "fiyat en az 1" in portfolio.CRITIC and "280 karakter" in portfolio.CRITIC


def test_opportunity_card_separates_known_from_unknown_and_gates_unproven_ventures(env):
    """ADR-110: kart bilineni ve bilinmeyeni ayırır; eksik ölçüt iyimser doldurulmaz; kritik ölçütü kanıtsız girişim 'fikir'in üstünde duramaz."""
    import json as _json
    portfolio.upsert(env.conn, env.clock, ven("VEN-KART-TEST"), actor="test")
    out = _json.dumps({"kartlar": {"VEN-KART-TEST": {"sepet": "yakin_nakit", "en_ucuz_deney": "Kendi formundan gelen 10 talebe sabit fiyatlı teklif; 2 kabul başarı, 0 kabul durma",
                                                      "olcutler": {"ihtiyac_kaniti": ["Pazar radarında 30 günde 1.829 kullanıcılı benzer araç", "KAYNAKLI", "radar: lead generation"],
                                                                   "odeme_istegi": ["Videoda 300 dolar üstü deniyor", "TEK_KAYNAK", "YNT-AAAAAA"], "rekabet": ["çok", "UYDURMA_DUZEY", "x"],
                                                                   "ilk_tahsilat_suresi": ["30 gün", "VARSAYIM", ""], "uydurma_olcut": ["x", "OLCUM", "y"]}},
                                    "VEN-KAYITSIZ": {"sepet": "uzun_vade", "olcutler": {}}, "kötü kimlik": {}}}, ensure_ascii=False)
    cards = portfolio.parse_cards("Düşündüm.\n" + out)
    assert set(cards) == {"VEN-KART-TEST", "VEN-KAYITSIZ"} and set(cards["VEN-KART-TEST"]["criteria"]) == set(portfolio.CARD)
    c = cards["VEN-KART-TEST"]["criteria"]
    assert c["rekabet"]["level"] == "BILINMIYOR" and c["marj"]["level"] == "BILINMIYOR" and c["ihtiyac_kaniti"]["level"] == "KAYNAKLI"     # tanınmayan düzey ve eksik ölçüt: bilinmiyor
    assert portfolio.store_cards(env.conn, env.clock, cards, task_id="T") == 1                     # kayıtsız girişimin kartı yazılmaz
    s = portfolio.card_summary(portfolio.card(env.conn, "VEN-KART-TEST"))
    assert (s["known"], s["single_source"], s["assumed"], s["unknown"]) == (1, 1, 1, 15) and s["critical_missing"] == list(portfolio.CRITICAL)
    assert portfolio.apply_gate(env.conn, env.clock, actor="test") == 1 and portfolio.apply_gate(env.conn, env.clock, actor="test") == 0
    row = env.conn.execute("SELECT stage, record_json FROM ventures WHERE venture_id='VEN-KART-TEST'").fetchone()
    assert row["stage"] == "FIKIR" and "kritik ölçüt kanıtsız" in _json.loads(row["record_json"])["blockers"][0]
    assert "18 ölçütün 1'i" in portfolio.card_line(env.conn, "VEN-KART-TEST") and "sepet: yakin_nakit" in portfolio.card_line(env.conn, "VEN-KART-TEST")
    assert len(portfolio.ANALYST) < 8000 and "BILINMIYOR" in portfolio.ANALYST


def test_overlong_text_fields_are_trimmed_instead_of_wasting_the_whole_review():
    """Gerileme (13.11.2026): 80 karakteri aşan bir ad yüzünden tek öneri atıldı ve üç model çağrısı boşa gitti. Uzun metin kırpılır; sayılar ve aşama düzeltilmez."""
    ok = {k: v for k, v in ven().items() if k not in ("version", "goal_id", "origin")}
    good, bad = portfolio.parse(json.dumps({"girisimler": [{**ok, "name": "Çok uzun bir girişim adı " * 6, "summary": "x" * 900}, {**ok, "venture_id": "VEN-BOZUK", "stage": "HAYAL"}]}, ensure_ascii=False))
    assert len(good) == 1 and len(good[0]["name"]) == 80 and good[0]["name"].endswith("…") and len(good[0]["summary"]) == 600 and len(bad) == 1
