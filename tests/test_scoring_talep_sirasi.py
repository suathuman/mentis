"""MBS-013 (20.11): fırsat sıralaması önce talebe bakar; iş ilanı (istihdam) hizmet talebi değildir ve en alta düşer."""
from domains.ventures import scoring as S


def _a(rec, facts, my):
    return S.assess(rec, facts, my, now_ms=1_800_000_000_000, signal_item=None)


def test_official_purchase_call_outranks_skill_matching_job_ad():
    my = {"python": ["K1"], "data": ["K2"]}
    ilan = _a({"demand_status": "HYPOTHESIS", "problem_hypothesis": "Full-time Python developer, salary", "status": "CANDIDATE"},
              {"skills": ["python", "data"], "remote": True}, my)
    ihale = _a({"demand_status": "PUBLISHED", "problem_hypothesis": "Supply of data reconciliation services", "status": "CANDIDATE"},
               {"skills": [], "terms": ["tender"], "budget_mentioned": True}, my)
    assert sorted([("ilan", ilan["sort_key"]), ("ihale", ihale["sort_key"])], key=lambda x: x[1], reverse=True)[0][0] == "ihale"
    assert ilan["sort_key"][0] == 0 and ihale["sort_key"][0] == 1
