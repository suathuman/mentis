"""v21 (ADR-149): MENTIS kendi ihtiyacından aracı KENDİSİ seçer, kullanır, doğrular, hafızaya yazar ve sonuçtan yeni karar/iş üretir.

Claude Code yalnız MEKANİZMAYI yazdı: çalışma anında türetilen araç kataloğu (manifest + etkin izin + onaylı kaynak), modelin katı JSON seçimi,
seçimin kodla denetimi, geçitten yürütme. Hangi iddia için hangi aracın kullanılacağı kodda tablo olarak YOKTUR; seçimi model verir.
Sınır: sahte saat, sahte model, sahte ağ taşıyıcısı; canlı değer kanıtı değildir.
"""
import datetime
from types import SimpleNamespace

from domains.core import autonomy
from kernel import rhythm
from tests.test_otonomi import DAY, _ticari_setup, typed

UKCF = "www.contractsfinder.service.gov.uk"


def _ventures_fetch_source(env, host=UKCF, sid="SRC-UK-CF", prefixes=("/Notice/",), goal="GOAL-VENTURES-KESIF"):
    env.control("source.register", {"record": env.source(host, sid, scheme="https", path_prefixes=list(prefixes),
                                                         owner_scope={"domain": "VENTURES", "project_id": None})})
    env.grant(f"PERM-FETCH-{sid[4:]}", subject={"domain": "VENTURES", "roles": ["sample_agent"], "goal_ids": [goal]},
              resource={"provider": sid, "account_ref": "public", "resource_types": ["web_source"], "targets": ["web:*"]}, actions_allowed=["fetch"])


def _start(env, t):
    rec = env.pulse.create_task(t, agent_id="sample_agent", actor="rhythm:RTM-OTONOMI-TICARI")
    tid = rec["task_id"]
    env.pulse.transition(tid, "PLANNED", actor="orchestrator", system=True)
    env.pulse.transition(tid, "READY", actor="orchestrator", system=True)
    tok = env.pulse.acquire_lease(tid, "w1")
    env.pulse.transition(tid, "RUNNING", actor="worker:w1", worker_id="w1", token=tok)
    return tid, tok


def _no_net(monkeypatch, body=b"Notice. Awarded to X Ltd on 1 October 2026, contract value 20,000. End."):
    from kernel.gateways.fetch import FetchGateway
    seen = []
    monkeypatch.setattr(FetchGateway, "_check_address", staticmethod(lambda host: None))
    monkeypatch.setattr(FetchGateway, "_http_get", lambda self, scheme, host, path, query: seen.append((host, path, query)) or (200, {}, body))
    return seen


# ---------------------------------------------------------------- B1
def test_b1_rhythm_task_with_a_free_source_fetch_op_gets_the_fetch_effect_and_the_gateway_reads(env, monkeypatch):
    """Canlı kusur: ritmin ticari görevi yalnız 'run_actor' istiyordu; imzalı ücretsiz kaynağın fetch adımı Fetch Gateway'de no_effect ile düşerdi."""
    seen = _no_net(monkeypatch)
    _ventures_fetch_source(env)
    w, did, tid0, q, plan = _ticari_setup(env)
    u = f"https://{UKCF}/Notice/abc"
    rep = typed().replace("https://alfa-qa.example/customers", u).replace('"tur": "musteri_odeme_davranisi"', '"tur": "gerceklesmis_sozlesme"')
    autonomy.apply_ticari(env.conn, env.clock, did, rep, task_state="COMPLETED")
    env.clock.advance(DAY)
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)
    [t] = rhythm.gen_otonomi_ticari({"goal_id": "GOAL-VENTURES-KESIF", "rhythm_id": "RTM-OTONOMI-TICARI"}, datetime.date(2026, 11, 20), core)
    fops = [o for o in t["inputs"]["plan"] if o["op"] == "fetch"]
    assert fops and "fetch" in t["requested_effects"] and "run_actor" not in t["requested_effects"]   # yalnız planın istediği etki
    tid, tok = _start(env, t)
    r = env.fetch.get(task_id=tid, worker_id="w1", token=tok, logical_key=fops[0]["key"], source_id=fops[0]["source_id"], url=fops[0]["url"])
    assert r["state"] == "DONE", r
    assert seen == [(UKCF, "/Notice/abc", "")]


def test_b1_plan_effects_are_exactly_what_the_plan_uses():
    assert rhythm.plan_effects([{"op": "compute"}, {"op": "model"}]) == set()
    assert rhythm.plan_effects([{"op": "fetch"}, {"op": "action", "tool": "apify.run_actor"}]) == {"fetch", "run_actor"}
    assert rhythm.plan_effects([{"op": "action", "tool": "api.read_query"}, {"op": "action", "tool": "fs.write_project_file"}]) == {"read_query"}


# ---------------------------------------------------------------- B3
def test_b3_claim_without_a_link_is_a_distinct_no_tool_signal_even_when_apify_is_ready():
    from domains.core import router
    c = {"id": "X", "var": True, "tur": "gerceklesmis_sozlesme", "iddia": "kamu ihalesi verildi"}
    assert router.route(c, memory={}, sources={}, apify_ok=True)["yol"] == "arac_yok"
    assert router.route(dict(c, kaynak="https://a.example/p"), memory={}, sources={}, apify_ok=True)["yol"] == "apify"


def test_b3_tool_needs_count_each_claim_once_and_keep_apify_routes_silent_unless_unreachable():
    from domains.core import capability_discovery as D
    now = 1_795_100_000_000
    c1 = {"id": "c1", "tur": "rakip_hizmet_fiyati", "kaynak": "https://www.trustpilot.com/review/x", "var": True}
    c2 = {"id": "c2", "tur": "gerceklesmis_sozlesme", "var": True}
    c3 = {"id": "c3", "tur": "musteri_odeme_davranisi", "kaynak": "https://b.example/c", "var": True}
    old = {"id": "W1", "at_ms": now - 10, "iddialar": [c1, c2], "yonlendirme": {"c1": {"yol": "model_okuma"}, "c2": {"yol": "arac_yok"}}}
    follow = {"id": "W2", "at_ms": now, "iddialar": [c1, c3], "yonlendirme": {"c1": {"yol": "model_okuma"}, "c3": {"yol": "apify"}}}   # c1 kopyalandı
    sig = D.tool_needs([old, follow], now)
    assert sorted((s["cid"], s["sinyal"]) for s in sig) == [("c1", "model_okuma"), ("c2", "arac_yok")]
    assert next(s for s in sig if s["cid"] == "c1")["wid"] == "W2"                       # en yeni kalem kazanır, ikinci kez sayılmaz
    unreachable = dict(follow, yonlendirme={"c3": {"yol": "apify", "ulasilamadi": True}})
    assert [(s["cid"], s["sinyal"]) for s in D.tool_needs([unreachable], now)] == [("c3", "kaynak_ulasilamadi")]
    got = {n["terim"]: n for n in D.needs([old, follow], now)}
    assert got["pricing"]["sayi"] == 1 and got["trustpilot"]["sayi"] == 1                # aynı iddia iki kalemde: bir kez


# ---------------------------------------------------------------- 3: katalog + MENTIS'in seçimi
import json  # noqa: E402
from pathlib import Path  # noqa: E402

import pytest  # noqa: E402

from domains.core import tool_choice as T  # noqa: E402
from kernel import contracts as C  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GOAL = "GOAL-VENTURES-KESIF"
TED = "api.read_query:ted:/v3/notices/search"
AWARD = {"tur": "gerceklesmis_sozlesme", "iddia": "Kamu ihalesi: Testwerk AG regression testing services contract awarded", "var": True, "kaynak": None}


def _api_signed(env, goal=GOAL, until="2100-01-01T00:00:00Z"):
    from kernel.guardian import registry
    if registry.manifest(env.conn, "api.read_query") is None:
        env.control("tool.register", {"record": C.load_yaml(ROOT / "kernel/capability_factory/manifests/api.read_query.yaml")})
    rec = C.load_yaml(ROOT / "ops/izin/PERM-VENTURES-API-OKUMA.yaml")
    rec["subject"]["goal_ids"] = [goal]
    rec["validity"] = {"from": "2000-01-01T00:00:00Z", "until": until, "revocable": True, "require_recheck": True}
    env.control("permission.grant", {"record": rec})


def _rates_source(env):
    _ventures_fetch_source(env, host="api.frankfurter.dev", sid="SRC-FRANKFURTER", prefixes=("/v2/rates",))


def _need_item(env, claims=None):
    """Canlıdaki biçimde, daha önceki bir doğrulama kaleminin yönlendirme kaydı: iddialardan biri için araç yok (B3 sinyali)."""
    from domains.ventures import evidence as E
    w, did, tid, q, plan = _ticari_setup(env)
    rep = typed()
    autonomy.apply_ticari(env.conn, env.clock, did, rep, task_state="COMPLETED")
    items = autonomy.work_items(env.conn)
    src = next(x for x in items if x.get("decision_id") == did)
    extra = [dict(c, id=E.claim_id(c), dogrulama=E.UNVERIFIED) for c in (claims or [AWARD])]
    src["iddialar"] = list(src.get("iddialar") or []) + extra
    src["yonlendirme"] = {c["id"]: {"yol": "arac_yok", "neden": "bağlantı yok"} for c in extra}
    items = [x for x in items if not (x.get("is") == "dogrulama" and x["durum"] == "ACIK")]           # kanıt zinciri burada araç ihtiyacından sürsün
    autonomy._save(env.conn, autonomy.WORK_KEY, items)
    env.clock.advance(DAY)
    return src, extra


