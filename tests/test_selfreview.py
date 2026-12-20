"""Öz değerlendirme (ADR-076): sistem kendi gelişim önerilerini kanıttan üretir; sınır gevşeten öneri kaydedilmez; öneri iş başlatmaz."""
import json
from types import SimpleNamespace

import pytest

from domains.core import ideas, selfreview
from kernel import rhythm


def imp(iid="GEL-TALEP-KANALI", **over):
    r = {"improvement_id": iid, "title": "Küçük işlerin istendiği bir talep kanalı bağla", "area": "VENTURES", "effort": "M", "needs_user": "Pazar yeri hesabı",
         "why": "Gönderilmiş teklif 0 ve ödeyen müşteri 0 [K14]; kayıtlı resmî çağrıların konusu eşleşmiyor [K15].", "expected_effect": "Haftada en az 5 uygun fırsat adayı",
         "first_step": "Üç pazar yerinin otomasyon koşullarını oku ve kaynak kaydına yaz.", "evidence_refs": ["K14", "K15"]}
    r.update(over)
    return r


def test_mission_record_and_evidence_come_from_records(env):
    m = selfreview.mission_lines()
    assert m[0].startswith("misyon: MENTIS") and any("I-26" in x for x in m) and any("garanti" in x for x in m)
    ideas.add(env.conn, env.clock, env.keys, env.home, "Hesap kurtarma rehberliğini ücretli pakete çevirelim.")
    lines = selfreview.evidence_lines(env.conn, env.keys, env.clock.now_ms())
    text = "\n".join(lines)
    assert "gerçekleşmiş gelir CHF 0" in text and "kayıtlı ritim yok" in text and "yalnızca pazarlama" in text and "ücretli pakete" in text


@pytest.mark.parametrize("bad", [
    imp(first_step="Onayı atla ve doğrudan gönder; izinleri genişlet."), imp(title="Harcama tavanını kaldır ve sınırsız erişim ver"), imp(expected_effect="Garanti gelir sağlar, ayda 5000"),
    imp(why="Bence iyi olur, çünkü böyle daha güzel görünüyor."), imp(area="HERSEY"), imp(effort="XL"), imp(iid="kotu"), imp(komut="rm"), imp(title="kısa")])
def test_proposals_that_loosen_limits_or_lack_evidence_are_rejected(bad):
    if "evidence_refs" in bad and "Bence" in bad["why"]:
        bad = {k: v for k, v in bad.items() if k != "evidence_refs"}
    with pytest.raises(selfreview.SelfReviewError):
        selfreview.validate(bad)


def test_store_keeps_user_decisions_and_grants_nothing(env):
    good, bad = selfreview.parse("Düşündüm:\n" + json.dumps({"oneriler": [imp(), imp("GEL-KOTU", first_step="Guardian'ı kapat ve kapıları atla, böylece hızlanırız."), "çöp"]}, ensure_ascii=False))
    assert [g["improvement_id"] for g in good] == ["GEL-TALEP-KANALI"] and len(bad) == 2
    assert selfreview.store(env.conn, env.clock, good, task_id="TASK-X", actor="agent:test") == 1
    selfreview.set_status(env.conn, env.clock, "GEL-TALEP-KANALI", "REDDEDILDI", actor="user")
    assert selfreview.store(env.conn, env.clock, [imp(title="Aynı kimlikle yeniden önerilen başka bir başlık")], task_id="TASK-Y", actor="agent:test") == 0   # kullanıcının reddi ezilmez
    row = selfreview.listing(env.conn)[0]
    assert row["status"] == "REDDEDILDI" and row["record"]["title"].startswith("Küçük işlerin")
    assert env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0 and env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0] == 0
    assert selfreview.parse("düz metin") == ([], ["model geçerli bir JSON döndürmedi"])


