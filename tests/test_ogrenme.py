"""Öğrenme müfredatı (ADR-079): önce öğren. Sistem eksik gördüğü konuyu kendi müfredatına kendisi ekleyebilir — kişisel bilgi olmadan, haftalık sınırla."""
import json
from types import SimpleNamespace

from domains.core import selfreview
from domains.ventures import research
from kernel import rhythm


def test_seed_curriculum_is_valid_public_and_ordered():
    c = research.curriculum()
    assert len(c) >= 20 and c[0]["id"] == "OGR-ARA-01" and {x["track"] for x in c} == set(research.TRACKS)
    assert all(not research.PERSONAL.search(x["question"]) for x in c)
    plan = research.learning_plan(c[0]["question"])
    assert plan[2]["provider_id"] == "claude_code_research" and "Uygulanabilir ilkeler" in plan[2]["instruction"] and "GEÇERLİ OLMADIĞI" in plan[2]["instruction"]


def test_system_can_extend_its_own_curriculum_within_limits(env, monkeypatch):
    ok = {"track": "para", "question": "Ürünleştirilmiş hizmetlerde müşteri kaybı oranları ve azaltma yöntemleri nelerdir", "why": "Abonelik tahminlerim kayıp oranını yok sayıyor"}
    added, bad = research.add_items(env.conn, env.clock, [ok, dict(ok), {**ok, "question": "ali@example.com adresli müşterinin sektörü ne kadar büyük acaba"},
                                                          {**ok, "track": "sihir"}, {**ok, "question": research.curriculum()[0]["question"]}, {**ok, "izin": "hepsi"}], origin="SYSTEM", actor="agent:test")
    assert added == 1 and sorted(bad) == ["biçim hatalı", "biçim hatalı", "kişisel bilgi içeriyor", "zaten müfredatta", "zaten müfredatta"]
    monkeypatch.setattr(research, "WEEKLY_SELF_ADDED", 6)
    more = [{**ok, "question": f"Küçük işletmelerde fiyat artışının müşteri kaybına etkisi üzerine çalışma {i} ne gösteriyor"} for i in range(8)]
    added2, bad2 = research.add_items(env.conn, env.clock, more, origin="SYSTEM", actor="agent:test")
    assert added + added2 == research.WEEKLY_SELF_ADDED and bad2.count("haftalık ekleme sınırı doldu") == 3            # sistem kendi müfredatını sınırsız büyütemez
    items = research.all_items(env.conn)
    assert items[len(research.curriculum())]["origin"] == "SYSTEM" and items[0]["origin"] == "SEED"                  # çekirdek sorular önce
    assert env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0] == 0 and env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0


def test_self_review_output_feeds_the_curriculum_and_daily_rhythm_picks_next_three(env, monkeypatch):
    monkeypatch.setattr(research, "LEARN_PER_DAY", 3)
    monkeypatch.setattr(research, "LEARN_WHEN_FREE", 3)
    monkeypatch.setattr(rhythm, "_measurement_tasks", lambda rec, core, room: [])        # burada yalnız öğrenme sırası sınanıyor (ölçüm: test_surekli_olcum.py)
    text = json.dumps({"ogrenme_sorulari": [{"track": "arastirma", "question": "Bir pazar yerindeki satış sayıları dışarıdan nasıl tahmin edilir", "why": "Rakip gelirini tahmin edemiyorum"}], "oneriler": []}, ensure_ascii=False)
    assert research.add_items(env.conn, env.clock, selfreview.parse_learning(text), origin="SYSTEM", actor="agent:test")[0] == 1
    assert selfreview.parse_learning("düz metin") == [] and "ogrenme_sorulari" in selfreview.PROMPT
    env.control("rhythm.register", {"record": {"rhythm_id": "RTM-OGRENME-TEST", "version": 1, "goal_id": "GOAL-VENTURES-KESIF", "domain": "VENTURES", "purpose": "Test: müfredattaki sıradaki soruları araştırır.",
                                               "cadence": {"every": "daily", "not_before_hour": 0}, "generator": "ogrenme_gunluk", "max_cost_rappen_per_run": 90, "enabled": True}})
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)
    ids = json.loads(rhythm.tick(core)[0]["task_ids_json"])
    assert ids == ["TASK-OGRENME-ARA-01", "TASK-OGRENME-ARA-02", "TASK-OGRENME-ARA-03"]
    t = env.pulse.get_task(ids[0])
    assert t["owner_domain"] == "VENTURES" and t["inputs"]["plan"][2]["provider_id"] == "claude_code_research" and t["requested_effects"] == ["model_call"]
    env.clock.advance(86_400_000)
    nxt = json.loads(rhythm.tick(core)[0]["task_ids_json"])                              # ertesi gün: bir boşluk sorusu (ADR-091) + sıradaki iki
    assert len(set(nxt)) == 3 and not set(nxt) & set(ids) and nxt[1:] == ["TASK-OGRENME-ARA-04", "TASK-OGRENME-DUS-01"]