def test_catalog_is_derived_from_live_records_not_from_a_claim_table(env):
    assert T.catalog(env.conn, env.clock.now_ms()) == []                                    # izin yok → araç yok
    _api_signed(env)
    _rates_source(env)
    ids = [e["id"] for e in T.catalog(env.conn, env.clock.now_ms())]
    assert TED in ids and "api.read_query:osv:/v1/query" in ids and "fetch:SRC-FRANKFURTER" in ids
    assert not any(i.startswith("apify") for i in ids)                                     # Apify izni yok: teklif edilmez
    assert T.catalog(env.conn, env.clock.now_ms(), goal_id="GOAL-BASKA") == []               # izin bu hedef için değil
    view = T.public_view(T.catalog(env.conn, env.clock.now_ms()))
    assert "PERM-" not in view and "_account" not in view                                  # modele yalnız aracın belgesi gider


def test_expired_permission_drops_the_tool_from_the_catalog(env):
    _api_signed(env, until="2001-01-01T00:00:00Z")
    assert T.catalog(env.conn, env.clock.now_ms()) == []


def _choice(cid, arac=TED, params=None, why="Kamu alım kaydı ödemeyi bağımsız gösterir"):
    return {"claim_id": cid, "arac": arac, "params": params if params is not None else
            {"query": "FT~\"regression testing\"", "fields": ["publication-number", "notice-title", "winner-name"], "limit": 10}, "gerekce": why}


def test_validation_rejects_unknown_tool_internal_or_foreign_words_secrets_and_out_of_scope_urls(env):
    _api_signed(env)
    _rates_source(env)
    from domains.ventures import evidence as E
    c = dict(AWARD, id=E.claim_id(AWARD))
    cat, svc = T.catalog(env.conn, env.clock.now_ms()), "yönetilen sürekli kabul ve regresyon testi hizmeti"
    ok = T.validate(env.conn, cat, c, _choice(c["id"]), svc)
    assert ok["ok"] and ok["secim"]["payload"]["target"] == "ted:/v3/notices/search", ok
    assert T.validate(env.conn, cat, c, _choice(c["id"], arac="api.read_query:evil:/x"), svc)["neden"].startswith("katalogda olmayan")
    assert not T.validate(env.conn, cat, c, _choice(c["id"], arac="fs.write_project_file"), svc)["ok"]
    leak = {"query": "FT~\"VEN-DENEME-SAAS\"", "fields": ["notice-title"]}
    assert "iç kayıt" in T.validate(env.conn, cat, c, _choice(c["id"], params=leak), svc)["neden"]
    foreign = {"query": "FT~\"gizlimusteri\"", "fields": ["notice-title"]}
    assert "iddiadan gelmeyen" in T.validate(env.conn, cat, c, _choice(c["id"], params=foreign), svc)["neden"]
    sec = {"query": "FT~\"regression\" api_key=abc", "fields": ["notice-title"]}
    assert not T.validate(env.conn, cat, c, _choice(c["id"], params=sec), svc)["ok"]
    out = T.validate(env.conn, cat, c, _choice(c["id"], arac="fetch:SRC-FRANKFURTER", params={"url": "https://api.frankfurter.dev/v1/latest"}), svc)
    assert not out["ok"] and "sınırı dışında" in out["neden"]
    fine = T.validate(env.conn, cat, c, _choice(c["id"], arac="fetch:SRC-FRANKFURTER", params={"url": "https://api.frankfurter.dev/v2/rates?base=EUR&quotes=CHF"}), svc)
    assert fine["ok"], fine                                                                 # kısa kod (EUR) sözcük sayılmaz; yol öneki içinde
    assert T.validate(env.conn, cat, c, _choice(c["id"], arac="yok"), svc)["secim"]["arac"] == "yok"
    assert not T.validate(env.conn, cat, c, _choice("IDD-BASKA"), svc)["ok"]                # başka iddianın seçimi


def test_selection_prompt_with_the_real_shaped_catalog_passes_the_egress_gate(env):
    _api_signed(env)
    _rates_source(env)
    src, extra = _need_item(env)
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)
    ts = rhythm.gen_otonomi_ticari({"goal_id": GOAL, "rhythm_id": "RTM-OTONOMI-TICARI"}, datetime.date(2026, 11, 20), core)
    item = next(x for x in autonomy.work_items(env.conn) if x.get("is") == "arac_secimi")
    assert ts, {k: item.get(k) for k in ("durum", "engel", "is")}
    t = ts[0]
    assert item["durum"] == "GOREVDE" and item["dogrulanacak"] == [extra[0]["id"]] and TED in item["katalog"]
    m = t["inputs"]["plan"][-1]
    assert m["op"] == "model" and m["provider_id"] == "openai_codex_cli" and TED in m["instruction"] and "PERM-" not in m["instruction"]
    assert t["requested_effects"] == ["model_call"]                                         # seçim adımı araç çağırmaz
    assert autonomy.open_tool_need(env.conn, env.clock, [{"wid": src["id"], "cid": extra[0]["id"], "sinyal": "arac_yok", "claim": extra[0]}]) is None   # tekrar yok


def _select(env, text):
    src, extra = _need_item(env)
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)
    rhythm.gen_otonomi_ticari({"goal_id": GOAL, "rhythm_id": "RTM-OTONOMI-TICARI"}, datetime.date(2026, 11, 20), core)
    item = next(x for x in autonomy.work_items(env.conn) if x.get("is") == "arac_secimi")
    r = autonomy.apply_ticari(env.conn, env.clock, item["decision_id"], text(extra[0]["id"]) if callable(text) else text, task_state="COMPLETED",
                              actor="rhythm:RTM-OTONOMI-TICARI-ISLE", goal_id=GOAL)
    return r, item, extra


@pytest.mark.parametrize("arac", ["yok", "api.read_query:evil:/x"])
def test_yok_or_a_tool_outside_the_catalog_never_leads_to_a_call(env, arac):
    _api_signed(env)
    r, item, extra = _select(env, lambda cid: json.dumps({"secimler": [_choice(cid, arac=arac)]}))
    assert r["verdict"] == "ARAC_YOK"
    assert not any(x.get("is") == "arac_kullanimi" for x in autonomy.work_items(env.conn))   # sonraki adım (çağrı) açılmadı
    a = env.conn.execute("SELECT actor, decision, detail_json FROM audit_log WHERE kind='tool.selection'").fetchall()
    assert len(a) == 1 and a[0]["actor"] == "rhythm:RTM-OTONOMI-TICARI-ISLE"
    d = json.loads(a[0]["detail_json"])
    assert d["choice"] == arac and TED in d["offered"] and d["valid"] == (arac == "yok") and a[0]["decision"] == ("RECORDED" if arac == "yok" else "DENY")
    assert env.conn.execute("SELECT COUNT(*) FROM actions").fetchone()[0] == 0


def test_internal_params_are_rejected_and_audited(env):
    _api_signed(env)
    r, item, extra = _select(env, lambda cid: json.dumps({"secimler": [_choice(cid, params={"query": "FT~\"VEN-DENEME-SAAS\"", "fields": ["notice-title"]})]}))
    assert r["verdict"] == "ARAC_YOK" and r["rejected"] and "iç kayıt" in r["rejected"][0]
    assert env.conn.execute("SELECT decision FROM audit_log WHERE kind='tool.selection'").fetchone()[0] == "DENY"


# ---------------------------------------------------------------- 6: uçtan uca (sahte saat, sahte model, sahte ağ)
class _Https:
    """Sahte HTTPS taşıyıcısı: kamu API'sine giden isteği kaydeder, sabit bir TED yanıtı döner."""
    sent: list = []
    body = json.dumps({"notices": [{"publication-number": "123456-2026", "notice-title": "Regression testing services",
                                    "winner-name": "Testwerk AG", "text": "Contract award notice: regression testing services awarded to Testwerk AG, contract value 20000 EUR"}]}).encode()

    def __init__(self, host, timeout=None, context=None):
        self.host = host

    def request(self, method, path, body=None, headers=None):
        _Https.sent.append({"host": self.host, "method": method, "path": path, "body": json.loads(body)})

    def getresponse(self):
        b = _Https.body

        class R:
            status = 200

            def read(self, n):
                return b[:n]
        return R()

    def close(self):
        pass


