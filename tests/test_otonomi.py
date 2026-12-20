"""MBS-003A otonomi döngüsü: kendi durumundan eksiklik → karar → olağan yoldan görev → kodla doğrulama → sonuç + ders → sonraki karar.

Sınır: bu testler yalıtılmış ortamdadır ve sahte model kullanır; canlı otonomi ya da modelin karar kalitesi kanıtı değildir.
"""
import json
import os
import subprocess
import sys

from domains.core import autonomy, focus, selfreview
from kernel import rhythm
from tests.fake_model import provider_record
from tests.proc import ROOT, wait_until
from tests.test_rhythm import core_of

DAY = 86_400_000


def seed(env, n=12, old_days=10):
    recs = [{"improvement_id": f"GEL-TEST-{i:02d}", "title": f"Deneme önerisi numara {i:02d}", "area": "CORE", "why": f"Kanıt satırı [K{i + 1}] bunu gösteriyor, ayrıntı.",
             "expected_effect": "ölçülebilir küçük etki", "effort": "S", "first_step": "ilk adımı yerel olarak yaz", "needs_user": "kullanıcı varlığı gerekir" if i == 3 else None}
            for i in range(n)]
    assert selfreview.store(env.conn, env.clock, recs, task_id=None, actor="test") == n
    env.conn.execute("UPDATE improvements SET created_ms=created_ms-? WHERE improvement_id<'GEL-TEST-06'", (old_days * DAY,))   # ilk altısı eski
    env.conn.commit()


def rhythms(env, minutes=10):
    base = {"version": 1, "goal_id": "GOAL-CORE-DEMO", "domain": "CORE", "cadence": {"every": "interval", "minutes": minutes}, "enabled": True}
    env.control("rhythm.register", {"record": base | {"rhythm_id": "RTM-OTONOMI", "generator": "otonomi", "max_cost_rappen_per_run": 0,
                                                       "purpose": "Kendi durumundan tespit edilen eksikliği karar ve göreve çevirmek (MBS-003A)."}})
    env.control("rhythm.register", {"record": base | {"rhythm_id": "RTM-OTONOMI-ISLE", "generator": "otonomi_isle", "max_cost_rappen_per_run": 0, "after": "RTM-OTONOMI",
                                                       "purpose": "Otonomi görevinin çıktısını kodla doğrulayıp sonuç, ders ve sonraki kararı yazmak."}})


GOOD = json.dumps({"kararlar": [
    {"improvement_id": "GEL-TEST-00", "etiket": "SURESI_DOLDU", "neden": "10 günlük ve kanıtta artık karşılığı yok"},
    {"improvement_id": "GEL-TEST-01", "etiket": "YINELENEN", "of": "GEL-TEST-02", "neden": "GEL-TEST-02 ile aynı işi söylüyor"},
    {"improvement_id": "GEL-TEST-03", "etiket": "KULLANICI_BEKLIYOR", "neden": "kullanıcının varlığına bağlı"},
    {"improvement_id": "GEL-TEST-04", "etiket": "KABUL", "neden": "bence kabul edilmeli artık"},                 # izinsiz: yazılamaz
    {"improvement_id": "GEL-TEST-09", "etiket": "SURESI_DOLDU", "neden": "eski görünüyor ama aslında yeni"},     # 7 günden genç: kod reddeder
    {"improvement_id": "GEL-YOK-99", "etiket": "YINELENEN", "of": "GEL-TEST-02", "neden": "var olmayan öneri"},
    {"improvement_id": "GEL-TEST-05", "etiket": "GELISTIRICI_BEKLIYOR", "neden": "çekirdek kod değişikliği gerekiyor"},
    {"improvement_id": "GEL-TEST-07", "etiket": "KALSIN", "neden": "geçerli"}]}, ensure_ascii=False)


def test_gap_becomes_one_decision_and_one_task_and_rerun_creates_nothing(env):
    seed(env)
    rhythms(env)
    core = core_of(env)
    runs = rhythm.tick(core)
    assert [(r["rhythm_id"], r["status"]) for r in runs] == [("RTM-OTONOMI", "CREATED")]
    tid = json.loads(runs[0]["task_ids_json"])[0]
    d = autonomy.open_decision(env.conn)
    assert d and tid == autonomy.task_id_for(d["decision_id"]) and "12/12" in d["reason"]
    task = env.pulse.get_task(tid)
    assert task["requested_effects"] == ["model_call"] and task["external_communication"] is False and task["goal_id"] == "GOAL-CORE-DEMO"
    env.clock.advance(11 * 60_000)                        # yeni dönem: açık karar varken ikinci karar ya da görev açılmaz
    rhythm.tick(core)
    assert env.conn.execute("SELECT COUNT(*) FROM tasks WHERE task_id LIKE 'TASK-OTONOMI-%'").fetchone()[0] == 1
    assert env.conn.execute("SELECT COUNT(*) FROM decisions WHERE title=?", (autonomy.TITLE,)).fetchone()[0] == 1


def test_no_gap_no_work(env):
    seed(env, n=5)
    rhythms(env)
    assert rhythm.tick(core_of(env))[0]["task_ids_json"] == "[]"
    assert autonomy.open_decision(env.conn) is None