def test_link_count_is_shared_and_learning_reports_are_written_with_the_real_count(env, tmp_path, monkeypatch):
    """Gerileme (12.11.2026): ritimdeki sayaç hatalı bir düzenli ifade yüzünden 12–17 bağlantılı raporlara '0 bağlantı' yazıp 'üçten az kaynaklı' uyarısı veriyordu."""
    from kernel import content
    text = "Rapor [A](https://a.example/x), [B](https://b.example/sayfa?q=1) ve https://c.example/son.\nTekrar: https://a.example/x"
    assert research.count_links(text) == 3 and research.count_links("") == 0
    monkeypatch.setenv("MENTIS_LEARNING_DIR", str(tmp_path / "ogr"))
    tid = "TASK-OGRENME-ARA-01"
    env.pulse.create_task(rhythm._core_task(tid, "Öğrenme OGR-ARA-01", "GOAL-CORE-DEMO", research.learning_plan("İyi araştırma nasıl yapılır, hangi adımlarla?")), agent_id="sample_agent", actor="user")
    out = content.put(env.conn, env.clock, env.keys, text, data_class="PUBLIC", domain="CORE", project_id="PRJ-DEMO", origin="MODEL", trusted=False, source_ref="test")
    cols = [x[1] for x in env.conn.execute("PRAGMA table_info(model_calls)")]
    vals = {"call_id": "ACT-MODEL-T", "task_id": tid, "state": "SUCCEEDED", "output_item_id": out, "created_ms": 1, "updated_ms": 1, "agent_id": "sample_agent", "project_id": "PRJ-DEMO", "logical_key": "o#1",
            "purpose": "x", "data_class": "PUBLIC", "request_sha256": "x", "request_json": "{}", "est_cost_rappen": 0, "actual_cost_rappen": 0, "input_items_json": "[]", "state_version": 1}
    env.conn.execute(f"INSERT INTO model_calls ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
    env.conn.commit()
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)
    s = rhythm.run_ogrenme_isle({"rhythm_id": "RTM-T"}, None, core, [tid])
    assert "1 öğrenme raporu yazıldı (0 tanesi üçten az kaynaklı); 0 yeni ilke damıtıldı" in s
    assert "3 ayrı bağlantı" in (tmp_path / "ogr" / "ara-01.md").read_text()
    assert "En az dört sayfayı gerçekten açıp oku" in research.learning_plan("x" * 20)[2]["instruction"]


def test_questions_naming_the_user_company_or_brands_never_reach_the_web(env):
    """ADR-083: sistemin girişimleri için ürettiği pazar soruları özel ad taşıyamaz; taşıyan soru müfredata girmez."""
    from domains.ventures import portfolio
    assert research.leaks("Doucée benzeri moda mağazaları kâr takibi için ne ödüyor acaba") == "özel ad içeriyor (doucée)"
    assert research.leaks("the operating company adına hangi pazar yerinde satış yapılabilir ve fiyatlar nedir") is not None
    assert research.leaks("Küçük moda mağazaları kâr takibi için hangi araçlara ne kadar ödüyor") is None
    text = json.dumps({"arastirma_sorulari": [{"track": "para", "question": "Küçük e-ticaret mağazaları iade yönetimi için hangi araçlara ne ödüyor", "why": "kâr paneli girişiminin ödeme kanıtı eksik"},
                                              {"track": "para", "question": "Doucee mağazasının rakipleri kimler ve fiyatları ne kadar acaba", "why": "x eksik kanıt için"}], "girisimler": []}, ensure_ascii=False)
    added, bad = research.add_items(env.conn, env.clock, portfolio.parse_questions(text), origin="SYSTEM", actor="t")
    assert (added, bad) == (1, ["özel ad içeriyor"]) and "arastirma_sorulari" in portfolio.PROMPT and portfolio.parse_questions("çöp") == []


