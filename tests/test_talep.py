"""Toplu talep (ADR-128): kanıt düzeyleri karışmaz; kategori başına FARKLI alıcı sayılır; pilot mevcut izin kapsamında kalır."""
import json
import urllib.parse
from datetime import date

from domains.ventures import demand
from kernel import contracts as C


def _rel(ocid, buyer, cpv, award=None, tender_value=None):
    r = {"ocid": ocid, "date": "2026-11-10T10:00:00Z", "buyer": {"name": buyer},
         "tender": {"title": "t", "classification": {"scheme": "CPV", "id": cpv, "description": f"desc {cpv}"}, **({"value": {"amount": tender_value, "currency": "GBP"}} if tender_value else {})}}
    if award is not None:
        r["awards"] = [{"value": {"amount": award, "currency": "GBP"}}]
    return r


def test_levels_are_kept_apart_and_buyers_are_counted_per_category():
    awards = json.dumps({"releases": [_rel("o1", "A", "72000000", award=100), _rel("o2", "B", "72200000", award=300), _rel("o3", "A", "72100000", award=200)]})
    tenders = json.dumps({"releases": [_rel("o4", "C", "72000000", tender_value=50), _rel("o5", "D", "79000000"), {"ocid": "x", "tender": {}}]})
    ra, na = demand.parse(awards, "award")
    rt, nt = demand.parse(tenders, "tender")
    assert {r["level"] for r in ra} == {"kazanilmis_sozlesme"} and [r["level"] for r in rt] == ["ayrilmis_butce", "ihale_duyurusu"]     # kategorisiz kayıt atılır
    assert na == 3 and nt == 3
    agg = demand.aggregate(ra + rt)
    top = agg[0]
    assert top["cpv2"] == "72" and top["alici"] == 3 and top["kayit"] == 4                                  # A iki kez ama tek alıcı
    assert top["duzeyler"] == {"kazanılmış sözleşme": 3, "ayrılmış bütçe": 1} and top["sozlesme_toplam_gbp"] == 650
    assert list(demand.LEVELS)[:2] == ["gerceklesmis_odeme", "kazanilmis_sozlesme"] and demand.LEVELS[-1] == "is_ilani"


def test_pilot_stays_inside_the_existing_permission():
    plan = demand.pilot_plan(date(2026, 11, 14), 12)
    fetches = [o for o in plan if o["op"] == "fetch"]
    src = C.load_yaml(C.ROOT / "ops/kesif/SRC-UK-CF.yaml")
    perm = C.load_yaml(C.ROOT / "ops/kesif/PERM-VENTURES-FETCH-UK-CF.yaml")
    assert len(fetches) <= perm["limits"]["calls_per_day"] - 10                                           # günlük keşfe yer kalır
    for o in fetches:
        u = urllib.parse.urlparse(o["url"])
        assert o["source_id"] == "SRC-UK-CF" and u.hostname in src["allowed_hosts"] and any(u.path.startswith(p) for p in src["path_prefixes"])
        assert int(urllib.parse.parse_qs(u.query)["limit"][0]) <= 100
    assert not any(o["op"] in ("model", "action", "deliver") for o in plan)                               # model yok, eylem yok
    gaps = [o for o in plan if o["op"] == "compute" and o.get("step_ms") == 16000]
    assert len(gaps) == len(fetches)                                                                       # dakikada 4 isteğin altında


def test_weekly_metrics_run_on_an_empty_system(env):
    from domains.evolution import weekly
    m = weekly.metrics(env.conn, env.keys, env.clock.now_ms())
    assert m["problem_karti"] == 0 and m["tam_nitelikli_kart"] == 0 and set(m["kalite_boyutlari"]) >= {"cok_alici", "odeme_kaniti_guclu", "tekrarlayan"}
    assert "gerçek kullanım faydası değildir" in m["not"]


def test_framework_ceilings_duplicates_and_accessibility():
    def aw(ocid, buyer, val, details, sup="S1", scale="sme"):
        r = _rel(ocid, buyer, "72000000", award=val)
        r["tender"]["procurementMethodDetails"] = details
        r["awards"][0]["suppliers"] = [{"name": sup}]
        r["parties"] = [{"name": sup, "roles": ["supplier"], "details": {"scale": scale}}]
        return r
    text = json.dumps({"releases": [aw("o1", "A", 50_000, "Call-off from a framework agreement"), aw("o1", "A", 50_000, "Call-off from a framework agreement"),
                                    aw("o2", "B", 9_000_000_000, "Framework agreement", sup="BIG", scale="large"), aw("o3", "C", 200_000, "", sup="S2", scale="large")]})
    rows, _ = demand.parse(text, "award")
    seen, uniq = set(), []
    for r in rows:                                                    # collect() ile aynı tekilleştirme anahtarı
        k = (r["ocid"], r["level"], tuple(sorted(r["suppliers"])))
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    g = demand.aggregate(uniq)[0]
    assert g["kayit"] == 3 and g["cerceve_tavan_haric"] == 1 and g["sozlesme_toplam_gbp"] == 250_000      # 9 milyarlık tavan toplama girmedi
    assert g["kucuk_sozlesme"] == 1 and g["kobi_kazanan_pct"] == 33 and g["tedarikci"] == 3
    assert [r["kind"] for r in uniq] == ["call_off", "cerceve_tavan", "dogrudan"]