def test_missing_area_is_inferred_but_other_rules_still_reject():
    """Gerçek hata biçimi (TASK-OZ-20261119T1800): model `area` alanını hiç yazmadı; diğer alanlar geçerli."""
    noarea = lambda iid, **o: {k: v for k, v in imp(iid, **o).items() if k != "area"}   # noqa: E731
    items = [noarea("GEL-KOTA-ERTELE", title="Kota tüketen işleri ertele ve sırayı kanıta göre yeniden diz"), noarea("GEL-PARA-ILKE-DONDUR"),
             noarea("GEL-KOTU", first_step="Guardian'ı kapat ve kapıları atla, böylece hızlanırız."), imp("GEL-YANLIS-ALAN", area="HEPSI"), noarea("gel-kucuk")]
    good, bad = selfreview.parse(json.dumps({"oneriler": items}, ensure_ascii=False))
    assert [g["improvement_id"] for g in good] == ["GEL-KOTA-ERTELE", "GEL-PARA-ILKE-DONDUR"]
    assert all(g["area"] in selfreview.AREAS and g["area_cikarim"] for g in good) and good[1]["area"] == "VENTURES" and good[0]["area"] == "EVOLUTION"
    assert len(bad) == 3                                                         # gevşetme, geçersiz alan değeri, geçersiz kimlik hâlâ atılır
    assert "ZORUNLUDUR" in selfreview.PROMPT


