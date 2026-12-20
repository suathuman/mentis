"""Sürekli ölçüm ve kota farkındalığı (ADR-092): sistem 'ilkeler işimi iyileştiriyor mu' sorusunu kendi döngüsünde, önceden kayıtlı kuralla ölçer."""
import json
from types import SimpleNamespace

from domains.evolution import research_eval as E
from kernel import content, rhythm

REC = {"rhythm_id": "RTM-T", "goal_id": "GOAL-VENTURES-KESIF"}
REPORT = "\n".join(f"- Ürün {i} aylık {10 + i} USD tutuyor ([fiyat sayfası](https://urun{i}.example/pricing))" for i in range(6))


def core_of(env):
    return SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)


def finish(env, tid, text):
    """Görevi tamamlanmış ve çıktısı yazılmış duruma getirir (yalnız ölçüm mantığı sınanıyor)."""
    out = content.put(env.conn, env.clock, env.keys, text, data_class="PUBLIC", domain="CORE", project_id="PRJ-DEMO", origin="MODEL", trusted=False, source_ref="test")
    cols = [x[1] for x in env.conn.execute("PRAGMA table_info(model_calls)")]
    vals = {"call_id": "ACT-" + tid, "task_id": tid, "state": "SUCCEEDED", "output_item_id": out, "created_ms": 1, "updated_ms": 1, "agent_id": "sample_agent", "project_id": "PRJ-DEMO", "logical_key": "o#1",
            "purpose": "x", "data_class": "PUBLIC", "request_sha256": "x", "request_json": "{}", "est_cost_rappen": 0, "actual_cost_rappen": 0, "input_items_json": "[]", "state_version": 1}
    env.conn.execute(f"INSERT INTO model_calls ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
    env.conn.execute("UPDATE tasks SET state='COMPLETED' WHERE task_id=?", (tid,))
    env.conn.commit()


def verdicts(good, n=6):
    return json.dumps({"sonuclar": [{"i": k + 1, "hukum": "DESTEKLIYOR" if k < good else "DESTEKLEMIYOR"} for k in range(n)]})


def create(env, tasks):
    for t in tasks:
        env.pulse.create_task(t, agent_id="sample_agent", actor="user")
    env.conn.commit()
    return [t["task_id"] for t in tasks]


def test_set_is_preregistered_and_rule_needs_both_margin_and_interval():
    s = E.load_set(E.C.ROOT / E.V2)
    assert s["rule"] == {"min_pairs": 12, "margin_points": 5, "confidence": 0.90} and len(s["questions"]) == 30 and len(set(s["questions"])) == 30
    mk = lambda ds: [{"with": 50 + d, "without": 50} for d in ds]   # noqa: E731
    assert E.decide_ci(mk([10] * 5), s["rule"])[0] == "YETERSIZ"
    assert E.decide_ci(mk([8, 12, 9, 11, 10, 7, 13, 9, 10, 11, 8, 12]), s["rule"])[0] == "IYILESTIRDI"
    assert E.decide_ci(mk([-8, -12, -9, -11, -10, -7, -13, -9, -10, -11, -8, -12]), s["rule"])[0] == "KOTULESTIRDI"
    assert E.decide_ci(mk([2, -1, 3, 0, 1, 2, -2, 1, 0, 3, 1, 2]), s["rule"])[0] == "GOSTERILEMEDI"            # eşiğin altında
    v, why = E.decide_ci(mk([90] + [0] * 11), s["rule"])                                                       # tek uç değer ortalamayı eşiğin üstüne çıkarır
    assert v == "GOSTERILEMEDI" and "güven aralığı" in why                                                    # ama aralık sıfırı içerir: hüküm verilmez


def test_each_run_starts_one_pair_then_verifies_and_never_distills_measurement_reports(env, tmp_path, monkeypatch):
    monkeypatch.setenv("MENTIS_LEARNING_DIR", str(tmp_path / "ogr"))
    core = core_of(env)
    ids = create(env, rhythm._measurement_tasks(REC, core, None))
    assert ids == ["TASK-OLCUM2-00I", "TASK-OLCUM2-00S"]
    with_p, without = (env.pulse.get_task(i)["inputs"]["plan"] for i in ids)
    assert any(o["op"] == "knowledge_bundle" for o in with_p) and not any(o["op"] == "knowledge_bundle" for o in without)      # tek fark ilke bloğu
    assert [t["task_id"] for t in rhythm._measurement_tasks(REC, core, None)] == ["TASK-OLCUM2-01I", "TASK-OLCUM2-01S"]       # sıradaki soru
    finish(env, ids[0], REPORT)
    finish(env, ids[1], "Kısa rapor, sayı ve bağlantı yok.")
    nxt = create(env, rhythm._measurement_tasks(REC, core, None))
    assert nxt == ["TASK-DOGRULUK-M-00I", "TASK-OLCUM2-01I", "TASK-OLCUM2-01S"]                # denetim + sıradaki çift; iddiası az kol denetlenmez
    pr = E.v2_progress(env.conn)
    assert pr["launched"] == 2 and pr["usable"] == [] and not pr["final"] and pr["next"] == 2
    finish(env, "TASK-DOGRULUK-M-00I", verdicts(6))
    n = env.conn.execute("SELECT COUNT(*) FROM principles").fetchone()[0]
    s = rhythm.run_ogrenme_isle(REC, None, core, ids + ["TASK-DOGRULUK-M-00I"])
    assert "0 öğrenme raporu yazıldı" in s and "ölçüm: 2/30 soru başladı, 0 kullanılabilir çift" in s
    assert env.conn.execute("SELECT COUNT(*) FROM principles").fetchone()[0] == n and not list((tmp_path / "ogr").glob("*.md"))
    row = json.loads(env.conn.execute("SELECT pairs_json FROM learning_evals WHERE set_id=? AND json_extract(pairs_json,'$.report')='TASK-OLCUM2-00I'", (E.V2_ACC,)).fetchone()[0])
    assert row["oran"] == 100.0


def test_quota_limits_what_a_run_creates_and_never_splits_a_pair(env):
    core = core_of(env)
    assert [t["task_id"] for t in rhythm._measurement_tasks(REC, core, 1)] == []                # bir çağrılık yer: çift yarım başlatılmaz
    assert len(rhythm._measurement_tasks(REC, core, 2)) == 2
    assert rhythm._research_calls_left(core) is None                                             # sınır kaydı yoksa karar Guardian'ındır
    for room, want in ((0, 0), (2, 2), (3, 3)):
        rhythm_left, rhythm._research_calls_left = rhythm._research_calls_left, lambda c, room=room: room
        try:
            got = rhythm.gen_ogrenme_gunluk(REC, None, core)
        finally:
            rhythm._research_calls_left = rhythm_left
        assert len(got) == want, (room, [t["task_id"] for t in got])


def test_verdict_is_recorded_once_when_every_arm_is_final(env, tmp_path, monkeypatch):
    monkeypatch.setenv("MENTIS_LEARNING_DIR", str(tmp_path / "ogr"))
    monkeypatch.setattr(E, "V2", str(tmp_path / "set.yaml"))
    (tmp_path / "set.yaml").write_text("schema: olcum-arastirma/2\nset_id: arastirma-v2\nrule: {min_pairs: 2, margin_points: 5, confidence: 0.90}\nquestions:\n"
                                       + "".join(f'  - "Deneme sorusu {i}: fiyatlar ve planlar nelerdir"\n' for i in range(3)), encoding="utf-8")
    monkeypatch.setattr(E.C, "ROOT", E.C.ROOT)
    core = core_of(env)
    for i in range(3):
        create(env, rhythm._measurement_tasks(REC, core, None)[-2:])
        for tag in "IS":
            finish(env, f"TASK-OLCUM2-{i:02d}{tag}", REPORT)
    while True:
        vs = create(env, [t for t in rhythm._measurement_tasks(REC, core, None) if t["task_id"].startswith("TASK-DOGRULUK-M-")])
        if not vs:
            break
        for v in vs:
            finish(env, v, verdicts(6 if v.endswith("I") else 3))
        rhythm.run_ogrenme_isle(REC, None, core, vs)
    r = env.conn.execute("SELECT verdict, summary FROM learning_evals WHERE set_id='arastirma-v2'").fetchall()
    assert len(r) == 1 and r[0]["verdict"] == "IYILESTIRDI" and "3 çift" in r[0]["summary"]
    assert rhythm._measurement_tasks(REC, core, None) == [] and "ÖLÇÜM" not in rhythm.run_ogrenme_isle(REC, None, core, [])      # hüküm yazıldı: ölçüm durur


def test_user_added_questions_jump_the_queue(env, monkeypatch):
    from domains.ventures import research
    monkeypatch.setattr(rhythm, "_measurement_tasks", lambda rec, core, room: [])
    q = "Herkese açık bir girişimcilik kanalının öğrettiği satış yöntemleri nelerdir ve hangileri bağımsız kanıtla destekleniyor"
    assert research.add_items(env.conn, env.clock, [{"track": "para", "question": q, "why": "Kullanıcı istedi, test"}], origin="USER", actor="user:test")[0] == 1
    got = rhythm.gen_ogrenme_gunluk(REC, None, core_of(env))
    assert got[0]["task_id"].startswith("TASK-OGRENME-U-") and q[:40] in got[0]["objective"] and len(got) == research.LEARN_WHEN_FREE      # çalışma hattı boş: tam kapasite
    q2 = "Daha sonra eklenen ikinci kullanıcı sorusu: uygulama pazarlamasında organik büyüme nasıl ölçülür"
    env.clock.advance(1000)
    research.add_items(env.conn, env.clock, [{"track": "para", "question": q2, "why": "Kullanıcı istedi, test"}], origin="USER", actor="user:test")
    assert q2[:40] in rhythm.gen_ogrenme_gunluk(REC, None, core_of(env))[0]["objective"]              # en son eklenen en önce


def test_failed_learning_question_is_asked_once_more_and_keeps_its_track(env, monkeypatch):
    """Gerileme (12.11.2026): hizmet yeniden başlarken yarıda kalan iki öğrenme sorusu düştü ve bir daha sorulmuyordu."""
    from domains.core import principles
    from domains.ventures import research
    monkeypatch.setattr(rhythm, "_measurement_tasks", lambda rec, core, room: [])
    core = core_of(env)
    first = create(env, rhythm.gen_ogrenme_gunluk(REC, None, core))
    env.conn.execute("UPDATE tasks SET state='FAILED' WHERE task_id=?", (first[0],))
    env.conn.execute("UPDATE tasks SET state='COMPLETED' WHERE task_id!=?", (first[0],))
    env.conn.commit()
    again = create(env, rhythm.gen_ogrenme_gunluk(REC, None, core))
    assert first[0] + "-R1" in again and principles.track_for(env.conn, first[0] + "-R1") == principles.track_for(env.conn, first[0])
    env.conn.execute("UPDATE tasks SET state='FAILED' WHERE task_id=?", (first[0] + "-R1",))
    env.conn.commit()
    item = next(it for it in research.all_items(env.conn) if first[0].endswith(it["id"][4:]))
    assert research.learn_tid(env.conn, item) == first[0] + "-R2"                                # üçüncü ve son deneme
    t = dict(env.conn.execute("SELECT * FROM tasks WHERE task_id=?", (first[0] + "-R1",)).fetchone())
    t["task_id"] = first[0] + "-R2"
    env.conn.execute(f"INSERT INTO tasks ({','.join(t)}) VALUES ({','.join('?' for _ in t)})", list(t.values()))
    env.conn.commit()
    assert research.learn_tid(env.conn, item) is None                                            # üç deneme de düştü: dördüncü yok