def _drive(env, core, tid, fake, answer):
    """İşçinin yaptığını süreç içinde yapar: her adım GERÇEK geçitten (Model/Action/Fetch Gateway + Guardian) ve kontrol sürecinin RPC işlevinden geçer."""
    from apps.local_controller import daemon
    from kernel.pulse import evidence as EV
    t = env.pulse.get_task(tid)
    env.pulse.transition(tid, "PLANNED", actor="orchestrator", system=True)
    env.pulse.transition(tid, "READY", actor="orchestrator", system=True)
    tok = env.pulse.acquire_lease(tid, "w1")
    env.pulse.transition(tid, "RUNNING", actor="worker:w1", worker_id="w1", token=tok)
    v, seen = {}, {"approvals": 0}
    for op in t["inputs"]["plan"]:
        if op["op"] == "action":
            p = dict(op["payload"], target=op["target"])
            a = env.gw.propose(task_id=tid, worker_id="w1", token=tok, tool=op["tool"], logical_key=op["key"], target_ref=op["target"],
                               external_account_ref=op["account"], risk_hint=None, payload=p)
            seen["actions"] = seen.get("actions", 0) + 1
            if a["state"] == "WAITING_APPROVAL":                       # Guardian ilk kez kullanılan hedefe onay ister: test onay cihazıyla onaylar
                seen["approvals"] += 1
                env.approve(a["action_id"])
                tok = env.reclaim(tid)
            a = env.gw.execute(a["action_id"], worker_id="w1", token=tok)
            assert a["outcome"] == "SUCCEEDED", a
            gw_core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse, home=env.home, gateway=env.gw)
            v[op["as"]] = daemon._action_result_item(gw_core, {"task_id": tid, "token": tok, "worker_id": "w1", "action_id": a["action_id"]})["item_id"]
        elif op["op"] == "fetch":
            r = env.fetch.get(task_id=tid, worker_id="w1", token=tok, logical_key=op["key"], source_id=op["source_id"], url=op["url"])
            assert r["state"] == "DONE", r
            v[op["as"]] = r["item_id"]
        elif op["op"] == "model":
            if answer is None:                                               # model adımı düşer: görev başarısız (araç sonucu kalır)
                env.pulse.transition(tid, "FAILED", actor="worker:w1", worker_id="w1", token=tok, reason="model yanıt vermedi")
                return dict(seen, failed=True, items=v)
            fake.script.append(answer)
            items = [v[i[1:]] if i.startswith("$") else i for i in op.get("items", [])]
            r = env.model.request(task_id=tid, worker_id="w1", token=tok, logical_key=op["key"], purpose=op["purpose"], instruction=op["instruction"],
                                  item_ids=items, max_output_tokens=op["max_output_tokens"], provider_id=op["provider_id"], model=op["model"])
            assert r["state"] == "AUTHORIZED", r
            assert env.model.execute(r["call_id"], worker_id="w1", token=tok)["state"] == "SUCCEEDED"
    EV.add(env.conn, env.clock, task_id=tid, kind="result_artifact", content_hash="sha256:" + "0" * 64, location="checkpoint:1", source_ref="worker:w1")
    env.pulse.transition(tid, "VERIFYING", actor="worker:w1", worker_id="w1", token=tok)
    env.pulse.transition(tid, "COMPLETED", actor="evaluator", system=True)
    return seen


def test_end_to_end_rhythm_need_catalog_choice_gateway_verification_memory_and_new_decision(env, monkeypatch):
    from domains.ventures import research
    from kernel.capability_factory import public_api
    from kernel.gateways import codex_cli
    from tests import fake_model
    _Https.sent = []
    monkeypatch.setattr(public_api.http.client, "HTTPSConnection", _Https)
    fake = fake_model.install("openai_codex_cli")["openai_codex_cli"]
    env.control("model_provider.register", {"record": codex_cli.provider_record()})
    env.grant("PERM-VENTURES-MODEL-CODEX", subject={"domain": "VENTURES", "roles": ["sample_agent"], "goal_ids": [GOAL]},
              resource={"provider": "openai_codex_cli", "account_ref": "chatgpt_codex_local", "resource_types": ["model"], "targets": ["model:*"]},
              actions_allowed=["model_call"], data={"maximum_sensitivity": "PUBLIC", "purpose": research.PURPOSE, "external_transfer": True})
    env.control("project.register", {"project_id": research.PROJECT, "root_path": str(env.home / "proje")})
    _api_signed(env)
    _rates_source(env)
    src, extra = _need_item(env)
    cid = extra[0]["id"]
    base = {"version": 1, "goal_id": GOAL, "domain": "VENTURES", "cadence": {"every": "interval", "minutes": 720}, "enabled": True, "max_cost_rappen_per_run": 0}
    env.control("rhythm.register", {"record": base | {"rhythm_id": "RTM-OTONOMI-TICARI", "generator": "otonomi_ticari", "purpose": "Odak kararlarından A sınıfı ticari doğrulamayı görev yapmak (MBS-003A.2)."}})
    env.control("rhythm.register", {"record": base | {"rhythm_id": "RTM-OTONOMI-TICARI-ISLE", "generator": "otonomi_isle", "after": "RTM-OTONOMI-TICARI",
                                                       "purpose": "Ticari doğrulama çıktısını kodla ölçüp devam/durdur/yeni araştırma kararını yazmak."}})
    env.conn.commit()
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse, home=env.home)

    # tik 1: ihtiyaç → katalog → seçim görevi (yalnız model)
    runs = rhythm.tick(core)
    sel_tid = json.loads(next(r for r in runs if r["rhythm_id"] == "RTM-OTONOMI-TICARI")["task_ids_json"])[0]
    choice = json.dumps({"secimler": [_choice(cid)]})
    _drive(env, core, sel_tid, fake, choice)
    assert TED in fake.calls[-1]["parts"][0]["text"] or any(TED in p["text"] for p in fake.calls[-1]["parts"])   # model kataloğu veri olarak gördü
    runs = rhythm.tick(core)                                                                  # işleme: seçim kodla denetlenir
    assert "ARAC_SECILDI" in next(r for r in runs if r["rhythm_id"] == "RTM-OTONOMI-TICARI-ISLE")["summary"]
    assert env.conn.execute("SELECT COUNT(*) FROM actions").fetchone()[0] == 0                # seçim adımında çağrı yok

    # tik 2 (12 saat sonra): seçilen araç Action Gateway'den
    env.clock.advance(720 * 60_000)
    runs = rhythm.tick(core)
    use_tid = json.loads(next(r for r in runs if r["rhythm_id"] == "RTM-OTONOMI-TICARI")["task_ids_json"])[0]
    t = env.pulse.get_task(use_tid)
    assert "read_query" in t["requested_effects"] and [o["tool"] for o in t["inputs"]["plan"] if o["op"] == "action"] == ["api.read_query"]
    quote = "Contract award notice: regression testing services awarded to Testwerk AG, contract value 20000 EUR"
    seen = _drive(env, core, use_tid, fake, json.dumps({"sonuclar": [{"id": cid, "durum": "var", "alinti": quote}]}))
    assert seen["approvals"] == 1                                                             # Guardian atlanmadı: ilk kullanım onayı istendi
    assert _Https.sent and _Https.sent[0]["host"] == "api.ted.europa.eu" and "regression testing" in _Https.sent[0]["body"]["query"]
    act = env.conn.execute("SELECT tool, target_ref, outcome, permission_id FROM actions WHERE task_id=?", (use_tid,)).fetchone()
    assert tuple(act) == ("api.read_query", "ted:/v3/notices/search", "SUCCEEDED", "PERM-VENTURES-API-OKUMA")
    runs = rhythm.tick(core)
    summ = next(r for r in runs if r["rhythm_id"] == "RTM-OTONOMI-TICARI-ISLE")["summary"]
    assert "ARAC_DOGRULADI" in summ, summ

    # doğrulama → hafıza → yeni karar/iş; köken ritim (kullanıcı değil)
    mem = env.conn.execute("SELECT * FROM memory_records WHERE subject_key=?", (f"ticari_iddia:{cid}",)).fetchall()
    assert len(mem) == 1 and mem[0]["claim_type"] == "SOURCE_CLAIM" and mem[0]["data_class"] == "PUBLIC" and mem[0]["created_by"] == "rhythm:RTM-OTONOMI-TICARI-ISLE"
    from kernel import content
    assert content.meta(env.conn, mem[0]["source_item_id"])["origin"] == "FETCH"              # kaynak: aracın döndürdüğü güvenilmeyen öğe
    assert "api:ted:/v3/notices/search" in content.read_internal(env.conn, env.keys, mem[0]["text_item_id"])
    item = next(x for x in autonomy.work_items(env.conn) if x.get("is") == "arac_kullanimi")
    assert item["sonuc"] == "ARAC_DOGRULADI" and next(c for c in item["iddialar"] if c["id"] == cid)["hafiza_kaydi"] == mem[0]["record_id"]
    nd = env.conn.execute("SELECT title, actor FROM decisions WHERE decision_id=?", (item["sonraki_karar"],)).fetchone()
    assert "ARAC_DOGRULADI" in nd["title"] and nd["actor"] == "rhythm:RTM-OTONOMI-TICARI-ISLE"
    assert any(x.get("is") == "soru_taslagi" and x["kaynak_karar"] == item["decision_id"] for x in autonomy.work_items(env.conn))   # kanıt tamam → sıradaki iş
    for tid in (sel_tid, use_tid):
        assert env.conn.execute("SELECT actor FROM audit_log WHERE kind='task.create' AND subject=?", (tid,)).fetchone()[0] == "rhythm:RTM-OTONOMI-TICARI"
    sel = env.conn.execute("SELECT actor, detail_json FROM audit_log WHERE kind='tool.selection'").fetchone()
    assert sel["actor"] == "rhythm:RTM-OTONOMI-TICARI-ISLE" and json.loads(sel["detail_json"])["choice"] == TED
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind LIKE 'action.%' AND subject IN (SELECT action_id FROM actions)").fetchone()[0] >= 1
    assert not env.conn.execute("SELECT 1 FROM audit_log WHERE kind='tool.selection' AND actor LIKE 'user%'").fetchone()
    n = env.conn.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0]
    assert autonomy.apply_ticari(env.conn, env.clock, item["decision_id"], "x", task_state="COMPLETED")["verdict"] == "ZATEN_ISLENDI"
    assert env.conn.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0] == n        # yeniden işleme ikinci kayıt yazmaz


