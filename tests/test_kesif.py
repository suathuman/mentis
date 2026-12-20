"""Profilden bağımsız keşif (ADR-124): kâşif kullanıcının profilini ve girişimlerini görmeden yalnız herkese açık bilgiden problem kartı yazar;
girişim değerlendirmesi bu kartlardan başlar."""
import datetime
import json

from domains.ventures import portfolio as P

CARDS = {"problemler": [
    {"id": "X", "problem": "Küçük muhasebe büroları e-fatura geçişinde müşteri verisini elle taşıyor", "kim_oder": "büro sahipleri, yıllık yazılım + danışmanlık",
     "bugunku_cozum": "danışman saatleri", "odeme_kaniti": ["P3", "ILK-PAR-1A2B3C"], "kanit_duzeyi": "KAYNAKLI", "neden_simdi": "2027 zorunluluğu", "pazar": "DE",
     "dogrulama_sorusu": "Almanya'da e-fatura geçişi için küçük bürolar danışmanlığa ne ödüyor?"},
    {"problem": "kısa"}, {"problem": "Kanıt düzeyi uydurulmuş bir problem kartı örneği burada", "kanit_duzeyi": "KESIN"}]}


def test_scout_sees_only_public_bundles_and_runs_as_a_ventures_research_task():
    plan = P.scout_plan("openai_codex_cli")
    ops = {o["op"] for o in plan}
    assert "strategy_bundle" not in ops and "self_bundle" not in ops and "archive_excerpts" not in ops      # profil ve girişimler görünmez
    assert {o.get("topic") for o in plan if o["op"] == "knowledge_bundle"} == {"ilkeler", "yontemler", "raporlar", "radar", "talepler", "talep_tablosu"}
    assert all("query" not in o for o in plan)                                                             # mevcut portföyle sorgulanmaz: çapa yok
    m = plan[-1]
    assert m["op"] == "model" and m["provider_id"] == "openai_codex_cli" and m["purpose"] != "core_profil"


def test_proposal_without_stage_is_kept_at_the_most_cautious_stage():
    from tests.test_portfolio import ven
    rec = {k: v for k, v in ven("VEN-ASAMASIZ").items() if k not in ("stage", "version", "goal_id", "origin")}
    good, bad = P.parse(json.dumps({"girisimler": [rec]}, ensure_ascii=False))
    assert not bad and good[0]["stage"] == "FIKIR"


def test_scout_rejects_single_buyer_cards_in_its_instruction():
    assert "tek bir şirketin iş ilanı" in P.SCOUT and "alıcı GRUBUNU" in P.SCOUT


def test_problem_cards_are_parsed_honestly():
    cards = P.parse_problems("Düşündüm.\n" + json.dumps(CARDS, ensure_ascii=False))
    assert [c["id"] for c in cards] == ["PRB-1", "PRB-3"]                    # kimliği kod verir; kısa kart atılır
    assert cards[0]["kanit_duzeyi"] == "KAYNAKLI" and cards[1]["kanit_duzeyi"] == "BILINMIYOR"      # tanınmayan düzey iyimser sayılmaz
    assert P.parse_problems("çöp") == []


def test_venture_review_starts_from_problem_cards_before_any_confidential_bundle():
    plan = P.task_plan()
    first = next(i for i, o in enumerate(plan) if o["op"] == "knowledge_bundle" and o.get("topic") == "problemler")
    assert first < next(i for i, o in enumerate(plan) if o["op"] == "strategy_bundle")
    founder = next(o for o in plan if o.get("key") == "g")
    assert founder["items"][0] == "$s" and "PROBLEM ÖNCE" in founder["instruction"] and "yetenek açığı" in founder["instruction"]


def test_one_scout_task_per_day_only_when_codex_is_available(env, monkeypatch):
    from domains.core import study
    from domains.evolution import model_policy
    from kernel import rhythm
    monkeypatch.setattr(study, "auto_pack", lambda *a, **k: [])
    core = type("C", (), {"conn": env.conn, "clock": env.clock, "keys": env.keys})()
    rec = {"goal_id": "GOAL-CORE-DEMO"}
    monkeypatch.setattr(model_policy, "available", lambda conn, pid, now: False)
    assert not any(t["task_id"].startswith("TASK-KASIF-") for t in rhythm.gen_ogrenme_gunluk(rec, datetime.date.today(), core))
    monkeypatch.setattr(model_policy, "available", lambda conn, pid, now: pid == "openai_codex_cli")
    out = [t for t in rhythm.gen_ogrenme_gunluk(rec, datetime.date.today(), core) if t["task_id"].startswith("TASK-KASIF-")]
    assert len(out) == 1 and out[0]["owner_domain"] == "VENTURES"


