"""N4 — Fırsat değerlendirmesi ve deney kaydı (§14.6–14.7): tek skor hüküm vermez; kanıtsız boyuta sayı yazılmaz; ölçütler sabitlenir."""
import json

import pytest

from domains.ventures import scoring

PROFILE = [{"record_id": "MEM-1", "field": "yetenek", "text": "Meta-Ads-Kampagnen planen und auswerten"},
           {"record_id": "MEM-2", "field": "proje", "text": "Doucée Kâr Paneli: Shopify siparişlerini gün bazında hesaplıyor"},
           {"record_id": "MEM-3", "field": "hedef", "text": "Python ile devops öğrenmek istiyor"},          # hedef, beceri kanıtı değildir
           {"record_id": "MEM-4", "field": "deneyim", "text": "WhatsApp botu için otomasyon ve entegrasyon kurdu"}]


def test_profile_skills_only_count_evidence_fields():
    my = scoring.profile_skills(PROFILE)
    assert my["marketing"] == ["MEM-1"] and "MEM-2" in my["ecommerce"] and "MEM-4" in my["automation"]
    assert "python" not in my and "devops" not in my


def test_assessment_keeps_dimensions_separate_and_never_invents_numbers():
    my = scoring.profile_skills(PROFILE)
    rec = {"demand_status": "HYPOTHESIS", "status": "CANDIDATE", "compliance_status": "NOT_CHECKED", "delivery_capability_refs": []}
    now = 1794300000000 + 5 * 86400000
    a = scoring.assess(rec, {"skills": ["ecommerce", "automation", "devops"], "remote": True, "budget_mentioned": "$90-110/hr", "posted_unix": 1794300000}, my, now_ms=now, signal_item="CNT-1")
    d = a["dimensions"]
    assert "score" not in a and "total" not in a                                               # tek skor yok
    assert d["stratejik_sinerji"]["score"] == 67 and "MEM-2" in d["stratejik_sinerji"]["evidence"] and d["butce"]["score"] == 60
    assert d["aciliyet"]["score"] == 55 and d["talep_ve_odeme_niyeti"]["score"] == 20          # iş ilanı: düşük niyet kanıtı
    unknown = [k for k, v in d.items() if v["score"] is None]
    assert set(unknown) - {"teslim_edilebilirlik"} == {"rekabet", "marj", "tekrar_satilabilirlik", "mrr", "pazar_buyuklugu", "sermaye_ve_zarar"} and all("kanıt yok" in d[k]["reason"] for k in unknown)
    assert a["known_dimensions"] == 7 and a["total_dimensions"] == 13 and "KARAR YOK" in a["verdict"] and a["hard_gates"]["teslim_edilebilirlik_kanitli"] is False
    assert d["teslim_edilebilirlik"]["score"] == 0
    part = scoring.assess(rec, {"skills": ["ecommerce", "devops"]}, my, now_ms=now, signal_item=None, proven={"ecommerce": ["DPRF-1"]})
    assert part["dimensions"]["teslim_edilebilirlik"]["score"] == 50 and part["hard_gates"]["teslim_edilebilirlik_kanitli"] is False   # kısmi kanıt kapıyı açmaz
    full = scoring.assess(rec, {"skills": ["ecommerce"]}, my, now_ms=now, signal_item=None, proven={"ecommerce": ["DPRF-1"]})
    assert full["hard_gates"]["teslim_edilebilirlik_kanitli"] is True and "KARAR YOK" in full["verdict"]                                 # uyum denetimi hâlâ yok
    bare = scoring.assess(rec, {}, my, now_ms=now, signal_item=None)["dimensions"]
    assert bare["butce"]["score"] is None and bare["aciliyet"]["score"] is None and bare["stratejik_sinerji"]["score"] is None


def _seed(env, n=3):
    env.conn.execute("INSERT INTO organizations (org_id, legal_name, created_ms) VALUES ('ORG-1','x',1)")
    for i, facts in enumerate([{"skills": ["ecommerce", "marketing"], "budget_mentioned": "$5k", "remote": True, "posted_unix": 1},
                               {"skills": ["devops"], "remote": True, "posted_unix": 1}, {"skills": ["marketing"], "remote": False, "posted_unix": 1}][:n]):
        rec = {"demand_status": "HYPOTHESIS", "status": "CANDIDATE", "compliance_status": "NOT_CHECKED", "delivery_capability_refs": []}
        env.conn.execute("INSERT INTO opportunities VALUES (?,?,?,?,?,?,?,?,?,?)", (f"OPP-{i}", 1, json.dumps(rec), "ORG-1", f"k{i}", None, None, None, 1, 1))
        env.conn.execute("INSERT INTO signal_facts VALUES (?,?,?,?)", (f"OPP-{i}", "p", json.dumps(facts), 1))