# ---------------------------------------------------------------- B4: registry adayı → karar + geliştirici kalemi
def test_b4_registry_candidate_that_passes_evaluation_becomes_a_decision_and_a_developer_item_once(env):
    from domains.core import capability_discovery as D
    from domains.evolution import autoeng
    from tests.test_yetenek_kesfi import _entry
    page = json.dumps({"servers": [_entry(), _entry(name="ai.y/secret", secret=True)]})
    cands = D.evaluate([page], ["procurement"], env.clock.now_ms())
    made = D.promote(env.conn, env.clock, cands, actor="rhythm:RTM-YETENEK-ISLE", task_id="TASK-YETENEK-1")
    assert len(made) == 1                                                                    # anahtar isteyen aday kalem olmaz
    d = env.conn.execute("SELECT title, actor FROM decisions WHERE decision_id=?", (made[0],)).fetchone()
    assert "ai.x/reader" in d["title"] and d["actor"] == "rhythm:RTM-YETENEK-ISLE"
    b = [w for w in autonomy.work_items(env.conn) if w.get("aday") == "ai.x/reader"]
    assert len(b) == 1 and b[0]["sinif"] == "B" and b[0]["kaynak_karar"] == made[0] and "kurulmaz" in b[0]["kabul"]
    assert D.promote(env.conn, env.clock, cands, actor="rhythm:RTM-YETENEK-ISLE", task_id="TASK-YETENEK-2") == []   # tekrar yok
    assert not any(w["id"] == b[0]["id"] for w, _ in autoeng.candidates(env.conn))         # otonom mühendislik kendiliğinden seçmez


# ---------------------------------------------------------------- gerçek yoldan ihtiyaç, yeniden deneme, ek sınırlar
def _apify_signed(env, goal=GOAL):
    from tests.test_apify import _signed_env
    _signed_env(env, goal=goal)


@pytest.mark.parametrize("pages,signal", [(None, "kaynak_ulasilamadi"), (["Our customers page. Nothing about payments here at all."], "sayfa_desteklemedi")])
def test_real_report_path_with_apify_ready_produces_a_tool_need_and_a_selection_item(env, pages, signal):
    """Elle yazılmış yönlendirme yok: türlü rapor → kanıt hükmü → doğrulama planı (Apify hazır) → sayfa sonucu → B3 sinyali → seçim kalemi."""
    from domains.core import capability_discovery as D
    _apify_signed(env)
    _api_signed(env)
    w, did, tid0, q, plan = _ticari_setup(env)
    autonomy.apply_ticari(env.conn, env.clock, did, typed(), task_state="COMPLETED")
    env.clock.advance(DAY)
    w2 = autonomy.pick_ticari(env.conn)
    did2, _, _, plan2 = autonomy.plan_ticari(env.conn, env.clock, w2, goal_id=GOAL)
    assert any(o["op"] == "action" and o["tool"] == "apify.run_actor" for o in plan2)
    item = next(x for x in autonomy.work_items(env.conn) if x["id"] == w2["id"])
    pid = next(c["id"] for c in item["iddialar"] if c["tur"] == "musteri_odeme_davranisi")
    out = json.dumps({"sonuclar": [{"id": pid, "durum": "var", "alinti": "Alfa QA has 40 paying customers listed"}]})
    autonomy.apply_ticari(env.conn, env.clock, did2, out, task_state="COMPLETED", pages=pages)
    sig = {s["cid"]: s["sinyal"] for s in D.tool_needs(autonomy.work_items(env.conn), env.clock.now_ms())}
    assert sig.get(pid) == signal, sig
    env.clock.advance(DAY)
    assert autonomy.open_tool_need(env.conn, env.clock, D.tool_needs(autonomy.work_items(env.conn), env.clock.now_ms()), goal_id=GOAL)
    sel = next(x for x in autonomy.work_items(env.conn) if x.get("is") == "arac_secimi")
    assert pid in sel["dogrulanacak"] and autonomy.pick_ticari(env.conn)["id"] == sel["id"]       # seçim, bekleyen araştırmadan önce


def test_failed_tool_run_is_retried_with_the_same_validated_params(env):
    _api_signed(env)
    r, item, extra = _select(env, lambda cid: json.dumps({"secimler": [_choice(cid)]}))
    assert r["verdict"] == "ARAC_SECILDI"
    use = next(x for x in autonomy.work_items(env.conn) if x.get("is") == "arac_kullanimi")
    did, _, _, plan = autonomy.plan_ticari(env.conn, env.clock, use, goal_id=GOAL)
    autonomy.apply_ticari(env.conn, env.clock, did, "", task_state="FAILED", goal_id=GOAL)          # API 500 / zaman aşımı
    env.clock.advance(DAY)
    again = next(x for x in autonomy.work_items(env.conn) if x["id"] == use["id"])
    assert again["durum"] == "ACIK"
    made = autonomy.plan_ticari(env.conn, env.clock, again, goal_id=GOAL)
    assert made and [o["tool"] for o in made[3] if o["op"] == "action"] == ["api.read_query"]
    assert next(o for o in made[3] if o["op"] == "action")["payload"]["query"]["query"].startswith("FT~")


def test_mixed_letter_digit_tokens_not_in_the_claim_are_rejected(env):
    _api_signed(env)
    from domains.ventures import evidence as E
    c = dict(AWARD, id=E.claim_id(AWARD))
    cat = T.catalog(env.conn, env.clock.now_ms())
    bad = T.validate(env.conn, cat, c, _choice(c["id"], params={"query": "FT~\"regression a1b2c3d4e5\"", "fields": ["notice-title"]}), "test hizmeti")
    assert not bad["ok"] and "a1b2c3d4e5" in bad["neden"]


def test_b4_open_candidate_items_are_capped_in_total(env):
    from domains.core import capability_discovery as D
    from tests.test_yetenek_kesfi import _entry
    for day in range(6):
        page = json.dumps({"servers": [_entry(name=f"ai.x/r{day}{i}") for i in range(3)]})
        D.promote(env.conn, env.clock, D.evaluate([page], ["procurement"], env.clock.now_ms()), actor="rhythm:RTM-YETENEK-ISLE", task_id=f"T{day}")
        env.clock.advance(DAY)
    assert sum(1 for w in autonomy.work_items(env.conn) if w.get("aday") and w["durum"] == "ACIK") == D.OPEN_MAX


# ---------------------------------------------------------------- gözden geçirme düzeltmeleri (v21 bağımsız inceleme)
AWARD_Y = {"tur": "gerceklesmis_sozlesme", "iddia": "Kamu ihalesi: Betaprüf GmbH software audit contract awarded", "var": True, "kaynak": None}


def _kullanim(env, claims=(AWARD, AWARD_Y)):
    """İki iddia için TED seçilmiş ve planlanmış kullanım kalemi; karar kimliği ve iddia kimlikleri döner."""
    _api_signed(env)
    src, extra = _need_item(env, list(claims))
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)
    rhythm.gen_otonomi_ticari({"goal_id": GOAL, "rhythm_id": "RTM-OTONOMI-TICARI"}, datetime.date(2026, 11, 20), core)
    item = next(x for x in autonomy.work_items(env.conn) if x.get("is") == "arac_secimi")
    words = {extra[0]["id"]: "Testwerk regression", extra[1]["id"]: "Betaprüf software"}
    ch = [_choice(c["id"], params={"query": f"FT~\"{words[c['id']]}\"", "fields": ["notice-title"], "limit": 5}) for c in extra]
    r = autonomy.apply_ticari(env.conn, env.clock, item["decision_id"], json.dumps({"secimler": ch}), task_state="COMPLETED", goal_id=GOAL)
    assert r["verdict"] == "ARAC_SECILDI", r
    env.clock.advance(DAY)
    use = next(x for x in autonomy.work_items(env.conn) if x.get("is") == "arac_kullanimi")
    made = autonomy.plan_ticari(env.conn, env.clock, use, goal_id=GOAL)
    return made, [c["id"] for c in extra]


def _verdict_for(env, did, quotes, claim_pages):
    out = json.dumps({"sonuclar": [{"id": i, "durum": "var", "alinti": q} for i, q in quotes.items()]})
    r = autonomy.apply_ticari(env.conn, env.clock, did, out, task_state="COMPLETED", goal_id=GOAL, claim_pages=claim_pages)
    item = next(x for x in autonomy.work_items(env.conn) if x.get("decision_id") == did)
    return r, {c["id"]: c for c in item["iddialar"]}, item


