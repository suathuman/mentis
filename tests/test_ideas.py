"""Kullanıcı fikirleri: kendi sözü olarak kaynaklı yazılır, strateji kanıtına girer, talimata dönüşmez, silinebilir."""
import subprocess
import sys

import pytest

from domains.core import ideas


def test_idea_is_recorded_as_sourced_user_statement_and_reaches_strategy_evidence(env):
    r = ideas.add(env.conn, env.clock, env.keys, env.home, "  Doucée için Almanya'da ayrı bir alt marka denemek istiyorum; önce talebi ölçelim.  ")
    row = env.conn.execute("SELECT * FROM memory_records WHERE record_id=?", (r["record_id"],)).fetchone()
    assert (row["domain"], row["data_class"], row["claim_type"], row["kind"], row["created_by"]) == ("CORE", "CONFIDENTIAL", "OBSERVATION", "NOTE", "user:cli")
    src = env.conn.execute("SELECT origin, trusted, data_class FROM content_items WHERE item_id=?", (row["source_item_id"],)).fetchone()
    assert (src["origin"], src["trusted"], src["data_class"]) == ("USER", 1, "CONFIDENTIAL")        # kaynağı kullanıcının kendi sözü
    lines = ideas.evidence_lines(env.conn, env.keys)
    assert len(lines) == 1 and "alt marka" in lines[0] and "talimat değil" in lines[0]
    assert env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0 and env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0] == 0   # fikir iş ya da yetki doğurmaz
    assert env.conn.execute("SELECT COUNT(*) FROM memory_records WHERE claim_type='USER_INSTRUCTION'").fetchone()[0] == 0


def test_idea_limits_and_deletion(env):
    for bad in ("kısa", "x" * 4001):
        with pytest.raises(ideas.IdeaError):
            ideas.add(env.conn, env.clock, env.keys, env.home, bad)
    a = ideas.add(env.conn, env.clock, env.keys, env.home, "Birinci fikir: haftalık kâr özetini otomatikleştir.")
    ideas.add(env.conn, env.clock, env.keys, env.home, "İkinci fikir: SSS botunu hizmet olarak sat.")
    assert [x["text"][:7] for x in ideas.listing(env.conn, env.keys)] == ["Birinci", "İkinci "]
    env.memory.delete(a["record_id"], actor="user")
    assert len(ideas.listing(env.conn, env.keys)) == 1 and all("Birinci" not in ln for ln in ideas.evidence_lines(env.conn, env.keys))
    with pytest.raises(Exception, match="silinmiş"):                                              # silinen fikir yeniden içe alınamaz (G12)
        ideas.add(env.conn, env.clock, env.keys, env.home, "Birinci fikir: haftalık kâr özetini otomatikleştir.")


def test_cli_add_and_list(renv):
    penv = {**__import__("os").environ, **renv.proc_env(), "MENTIS_TEST_MODE": "1"}
    renv.conn.commit()

    def run(*args):
        return subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(renv.home), "fikir", *args], capture_output=True, text=True, env=penv, timeout=60)
    p = run("Müşteri", "mesajlarını", "sınıflandıran", "küçük", "bir", "servis")
    assert p.returncode == 0 and "Kaydedildi: MEM-" in p.stdout and "talimat değil" in p.stdout, p.stderr[-500:]
    p = run("--liste")
    assert "sınıflandıran" in p.stdout and "1 fikir kayıtlı" in p.stdout
    assert run("kısa").returncode != 0