def test_score_all_and_demand_map(env):
    _seed(env)
    out = scoring.score_all(env.conn, env.clock, PROFILE)
    assert out["scored"] == 3 and env.conn.execute("SELECT COUNT(*) FROM opportunity_scores").fetchone()[0] == 3
    dm = {d["skill"]: d for d in scoring.demand_map(env.conn, PROFILE)}
    assert dm["marketing"]["demand"] == 2 and dm["marketing"]["profile_evidence"] == 1 and dm["devops"]["profile_evidence"] == 0
    assert "kanıt YOK" in dm["devops"]["fit"] and [d["skill"] for d in scoring.demand_map(env.conn, PROFILE)][-1] == "devops"   # kanıtsız alan sona


EXP = {"hypothesis": "h", "segment": "s", "offer": "o", "channel": "c", "budget_chf": 20, "max_days": 14, "metric": "yanıt sayısı",
       "go_criterion": "en az 2 nitelikli yanıt", "stop_criterion": "14 günde 0 yanıt", "loss_limit_chf": 20, "evidence_to_collect": ["yanıt kayıtları"]}


def test_experiment_criteria_are_fixed_bounded_and_need_measurement(env):
    for bad, code in (({**EXP, "go_criterion": ""}, "incomplete"), ({**EXP, "budget_chf": 301}, "over_cap"), ({**EXP, "max_days": 400}, "unbounded")):
        with pytest.raises(scoring.ScoringError) as e:
            scoring.create_experiment(env.conn, env.clock, bad)
        assert e.value.code == code
    eid = scoring.create_experiment(env.conn, env.clock, EXP)
    with pytest.raises(scoring.ScoringError):
        scoring.close_experiment(env.conn, env.clock, eid, outcome="DONE", result={"measured": {"yanit": 3}})   # başlamamış deney kapanmaz
    scoring.start_experiment(env.conn, env.clock, eid)
    moved = {**EXP, "go_criterion": "en az 1 yanıt"}                                           # hedef direğini oynatma girişimi
    env.conn.execute("UPDATE experiments SET record_json=? WHERE experiment_id=?", (json.dumps(moved), eid))
    with pytest.raises(scoring.ScoringError) as e:
        scoring.close_experiment(env.conn, env.clock, eid, outcome="DONE", result={"measured": {"yanit": 1}})
    assert e.value.code == "criteria_changed"
    env.conn.execute("UPDATE experiments SET record_json=? WHERE experiment_id=?", (json.dumps(EXP), eid))
    with pytest.raises(scoring.ScoringError) as e:
        scoring.close_experiment(env.conn, env.clock, eid, outcome="DONE", result={})
    assert e.value.code == "no_measurement"
    scoring.close_experiment(env.conn, env.clock, eid, outcome="INSUFFICIENT_EVIDENCE", result={"note": "örneklem küçük"})
    assert env.conn.execute("SELECT status FROM experiments WHERE experiment_id=?", (eid,)).fetchone()[0] == "INSUFFICIENT_EVIDENCE"


def test_tenders_get_no_keyword_based_fit_and_expired_ones_are_inactive():
    rec = {"demand_status": "INTENT_EVIDENCED", "status": "CANDIDATE", "compliance_status": "NOT_CHECKED", "delivery_capability_refs": []}
    a = scoring.assess(rec, {"terms": ["tender"], "skills": ["automation"], "budget_mentioned": "GBP 20,000"}, {"automation": ["MEM-4"]}, now_ms=1, signal_item="CNT-1",
                       proven={"automation": ["DPRF-1"]}, active=False)
    d = a["dimensions"]
    assert d["talep_ve_odeme_niyeti"]["score"] == 70 and d["teslim_edilebilirlik"]["score"] is None and d["stratejik_sinerji"]["score"] is None
    assert a["hard_gates"] == {"aktif": False, "uyum_denetimi": False, "teslim_edilebilirlik_kanitli": False, "hizmet_talebi": True}