def test_fix1_quote_from_another_claims_tool_output_never_verifies_this_claim(env):
    (did, *_), (x, y) = _kullanim(env)
    y_out = "Award Amount 20000. Contract award notice: software audit awarded to Betaprüf GmbH; also Testwerk AG regression testing services awarded"
    q = "Testwerk AG regression testing services awarded"                                       # yalnız Y'nin çıktısında geçiyor
    r, by, _ = _verdict_for(env, did, {x: q}, {x: ["Notice list: nothing relevant here."], y: [y_out]})
    assert by[x]["dogrulama"] != "DOGRULANDI" and r["verdict"] == "ARAC_DOGRULAYAMADI"


def test_fix1_quote_without_the_claims_subject_is_not_verification(env):
    (did, *_), (x, y) = _kullanim(env)
    page = "Contract award notice: regression testing services awarded, Award Amount 20000 EUR"
    r, by, _ = _verdict_for(env, did, {x: "regression testing services awarded, Award Amount 20000 EUR"}, {x: [page]})
    assert by[x]["dogrulama"] == "DOGRULANAMADI" and "öznesini" in by[x]["dogrulama_notu"]
    from domains.core import tool_choice as TC
    assert TC.subject_terms({"iddia": "Kamu ihalesi verildi", "kaynak": None}) == set()          # özne yoksa doğrulanamaz
    assert "testwerk" in TC.subject_terms(AWARD)


def test_fix4_no_tool_output_means_not_verified_and_is_transient(env):
    (did, *_), (x, y) = _kullanim(env)
    r, by, item = _verdict_for(env, did, {x: "Contract award notice: regression testing services awarded to Testwerk AG"}, {})
    assert r["verdict"] == "ARAC_DOGRULAYAMADI" and by[x]["dogrulama"] == "DOGRULANMADI" and x in item["gecici"]
    assert x in autonomy.covered_claims(autonomy.work_items(env.conn), env.clock.now_ms())          # hemen yeniden değil
    assert x not in autonomy.covered_claims(autonomy.work_items(env.conn), env.clock.now_ms() + DAY + 1)   # soğumadan sonra yeniden seçilebilir


def test_fix3_blocked_selection_becomes_eligible_again_after_cooldown(env):
    from domains.core import capability_discovery as D
    _api_signed(env)
    src, extra = _need_item(env)
    sig = lambda: D.tool_needs(autonomy.work_items(env.conn), env.clock.now_ms())  # noqa: E731
    first = autonomy.open_tool_need(env.conn, env.clock, sig(), goal_id=GOAL)
    w = next(x for x in autonomy.work_items(env.conn) if x["id"] == first)
    assert autonomy.plan_ticari(env.conn, env.clock, w, goal_id="GOAL-IZINSIZ") is None          # katalog boş → ENGELLI
    assert next(x for x in autonomy.work_items(env.conn) if x["id"] == first)["durum"] == "ENGELLI"
    assert autonomy.open_tool_need(env.conn, env.clock, sig(), goal_id=GOAL) is None              # soğuma süresi içinde
    env.clock.advance(DAY + 1)
    again = autonomy.open_tool_need(env.conn, env.clock, sig(), goal_id=GOAL)
    assert again and again != first
    items = {x["id"]: x for x in autonomy.work_items(env.conn)}
    assert items[first]["durum"] == "KAPANDI" and items[again]["dogrulanacak"] == [extra[0]["id"]]


def test_fix5_claims_cut_by_the_page_limit_are_not_covered(env, monkeypatch):
    monkeypatch.setattr(autonomy, "PAGES_MAX", 1)
    _api_signed(env)
    src, extra = _need_item(env, [AWARD, AWARD_Y])
    monkeypatch.setattr(autonomy, "PAGES_MAX", 4)
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)
    rhythm.gen_otonomi_ticari({"goal_id": GOAL, "rhythm_id": "RTM-OTONOMI-TICARI"}, datetime.date(2026, 11, 20), core)
    item = next(x for x in autonomy.work_items(env.conn) if x.get("is") == "arac_secimi")
    words = {extra[0]["id"]: "Testwerk", extra[1]["id"]: "Betaprüf"}
    ch = [_choice(c["id"], params={"query": f"FT~\"{words[c['id']]}\"", "fields": ["notice-title"]}) for c in extra]
    autonomy.apply_ticari(env.conn, env.clock, item["decision_id"], json.dumps({"secimler": ch}), task_state="COMPLETED", goal_id=GOAL)
    monkeypatch.setattr(autonomy, "PAGES_MAX", 1)
    use = next(x for x in autonomy.work_items(env.conn) if x.get("is") == "arac_kullanimi")
    autonomy.plan_ticari(env.conn, env.clock, use, goal_id=GOAL)
    planned = next(x for x in autonomy.work_items(env.conn) if x["id"] == use["id"])["dogrulanacak"]
    cov = autonomy.covered_claims(autonomy.work_items(env.conn), env.clock.now_ms())
    assert len(planned) == 1 and planned[0] in cov and [i for i in (c["id"] for c in extra) if i not in planned][0] not in cov


def _ted_action(env, monkeypatch, tid, tok, key, text):
    from kernel.capability_factory import public_api
    body = json.dumps({"notices": [{"text": text}]}).encode()

    class H(_Https):
        def getresponse(self):
            class R:
                status = 200

                def read(self, n):
                    return body[:n]
            return R()
    monkeypatch.setattr(public_api.http.client, "HTTPSConnection", H)
    p = {"target": "ted:/v3/notices/search", "target_type": "public_api_endpoint", "data_class": "PUBLIC", "query": {"query": "FT~\"x\"", "fields": ["notice-title"]},
         "purpose": "ticari iddianın kamu kaydıyla bağımsız doğrulaması"}
    a = env.gw.propose(task_id=tid, worker_id="w1", token=tok, tool="api.read_query", logical_key=key, target_ref=p["target"], external_account_ref="public", risk_hint=None, payload=p)
    if a["state"] == "WAITING_APPROVAL":
        # ~/Mentis/imza-paketi-3/api-ilk-onay.sh bu satırı şu süzgeçle arar: tool, target_ref, permission_id, coalesce(cost_rappen,0)=0
        row = env.conn.execute("SELECT tool, target_ref, permission_id, coalesce(cost_rappen,0) c FROM actions WHERE action_id=?", (a["action_id"],)).fetchone()
        assert (row["tool"], row["target_ref"], row["c"]) == ("api.read_query", "ted:/v3/notices/search", 0), dict(row)
        assert row["permission_id"] == "PERM-VENTURES-API-OKUMA", dict(row)
        env.approve(a["action_id"])
        tok = env.reclaim(tid)
    assert env.gw.execute(a["action_id"], worker_id="w1", token=tok)["outcome"] == "SUCCEEDED"
    return a["action_id"], tok


def test_fix7_outputs_are_bound_per_claim_and_a_missing_result_item_is_audited(env, monkeypatch):
    from apps.local_controller import daemon
    _api_signed(env)
    tid, tok = env.running_task(owner_domain="VENTURES", requested_effects=["read_query"])
    a0, tok = _ted_action(env, monkeypatch, tid, tok, "arac0", "Award to Testwerk AG")
    a1, tok = _ted_action(env, monkeypatch, tid, tok, "arac1", "Award to Betaprüf GmbH")
    gw_core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse, home=env.home, gateway=env.gw)
    daemon._action_result_item(gw_core, {"task_id": tid, "token": tok, "worker_id": "w1", "action_id": a0})          # yalnız a0 içe alındı
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse, home=env.home)
    sel = [{"key": "arac0", "claim_id": "X", "tur": "action", "tool": "api.read_query", "target": "ted:/v3/notices/search", "arac": TED},
           {"key": "arac1", "claim_id": "Y", "tur": "action", "tool": "api.read_query", "target": "ted:/v3/notices/search", "arac": TED}]
    outs = rhythm._claim_outputs(core, tid, sel)
    assert "Testwerk" in outs["X"][0]["text"] and "Betaprüf" not in outs["X"][0]["text"] and "Betaprüf" in outs["Y"][0]["text"]
    assert outs["X"][0]["item"] and outs["Y"][0]["item"] is None
    a = env.conn.execute("SELECT subject, reason FROM audit_log WHERE kind='tool.result_unlinked'").fetchall()
    assert [r["subject"] for r in a] == [a1]
    rem = rhythm._rememberer(core, tid, "rhythm:RTM-OTONOMI-TICARI-ISLE", outs)
    assert rem({"id": "Y", "alinti": "Award to Betaprüf GmbH", "iddia": "y"}, sel) is None             # kaynak gösterilemez: kayıt yok
    assert rem({"id": "X", "alinti": "Award to Betaprüf GmbH", "iddia": "x"}, sel) is None             # başka iddianın çıktısından kayıt yok
    assert rem({"id": "X", "alinti": "Award to Testwerk AG", "iddia": "x"}, sel)