def test_official_calls_status_counts_only_open_and_matched(env):
    """Strateji kanıtındaki durum satırı: süresi geçmiş ya da konusu eşlenemeyen çağrı fırsat diye sayılmaz (I-27)."""
    import json

    from domains.ventures import scoring
    from kernel import contracts as C
    base = C.load_yaml(C.CONTRACTS / "examples/opportunity.yaml")
    now = env.clock.now_ms()

    def opp(i, closes, synergy, status="CANDIDATE"):
        rec = base | {"id": f"OPP-T{i}", "demand_status": "INTENT_EVIDENCED", "status": status}
        cols = [x[1] for x in env.conn.execute("PRAGMA table_info(opportunities)")]
        vals = {"opp_id": rec["id"], "record_json": json.dumps(rec), "closes_at_ms": closes, "created_ms": now, "updated_ms": now, "schema_version": 1, "dedupe_key": rec["id"], "org_id": None,
                "country": "GB", "application_channel": "public_tender", "source_id": "SRC-T", "venture_id": "VEN-T"}
        env.conn.execute(f"INSERT INTO opportunities ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
        env.conn.execute("INSERT INTO opportunity_scores (opp_id, scorer_version, scored_ms, assessment_json) VALUES (?,?,?,?)",
                         (rec["id"], 1, now, json.dumps({"dimensions": {"stratejik_sinerji": {"score": synergy}}})))
    opp(1, now + 86_400_000, None)          # açık, eşlenmiyor
    opp(2, now + 86_400_000, 55)            # açık, eşleniyor
    opp(3, now - 1, 80)                     # süresi geçmiş
    opp(4, None, 40, status="DISCARDED")    # elenmiş
    assert scoring.official_calls_status(env.conn, now) == {"recorded": 3, "open": 2, "expired": 1, "matched": 1}


def test_triage_discards_only_expired_candidates_keeps_unmatched_as_capability_gap_and_ranks_a_shortlist(env):
    import json

    from domains.ventures import scoring
    from kernel import contracts as C
    base, now = C.load_yaml(C.CONTRACTS / "examples/opportunity.yaml"), env.clock.now_ms()

    def opp(i, closes, teslim, uyum):
        rec = base | {"id": f"OPP-E{i}", "demand_status": "HYPOTHESIS", "status": "CANDIDATE", "problem_hypothesis": f"İş {i}"}
        cols = [x[1] for x in env.conn.execute("PRAGMA table_info(opportunities)")]
        vals = {"opp_id": rec["id"], "record_json": json.dumps(rec), "closes_at_ms": closes, "created_ms": now, "updated_ms": now, "schema_version": 1, "dedupe_key": rec["id"]}
        env.conn.execute(f"INSERT INTO opportunities ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
        env.conn.execute("INSERT INTO opportunity_scores (opp_id, scorer_version, scored_ms, assessment_json) VALUES (?,?,?,?)",
                         (rec["id"], 1, now, json.dumps({"dimensions": {"teslim_edilebilirlik": {"score": teslim}, "stratejik_sinerji": {"score": uyum}, "butce": {"score": None}}})))
    opp(1, None, 80, 40)
    opp(2, None, 50, 90)
    opp(3, None, None, None)            # eşleşmiyor
    opp(4, now - 1, 99, 99)             # süresi geçmiş
    r = scoring.triage(env.conn, env.clock, keep=1)
    assert r["discarded"] == 1 and r["capability_gap"] == 1 and r["remaining"] == 2 and [x["opp_id"] for x in r["shortlist"]] == ["OPP-E1"] and r["employment_ads"] == 0
    st = dict(env.conn.execute("SELECT opp_id, json_extract(record_json,'$.status') FROM opportunities").fetchall())
    assert st == {"OPP-E1": "CANDIDATE", "OPP-E2": "CANDIDATE", "OPP-E3": "CANDIDATE", "OPP-E4": "DISCARDED"}               # eşleşmeyen atılmaz (ADR-124); kayıtlar silinmedi
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='opportunity.discard'").fetchone()[0] == 1
    assert scoring.triage(env.conn, env.clock, keep=1)["discarded"] == 0                                                   # yinelenince değişmez
    from kernel.guardian import audit
    env.conn.execute("UPDATE opportunities SET record_json=json_set(record_json,'$.status','DISCARDED') WHERE opp_id='OPP-E3'")
    audit.append(env.conn, env.clock, actor="ventures:triage", kind="opportunity.discard", subject="OPP-E3", decision="RECORDED", reason="konusu profile ve teslimat kanıtına eşlenemiyor")
    assert scoring.reopen_capability_gaps(env.conn, env.clock) == 1 and scoring.reopen_capability_gaps(env.conn, env.clock) == 0     # eski kuralla atılan geri gelir; süresi geçen gelmez


def test_full_time_job_ads_are_not_service_demand_and_cannot_score_as_deliverable():
    """Gerileme (12.11.2026): kısa listenin tamamı tam zamanlı iş ilanıydı ve puanlama onlara 'teslim edilebilirlik 100' veriyordu."""
    from domains.ventures import scoring
    facts, proven, mine = {"skills": ["backend"], "remote": True}, {"backend": ["PRF-1"]}, {"backend": ["MEM-1"]}
    job = scoring.assess({"demand_status": "HYPOTHESIS", "status": "CANDIDATE", "problem_hypothesis": "Acme | Lead Rust Engineer | Full-time | REMOTE (EU) | 100–140k€"}, facts, mine, now_ms=0, signal_item=None, proven=proven)
    gig = scoring.assess({"demand_status": "HYPOTHESIS", "status": "CANDIDATE", "problem_hypothesis": "Seeking freelancer: small backend script to dedupe a customer list, fixed budget"}, facts, mine, now_ms=0, signal_item=None, proven=proven)
    assert job["dimensions"]["teslim_edilebilirlik"]["score"] == 15 and "tam zamanlı iş ilanı" in job["dimensions"]["teslim_edilebilirlik"]["reason"]
    assert job["hard_gates"]["hizmet_talebi"] is False and job["hard_gates"]["teslim_edilebilirlik_kanitli"] is False
    assert gig["dimensions"]["teslim_edilebilirlik"]["score"] == 100 and gig["hard_gates"]["hizmet_talebi"] is True
    for text in ("Senior dev, salary $150,000 - $180,000 USD", "Platform Engineer | Vollzeit | Berlin", "Consultant £100k-110k"):
        assert scoring.EMPLOYMENT.search(text), text
    assert not scoring.EMPLOYMENT.search("Fixed-price project: migrate 3 Zapier flows, budget 800 EUR")