def test_quota_check_holds_the_task_like_any_other(env):
    """Görev olağan yoldan geçer: MENTIS'in günlük Claude payı doluyken alınmaz, pay açılınca alınır."""
    from apps.local_controller.daemon import plan_created
    seed(env)
    rhythms(env)
    rhythm.tick(core_of(env))
    plan_created(SimpleCore(env))
    env.conn.execute("INSERT INTO meta (key, value) VALUES ('claude_budget', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps({"input_tokens_per_day": 0}),))
    env.conn.commit()
    assert env.pulse.claim_next("w1") is None
    env.conn.execute("UPDATE meta SET value=? WHERE key='claude_budget'", (json.dumps({"input_tokens_per_day": 10_000}),))
    env.conn.commit()
    c = env.pulse.claim_next("w1")
    assert c and c["task_id"].startswith("TASK-OTONOMI-")


class SimpleCore:
    def __init__(self, env):
        self.conn, self.clock, self.keys, self.pulse = env.conn, env.clock, env.keys, env.pulse


def test_code_applies_only_safe_marks_closes_decision_and_rerun_has_no_side_effect(env):
    seed(env)
    rhythms(env)
    rhythm.tick(core_of(env))
    did = autonomy.open_decision(env.conn)["decision_id"]
    r = autonomy.apply(env.conn, env.clock, did, GOOD, task_state="COMPLETED")
    assert sorted(r["applied"]) == [("GEL-TEST-00", "SURESI_DOLDU"), ("GEL-TEST-01", "YINELENEN"), ("GEL-TEST-03", "KULLANICI_BEKLIYOR"), ("GEL-TEST-05", "GELISTIRICI_BEKLIYOR")]
    assert len(r["rejected"]) == 3 and r["kept"] == 1 and r["before"] == 12 and r["after"] == 8 and r["met"]
    assert {s for (s,) in env.conn.execute("SELECT status FROM improvements").fetchall()} == {"ONERI"}          # kabul/ret yazılmadı; hiçbir şey silinmedi
    assert env.conn.execute("SELECT COUNT(*) FROM improvements").fetchone()[0] == 12
    d = dict(env.conn.execute("SELECT * FROM decisions WHERE decision_id=?", (did,)).fetchone())
    assert d["closed_ms"] and d["outcome"].startswith("ÖLÇÜT KARŞILANDI") and "kod kurallarını ihlal" in d["lesson"]
    assert r["next_decision"] and "öz değerlendirme yeniden öneri" in env.conn.execute("SELECT title FROM decisions WHERE decision_id=?", (r["next_decision"],)).fetchone()[0]
    # sonraki karar gerçek etki: kuyruk açıldı, öz değerlendirme yeni öneri kaydedebiliyor
    assert selfreview.store(env.conn, env.clock, [{"improvement_id": "GEL-YENI-01", "title": "Yeni bir gelişim önerisi", "area": "CORE", "why": "Kanıt [K1] gösteriyor bunu.",
                                                   "expected_effect": "küçük etki", "effort": "S", "first_step": "yerel adımı yaz"}], task_id=None, actor="test") == 1
    again = autonomy.apply(env.conn, env.clock, did, GOOD, task_state="COMPLETED")          # yinelenen işleme: yeni işaret yok, karar ikinci kez kapanmaz
    assert again["applied"] == [] and again["closed"] is False
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='selfreview.lifecycle'").fetchone()[0] == 4
    assert selfreview.clear_lifecycle(env.conn, env.clock, "GEL-TEST-00", actor="user") and selfreview.open_count(env.conn) == 10   # geri alınabilir
    hist = json.loads(env.conn.execute("SELECT record_json FROM improvements WHERE improvement_id='GEL-TEST-00'").fetchone()[0])["yasam_gecmisi"]
    assert [h["durum"] for h in hist] == ["SURESI_DOLDU", "GERI_ALINDI"]


def test_failed_task_closes_decision_as_failure_and_waits_cooldown(env):
    seed(env)
    rhythms(env)
    rhythm.tick(core_of(env))
    did = autonomy.open_decision(env.conn)["decision_id"]
    r = autonomy.apply(env.conn, env.clock, did, "", task_state="FAILED")
    assert not r["met"] and r["applied"] == [] and r["after"] == 12
    assert env.conn.execute("SELECT outcome FROM decisions WHERE decision_id=?", (did,)).fetchone()[0].startswith("BAŞARISIZ")
    assert autonomy.plan_task(env.conn, env.clock, env.keys, autonomy.detect(env.conn, env.clock.now_ms())) is None       # soğuma süresi
    assert any("kullanıcı paketine" in d["title"] for d in focus.listing(env.conn)["decisions"])


def test_end_to_end_serve_runs_the_loop_through_pulse_and_model_gateway_without_a_human(renv, tmp_path):
    """Kimse görev açmadan: ritim → pulse (izin, pay) → işçi → Model Gateway (sahte model) → kod doğrulaması → sonuç, ders, sonraki karar."""
    env = renv
    env.control("model_provider.register", {"record": provider_record("claude_code_cli", allowed_data_classes=["PUBLIC", "INTERNAL", "CONFIDENTIAL"])})
    env.grant("PERM-MODEL", resource={"provider": "claude_code_cli", "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]},
              actions_allowed=["model_call"], data={"external_transfer": True, "maximum_sensitivity": "CONFIDENTIAL"})
    seed(env)
    rhythms(env)
    env.conn.commit()
    script, log = tmp_path / "script.json", tmp_path / "log.jsonl"
    script.write_text(json.dumps([GOOD]))
    penv = {**os.environ, **env.proc_env(), "MENTIS_TEST_MODE": "1", "MENTIS_NO_UI": "1", "MENTIS_RHYTHM_CHECK_MS": "200", "MENTIS_TICK_MS": "50",
            "MENTIS_FAKE_MODELS": "claude_code_cli", "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_FAKE_MODEL_LOG": str(log), "PYTHONPATH": str(ROOT)}
    p = subprocess.Popen([sys.executable, "-m", "apps.cli.main", "--home", str(env.home), "serve"], env=penv, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        wait_until(lambda: env.conn.execute("SELECT 1 FROM rhythm_runs WHERE rhythm_id='RTM-OTONOMI-ISLE' AND status='DONE'").fetchone() is not None, 90,
                   "otonomi döngüsü kendiliğinden tamamlanmadı")
    finally:
        p.terminate()
        try:
            p.wait(20)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(5)
        out = p.stderr.read()
        for f in (p.stdout, p.stderr):
            f.close()
    env.conn.rollback()
    run = env.conn.execute("SELECT * FROM rhythm_runs WHERE rhythm_id='RTM-OTONOMI-ISLE'").fetchone()
    dbg = [dict(r) for r in env.conn.execute("SELECT task_id, state, json_extract(record_json,'$.last_reason') lr FROM tasks")] + \
          [dict(r) for r in env.conn.execute("SELECT state, last_reason, data_class FROM model_calls")] + \
          [dict(r) for r in env.conn.execute("SELECT outcome FROM decisions WHERE outcome IS NOT NULL")]
    assert "ölçüt karşılandı" in run["summary"] and json.loads(run["task_ids_json"]), (run["summary"], dbg, out[-1500:])
    tid = json.loads(run["task_ids_json"])[0]
    assert env.conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()[0] == "COMPLETED"
    call = env.conn.execute("SELECT state, provider_id, data_class, permission_id FROM model_calls WHERE task_id=?", (tid,)).fetchone()
    assert tuple(call) == ("SUCCEEDED", "claude_code_cli", "CONFIDENTIAL", "PERM-MODEL")                                # Gateway üzerinden, izinle
    assert selfreview.open_count(env.conn) == 8
    assert {s for (s,) in env.conn.execute("SELECT status FROM improvements").fetchall()} == {"ONERI"}
    closed = env.conn.execute("SELECT outcome, lesson FROM decisions WHERE title=? AND closed_ms IS NOT NULL", (autonomy.TITLE,)).fetchone()
    assert closed and closed["outcome"].startswith("ÖLÇÜT KARŞILANDI") and closed["lesson"]
    assert env.conn.execute("SELECT COUNT(*) FROM decisions WHERE title LIKE 'Otonomi[oneri_kuyrugu] sonrası:%'").fetchone()[0] == 1
    assert env.conn.execute("SELECT COUNT(*) FROM tasks WHERE task_id LIKE 'TASK-OTONOMI-%'").fetchone()[0] == 1          # tekrar yok
    assert sum(1 for _ in open(log)) == 1                                                                               # tek model çağrısı


def test_failed_task_with_output_applies_no_marks(env):
    seed(env)
    rhythms(env)
    rhythm.tick(core_of(env))
    did = autonomy.open_decision(env.conn)["decision_id"]
    r = autonomy.apply(env.conn, env.clock, did, GOOD, task_state="FAILED")
    assert r["applied"] == [] and r["after"] == 12 and not r["met"]
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='selfreview.lifecycle'").fetchone()[0] == 0


def test_model_cannot_empty_the_queue_by_marking_everything(env):
    seed(env)
    rhythms(env)
    rhythm.tick(core_of(env))
    did = autonomy.open_decision(env.conn)["decision_id"]
    greedy = json.dumps({"kararlar": [{"improvement_id": f"GEL-TEST-{i:02d}", "etiket": "KULLANICI_BEKLIYOR" if i in (0, 2) else "GELISTIRICI_BEKLIYOR",
                                       "neden": "hepsini işaretle, kuyruk boşalsın"} for i in range(12)]})
    r = autonomy.apply(env.conn, env.clock, did, greedy, task_state="COMPLETED")
    assert len(r["applied"]) <= autonomy.MAX_MARKS_PER_RUN and r["after"] >= 12 - autonomy.MAX_MARKS_PER_RUN
    assert all(lab != "KULLANICI_BEKLIYOR" or iid == "GEL-TEST-03" for iid, lab in r["applied"])     # yalnız kaydında kullanıcı ihtiyacı yazılı olan
    assert any("kullanıcı ihtiyacı yazılı değil" in x for x in r["rejected"]) and any("işaret sınırı" in x for x in r["rejected"])
    detail = env.conn.execute("SELECT detail_json FROM audit_log WHERE kind='selfreview.lifecycle' LIMIT 1").fetchone()[0]
    assert "hepsini işaretle" not in detail                                                          # model metni denetim kaydına girmez


# ================================================================ MBS-003A.2 — yürütme sınıfları ve ticari doğrulama (SENTETİK veri)
FOCUS_ITEMS = ["Kullanıcıdan 3 varlığını alıp 'neden bizden' alanını doldurmak; DENEME-SAAS için önceden yazılmış eşikle masa başı sınama yapıp tarihli devam/öldür kararı vermek",
               "Görev alınırken kota ve izin ön kontrolünü uygulamak (GEL-TEST-05)",
               "Yeni bir pazarlama otomasyonu fikrini düşünmek"]


def venture(env, vid="VEN-DENEME-SAAS", stage="FIKIR", summary="Küçük SaaS işletmeleri için yönetilen sürekli kabul ve regresyon testi hizmeti"):
    rec = {"venture_id": vid, "name": summary, "summary": summary + ". Teslim modülü var; ödeyen grup gösterilmedi.", "stage": stage, "assumptions": {"price_chf": {"low": 50, "expected": 120, "high": 250, "basis": "ASSUMPTION"}}}
    env.conn.execute("INSERT INTO ventures (venture_id, version, record_json, stage, origin, created_ms, updated_ms) VALUES (?,?,?,?,?,?,?)",
                     (vid, 1, json.dumps(rec), stage, "MODEL", env.clock.now_ms(), env.clock.now_ms()))
    env.conn.commit()


def focus_row(env, items, n=1):
    for i in range(n):
        env.conn.execute("INSERT INTO focus_log (focus_id, phase, top_json, drop_text, reason, metric, prior_outcome, task_id, created_ms) VALUES (?,?,?,?,?,?,?,?,?)",
                         (f"ODK-T{env.clock.now_ms()}-{i}-{len(items)}-{abs(hash(items[0])) % 10**6}", "sina", json.dumps(items, ensure_ascii=False), "x", "gerekçe metni yeterince uzun", "ölçüt", "ilk", None, env.clock.now_ms() + i))
    env.conn.commit()


def test_focus_items_are_split_and_classified_by_code_and_rerun_adds_nothing(env):
    seed(env)
    venture(env)
    focus_row(env, FOCUS_ITEMS, n=3)
    added = autonomy.route_focus(env.conn, env.clock)
    items = autonomy.work_items(env.conn)
    by = {w["sinif"]: [x for x in items if x["sinif"] == w["sinif"]] for w in items}
    assert added == {"A": 1, "B": 2, "C": 1}
    a = by["A"][0]
    assert a["tur"] == autonomy.TICARI and a["hedef"] == "VEN-DENEME-SAAS" and len(a["odaklar"]) == 3      # üç odakta geçti → önem
    assert "Kullanıcıdan" in by["C"][0]["metin"] and autonomy.decision_packet(env.conn)[0]["id"] == by["C"][0]["id"]
    linked = next(b for b in by["B"] if b.get("bagimlilik") == "GEL-TEST-05")
    assert linked["kok_neden"].startswith("Kanıt satırı") and linked["kabul"] and not linked["eksik"]
    assert any(b.get("eksik") and "şablonu yok" in b["gerekce"] for b in by["B"])                           # şablonsuz iş A sayılmaz
    assert autonomy.route_focus(env.conn, env.clock) == {"A": 0, "B": 0, "C": 0} and len(autonomy.work_items(env.conn)) == 4


def test_model_hint_can_only_make_class_more_cautious_and_stopped_venture_is_not_A(env):
    venture(env, "VEN-DUR-SAAS", stage="DURDURULDU")
    vs = autonomy._ventures(env.conn)
    assert autonomy.classify("DUR-SAAS için fiyat kanıtını doğrula", vs)[0] == "B"                       # durdurulmuş girişim: şablon uygulanmaz
    venture(env)
    vs = autonomy._ventures(env.conn)
    assert autonomy.classify("DENEME-SAAS için fiyat kanıtını doğrula", vs)[0] == "A"
    assert autonomy.classify("DENEME-SAAS için fiyat kanıtını doğrula", vs, model_hint="C")[0] == "C"
    assert autonomy.classify("DENEME-SAAS için müşteriye e-posta gönder ve fiyat doğrula", vs, model_hint="A")[0] == "C"   # dış etki: model A dese de C


REPORT = """1. Kısa yanıt: piyasada bu hizmet satılıyor.
4. Rakipler: Alfa QA aylık 499 GBP https://alfa-qa.example/pricing ; Beta Test 1200 EUR proje https://betatest.example/fiyat ;
Gama 79 USD ay https://gama.example/plans ; ek kaynak https://forum.example/thread/1
{"fiyatlar": [{"saglayici": "Alfa QA", "fiyat": 499, "para": "GBP", "birim": "ay", "kaynak": "https://alfa-qa.example/pricing"},
 {"saglayici": "Beta", "fiyat": 1200, "para": "EUR", "birim": "proje", "kaynak": "https://betatest.example/fiyat"},
 {"saglayici": "Gama", "fiyat": 79, "para": "USD", "birim": "ay", "kaynak": "https://gama.example/plans"},
 {"saglayici": "Uydurma", "fiyat": 10, "para": "CHF", "birim": "ay", "kaynak": "https://yok.example/x"}],
 "odeme_kaniti": "Alfa QA müşteri sayfasında ödeyen 40 şirket listeliyor https://alfa-qa.example/pricing", "hukum": "destekliyor"}"""


def typed(prices=3, pay=True, pay_link_in_body=True):
    """MBS-008 biçiminde rapor: türlü iddialar. Rakip hizmet fiyatları ayrı alan adlarından; bir yazılım abonelik fiyatı (rakip fiyatı sayılmaz)."""
    body, claims = "Rapor.\n", []
    for i, h in enumerate(["alfa-qa", "betatest", "gama"][:prices]):
        u = f"https://{h}.example/pricing"
        body += f"{h} fiyat sayfası {u}\n"
        claims.append({"tur": "rakip_hizmet_fiyati", "iddia": f"{h} aylık paket", "var": True, "kaynak": u, "para": "CHF", "tutar": 400 + i * 100, "donem": "ay"})
    body += "araç https://tool.example/plans\n"
    claims.append({"tur": "yazilim_abonelik_fiyati", "iddia": "Araç X", "var": True, "kaynak": "https://tool.example/plans", "para": "USD", "tutar": 10, "donem": "ay"})
    if pay is True:
        u = "https://alfa-qa.example/customers"
        body += f"müşteriler {u}\n" if pay_link_in_body else ""
        claims.append({"tur": "musteri_odeme_davranisi", "iddia": "Alfa QA 40 ödeyen müşteri listeliyor", "var": True, "kaynak": u})
    elif pay is False:
        claims.append({"tur": "musteri_odeme_davranisi", "iddia": "ödeme kanıtı bulunamadı", "var": False})
    return body + json.dumps({"iddialar": claims, "hukum": "destekliyor"})


def verified(ids, durum="var", alinti="Trusted by 40 paying companies including Example AG"):
    return "Açtım.\n" + json.dumps({"sonuclar": [{"id": i, "durum": durum, "alinti": alinti} for i in ids]})


def _ticari_setup(env):
    seed(env, n=5)
    venture(env)
    focus_row(env, FOCUS_ITEMS, n=2)
    autonomy.route_focus(env.conn, env.clock)
    w = autonomy.pick_ticari(env.conn)
    did, tid, q, plan = autonomy.plan_ticari(env.conn, env.clock, w)
    return w, did, tid, q, plan


def test_ticari_plan_is_public_model_only_and_payment_needs_independent_verification(env):
    w, did, tid, q, plan = _ticari_setup(env)
    assert plan[-1]["provider_id"] == "claude_code_research" and '"iddialar"' in plan[-1]["instruction"] and "VEN-" not in q
    assert autonomy.pick_ticari(env.conn) is None                                                          # açık ticari karar varken ikinci iş yok
    r = autonomy.apply_ticari(env.conn, env.clock, did, typed(), task_state="COMPLETED")
    assert r["verdict"] == "DOGRULAMA" and r["prices"] == 3 and r["evidence"]["verified_payment"] == 0     # ödeme iddiası var ama doğrulanmadı: DEVAM yok
    assert r["evidence"]["by_type"]["yazilim_abonelik_fiyati"] == 1                                         # yazılım fiyatı rakip hizmet fiyatı sayılmadı
    env.clock.advance(DAY)
    w2 = autonomy.pick_ticari(env.conn)
    assert w2["is"] == "dogrulama" and w2["kaynak_karar"] == did
    pay_id = next(c["id"] for c in w2["iddialar"] if c["tur"] == "musteri_odeme_davranisi")
    assert w2["dogrulanacak"][0] == pay_id                                                                  # en değerli iddia (ödeme) önce
    did2, _, _, plan2 = autonomy.plan_ticari(env.conn, env.clock, w2)
    assert plan2[-1]["provider_id"] == "claude_code_research" and "https://alfa-qa.example/customers" in plan2[-1]["instruction"]
    r2 = autonomy.apply_ticari(env.conn, env.clock, did2, verified([pay_id]), task_state="COMPLETED")
    assert r2["verdict"] == "DEVAM" and r2["evidence"]["verified_payment"] == 1
    nxt = next(x for x in autonomy.work_items(env.conn) if x.get("kaynak_karar") == did2)
    assert nxt["sinif"] == "A" and nxt["is"] == "soru_taslagi" and nxt["bilinmeyen"] == "farklilasma"     # şablon yok diye geliştiriciye düşmez
    d = env.conn.execute("SELECT outcome, lesson, closed_ms FROM decisions WHERE decision_id=?", (did2,)).fetchone()
    assert d["closed_ms"] and "doğrulanmış 1" in d["outcome"] and "sayfa kodla açılmadı" in d["lesson"]
    assert env.conn.execute("SELECT stage FROM ventures WHERE venture_id='VEN-DENEME-SAAS'").fetchone()[0] == "FIKIR"    # aşama değiştirilmedi


def test_verification_that_does_not_quote_the_page_fails_and_payment_is_searched_again(env):
    w, did, tid, q, plan = _ticari_setup(env)
    autonomy.apply_ticari(env.conn, env.clock, did, typed(), task_state="COMPLETED")
    env.clock.advance(DAY)
    w2 = autonomy.pick_ticari(env.conn)
    did2, *_ = autonomy.plan_ticari(env.conn, env.clock, w2)
    by = {c["id"]: c for c in w2["iddialar"]}
    res = [{"id": i, "durum": "var", "alinti": "evet" if by[i]["tur"] == "musteri_odeme_davranisi" else f"Paket {by[i]['tutar']} CHF pro Monat, alles inklusive"}
           for i in w2["dogrulanacak"]]
    r = autonomy.apply_ticari(env.conn, env.clock, did2, "Açtım.\n" + json.dumps({"sonuclar": res}), task_state="COMPLETED")   # ödeme alıntısı yok
    assert r["verdict"] == "YENI_ARASTIRMA" and r["evidence"]["odak"] == "odeme" and r["evidence"]["verified_payment"] == 0
    wrong = [{"id": i, "durum": "var", "alinti": "Paket 999 CHF pro Monat, alles inklusive"} for i in w2["dogrulanacak"]]
    from domains.ventures import evidence as E
    assert all(c["dogrulama"] == E.FAILED for c in E.apply_verification(w2["iddialar"], {x["id"]: x for x in wrong}) if c["id"] in w2["dogrulanacak"])  # tutar alıntıda yoksa


def test_ticari_no_prices_becomes_stop_proposal_for_user_insufficient_becomes_new_research_failure_reopens(env):
    w, did, tid, q, plan = _ticari_setup(env)
    none = "Bakıldı: https://a.example/1 https://b.example/2 https://c.example/3\n" + json.dumps({"fiyatlar": [], "odeme_kaniti": "bulunamadı", "hukum": "curutuyor"})
    assert autonomy.apply_ticari(env.conn, env.clock, did, none, task_state="COMPLETED")["verdict"] == "DURDURMA_ONERISI"
    assert any("durdurma önerisi" in c["metin"] for c in autonomy.decision_packet(env.conn))
    json_only = json.dumps({"fiyatlar": [{"saglayici": "x", "fiyat": 5, "para": "CHF", "kaynak": f"https://{h}.example/p"} for h in "abc"], "odeme_kaniti": "var", "hukum": "destekliyor"})
    w2 = {"id": "OTI-X", "sinif": "A", "tur": autonomy.TICARI, "hedef": "VEN-DENEME-SAAS", "odaklar": ["o"], "durum": "ACIK", "at_ms": 0}
    autonomy._save(env.conn, autonomy.WORK_KEY, autonomy.work_items(env.conn) + [w2])
    env.clock.advance(DAY)
    did2, *_ = autonomy.plan_ticari(env.conn, env.clock, w2)
    r = autonomy.apply_ticari(env.conn, env.clock, did2, json_only, task_state="COMPLETED")                 # bağlantılar yalnız JSON'da: sayılmaz
    assert r["verdict"] == "YENI_ARASTIRMA" and r["prices"] == 0
    env.clock.advance(DAY)
    w3 = next(x for x in autonomy.work_items(env.conn) if x["durum"] == "ACIK" and x["sinif"] == "A")
    did3, *_ = autonomy.plan_ticari(env.conn, env.clock, w3)
    assert autonomy.apply_ticari(env.conn, env.clock, did3, REPORT, task_state="FAILED")["verdict"] == "BAŞARISIZ"
    assert next(x for x in autonomy.work_items(env.conn) if x["id"] == w3["id"])["durum"] == "ACIK"         # başarısız görev işi kapatmaz


def test_mark_reliability_duplicate_needs_similarity_recent_focus_blocks_expiry_and_recheck_reopens(env):
    seed(env)
    env.conn.execute("UPDATE improvements SET status='REDDEDILDI' WHERE improvement_id='GEL-TEST-11'")       # yer aç, farklı öneriyi ekle: kuyruk yine 12
    env.conn.commit()
    selfreview.store(env.conn, env.clock, [{"improvement_id": "GEL-FARKLI-01", "title": "Tamamen başka bir konuda iş", "area": "CORE", "why": "Kanıt [K3] ödeme sağlayıcı entegrasyonu hakkında.",
                                            "expected_effect": "küçük etki", "effort": "S", "first_step": "yerel adımı yaz"}], task_id=None, actor="test")
    focus_row(env, ["GEL-TEST-00 hâlâ önemli, sürdür"])
    rhythms(env)
    rhythm.tick(core_of(env))
    did = autonomy.open_decision(env.conn)["decision_id"]
    text = json.dumps({"kararlar": [{"improvement_id": "GEL-TEST-00", "etiket": "SURESI_DOLDU", "neden": "eski ve geçersiz görünüyor"},
                                    {"improvement_id": "GEL-FARKLI-01", "etiket": "YINELENEN", "of": "GEL-TEST-02", "neden": "aynı iş bence"},
                                    {"improvement_id": "GEL-TEST-03", "etiket": "KULLANICI_BEKLIYOR", "neden": "kullanıcının varlığına bağlı"},
                                    {"improvement_id": "GEL-TEST-01", "etiket": "SURESI_DOLDU", "neden": "10 günlük ve kanıtta karşılığı yok"}]})
    r = autonomy.apply(env.conn, env.clock, did, text, task_state="COMPLETED")
    assert sorted(r["applied"]) == [("GEL-TEST-01", "SURESI_DOLDU"), ("GEL-TEST-03", "KULLANICI_BEKLIYOR")]
    assert any("yakın tarihli odakta" in x for x in r["rejected"]) and any("benzerliği" in x for x in r["rejected"])
    assert any(c.get("oneri") == "GEL-TEST-03" for c in autonomy.decision_packet(env.conn))                # kullanıcı onayı gizlenmedi: pakette
    focus_row(env, ["GEL-TEST-01 yeniden gündemde"])
    env.conn.execute("UPDATE focus_log SET created_ms=created_ms+1000 WHERE top_json LIKE '%GEL-TEST-01%'")
    env.conn.commit()
    assert autonomy.recheck_marks(env.conn, env.clock) == ["GEL-TEST-01"]                                 # yanlış işaret: yeniden açıldı


def test_end_to_end_ticari_validation_runs_from_focus_to_next_decision_without_a_human(renv, tmp_path):
    """SENTETİK: odak kaydı → kod A sınıfı → karar → VENTURES araştırma görevi (pulse, izin, Gateway, PUBLIC) → kodla kabul → DEVAM → sonraki karar."""
    env = renv
    env.control("model_provider.register", {"record": provider_record("claude_code_research", models=[{"model_id": "claude-sonnet-5-5", "pinned_version": "2026-11-01",
                                                                       "input_chf_per_million_tokens": 0, "output_chf_per_million_tokens": 0, "max_output_tokens": 6000}])})
    env.grant("PERM-ARASTIRMA", subject={"domain": "VENTURES", "roles": ["sample_agent"], "goal_ids": ["GOAL-VENTURES-KESIF"]},
              resource={"provider": "claude_code_research", "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]}, actions_allowed=["model_call"])
    env.control("project.register", {"project_id": "VEN-ARASTIRMA", "root_path": str(tmp_path)})
    seed(env, n=5)
    venture(env)
    focus_row(env, FOCUS_ITEMS, n=2)
    base = {"version": 1, "goal_id": "GOAL-VENTURES-KESIF", "domain": "VENTURES", "cadence": {"every": "interval", "minutes": 10}, "enabled": True, "max_cost_rappen_per_run": 0}
    env.control("rhythm.register", {"record": base | {"rhythm_id": "RTM-OTONOMI-TICARI", "generator": "otonomi_ticari", "purpose": "Odak kararlarından A sınıfı ticari doğrulamayı görev yapmak (MBS-003A.2)."}})
    env.control("rhythm.register", {"record": base | {"rhythm_id": "RTM-OTONOMI-TICARI-ISLE", "generator": "otonomi_isle", "after": "RTM-OTONOMI-TICARI",
                                                       "purpose": "Ticari doğrulama çıktısını kodla ölçüp devam/durdur/yeni araştırma kararını yazmak."}})
    env.conn.commit()
    script, log = tmp_path / "script.json", tmp_path / "log.jsonl"
    script.write_text(json.dumps([typed()]))
    penv = {**os.environ, **env.proc_env(), "MENTIS_TEST_MODE": "1", "MENTIS_NO_UI": "1", "MENTIS_RHYTHM_CHECK_MS": "200", "MENTIS_TICK_MS": "50",
            "MENTIS_FAKE_MODELS": "claude_code_research", "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_FAKE_MODEL_LOG": str(log), "PYTHONPATH": str(ROOT)}
    p = subprocess.Popen([sys.executable, "-m", "apps.cli.main", "--home", str(env.home), "serve"], env=penv, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        wait_until(lambda: env.conn.execute("SELECT 1 FROM rhythm_runs WHERE rhythm_id='RTM-OTONOMI-TICARI-ISLE' AND status='DONE'").fetchone() is not None, 90, "ticari döngü tamamlanmadı")
    finally:
        p.terminate()
        try:
            p.wait(20)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(5)
        err = p.stderr.read()
        for f in (p.stdout, p.stderr):
            f.close()
    env.conn.rollback()
    run = env.conn.execute("SELECT summary, task_ids_json FROM rhythm_runs WHERE rhythm_id='RTM-OTONOMI-TICARI-ISLE'").fetchone()
    dbg = [dict(r) for r in env.conn.execute("SELECT state, last_reason, data_class, provider_id FROM model_calls")]
    assert "DOGRULAMA" in run["summary"], (run["summary"], dbg, err[-1500:])
    tid = json.loads(run["task_ids_json"])[0]
    t = env.conn.execute("SELECT state, json_extract(record_json,'$.owner_domain') d FROM tasks WHERE task_id=?", (tid,)).fetchone()
    assert tuple(t) == ("COMPLETED", "VENTURES")
    call = env.conn.execute("SELECT state, provider_id, data_class FROM model_calls WHERE task_id=?", (tid,)).fetchone()
    assert tuple(call) == ("SUCCEEDED", "claude_code_research", "PUBLIC")
    item = next(x for x in autonomy.work_items(env.conn) if x["sinif"] == "A" and x.get("task_id") == tid)
    assert item["sonuc"] == "DOGRULAMA" and item["sonraki_karar"]
    assert any(x.get("is") == "dogrulama" and x["durum"] == "ACIK" for x in autonomy.work_items(env.conn))    # sonraki iş insan olmadan açıldı
    assert env.conn.execute("SELECT COUNT(*) FROM tasks WHERE task_id LIKE 'TASK-OTONOMI-%'").fetchone()[0] == 1
    assert sum(1 for _ in open(log)) == 1
    assert len(autonomy.decision_packet(env.conn)) == 1                                                    # C işi görev olmadı, pakette bekliyor


def test_ticari_loop_continues_after_each_verdict_and_rerun_has_no_side_effect(env):
    w, did, tid, q, plan = _ticari_setup(env)
    r = autonomy.apply_ticari(env.conn, env.clock, did, typed(), task_state="COMPLETED")
    assert r["verdict"] == "DOGRULAMA"
    n_items, n_dec = len(autonomy.work_items(env.conn)), env.conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0]
    again = autonomy.apply_ticari(env.conn, env.clock, did, typed(), task_state="COMPLETED")
    assert again["verdict"] == "ZATEN_ISLENDI" and len(autonomy.work_items(env.conn)) == n_items and env.conn.execute("SELECT COUNT(*) FROM decisions").fetchone()[0] == n_dec
    follow = [x for x in autonomy.work_items(env.conn) if x.get("kaynak_karar") == did]
    assert len(follow) == 1 and follow[0]["sinif"] == "A" and follow[0]["is"] == "dogrulama"             # mükerrer kalem yok


def test_payment_evidence_must_cite_a_narrative_link(env):
    w, did, tid, q, plan = _ticari_setup(env)
    r = autonomy.apply_ticari(env.conn, env.clock, did, typed(pay_link_in_body=False), task_state="COMPLETED")
    assert r["verdict"] == "YENI_ARASTIRMA" and r["evidence"]["odak"] == "odeme" and any("anlatısında yok" in x for x in r["rejected"])


def test_user_or_developer_item_can_be_closed_with_history(env):
    seed(env)
    venture(env)
    focus_row(env, FOCUS_ITEMS)
    autonomy.route_focus(env.conn, env.clock)
    c = autonomy.decision_packet(env.conn)[0]
    assert not autonomy.close_item(env.conn, env.clock, c["id"], "", actor="user")
    assert autonomy.close_item(env.conn, env.clock, c["id"], "varlıklar verildi", actor="user") and autonomy.decision_packet(env.conn) == []
    assert next(x for x in autonomy.work_items(env.conn) if x["id"] == c["id"])["kapanis"] == "varlıklar verildi"


def test_public_question_uses_only_allowed_structured_fields_and_never_free_text():
    """MBS-005 §2: soru yalnız `name` (etiketsiz) ve `recurring` alanlarından üretilir; özet, engeller ve notlar hiç okunmaz."""
    from domains.core import autonomy as A
    ok = A.ticari_question({"name": "Küçük SaaS'lar için yönetilen sürekli kabul ve regresyon testi", "recurring": True,
                            "summary": "Teslim modülü var; ödeyen grup gösterilmedi. İletişim: ali@example.com", "blockers": ["gizli engel"]})
    assert ok and ok.endswith("Hizmet: Küçük SaaS'lar için yönetilen sürekli kabul ve regresyon testi (abonelik)")
    assert "Teslim" not in ok and "example" not in ok and "engel" not in ok
    lab = A.ticari_question({"name": "HUMAN: Meta hesap kurtarma rehberliği ve vaka dosyası"})
    assert lab and "HUMAN" not in lab and lab.endswith("Hizmet: Meta hesap kurtarma rehberliği ve vaka dosyası")   # proje etiketi atılır
    for bad in ("VEN-KAR-RAPOR", "Kısa ad", "Durduruldu: iş basit ve müşterinin kendi araçlarıyla yapabileceği türden", "x" * 200):
        assert A.ticari_question({"name": bad}) is None, bad


def test_guardian_egress_gate_fails_closed_and_blocks_labels_personal_data_and_denied_class(env):
    from domains.core import autonomy as A
    q = "Şu hizmet için kimler para ödüyor? Hizmet: küçük işletmeler için sürekli test"
    env.conn.execute("DELETE FROM meta WHERE key='egress_matrix'")
    assert "matrisi yok" in A.guardian_egress(env.conn, q)                                  # kabul edilmiş matris yoksa gönderilmez
    m = {"data": {"matrix": {"INTERNAL": {"fetch_query": "NO_PERSONAL_DATA"}}}}
    env.conn.execute("INSERT INTO meta (key, value) VALUES ('egress_matrix', ?)", (json.dumps(m),))
    venture(env, vid="VEN-ETIKET", summary="Gladsheim Studio: Deutschschweiz KOBİ'leri için sosyal medya yönetimi")
    assert A.guardian_egress(env.conn, q) is None
    assert "kişisel" in A.guardian_egress(env.conn, q + " ali@example.com")
    assert "gladsheim" in A.guardian_egress(env.conn, q + " Gladsheim tarzı")               # kayıtlardaki proje/marka etiketi özel sayılır
    m["data"]["matrix"]["INTERNAL"]["fetch_query"] = "DENY"
    env.conn.execute("UPDATE meta SET value=? WHERE key='egress_matrix'", (json.dumps(m),))
    assert "DENY" in A.guardian_egress(env.conn, q)


# ================================================================ MBS-007 — yeni araştırma gerçekten daralır; üç turda biter
def test_new_research_narrows_to_the_failed_criterion_and_stops_after_three_rounds(env):
    w, did, tid, q, plan = _ticari_setup(env)
    thin = typed(prices=0, pay=None)                                                              # yalnız yazılım fiyatı: rakip hizmet fiyatı yok
    assert autonomy.apply_ticari(env.conn, env.clock, did, thin, task_state="COMPLETED")["verdict"] == "YENI_ARASTIRMA"
    env.clock.advance(DAY)
    w2 = autonomy.pick_ticari(env.conn)
    assert w2["odak"] == "fiyat" and w2["tur_no"] == 2
    did2, _, q2, plan2 = autonomy.plan_ticari(env.conn, env.clock, w2)
    assert q2 != q and q2.startswith(q) and autonomy.NARROW["fiyat"] in q2 and autonomy.NARROW["fiyat"] in plan2[-1]["instruction"]
    assert autonomy.guardian_egress(env.conn, q2) is None
    assert autonomy.apply_ticari(env.conn, env.clock, did2, typed(pay=False), task_state="COMPLETED")["verdict"] == "YENI_ARASTIRMA"
    env.clock.advance(DAY)
    w3 = autonomy.pick_ticari(env.conn)
    assert w3["odak"] == "odeme" and w3["tur_no"] == 3                                            # fiyat ölçütü tuttu, ödeme yok (olumsuz bulgu)
    did3, _, q3, _ = autonomy.plan_ticari(env.conn, env.clock, w3)
    assert autonomy.NARROW["odeme"] in q3 and autonomy.NARROW["fiyat"] not in q3
    assert autonomy.apply_ticari(env.conn, env.clock, did3, thin, task_state="COMPLETED")["verdict"] == "YENI_ARASTIRMA"
    env.clock.advance(DAY)
    assert autonomy.pick_ticari(env.conn) is None                                                 # dördüncü tur yok
    assert any("3 turda" in c["metin"] for c in autonomy.decision_packet(env.conn))


def test_truncated_venture_name_never_sends_half_a_word():
    assert autonomy.public_service("Etiket: Deutschschweiz KOBİ'leri için otomasyonlu premium sosyal medy…") == "Deutschschweiz KOBİ'leri için otomasyonlu premium sosyal"
    assert autonomy.public_service("Küçük SaaS'lar için yönetilen sürekli kabul ve regresyon testi") == "Küçük SaaS'lar için yönetilen sürekli kabul ve regresyon testi"


def test_v13_follow_up_item_without_narrowing_field_still_gets_a_narrowed_question(env):
    """v13'ün açtığı takip kalemi (odak/tur_no yok) v14'te aynı soruyu yinelemez; düşen ölçüt kaynak kararın kod sonucundan çıkarılır."""
    w, did, tid, q, plan = _ticari_setup(env)
    thin = "Bakıldı: https://a.example/1 https://b.example/2\n" + json.dumps({"fiyatlar": [], "odeme_kaniti": "bulunamadı", "hukum": "belirsiz"})
    autonomy.apply_ticari(env.conn, env.clock, did, thin, task_state="COMPLETED")
    items = autonomy.work_items(env.conn)
    for x in items:                                                     # v13 biçimi: daraltma alanları yok
        if x.get("kaynak_karar") == did:
            x.pop("odak", None), x.pop("tur_no", None), x.pop("sira", None)
    autonomy._save(env.conn, autonomy.WORK_KEY, items)
    env.clock.advance(DAY)
    w2 = autonomy.pick_ticari(env.conn)
    _, _, q2, _ = autonomy.plan_ticari(env.conn, env.clock, w2)
    assert q2 != q and autonomy.NARROW["fiyat"] in q2
    assert next(x for x in autonomy.work_items(env.conn) if x["id"] == w2["id"])["tur_no"] == 2


def test_narrowed_follow_up_keeps_its_predecessors_priority(env):
    w, did, tid, q, plan = _ticari_setup(env)
    thin = "Bakıldı: https://a.example/1\n" + json.dumps({"fiyatlar": [], "odeme_kaniti": "bulunamadı", "hukum": "belirsiz"})
    autonomy.apply_ticari(env.conn, env.clock, did, thin, task_state="COMPLETED")
    f = next(x for x in autonomy.work_items(env.conn) if x.get("kaynak_karar") == did)
    assert f["sira"] == w.get("sira", 9)


def test_payment_evidence_that_says_not_found_is_not_payment_evidence_even_with_a_link(env):
    """Canlı bulgu (18.11.2026, KRR-F1CB42C9): olumsuz ödeme bulgusu, raporda fiyatlar olsa da olumluya dönmez."""
    w, did, tid, q, plan = _ticari_setup(env)
    r = autonomy.apply_ticari(env.conn, env.clock, did, typed(pay=False), task_state="COMPLETED")
    assert r["verdict"] == "YENI_ARASTIRMA" and r["met"]
    nxt = next(x for x in autonomy.work_items(env.conn) if x.get("kaynak_karar") == did)
    assert nxt["odak"] == "odeme"