def test_fix2_fetch_param_names_short_tokens_digits_and_unchecked_claim_text_are_rejected(env):
    _api_signed(env)
    _rates_source(env)
    from domains.ventures import evidence as E
    c = dict(AWARD, id=E.claim_id(AWARD), para="EUR", tutar=20000)
    cat, svc = T.catalog(env.conn, env.clock.now_ms()), "test hizmeti"
    fx = lambda url: T.validate(env.conn, cat, c, _choice(c["id"], arac="fetch:SRC-FRANKFURTER", params={"url": url}), svc)  # noqa: E731
    assert fx("https://api.frankfurter.dev/v2/rates?base=EUR&quotes=CHF")["ok"]
    assert "belgelenmiş" in fx("https://api.frankfurter.dev/v2/rates?gizlimusteri=1")["neden"]       # ad üzerinden kaçak
    assert "belgelenmiş" in fx("https://api.frankfurter.dev/v2/rates?xq=EUR")["neden"]
    assert not fx("https://api.frankfurter.dev/v2/rates?base=QZX")["ok"]                              # kısa belirteç sözlükte yok
    assert not fx("https://api.frankfurter.dev/v2/rates?base=EUR&date=987654")["ok"]                  # 5+ basamak iddiada yok
    assert fx("https://api.frankfurter.dev/v2/rates?base=EUR&date=20000")["ok"]                       # iddianın tutarı (kamu metni)
    ted = lambda q: T.validate(env.conn, cat, c, _choice(c["id"], params={"query": q, "fields": ["notice-title"]}), svc)  # noqa: E731
    assert not ted("FT~\"Testwerk\" AND PD>=20260101")["ok"]                                          # iddiada geçmeyen tarih de sızıntı taşıyabilir
    assert not ted("FT~\"Testwerk\" AND PD>=99887766")["ok"]
    assert not ted("FT~\"Testwerk zq\"")["ok"]
    leaky = dict(c, iddia="Testwerk AG iletişim ali@example.com sözleşme aldı")
    r = T.validate(env.conn, cat, leaky, _choice(c["id"], params={"query": "FT~\"Testwerk\"", "fields": ["notice-title"]}), svc)
    assert not r["ok"] and "iddia metni" in r["neden"]


def test_fix6_retry_after_failure_reuses_the_previous_successful_tool_result_instead_of_running_it_again(env, monkeypatch):
    from domains.ventures import research
    from kernel.capability_factory import public_api
    from kernel.gateways import codex_cli
    from tests import fake_model
    _Https.sent = []
    monkeypatch.setattr(public_api.http.client, "HTTPSConnection", _Https)
    fake = fake_model.install("openai_codex_cli")["openai_codex_cli"]
    env.control("model_provider.register", {"record": codex_cli.provider_record()})
    env.grant("PERM-VENTURES-MODEL-CODEX", subject={"domain": "VENTURES", "roles": ["sample_agent"], "goal_ids": [GOAL]},
              resource={"provider": "openai_codex_cli", "account_ref": "chatgpt_codex_local", "resource_types": ["model"], "targets": ["model:*"]},
              actions_allowed=["model_call"], data={"maximum_sensitivity": "PUBLIC", "purpose": research.PURPOSE, "external_transfer": True})
    env.control("project.register", {"project_id": research.PROJECT, "root_path": str(env.home / "proje")})
    _api_signed(env)
    src, extra = _need_item(env)
    cid = extra[0]["id"]
    base = {"version": 1, "goal_id": GOAL, "domain": "VENTURES", "cadence": {"every": "interval", "minutes": 720}, "enabled": True, "max_cost_rappen_per_run": 0}
    env.control("rhythm.register", {"record": base | {"rhythm_id": "RTM-OTONOMI-TICARI", "generator": "otonomi_ticari", "purpose": "Odak kararlarından A sınıfı ticari doğrulamayı görev yapmak (MBS-003A.2)."}})
    env.control("rhythm.register", {"record": base | {"rhythm_id": "RTM-OTONOMI-TICARI-ISLE", "generator": "otonomi_isle", "after": "RTM-OTONOMI-TICARI",
                                                       "purpose": "Ticari doğrulama çıktısını kodla ölçüp devam/durdur/yeni araştırma kararını yazmak."}})
    env.conn.commit()
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse, home=env.home)
    tid_of = lambda runs: json.loads(next(r for r in runs if r["rhythm_id"] == "RTM-OTONOMI-TICARI")["task_ids_json"])[0]  # noqa: E731
    _drive(env, core, tid_of(rhythm.tick(core)), fake, json.dumps({"secimler": [_choice(cid)]}))
    rhythm.tick(core)
    env.clock.advance(720 * 60_000)
    t1 = tid_of(rhythm.tick(core))
    first = _drive(env, core, t1, fake, None)                                                   # araç çalıştı, model adımı düştü
    assert first["failed"] and first["actions"] == 1 and len(_Https.sent) == 1
    assert "BAŞARISIZ" in next(r for r in rhythm.tick(core) if r["rhythm_id"] == "RTM-OTONOMI-TICARI-ISLE")["summary"]
    env.clock.advance(720 * 60_000)
    t2 = tid_of(rhythm.tick(core))
    plan = env.pulse.get_task(t2)["inputs"]["plan"]
    assert not any(o["op"] == "action" for o in plan) and "read_query" not in env.pulse.get_task(t2)["requested_effects"]
    assert first["items"]["a0"] in next(o for o in plan if o["op"] == "model")["items"]           # önceki öğe modele veri
    quote = "Contract award notice: regression testing services awarded to Testwerk AG, contract value 20000 EUR"
    again = _drive(env, core, t2, fake, json.dumps({"sonuclar": [{"id": cid, "durum": "var", "alinti": quote}]}))
    assert again.get("actions", 0) == 0 and len(_Https.sent) == 1                                 # ikinci kez çağrılmadı (ödenmedi)
    assert "ARAC_DOGRULADI" in next(r for r in rhythm.tick(core) if r["rhythm_id"] == "RTM-OTONOMI-TICARI-ISLE")["summary"]
    m = env.conn.execute("SELECT source_item_id FROM memory_records WHERE subject_key=?", (f"ticari_iddia:{cid}",)).fetchone()
    assert m and m["source_item_id"] == first["items"]["a0"]
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='tool.result_reused'").fetchone()[0] == 1


# ---------------------------------------------------------------- ikinci bağımsız inceleme (round 2)
def _cat_claim(env, **over):
    _api_signed(env)
    _rates_source(env)
    from domains.ventures import evidence as E
    c = dict(AWARD, **over)
    c["id"] = E.claim_id(c)
    return T.catalog(env.conn, env.clock.now_ms()), c


def test_r2_1_numbers_cannot_be_smuggled_in_chunks_or_with_unicode_digits(env):
    cat, c = _cat_claim(env, tutar=20000, para="EUR")
    ted = lambda q, **kw: T.validate(env.conn, cat, c, _choice(c["id"], params={"query": q, "fields": ["notice-title"], **kw}), "test hizmeti")  # noqa: E731
    assert ted("FT~\"Testwerk 20000\"")["ok"]                                                         # iddianın kendi tutarı
    assert ted("FT~\"Testwerk\"", limit=10)["ok"]                                                     # küçük sınır değeri
    for q in ("FT~\"Testwerk 1234 5678 9012\"", "FT~\"Testwerk 12 34 56\"", "FT~\"Testwerk 123\"", "FT~\"Testwerk ١٢\""):
        assert not ted(q)["ok"], q
    fx = lambda url: T.validate(env.conn, cat, c, _choice(c["id"], arac="fetch:SRC-FRANKFURTER", params={"url": url}), "test hizmeti")  # noqa: E731
    assert not fx("https://api.frankfurter.dev/v2/rates/12/34/56?base=EUR")["ok"]


def test_r2_2_currency_country_and_generic_words_are_not_a_subject():
    from domains.core import tool_choice as TC
    assert TC.subject_terms({"iddia": "Price 20 CHF per month", "kaynak": "https://shop.example/p"}) == set()
    assert TC.subject_terms({"iddia": "Paket Fiyatı Zürich CHF EUR USA Premium", "kaynak": "https://news.example/x"}) == set()
    assert TC.subject_terms({"iddia": "Fiyat: Testwerk Premium 20 CHF", "kaynak": "https://www.testwerk.ch/preise"}) == {"testwerk"}


def test_r2_2_price_quote_without_the_vendor_does_not_verify(env):
    (did, *_), (x, y) = _kullanim(env)
    r, by, _ = _verdict_for(env, did, {x: "Price 20 CHF per month for regression testing services"}, {x: ["Price 20 CHF per month for regression testing services"]})
    assert by[x]["dogrulama"] != "DOGRULANDI"


