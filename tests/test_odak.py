"""Odak döngüsü ve karar kaydı (ADR-109): sistem 'şu an en değerli iş ne' sorusunu yanıtlar ve önceki odağının hesabını verir; önemli kararın dayanağı ve sonucu kayıtlıdır."""
import json

from domains.core import focus, selfreview

GOOD = {"oneriler": [], "odak": {"evre": "sina", "en_degerli_isler": ["İzinli tek kanaldan on teklif hazırlamak için kullanıcı kararını istemek", "Soğuk e-postanın yasal koşullarını araştırmak"],
                                 "birakilacak": "Yeni kanal notlarını çoğaltmak", "gerekce": "K3: gelir sıfır ve gönderilmiş teklif yok; öğrenme birikiyor ama sınanmıyor",
                                 "olcut": "Yarın kullanıcıya sunulmuş bir kanal kararı notu var", "onceki_odak_sonucu": "ilk odak"},
        "kararlar": [{"baslik": "Yeni kanallarda ön eleme kullanmak", "secenekler": ["hepsini not et", "önce karar modeliyle puanla"], "secilen": "önce karar modeliyle puanla",
                      "neden": "1.209 videonun hepsini not etmek paylaşılan kotayla 55–85 saat sürer", "varsayimlar": ["puanlar değeri doğru sıralıyor"], "beklenen": "en değerli %30 bir günde not edilir", "gozden_gecirme_gun": 3}]}


def test_focus_is_stored_only_when_complete_and_next_review_must_account_for_it(env):
    assert focus.evidence_lines(env.conn, env.clock.now_ms())[0].startswith("önceki odak: yok")
    assert focus.store_focus(env.conn, env.clock, "düz metin", task_id="T") is False
    assert focus.store_focus(env.conn, env.clock, json.dumps({"odak": {"evre": "her şeyi yap", "en_degerli_isler": ["x" * 20], "gerekce": "y" * 20, "olcut": "z" * 10}}), task_id="T") is False
    assert focus.store_focus(env.conn, env.clock, json.dumps({"odak": {**GOOD["odak"], "olcut": ""}}), task_id="T") is False       # ölçütsüz odak kaydedilmez
    r = focus.store_from_review(env.conn, env.clock, "Önce düşündüm.\n" + json.dumps(GOOD, ensure_ascii=False), task_id="TASK-OZ-1")
    assert r == {"focus": True, "decisions": 1, "closed": 0}
    line = focus.evidence_lines(env.conn, env.clock.now_ms())[0]
    assert "evre: sina" in line and "on teklif" in line and "onceki_odak_sonucu" in line           # bir sonraki değerlendirme hesabını vermek zorunda
    assert env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0 and env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0] == 0     # odak iş ya da yetki doğurmaz


def test_decision_needs_options_and_reason_and_comes_back_for_review_with_its_lesson(env):
    assert focus.add_decision(env.conn, env.clock, {"baslik": "Tek seçenekli karar", "secenekler": ["a"], "secilen": "a", "neden": "çünkü öyle istedim işte"}, actor="user") is None
    did = focus.add_decision(env.conn, env.clock, GOOD["kararlar"][0], actor="user")
    assert did.startswith("KRR-") and focus.add_decision(env.conn, env.clock, GOOD["kararlar"][0], actor="user") is None       # aynı gün aynı karar ikinci kez yazılmaz
    assert not any("gözden geçirme zamanı gelen karar" in ln for ln in focus.evidence_lines(env.conn, env.clock.now_ms()))
    env.clock.advance(4 * 86_400_000)
    due = [ln for ln in focus.evidence_lines(env.conn, env.clock.now_ms()) if "gözden geçirme zamanı gelen karar" in ln]
    assert len(due) == 1 and did in due[0] and "puanlar değeri doğru sıralıyor" in due[0]
    out = {"odak": GOOD["odak"], "karar_sonuclari": [{"decision_id": did, "sonuc": "20 videoluk elle denetimde uyum yüzde 90 çıktı", "ders": "Yeni kaynaklarda ön eleme varsayılan olsun"}, {"decision_id": "KRR-UYDURMA", "sonuc": "x" * 20, "ders": "y" * 20}]}
    assert focus.store_from_review(env.conn, env.clock, json.dumps(out, ensure_ascii=False), task_id="T2")["closed"] == 1
    lines = focus.evidence_lines(env.conn, env.clock.now_ms())
    assert any("kapanmış kararın dersi" in ln and "varsayılan olsun" in ln for ln in lines) and not any("gözden geçirme zamanı gelen karar [" in ln for ln in lines)