def _scout_output(env, cards):
    from kernel import content, rhythm
    env.pulse.create_task(rhythm._core_task("TASK-KASIF-2026-11-14", "keşif", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10}]), agent_id="sample_agent", actor="user")
    item = content.put(env.conn, env.clock, env.keys, json.dumps({"problemler": cards}, ensure_ascii=False), data_class="PUBLIC", domain="CORE", project_id="PRJ-DEMO", origin="TOOL", trusted=False, source_ref="t")
    cols = [x[1] for x in env.conn.execute("PRAGMA table_info(model_calls)")]
    vals = {"call_id": "ACT-K1", "task_id": "TASK-KASIF-2026-11-14", "state": "SUCCEEDED", "created_ms": env.clock.now_ms(), "updated_ms": 1, "agent_id": "sample_agent", "project_id": "PRJ-DEMO",
            "logical_key": "k#1", "purpose": "x", "data_class": "PUBLIC", "request_sha256": "x", "request_json": "{}", "est_cost_rappen": 0, "input_items_json": "[]", "state_version": 1,
            "last_reason": "", "permission_id": "PERM-X", "provider_id": "openai_codex_cli", "actual_cost_rappen": 0, "output_item_id": item}
    env.conn.execute(f"INSERT INTO model_calls ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
    env.conn.commit()


def test_prep_packs_only_for_evidenced_problems_at_most_three_and_never_send(env):
    strong = CARDS["problemler"][0]
    cards = [dict(strong, kanit_duzeyi=lvl, problem=f"{lvl} düzeyli problem kartı örneği, yeterince uzun") for lvl in ("VARSAYIM", "KAYNAKLI", "TEK_KAYNAK", "OLCUM", "KAYNAKLI", "BILINMIYOR", "KAYNAKLI")]
    cards.append(dict(strong, kanit_duzeyi="OLCUM", odeme_kaniti=["P1"], problem="tek kanıtlı ölçüm kartı, yeterince uzun bir metin"))
    _scout_output(env, cards)
    got = P.prep_candidates(env.conn, env.keys, "2026-11-14")
    assert len(got) == 3 and [g["card"]["kanit_duzeyi"] for g in got] == ["OLCUM", "KAYNAKLI", "KAYNAKLI"]      # güçlü ve çok kanıtlı önce; tek kaynak, varsayım, bilinmeyen hazırlanmaz
    from kernel import rhythm
    for g in got:
        env.pulse.create_task(rhythm._core_task(g["task_id"], "hazırlık", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10}]), agent_id="sample_agent", actor="user")
    assert P.prep_candidates(env.conn, env.keys, "2026-11-14") == []                                         # günlük tavan
    assert all(g["task_id"].startswith("TASK-HAZIRLIK-2026-11-14-PRB-") for g in got)
    plan = P.prep_plan("ITEM")
    assert [o["op"] for o in plan] == ["compute", "model"] and plan[1]["provider_id"] == "openai_codex_cli"       # gönderim, yayın ya da eylem adımı yok
    assert "GÖNDERİLMEZ" in P.PREP and "garantisi YOK" in P.PREP


def test_discovery_and_prep_are_claimed_before_bulk_notes():
    from kernel.pulse import _priority
    assert _priority("TASK-KASIF-2026-11-14") == 0 == _priority("TASK-HAZIRLIK-2026-11-14-PRB-1") < _priority("TASK-CALISMA-ABC-0-001")


def test_proposal_pause_stops_only_proposals_not_discovery(env, monkeypatch):
    from domains.core import study
    from domains.evolution import model_policy
    from kernel import rhythm
    monkeypatch.setattr(study, "auto_pack", lambda *a, **k: [])
    monkeypatch.setattr(model_policy, "available", lambda conn, pid, now: pid == "openai_codex_cli")
    core = type("C", (), {"conn": env.conn, "clock": env.clock, "keys": env.keys})()
    rec = {"goal_id": "GOAL-VENTURES-PROFIT"}
    assert rhythm.gen_girisim_haftalik(dict(rec, _period="P1"), datetime.date.today(), core)
    env.conn.execute("INSERT INTO meta (key, value) VALUES (?,?)", (rhythm.PROPOSAL_PAUSE_KEY, json.dumps({"until_ms": env.clock.now_ms() + 86_400_000})))
    assert rhythm.gen_girisim_haftalik(dict(rec, _period="P2"), datetime.date.today(), core) == []
    assert any(t["task_id"].startswith("TASK-KASIF-") for t in rhythm.gen_ogrenme_gunluk(rec, datetime.date.today(), core))    # keşif sürer
    env.clock.advance(86_400_001)
    assert rhythm.proposals_paused(env.conn, env.clock.now_ms()) is None