def test_revalidate_discards_signals_the_tightened_parser_rejects(env):
    from kernel import content
    body = json.dumps({"releases": [
        {"ocid": "ok-1", "date": "2026-11-05", "buyer": {"name": "B"}, "tender": {"title": "Finance system", "classification": {"id": "72263000"}}},
        {"ocid": "eski-2", "date": "2026-11-05", "buyer": {"name": "B"}, "tender": {"title": "Landscaping", "classification": {"id": "77000000"}}}]})
    item = content.put(env.conn, env.clock, env.keys, body, data_class="PUBLIC", domain="VENTURES", project_id=None, origin="FETCH", trusted=False, source_ref="SRC-X:h/p")
    env.conn.execute("INSERT INTO organizations (org_id, legal_name, created_ms) VALUES ('ORG-1','x',1)")
    for i, ext in enumerate(["ocds:ok-1", "ocds:eski-2"]):
        rec = {"status": "CANDIDATE", "demand_status": "INTENT_EVIDENCED"}
        env.conn.execute("INSERT INTO opportunities VALUES (?,?,?,?,?,?,?,?,?,?)", (f"OPP-{i}", 1, json.dumps(rec), "ORG-1", f"k{i}", None, None, None, 1, 1))
        env.conn.execute("INSERT INTO signals (signal_id, source_id, external_id, opp_id, item_id, seen_ms) VALUES (?,?,?,?,?,1)", (f"SIG-{i}", "SRC-X", ext, f"OPP-{i}", item))
        env.conn.execute("INSERT INTO signal_facts VALUES (?,?,?,1)", (f"OPP-{i}", "ocds_tender", "{}"))
    assert scoring.revalidate_signals(env.conn, env.clock, env.keys, "ocds_tender") == {"checked": 2, "kept": 1, "closed": 1}
    st = {r[0]: json.loads(r[1])["status"] for r in env.conn.execute("SELECT opp_id, record_json FROM opportunities")}
    assert st == {"OPP-0": "CANDIDATE", "OPP-1": "DISCARDED"} and env.conn.execute("SELECT COUNT(*) FROM signals").fetchone()[0] == 2   # kayıt silinmez


def test_budget_dimension_separates_tender_value_salary_and_service_rate():
    my = scoring.profile_skills(PROFILE)
    now = 1794300000000
    hyp = {"demand_status": "HYPOTHESIS", "status": "CANDIDATE", "compliance_status": "NOT_CHECKED", "delivery_capability_refs": []}
    off = {**hyp, "demand_status": "INTENT_EVIDENCED"}
    tender = scoring.assess(off, {"terms": ["tender"], "budget_mentioned": "GBP 20,000", "value": 20000}, my, now_ms=now, signal_item="CNT-1")["dimensions"]["butce"]
    salary = scoring.assess(hyp, {"budget_mentioned": "$120k"}, my, now_ms=now, signal_item="CNT-2")["dimensions"]["butce"]
    rate = scoring.assess(hyp, {"budget_mentioned": "$90-110/hr"}, my, now_ms=now, signal_item="CNT-3")["dimensions"]["butce"]
    assert tender["score"] == 70 and "resmî alım" in tender["reason"] and salary["score"] == 20 and "hizmet satın alma bütçesi değildir" in salary["reason"]
    assert rate["score"] == 60
    assert scoring.assess(hyp, {"budget_mentioned": None, "value": 5000}, my, now_ms=now, signal_item=None)["dimensions"]["butce"]["score"] is None   # resmî değilse değer bütçe sayılmaz



def test_evidence_kinds_are_separated_and_never_reach_purchase_level_from_an_ad(env):
    """MBS-007 §5: iş ilanı, serbest talep ve resmî alım çağrısı ayrı kanıt türüdür; hiçbir ilan 'gerçekleşmiş satın alma' düzeyine çıkmaz."""
    my = scoring.profile_skills(PROFILE)
    hyp = {"demand_status": "HYPOTHESIS", "status": "CANDIDATE", "compliance_status": "NOT_CHECKED", "delivery_capability_refs": []}
    off = {**hyp, "demand_status": "INTENT_EVIDENCED"}
    k = lambda rec, facts: scoring.assess(rec, facts, my, now_ms=1, signal_item=None)["kanit"]
    assert k(off, {"terms": ["tender"], "value": 20000, "budget_mentioned": "GBP 20,000"}) == {"tur": "kamu_alim_cagrisi", "duzey": "odeme_niyeti", "neden": k(off, {})["neden"]}
    assert k({**hyp, "problem_hypothesis": "Senior engineer, full-time, salary $120k"}, {"budget_mentioned": "$120k"})["tur"] == "is_ilani"
    assert k({**hyp, "problem_hypothesis": "Freelance Shopify fix"}, {"budget_mentioned": "$90-110/hr"}) == {"tur": "serbest_is_talebi", "duzey": "odeme_niyeti",
                                                                                                           "neden": "serbest çalışan / proje talebi ve ücret anılıyor: ödeme niyeti"}
    assert k({**hyp, "problem_hypothesis": "Freelance Shopify fix"}, {})["duzey"] is None
    assert k({**hyp, "problem_hypothesis": "We are hiring"}, {})["tur"] == "belirsiz_ilan"
    _seed(env)
    scoring.score_all(env.conn, env.clock, PROFILE)
    mix = scoring.evidence_mix(env.conn)
    assert sum(mix["tur"].values()) == 3 and "gerceklesmis_satin_alma" in mix["eksik_duzeyler"] and "kendi_tahsilatimiz" in mix["eksik_duzeyler"]