def test_self_review_asks_for_focus_and_sees_the_previous_one(env):
    plan = selfreview.task_plan()
    m = next(o for o in plan if o["op"] == "model")
    assert '"odak"' in m["instruction"] and "en değerli iş" in m["instruction"] and len(m["instruction"]) < 8000
    focus.store_from_review(env.conn, env.clock, json.dumps(GOOD, ensure_ascii=False), task_id="T")
    assert any(ln.startswith("önceki odak (") for ln in selfreview.evidence_lines(env.conn, env.keys, env.clock.now_ms()))


def test_focus_phase_selects_a_fixed_profile_that_only_lowers_generation(env):
    assert focus.allocation(env.conn, env.clock.now_ms())["phase"] is None                   # odak yok: kısıt yok
    focus.store_from_review(env.conn, env.clock, json.dumps(GOOD, ensure_ascii=False), task_id="TASK-OZ-1")
    p = focus.allocation(env.conn, env.clock.now_ms())
    assert p["phase"] == "sina" and p["auto_pack"] is False and p["venture_only"] is True
    assert focus.cap(30, p["notes"]) == 10 and focus.cap(6, p["notes"]) == 6                 # tavan yalnızca kısar, hiçbir zaman yükseltmez
    for prof in focus.PROFILES.values():                                                      # hiçbir profil varsayılan üretimin üstüne çıkamaz
        assert prof["learn"] <= 1.0 and focus.cap(5, prof["notes"]) <= 5
    env.clock.advance(focus.FRESH_MS + 1)
    assert focus.allocation(env.conn, env.clock.now_ms())["phase"] is None                   # bayat odak üretimi sınırlamaz
    assert env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0] == 0


def test_hourly_generator_obeys_the_focus_profile(env, monkeypatch):
    from domains.core import study
    from kernel import rhythm
    calls = []
    monkeypatch.setattr(study, "auto_pack", lambda *a, **k: calls.append("pack") or [])
    monkeypatch.setattr(study, "pending", lambda conn: [{"task_id": f"TASK-CALISMA-X{i}", "title": "t"} for i in range(40)])
    monkeypatch.setattr(study, "plan", lambda p, conn, now: [{"op": "model", "provider_id": "openai_codex_cli", "key": "k", "purpose": "x", "instruction": "y", "items": [], "as": "a"}])
    from domains.evolution import model_policy
    monkeypatch.setattr(model_policy, "available", lambda conn, pid, now: pid == "openai_codex_cli")
    core = type("C", (), {"conn": env.conn, "clock": env.clock, "keys": env.keys})()
    rec = {"goal_id": "GOAL-CORE-DEMO"}
    import datetime
    n = lambda out: sum(t["task_id"].startswith("TASK-CALISMA-") for t in out)   # noqa: E731
    assert n(rhythm.gen_ogrenme_gunluk(rec, datetime.date.today(), core)) == study.PER_RUN_CODEX and calls == ["pack"]
    focus.store_from_review(env.conn, env.clock, json.dumps(GOOD, ensure_ascii=False), task_id="TASK-OZ-1")
    calls.clear()
    assert n(rhythm.gen_ogrenme_gunluk(rec, datetime.date.today(), core)) == focus.PROFILES["sina"]["notes"] and calls == []


def test_focus_text_asking_for_less_learning_reduces_even_in_research_phase(env):
    g = json.loads(json.dumps(GOOD))
    g["odak"].update(evre="arastir", birakilacak="Para kolunda hacim büyütmek bırakılacak; öğrenme ritmini günlük tavana indir")
    focus.store_from_review(env.conn, env.clock, json.dumps(g, ensure_ascii=False), task_id="TASK-OZ-2")
    p = focus.allocation(env.conn, env.clock.now_ms())
    assert p["phase"] == "arastir" and p["reduced"] and p["notes"] == focus.PROFILES["sina"]["notes"] and p["auto_pack"] is False
    g["odak"].update(birakilacak="Yeni girişim önerisi üretmek bırakılacak", olcut="Yarın bir teklif taslağı onaya sunulmuş olacak", en_degerli_isler=["Teklif taslağı hazırlamak için kanıt toplamak"])
    env.clock.advance(1000)
    focus.store_from_review(env.conn, env.clock, json.dumps(g, ensure_ascii=False), task_id="TASK-OZ-3")
    assert focus.allocation(env.conn, env.clock.now_ms())["reduced"] is False                # kısma istemeyen metin profili değiştirmez