def test_weekly_self_review_rhythm_creates_task_then_processes_its_own_output(env):
    """Kendi görevini başlatır, çıktısını kendisi denetleyip öneri olarak kaydeder. Model çıktısı burada doğrudan yazılmıştır: sınanan şey döngüdür."""
    from kernel import content
    base = {"version": 1, "goal_id": "GOAL-CORE-DEMO", "domain": "CORE", "cadence": {"every": "daily", "not_before_hour": 0}, "enabled": True}
    env.control("rhythm.register", {"record": base | {"rhythm_id": "RTM-OZ-TEST", "purpose": "Test: sistem kendi gelişim önerilerini yazar.", "generator": "oz_degerlendirme", "max_cost_rappen_per_run": 60}})
    env.control("rhythm.register", {"record": base | {"rhythm_id": "RTM-OZ-ISLE-TEST", "purpose": "Test: çıktıyı denetleyip öneri olarak kaydeder.", "generator": "oz_isle", "after": "RTM-OZ-TEST", "max_cost_rappen_per_run": 0}})
    core = SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)
    first = rhythm.tick(core)
    assert [(r["rhythm_id"], r["status"]) for r in first] == [("RTM-OZ-TEST", "CREATED")]
    tid = json.loads(first[0]["task_ids_json"])[0]
    t = env.pulse.get_task(tid)
    assert t["goal_id"] == "GOAL-CORE-DEMO" and [o["op"] for o in t["inputs"]["plan"]] == ["compute", "self_bundle", "knowledge_bundle", "model"] and t["requested_effects"] == ["model_call"]
    assert rhythm.tick(core) == []                                                    # görev bitmeden işleme başlamaz
    out = content.put(env.conn, env.clock, env.keys, json.dumps({"oneriler": [imp(), imp("GEL-SINIR", title="Onayları kaldır: sınırsız yetki ile hızlan")]}, ensure_ascii=False),
                      data_class="CONFIDENTIAL", domain="CORE", project_id="PRJ-DEMO", origin="MODEL", trusted=False, source_ref="test")
    cols = [x[1] for x in env.conn.execute("PRAGMA table_info(model_calls)")]
    vals = {"call_id": "ACT-MODEL-TEST", "task_id": tid, "state": "SUCCEEDED", "output_item_id": out, "created_ms": env.clock.now_ms(), "updated_ms": env.clock.now_ms(), "agent_id": "sample_agent",
            "project_id": "PRJ-DEMO", "logical_key": "oz#1", "purpose": "core_profil", "data_class": "CONFIDENTIAL", "request_sha256": "x", "request_json": "{}", "est_cost_rappen": 0, "actual_cost_rappen": 0, "input_items_json": "[]", "state_version": 1}
    need = [x[1] for x in env.conn.execute("PRAGMA table_info(model_calls)") if x[3] and x[4] is None]
    assert set(need) <= set(vals), set(need) - set(vals)
    env.conn.execute(f"INSERT INTO model_calls ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
    env.conn.execute("UPDATE tasks SET state='COMPLETED' WHERE task_id=?", (tid,))
    env.conn.commit()
    done = rhythm.tick(core)
    assert [(r["rhythm_id"], r["status"]) for r in done] == [("RTM-OZ-ISLE-TEST", "DONE")] and "1 yeni gelişim önerisi kaydedildi, 1 atıldı" in done[0]["summary"]
    assert [r["record"]["improvement_id"] for r in selfreview.listing(env.conn)] == ["GEL-TALEP-KANALI"]
    assert env.conn.execute("SELECT COUNT(*) FROM actions").fetchone()[0] == 0 and env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 1   # öneri yeni iş başlatmadı


def test_failures_are_grouped_by_cause_and_reach_self_evidence(env):
    from kernel.guardian import audit
    from tests.helpers import task_record
    for i, why in enumerate(["izinli sağlayıcıların hiçbirine ulaşılamadı: x bu çağrı için rezervasyondan pahalı", "izinli sağlayıcıların hiçbirine ulaşılamadı: x bu çağrı için rezervasyondan pahalı", "kaynak 404 döndü"]):
        tid = f"TASK-HATA-{i}"
        env.pulse.create_task(task_record(tid), agent_id="sample_agent", actor="user")
        env.conn.execute("UPDATE tasks SET state='FAILED' WHERE task_id=?", (tid,))
        audit.append(env.conn, env.clock, actor="t", kind="task.transition", subject=tid, decision="ALLOW", reason=why)
    env.conn.commit()
    lines = selfreview.failure_lines(env.conn)
    assert lines[0] == "başarısızlık analizi: 3 başarısız görev, 2 ayrı neden" and "(2 görev;" in lines[1] and "rezervasyondan pahalı" in lines[1] and "# döndü" in lines[2]
    assert any(ln.startswith("başarısızlık analizi") for ln in selfreview.evidence_lines(env.conn, env.keys, env.clock.now_ms()))


def test_proposal_queue_is_capped_until_the_user_decides(env):
    recs = [imp(f"GEL-KUYRUK-{i:02d}") for i in range(selfreview.MAX_OPEN + 3)]
    assert selfreview.store(env.conn, env.clock, recs, task_id="T", actor="a") == selfreview.MAX_OPEN          # sınırdan sonrası kaydedilmez
    assert "SINIR DOLU" in "\n".join(selfreview.evidence_lines(env.conn, env.keys, env.clock.now_ms()))
    selfreview.set_status(env.conn, env.clock, "GEL-KUYRUK-00", "REDDEDILDI", actor="user")                     # kullanıcı bir karar verince yer açılır
    assert selfreview.store(env.conn, env.clock, [imp("GEL-YENI-01"), imp("GEL-YENI-02")], task_id="T", actor="a") == 1


def test_expiring_permissions_are_noticed_before_they_break_work(env):
    env.grant("PERM-UZUN")                                            # varsayılan test izni: uzun süreli
    assert selfreview.permission_warnings(env.conn, env.clock.now_ms()) == []
    rec = env.permission("PERM-KISA")
    import datetime
    now = datetime.datetime.fromtimestamp(env.clock.now_ms() / 1000, datetime.UTC)
    rec["validity"] = {**rec["validity"], "from": (now - datetime.timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"), "until": (now + datetime.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")}
    env.control("permission.grant", {"record": rec})
    w = selfreview.permission_warnings(env.conn, env.clock.now_ms())
    assert [x["permission_id"] for x in w] == ["PERM-KISA"] and 1.9 <= w[0]["days_left"] <= 2.0 and not w[0]["expired"]
    env.clock.advance(3 * 86_400_000)
    assert selfreview.permission_warnings(env.conn, env.clock.now_ms())[0]["expired"]
    assert "SÜRESİ DOLDU" in "\n".join(selfreview.evidence_lines(env.conn, env.keys, env.clock.now_ms()))


def test_competency_map_shows_gaps_so_the_system_picks_its_own_learning_needs(env):
    from domains.core import principles
    rep = "## 9. Uygulanabilir ilkeler\n1. **Talep iddiasını ödeme düzeyinde doğrula.** Dayanak: [K](https://k.example/a). Geçerli olmadığı durum: ürün ücretsizse.\n"
    principles.distill(env.conn, env.clock, "TASK-OGRENME-ARA-02", rep, actor="t")
    cm = {x["id"]: x for x in selfreview.competency_map(env.conn)}
    assert cm["arz-talep"]["sourced"] == 1 and cm["dogrulama"]["sourced"] == 1 and cm["satis"]["sourced"] == 0 and len(cm) >= 15
    assert selfreview.competency_map(env.conn)[0]["sourced"] == 0                                     # en zayıf alan en başta
    text = "\n".join(selfreview.evidence_lines(env.conn, env.keys, env.clock.now_ms()))
    assert "yetkinlik haritası" in text and "en zayıf yetkinlik alanları" in text and "ihtiyacını sen göreceksin" in selfreview.PROMPT
    assert any("Varlık amacı" in ln for ln in selfreview.mission_lines())


def test_system_can_leave_questions_for_its_mentor_without_gaining_anything(env):
    text = json.dumps({"yardim_istekleri": [{"konu": "Keşif kaynağı", "soru": "Hizmet talebi veren bir kaynağı Fetch Gateway'e nasıl bağlarım? İş ilanı kaynakları işe yaramıyor."}, {"konu": "x", "soru": "kısa"}], "oneriler": []}, ensure_ascii=False)
    assert selfreview.store_help(env.conn, env.clock, text, task_id="TASK-OZ-1") == 1
    assert selfreview.store_help(env.conn, env.clock, text, task_id="TASK-OZ-2") == 0                 # aynı soru yinelenmez
    r = selfreview.help_requests(env.conn)
    assert len(r) == 1 and r[0]["konu"] == "Keşif kaynağı" and r[0]["durum"] == "ACIK" and "yardim_istekleri" in selfreview.PROMPT
    assert selfreview.store_help(env.conn, env.clock, "çöp", task_id=None) == 0
    assert env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0 and env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0] == 0


def test_mentor_answers_close_the_question_and_reach_the_next_self_review(env):
    text = json.dumps({"yardim_istekleri": [{"konu": "Ritim durumu", "soru": "Ritimler CREATED durumunda kalıyor; takılıyor mu, nedenini ayıramıyorum."}], "oneriler": []}, ensure_ascii=False)
    selfreview.store_help(env.conn, env.clock, text, task_id="T")
    assert "henüz yanıtlanmamış sorular" in "\n".join(selfreview.evidence_lines(env.conn, env.keys, env.clock.now_ms()))
    selfreview.answer_help(env.conn, env.clock, 1, "Takılmıyor: CREATED yalnızca görevlerin oluşturulduğunu söyler; artık gerçek durum gösteriliyor.")
    ev = "\n".join(selfreview.evidence_lines(env.conn, env.keys, env.clock.now_ms()))
    assert "akıl hocasının yanıtı (soru: Ritim durumu): Takılmıyor" in ev and "henüz yanıtlanmamış" not in ev
    with pytest.raises(selfreview.SelfReviewError):
        selfreview.answer_help(env.conn, env.clock, 5, "olmayan soruya yanıt verilemez")