def test_r2_3_an_old_verdict_never_survives_a_run_without_its_own_quote(env):
    (did, *_), (x, y) = _kullanim(env)
    items = autonomy.work_items(env.conn)
    for w in items:
        if w.get("decision_id") == did:
            for c in w["iddialar"]:
                if c["id"] == x:
                    c.update(dogrulama="DOGRULANDI", alinti="Testwerk AG awarded", dogrulama_kaynagi="kod (sayfa açıldı)")
    autonomy._save(env.conn, autonomy.WORK_KEY, items)
    r, by, _ = _verdict_for(env, did, {}, {x: ["Testwerk AG awarded the contract"]})                  # model bu iddia için sonuç yazmadı
    assert by[x]["dogrulama"] == "DOGRULANMADI" and not by[x].get("alinti") and r["verdict"] == "ARAC_DOGRULAYAMADI"
    assert env.conn.execute("SELECT COUNT(*) FROM memory_records").fetchone()[0] == 0


def test_r2_4_tool_attempts_per_claim_are_capped(env):
    (did, *_), (x, y) = _kullanim(env)
    items = autonomy.work_items(env.conn)
    use = next(w for w in items if w.get("decision_id") == did)
    use["onceki_gorevler"] = ["T-1", "T-2"]                                                        # iki deneme zaten düştü
    autonomy._save(env.conn, autonomy.WORK_KEY, items)
    r, by, item = _verdict_for(env, did, {}, {})                                                    # üçüncü deneme de çıktısız
    assert r["verdict"] == "ARAC_DOGRULAYAMADI" and x in item["kapsanan"] and not item.get("gecici")
    assert "deneme sınırı" in by[x]["dogrulama_notu"]
    assert x in autonomy.covered_claims(autonomy.work_items(env.conn), env.clock.now_ms() + 10 * DAY)   # bir daha açılmaz
    assert autonomy.tool_attempts(autonomy.work_items(env.conn), x) >= autonomy.MAX_TOOL_ATTEMPTS


def test_r2_4_repeated_task_failure_closes_the_step(env):
    (did, *_), (x, y) = _kullanim(env)
    items = autonomy.work_items(env.conn)
    use = next(w for w in items if w.get("decision_id") == did)
    use["onceki_gorevler"] = ["T-1", "T-2"]
    autonomy._save(env.conn, autonomy.WORK_KEY, items)
    r = autonomy.apply_ticari(env.conn, env.clock, did, "", task_state="FAILED", goal_id=GOAL)
    item = next(w for w in autonomy.work_items(env.conn) if w["id"] == use["id"])
    assert r["verdict"] == "ARAC_DOGRULAYAMADI" and item["durum"] == "TAMAM" and x in item["kapsanan"]


def test_r2_5_url_fragment_is_rejected(env):
    cat, c = _cat_claim(env)
    r = T.validate(env.conn, cat, c, _choice(c["id"], arac="fetch:SRC-FRANKFURTER", params={"url": "https://api.frankfurter.dev/v2/rates?base=EUR#gizli"}), "x hizmet")
    assert not r["ok"] and "#" in r["neden"]


def test_r2_6_prior_result_is_reused_only_for_the_same_target_and_payload_and_while_fresh(env, monkeypatch):
    from apps.local_controller import daemon
    _api_signed(env)
    tid, tok = env.running_task(owner_domain="VENTURES", requested_effects=["read_query"])
    a0, tok = _ted_action(env, monkeypatch, tid, tok, "arac-X", "Award to Testwerk AG")
    gw_core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse, home=env.home, gateway=env.gw)
    daemon._action_result_item(gw_core, {"task_id": tid, "token": tok, "worker_id": "w1", "action_id": a0})
    autonomy._save(env.conn, autonomy.WORK_KEY, [{"id": "W", "is": "arac_kullanimi", "durum": "ACIK", "at_ms": 0, "secimler": [{"key": "arac-X", "claim_id": "X"}]}])
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse, home=env.home)
    pay = {"target": "ted:/v3/notices/search", "target_type": "public_api_endpoint", "data_class": "PUBLIC", "query": {"query": "FT~\"x\"", "fields": ["notice-title"]},
           "purpose": "ticari iddianın kamu kaydıyla bağımsız doğrulaması"}
    plan = lambda p: [{"op": "action", "key": "arac-X", "tool": "api.read_query", "target": "ted:/v3/notices/search", "account": "public", "as": "a0", "payload": p},  # noqa: E731
                      {"op": "model", "key": "ticari", "items": ["$a0"]}]
    assert not any(o["op"] == "action" for o in rhythm._reuse_prior_actions(core, "W", plan(pay), [tid]))          # aynı hedef + gövde: yeniden kullanılır
    other = dict(pay, query={"query": "FT~\"y\"", "fields": ["notice-title"]})
    assert any(o["op"] == "action" for o in rhythm._reuse_prior_actions(core, "W", plan(other), [tid]))           # gövde farklı: yeniden çalışır
    env.clock.advance(8 * DAY)
    assert any(o["op"] == "action" for o in rhythm._reuse_prior_actions(core, "W", plan(pay), [tid]))             # 7 günden eski: yeniden çalışır


# ---- üçüncü inceleme: özne bağı aşırı katıydı; görünmez biçim karakteri
def test_subject_terms_handle_glued_names_public_suffix_and_short_hosts():
    from domains.core import tool_choice as T
    c = {"iddia": "Competitor X charges £99/month for bill validation", "kaynak": "https://www.competitorx.com/pricing"}
    terms = T.subject_terms(c)
    assert "competitorx" in terms
    assert T.mentions_subject("Competitor X: Pro plan £99 per month", terms)
    uk = {"iddia": "Acme Billing charges £49/month", "kaynak": "https://www.acmebilling.co.uk/prices"}
    assert "acmebilling" in T.subject_terms(uk) and T.registered_label("www.acmebilling.co.uk") == "acmebilling"
    assert "wixplans" not in T.subject_terms({"iddia": "plan $17", "kaynak": "https://www.wix.com/plans"})
    assert not ({"and", "one"} & T.subject_terms({"iddia": "x", "kaynak": "https://the-one-and-only.com"}))
    assert not T.mentions_subject("Price 20 CHF per month", {"testwerk"})


def test_own_source_page_implies_subject_but_other_hosts_do_not():
    from domains.core import tool_choice as T
    c = {"id": "K1", "iddia": "Competitor X charges £99/month", "kaynak": "https://www.competitorx.com/pricing"}
    own = {"claim_id": "K1", "tool": "apify.run_actor", "payload": {"target_type": "apify_actor", "input": {"query": "https://www.competitorx.com/pricing"}}}
    other = {"claim_id": "K1", "url": "https://api.crossref.org/works?query=competitor"}
    generic = {"iddia": "plan £5", "kaynak": "https://shop.example/x"}
    assert T.own_source_page(c, own) is True
    assert T.own_source_page(c, other) is False
    assert T.own_source_page(c, None) is False
    assert T.own_source_page(dict(generic, id="K2"), {"url": "https://other.example/y"}) is False
    shop = {"id": "K3", "iddia": "Acme plan £5", "kaynak": "https://acme.myshopify.com/pages/pricing"}
    assert T.own_source_page(shop, {"url": "https://other.myshopify.com/pricing"}) is False      # çok kiracılı barındırıcı
    assert T.own_source_page(c, {"url": "https://www.competitorx.net/pricing"}) is False         # farklı üst alan
    assert T.own_source_page(c, {"tool": "apify.run_actor", "url": "https://competitorx.com/pricing"}) is True   # yalnız www. farkı


def test_zero_width_characters_in_params_are_rejected(env):
    from domains.core import tool_choice as T
    claim = {"id": "K1", "iddia": "Acme Testing charges $99", "kaynak": "https://acme.example/pricing"}
    assert T._public_only(env.conn, ["ac​me"], {"ac", "me", "acme"}, claim) == "parametrede görünmez biçim karakteri var"


def test_generic_marketing_words_from_live_claims_are_not_subjects():
    from domains.core import tool_choice as T
    t = T.subject_terms({"iddia": "Kodus Managed QA tek plan olarak $2.000/ay.", "kaynak": "https://kodus.io/managed-qa"})
    assert "kodus" in t and "managed" not in t
    assert not T.mentions_subject("Fully managed automation at scale", t)


def _page(url):
    return {"claim_id": "K1", "tool": "apify.run_actor", "payload": {"target_type": "apify_actor", "input": {"query": url}}}


@pytest.mark.parametrize("url", [
    "https://evil.vercel.app/pricing", "https://x.com/acme/status/1", "https://u.substack.com/p/price", "https://acme.myshopify.com/pages/pricing",
    "https://www.producthunt.com/products/acme", "https://acme.github.io/pricing", "https://203.0.113.7/pricing", "https://u:p@acme.com/pricing",
    "https://acme.com:8443/pricing", "https://xn--bcher-kva.example/preise",
])
def test_own_source_page_never_vouches_for_shared_hosts_platforms_ip_userinfo_or_ports(url):
    """MBS-013 inceleme #2: herkesin sayfa açabildiği ana bilgisayarda eşitlik öznenin kanıtı değildir."""
    from domains.core import tool_choice as T
    assert T.own_source_page({"id": "K1", "iddia": "Acme plan £5", "kaynak": url}, _page(url)) is False