def test_accuracy_check_runs_inside_the_learning_loop_and_feeds_the_correction_step(env, tmp_path, monkeypatch):
    """ADR-086: yeni raporun doğruluğu döngü içinde kendiliğinden denetlenir; düşük doğruluk o raporun ilkelerini zayıfa düşürür."""
    from domains.core import principles
    from kernel import content
    monkeypatch.setenv("MENTIS_LEARNING_DIR", str(tmp_path / "ogr"))
    monkeypatch.setattr(research, "LEARN_PER_DAY", 0)
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)
    report = "\n".join(f"- Ürün {i} ayda {10 + i} dolar tutuyor ve fiyatı 2026 boyunca değişmedi ([K{i}](https://k{i}.example/fiyat))." for i in range(6)) + \
        "\n## 9. Uygulanabilir ilkeler\n1. **Fiyatı satıcının kendi sayfasından al.** Dayanak: [K0](https://k0.example/fiyat). Geçerli olmadığı durum: fiyat gizliyse.\n"

    def call(tid, text, cid):
        out = content.put(env.conn, env.clock, env.keys, text, data_class="PUBLIC", domain="CORE", project_id="PRJ-DEMO", origin="MODEL", trusted=False, source_ref="t")
        cols = [x[1] for x in env.conn.execute("PRAGMA table_info(model_calls)")]
        vals = {"call_id": cid, "task_id": tid, "state": "SUCCEEDED", "output_item_id": out, "created_ms": 1, "updated_ms": 1, "agent_id": "sample_agent", "project_id": "PRJ-DEMO", "logical_key": "o#1",
                "purpose": "x", "data_class": "PUBLIC", "request_sha256": "x", "request_json": "{}", "est_cost_rappen": 0, "actual_cost_rappen": 0, "input_items_json": "[]", "state_version": 1}
        env.conn.execute(f"INSERT INTO model_calls ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
    env.pulse.create_task(rhythm._core_task("TASK-OGRENME-ARA-01", "Öğrenme", "GOAL-CORE-DEMO", research.learning_plan("İyi araştırma nasıl yapılır, hangi adımlarla?")), agent_id="sample_agent", actor="user")
    call("TASK-OGRENME-ARA-01", report, "ACT-M1")
    principles.distill(env.conn, env.clock, "TASK-OGRENME-ARA-01", report, actor="t")
    env.conn.commit()
    ts = rhythm._verification_tasks({"goal_id": "GOAL-VENTURES-KESIF"}, core)
    assert [t["task_id"] for t in ts] == ["TASK-DOGRULUK-ARA-01"] and ts[0]["inputs"]["plan"][1]["provider_id"] == "claude_code_research" and ts[0]["inputs"]["plan"][1]["items"][0].startswith("CNT-")
    env.pulse.create_task(ts[0], agent_id="sample_agent", actor="user")
    assert rhythm._verification_tasks({"goal_id": "GOAL-VENTURES-KESIF"}, core) == []                      # aynı rapor ikinci kez denetlenmez
    call("TASK-DOGRULUK-ARA-01", json.dumps({"sonuclar": [{"i": i, "hukum": "DESTEKLEMIYOR"} for i in range(1, 5)] + [{"i": 5, "hukum": "DESTEKLIYOR"}, {"i": 6, "hukum": "ACILAMADI"}]}), "ACT-M2")
    env.conn.commit()
    s = rhythm.run_ogrenme_isle({"rhythm_id": "RTM-T"}, None, core, ["TASK-DOGRULUK-ARA-01"])
    assert "1 raporun doğruluğu denetlendi (1 ilke zayıfa düşürüldü)" in s
    assert principles.counts(env.conn)["arastirma"] == {"total": 1, "weak": 1}
    assert env.conn.execute("SELECT summary FROM learning_evals").fetchone()[0].startswith("TASK-OGRENME-ARA-01: 20.0 / 100")


def test_public_company_names_are_not_private_terms(env):
    """Gerileme (12.11.2026): süzgeç keşifte toplanan şirket adlarını özel ad sayıp 'Fiverr', 'Zapier' geçen soruları reddediyordu."""
    env.conn.execute("INSERT INTO organizations (org_id, registry_country, registry_id, legal_name, domain, created_ms) VALUES ('ORG-1','GB','1','Fiverr Zapier Limited','x.example',1)")
    env.conn.commit()
    assert research.leaks("Fiverr ve Zapier üzerinde otomasyon hizmetleri hangi fiyatlarla satılıyor", env.conn) is None
    assert research.leaks("the operating company için hangi pazar yeri uygun olur ve fiyatlar nedir", env.conn) is not None


def test_learning_order_gives_half_the_slots_to_the_weakest_areas():
    """ADR-091: boşluk önce. Yerlerin yarısı en zayıf alanların sorularına, kalanı müfredat sırasına; sayı değişmez, soru yinelenmez."""
    from types import SimpleNamespace

    from domains.core import selfreview
    from kernel import rhythm
    areas = [{"keys": ["katma değer"]}, {"keys": ["fiyat"]}, {"keys": ["talep"]}]
    pending = [{"id": f"OGR-{i}", "question": q} for i, q in enumerate(["Talep nasıl doğrulanır", "Fiyat nasıl konur", "Araştırma nasıl yapılır", "Kaynak nasıl seçilir", "Katma değer nedir", "Fiyat çıpası nedir"])]
    old, selfreview.competency_map = selfreview.competency_map, lambda conn: areas
    try:
        got = [it["id"] for it in rhythm._gap_first(SimpleNamespace(conn=None), pending, 4)]
        assert got == ["OGR-4", "OGR-1", "OGR-0", "OGR-2"]                                       # iki boşluk sorusu + sıradaki iki soru
        assert [it["id"] for it in rhythm._gap_first(SimpleNamespace(conn=None), pending[:1], 4)] == ["OGR-0"]
    finally:
        selfreview.competency_map = old