def test_card_quality_separates_dimensions_instead_of_counting_cards():
    c = P.parse_problems(json.dumps({"problemler": [dict(CARDS["problemler"][0], alici_sayisi=5, talep_duzeyi="kazanilmis_sozlesme", tekrar="tekrarlayan",
                                                         avantaj_acigi="kamu alımı yeterlilik belgesi ve referans gerekir", kar_tahmini="BILINMIYOR", dogrulama_maliyeti_chf=10)]}))[0]
    q = P.card_quality(c)
    assert q == {"cok_alici": True, "odeme_kaniti_guclu": True, "tekrarlayan": True, "avantaj_acigi_yazili": True, "kar_tahmini_dayanakli": False, "ucuz_dogrulama": True,
                 "erisilebilir": False, "kademeli_yol_yazili": False, "neden_biz_yazili": False, "edinme_yolu_yazili": False,
                 "fiyat_dayanakli": False, "karar_verici_yazili": False, "kayip_sinirli": False, "izinler_yazili": False, "urunlesme_yazili": False, "cok_pazarda_kanit": False}   # yazılmayan boyut sayılmaz
    c2 = P.parse_problems(json.dumps({"problemler": [dict(CARDS["problemler"][0], aci="alt_yuklenici", giris_engeli="orta", baslangic_sermayesi_chf=15000, ilk_adim_maliyeti_chf=10, musteri_edinme="lider tedarikçilerin ortaklık sayfaları; ~CHF 0")]}))[0]
    assert P.card_quality(c2)["erisilebilir"] and P.card_quality(c2)["edinme_yolu_yazili"] and c2["aci"] == "alt_yuklenici"     # büyük sermaye fırsatı elemez; ilk adım ucuz
    c3 = P.parse_problems(json.dumps({"problemler": [dict(CARDS["problemler"][0], kar_tahmini="BILINMIYOR; fiyat verisi yok")]}))[0]
    assert P.card_quality(c3)["kar_tahmini_dayanakli"] is False                                             # 'bilinmiyor' ile başlayan metin dayanak sayılmaz
    weak = P.parse_problems(json.dumps({"problemler": [dict(CARDS["problemler"][0], talep_duzeyi="kesin_odeme", alici_sayisi="çok")]}))[0]
    assert weak["talep_duzeyi"] == "yok" and weak["alici_sayisi"] is None                                   # uydurma düzey ve sayı kabul edilmez


def test_scout_must_account_for_top_categories_and_rejections_are_parsed():
    assert "EN ÇOK ALICILI 5 kategorinin" in P.SCOUT and '"elenenler"' in P.SCOUT
    assert P.parse_rejected(json.dumps({"elenenler": [{"kategori": "CPV 45", "neden": "inşaat: sermaye ve sertifika engeli"}], "problemler": []})) == [{"kategori": "CPV 45", "neden": "inşaat: sermaye ve sertifika engeli"}]
    assert P.parse_rejected("çöp") == []


def test_subsegment_plan_is_public_only_and_keeps_parent_cards(env):
    plan = P.subsegment_plan()
    assert not any(o["op"] in ("strategy_bundle", "self_bundle", "archive_excerpts") for o in plan)
    m = plan[-1]
    assert m["provider_id"] == "openai_codex_cli" and "GÜÇLÜ GİRİŞİM SAYMA" in m["instruction"] and "ust_kart" in m["instruction"] and "en çok CHF 20" in m["instruction"]
    _scout_output(env, [CARDS["problemler"][0]])
    got = P.recent_problems(env.conn, env.keys)
    assert got and got[0]["id"].endswith("/PRB-1") and got[0]["kaynak_gorev"].startswith("TASK-KASIF-")



def test_two_motors_are_scored_separately():
    base = dict(CARDS["problemler"][0], alici_sayisi=5, talep_duzeyi="kazanilmis_sozlesme", giris_engeli="dusuk", ilk_adim_maliyeti_chf=10, gercekci_fiyat="CHF 400–900/ay; 3 rakip fiyat sayfası",
                karar_verici="operasyon müdürü", en_kotu_kayip_chf=20, gerekli_izinler="dış ileti izni, veri işleme sözleşmesi", musteri_edinme="gelen talep sayfası", neden_biz="tek iş akışında ölçülen tasarruf")
    cf = P.parse_problems(json.dumps({"problemler": [dict(base, motor="CASHFLOW")]}))[0]
    sc = P.motor_scores(cf)
    assert cf["motor"] == "CASHFLOW" and sc["ilk_satisa_yakinlik"] > sc["uzun_vade_potansiyel"]          # hızlı satışa yakın ama büyüme kanıtı yok: ayrı görünür
    bad = P.parse_problems(json.dumps({"problemler": [dict(base, motor="HIZLI_PARA")]}))[0]
    assert bad["motor"] == "BELIRSIZ" and set(P.MOTORS) == {"CASHFLOW", "SCALE"} and P.MOTORS["CASHFLOW"] in P.BASKETS
    assert "GELİŞTİRME KOLAYLIĞINA" in P.SCOUT and "kesin vaat" in P.SCOUT