def test_own_source_page_only_for_the_page_tool_not_fetch_or_api_hosts():
    from domains.core import tool_choice as T
    c = {"id": "K1", "iddia": "Acme Studio costs 0.93 CHF", "kaynak": "https://api.frankfurter.dev/v2/rates?base=EUR&quotes=CHF"}
    assert T.own_source_page(c, {"claim_id": "K1", "tur": "fetch", "source_id": "SRC-FRANKFURTER", "url": "https://api.frankfurter.dev/v2/rates?base=EUR"}) is False
    own = {"id": "K2", "iddia": "Acme Analytics plan £5", "kaynak": "https://acme-analytics.com/pricing"}
    assert T.own_source_page(own, _page("https://acme-analytics.com/pricing")) is True        # olumlu denetim: gerçek kendi sayfası


@pytest.mark.parametrize("text", [
    "software " + chr(0x2800) + chr(0x2801),        # Braille: karakter başına 8 bit
    "software" + chr(0x0301),                       # birleşik işaret (Mn)
    "software ★☆",                                   # simge
    "software " + chr(0xFE0F),                      # değişken seçici
    "software 😀",
])
def test_non_token_characters_cannot_carry_data_into_params(env, text):
    """MBS-013 inceleme #1: belirteç sözlüğü yalnız harf/rakam dizilerini görür; geri kalan karakterler izin listesinde olmalı."""
    from domains.core import tool_choice as T
    claim = {"id": "K1", "iddia": "Acme software charges $99", "kaynak": "https://acme.example/pricing"}
    why = T._public_only(env.conn, [text], {"software", "acme", "charges"}, claim)
    assert why and ("izin verilmeyen karakter" in why or "görünmez biçim" in why)


def test_letter_case_pattern_cannot_carry_bits_but_plain_and_claim_forms_pass(env):
    from domains.core import tool_choice as T
    claim = {"id": "K1", "iddia": "HubSpot software charges $99", "kaynak": "https://hubspot.example/pricing"}
    vocab = {"hubspot", "software", "charges"}
    assert T._public_only(env.conn, ["SoFtWaRe"], vocab, claim) is not None
    assert T._public_only(env.conn, ["sOFTWARE"], vocab, claim) is not None
    for ok in ("software", "Software", "SOFTWARE", "HubSpot software", "hubspot"):
        assert T._public_only(env.conn, [ok], vocab, claim) is None, ok


def test_plain_punctuation_and_non_latin_letters_still_pass(env):
    """Olumlu denetim: izin listesi meşru sorguları bozmaz (tire, nokta, Türkçe/Almanca harf, CJK harf)."""
    from domains.core import tool_choice as T
    claim = {"id": "K1", "iddia": "Müller-Lüdenscheid GmbH kostet 99 CHF; 東京 office", "kaynak": "https://mueller.example/preise"}
    vocab = {"müller", "lüdenscheid", "gmbh", "kostet", "chf", "東京", "office"}
    assert T._public_only(env.conn, ["Müller-Lüdenscheid GmbH", "東京 office", "99"], vocab, claim) is None


def test_page_tool_rejects_userinfo_ports_and_non_ascii_in_url(env):
    from domains.core import tool_choice as T
    for bad in ("https://u:p@acme.example/pricing", "https://acme.example:8443/pricing", "https://acme.example/pri" + chr(0x200B) + "cing"):
        claim = {"id": "K1", "iddia": "Acme plan £5", "kaynak": bad}
        sel = {"claim_id": "K1", "arac": "apify.run_actor:apify/rag-web-browser", "params": {"url": bad}, "gerekce": "kendi sayfası"}
        cat = [{"id": "apify.run_actor:apify/rag-web-browser", "tur": "action", "tool": "apify.run_actor", "target": "apify/rag-web-browser", "_account": "apify_account"}]
        assert T.validate(env.conn, cat, claim, sel, "Acme")["ok"] is False, bad


def test_selection_for_a_missing_claim_is_refused_not_crashed(env):
    from domains.core import tool_choice as T
    assert T.validate(env.conn, [], {}, {"claim_id": None, "arac": "yok"}, "x")["ok"] is False


def test_review2_bad_port_is_refused_not_raised_and_pypi_passes_and_punctuation_runs_fail(env):
    from domains.core import tool_choice as T
    for bad in ("https://a.com:abc/x", "https://a.com:99999/x", "https://[::1/x"):
        c = {"id": "K1", "iddia": "Acme plan £5", "kaynak": bad}
        assert T.own_source_page(c, _page(bad)) is False
        sel = {"claim_id": "K1", "arac": "apify.run_actor:apify/rag-web-browser", "params": {"url": bad}, "gerekce": "x"}
        cat = [{"id": "apify.run_actor:apify/rag-web-browser", "tur": "action", "tool": "apify.run_actor", "target": "apify/rag-web-browser", "_account": "apify_account"}]
        assert T.validate(env.conn, cat, c, sel, "Acme")["ok"] is False
    claim = {"id": "K1", "iddia": "requests library has a CVE", "kaynak": "https://pypi.example/requests"}
    vocab = {"requests", "library", "has", "cve", "pypi"}
    assert T._public_only(env.conn, ["PyPI", "requests"], vocab, claim, {"PyPI"}) is None           # belgedeki birebir biçim
    assert T._public_only(env.conn, ["software !#$%&'()*+"], {"software"}, claim) is not None        # noktalama dizisi
    assert T._public_only(env.conn, [" ".join(["requests"] * 41)], vocab, claim) is not None         # belirteç sınırı


def test_own_source_page_requires_host_label_named_in_claim_text():
    from domains.core import tool_choice as T
    for url in ("https://acme.ghost.io/pricing", "https://acme.typedream.site/p", "https://linktr.ee/acme", "https://t.me/acme"):
        assert T.own_source_page({"id": "K1", "iddia": "Acme plan £5", "kaynak": url}, _page(url)) is False, url
    assert T.own_source_page({"id": "K1", "iddia": "Competitor X charges £99", "kaynak": "https://competitorx.com/p"}, _page("https://competitorx.com/p")) is True


def test_full_field_lists_do_not_hit_egress_caps_but_free_text_still_does(env):
    """Olumlu denetim (MBS-013): şemanın sabit alan adları ve enum değerleri bilgi taşıyamaz; sınırlar yalnız serbest metne uygulanır."""
    from domains.core import tool_choice as T
    from kernel.capability_factory import public_api as P
    claim = {"id": "K1", "iddia": "Acme software contract award notice for testing services", "kaynak": "https://acme.example/x"}
    usa = {"filters": {"keywords": ["software testing"], "award_type_codes": ["A", "B", "C", "D"]}, "fields": list(P.USA_FIELDS), "limit": 10}
    ted = {"query": 'FT~"software testing" AND PD>=20260101', "fields": list(P.TED_FIELDS), "limit": 10}
    for ep, params in (("usaspending:/api/v2/search/spending_by_award/", usa), ("ted:/v3/notices/search", ted)):
        assert not P.check(ep, params)
        texts, bound = T._leaves(params) + T._keys(params), T.schema_enums(P.ENDPOINTS[ep]["schema"])
        vocab = T._tokens(claim) | T._tokens(P.ENDPOINTS[ep]) | T.SYNTAX | {t.casefold() for x in bound for t in T.TOKEN.findall(x)} | {"20260101", "ft", "pd"}
        why = T._public_only(env.conn, texts, vocab, claim, {t for x in bound for t in T.TOKEN.findall(x)}, bound)
        assert why is None or "belirteç var" in why, (ep, why)        # sınır (belirteç/noktalama) nedeniyle REDDEDİLMEZ
    long_q = {"query": " ".join(["software"] * 41), "fields": ["notice-title"]}
    assert "belirteç sınırı" in (T._public_only(env.conn, T._leaves(long_q) + T._keys(long_q), {"software"}, claim, set(),
                                                  T.schema_enums(P.ENDPOINTS["ted:/v3/notices/search"]["schema"])) or "")


def test_review3_bad_ipv6_url_refused_tenant_subdomain_not_own_page_and_enum_sequence_capped(env):
    from domains.core import tool_choice as T
    bad = "https://[abc/x"
    sel = {"claim_id": "K1", "arac": "apify.run_actor:apify/rag-web-browser", "params": {"url": bad}, "gerekce": "x"}
    cat = [{"id": "apify.run_actor:apify/rag-web-browser", "tur": "action", "tool": "apify.run_actor", "target": "apify/rag-web-browser", "_account": "apify_account"}]
    assert T.validate(env.conn, cat, {"id": "K1", "iddia": "Acme plan £5", "kaynak": bad}, sel, "Acme")["ok"] is False
    for url in ("https://acme.ghost.io/p", "https://pricing.acme.com/p"):
        assert T.own_source_page({"id": "K1", "iddia": "Ghost Acme plan £5", "kaynak": url}, _page(url)) is False, url
    assert T.own_source_page({"id": "K1", "iddia": "Acme plan £5", "kaynak": "https://acme.co.uk/p"}, _page("https://acme.co.uk/p")) is True
    bound = {"PyPI", "npm", "Go"}
    claim = {"id": "K1", "iddia": "requests has a CVE", "kaynak": "https://x.example"}
    assert "sabit değer" in (T._public_only(env.conn, ["PyPI", "npm", "PyPI"], {"pypi", "npm"}, claim, {"PyPI"}, bound) or "")
