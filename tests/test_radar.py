"""Pazar radarı (ADR-104): kod çeker, ayrıştırır ve sayar; kaynak kaydı ve izin yoksa kapalıdır; sayı uydurulmaz."""
import json

from domains.ventures import radar
from kernel import content
from kernel import contracts as C

RAW = json.dumps({"data": {"total": 3, "items": [
    {"name": "leads-finder", "username": "code_crafter", "title": "Leads Finder", "categories": ["LEAD_GENERATION"],
     "stats": {"totalUsers": 50172, "totalUsers30Days": 1829, "actorReviewCount": 540, "actorReviewRating": 3.44},
     "currentPricingInfo": {"pricingModel": "PRICE_PER_DATASET_ITEM", "pricePerUnitUsd": 0.0015, "unitName": "result"}},
    {"name": "free-tool", "username": "x", "title": "Free Tool", "stats": {"totalUsers": 10, "totalUsers30Days": True}, "currentPricingInfo": None},
    {"title": "kimliği olmayan öğe"}, "çöp"]}})


def test_source_and_permission_records_are_valid_and_restrictive():
    src = C.load_yaml(C.ROOT / "ops/radar/SRC-APIFY-STORE.yaml")
    C.validate("source", src)
    assert src["allowed_hosts"] == ["api.apify.com"] and src["redistribution_allowed"] is False and src["rate_limit_per_minute"] == 2 and "13.11.2026" in src["usage_terms_ref"]
    perm = C.load_yaml(C.ROOT / "ops/radar/PERM-VENTURES-FETCH-APIFY.yaml")
    C.validate("permission", perm)
    assert perm["resource"]["provider"] == "SRC-APIFY-STORE" and perm["actions_allowed"] == ["fetch"] and perm["data"]["maximum_sensitivity"] == "PUBLIC"


def test_parser_keeps_only_reported_numbers():
    a, b = radar.parse_apify(RAW)
    assert a["record_id"] == "apify:code_crafter/leads-finder" and (a["buyers"], a["buyers_30d"], a["reviews"]) == (50172, 1829, 540) and a["pricing"].startswith("PRICE_PER_DATASET_ITEM: 0.0015 USD/result")
    assert (b["buyers"], b["buyers_30d"], b["rating"], b["pricing"]) == (10, None, None, "FREE")       # eksik ya da bozuk sayı uydurulmaz
    assert radar.parse_apify("bozuk") == [] and radar.parse_apify("{}") == []


def test_plan_respects_rate_limit_and_scan_is_off_without_source_and_permission(env):
    p = radar.plan()
    fetches = [o for o in p if o["op"] == "fetch"]
    assert len(fetches) == len(radar.QUERIES) and all(o["source_id"] == radar.APIFY and o["url"].startswith("https://api.apify.com/v2/store?limit=250") for o in fetches)
    assert all(p[i + 1]["op"] == "compute" and p[i + 1]["step_ms"] >= 30000 for i, o in enumerate(p) if o["op"] == "fetch")      # dakikada en çok iki istek
    assert radar.enabled(env.conn) is False and radar.evidence_lines(env.conn) == []


def test_ingest_writes_records_per_query_and_evidence_states_source_and_limits(env):
    item = content.put(env.conn, env.clock, env.keys, RAW, data_class="PUBLIC", domain="VENTURES", project_id="VEN-KESIF", origin="FETCH", trusted=False, source_ref="test")
    from kernel import rhythm
    env.pulse.create_task(rhythm._core_task("TASK-RADAR-APIFY-20261113", "radar", "GOAL-CORE-DEMO", [{"op": "compute", "steps": 1, "step_ms": 10}]), agent_id="sample_agent", actor="user")
    cols = [x[1] for x in env.conn.execute("PRAGMA table_info(fetch_log)")]
    vals = {"fetch_id": "FCH-1", "task_id": "TASK-RADAR-APIFY-20261113", "agent_id": "sample_agent", "project_id": "PRJ-DEMO", "logical_key": "q1", "source_id": radar.APIFY, "state": "DONE",
            "item_id": item, "cost_rappen": 0, "created_ms": 1}
    env.conn.execute(f"INSERT INTO fetch_log ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
    env.conn.commit()
    assert radar.ingest(env.conn, env.clock, env.keys, "TASK-RADAR-APIFY-20261113") == 2 and radar.ingest(env.conn, env.clock, env.keys, "TASK-RADAR-APIFY-20261113") == 2
    assert env.conn.execute("SELECT COUNT(*), MIN(query) FROM market_records").fetchone()[:2] == (2, "lead generation")       # yinelenen tarama kaydı çoğaltmaz
    (line,) = radar.evidence_lines(env.conn)
    assert "sorgu: lead generation" in line and "2 araç" in line and "ücretli fiyat modeli olan 1/2" in line and "Leads Finder (1829 kullanıcı/30 gün" in line
    assert "platformun beyanı" in line and "tek kaynak" in line