def test_each_market_needs_its_own_evidence():
    c = P.parse_problems(json.dumps({"problemler": [dict(CARDS["problemler"][0], kuresel_tekrar="cok_ulke",
        pazarlar=[{"ulke": "gb", "kanit": "kazanilmis_sozlesme"}, {"ulke": "DE", "kanit": "kanit_bulunamadi", "not": "benzer olabilir"}, {"ulke": "CH", "kanit": "çok güçlü"}])]}))[0]
    assert [m["ulke"] for m in c["pazarlar"]] == ["GB", "DE", "CH"] and [m["kanit"] for m in c["pazarlar"]] == ["kazanilmis_sozlesme", "kanit_bulunamadi", "arastirilmadi"]   # uydurma düzey 'araştırılmadı' olur
    assert P.card_quality(c)["cok_pazarda_kanit"] is False                                  # tek ülkede kanıt; benzerlik kanıt değildir
    c["pazarlar"][1]["kanit"] = "satici_fiyati"
    assert P.card_quality(c)["cok_pazarda_kanit"] is False                                  # satıcı fiyatı ödeme kanıtı değildir
    c["pazarlar"][1]["kanit"] = "dogrulanabilir_musteri"
    assert P.card_quality(c)["cok_pazarda_kanit"] is True
    weak = P.parse_problems(json.dumps({"problemler": [dict(CARDS["problemler"][0], talep_duzeyi="satici_fiyati")]}))[0]
    assert P.card_quality(weak)["odeme_kaniti_guclu"] is False
    assert "benzerlik KANIT DEĞİLDİR" in P.SCOUT and "En büyük pazar en iyi başlangıç pazarı olmayabilir" in P.SCOUT


def test_scout_instruction_always_fits_the_model_gateway_limit():
    """20.11.2026 canlı bulgu: büyüyen 'bilinen problemler' listesi talimatı 9.695 karaktere çıkardı (sınır 8.000); geçit reddetti, görev 10 saat döngüde kaldı."""
    from domains.ventures import portfolio as P
    from kernel.gateways.model import MAX_INSTRUCTION_CHARS
    long = ["Çok uzun bir problem başlığı " * 6 + str(i) for i in range(40)]
    for known in ([], ["kısa"], long):
        plan = P.scout_plan("openai_codex_cli", known=known)
        assert len(plan[-1]["instruction"]) <= MAX_INSTRUCTION_CHARS
    op = P.scout_plan(known_item="CNT-BILINEN")[-1]                             # canlı yol: liste ayrı veri öğesi, talimat sınırın altında
    assert op["items"][-1] == "CNT-BILINEN" and "<bilinen>" in op["instruction"] and len(op["instruction"]) <= MAX_INSTRUCTION_CHARS


def test_worker_fails_task_on_permanent_refusal_instead_of_dropping_it(monkeypatch):
    """Kalıcı ret (bad_request) görevi bırakmıyor, düşürüyor: aksi halde görev RUNNING kalıp her lease dolumunda yeniden alınıyordu."""
    from kernel.rpc import RpcError
    from workers.mac_local import worker as W
    calls = []

    class Rpc:
        def __init__(self):
            self.n = 0

        def call(self, method, **p):
            calls.append(method)
            if method == "task.claim":
                self.n += 1
                return {"task_id": "TASK-X", "token": 3, "task": {}, "lease_secret": "s", "checkpoint": None, "lease_expires_ms": 0} if self.n == 1 else None
            return {}
    w = W.Worker.__new__(W.Worker)
    w.rpc, w.worker_id, w.agent_id, w.secret = Rpc(), "w1", None, None
    monkeypatch.setattr(w, "run_task", lambda claim: (_ for _ in ()).throw(RpcError("bad_request", "talimat en çok 8000 karakter")))
    monkeypatch.setattr(W.time, "sleep", lambda s: None)
    assert w.loop(max_tasks=None, idle_exit=True) == 0
    assert "task.fail" in calls
