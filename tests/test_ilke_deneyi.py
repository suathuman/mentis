"""İlke yükleme deneyi (ADR-151): atama, eşik kolu, kontrol kolu, denetim izi, kör puanlama, karar kuralı."""
import inspect
import json

from domains.core import principles, retrieval
from domains.evolution import ilke_deneyi as D
from domains.evolution import research_eval as E
from kernel import rhythm
from kernel.guardian import audit


def put(env, pid, rule, strength, task="TASK-OGRENME-ARA-01", track="arastirma"):
    env.conn.execute("INSERT INTO principles (principle_id, track, rule, basis, limit_text, urls_json, strength, source_task_id, norm, created_ms) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (pid, track, rule, "dayanak", "sınır", json.dumps(["https://x.example"] if strength == "KAYNAKLI" else []), strength, task, rule.lower(), 1))


def corpus(env):
    """Sorgu 'kohort retention abonelik'. A: ZAYIF yüksek puan; B: ZAYIF düşük puan (tek ortak kök, uzun belge); K1: KAYNAKLI düşük puan; K2/K3: KAYNAKLI ilgisiz."""
    put(env, "ILK-ARA-A", "kohort retention abonelik kaybı ölçümü", "ZAYIF", "TASK-OGRENME-ARA-02")
    put(env, "ILK-ARA-B", "retention " + " ".join(f"alakasız{i}x kelime{i}y" for i in range(12)), "ZAYIF", "TASK-OGRENME-ARA-03")
    put(env, "ILK-ARA-C", "retention " + " ".join(f"baska{i}x sozcuk{i}y" for i in range(12)), "KAYNAKLI", "TASK-OGRENME-ARA-04")
    for i in range(3):
        put(env, f"ILK-ARA-N{i}", f"tamamen başka konu{i} gündem{i} planlama{i} yöntemi{i}", "KAYNAKLI", f"TASK-OGRENME-ARA-1{i}")
    env.conn.commit()


Q = "kohort retention abonelik"


def test_assignment_is_deterministic_balanced_and_only_for_learning_track(monkeypatch):
    ids = [f"TASK-OGRENME-ARA-{i:03d}" for i in range(400)]
    arms = [principles.arm_for(t) for t in ids]
    assert arms == [principles.arm_for(t) for t in ids] and set(arms) == {"ilgili", "kontrol"}
    assert 140 <= arms.count("ilgili") <= 260                                   # kabaca dengeli
    assert principles.arm_for("TASK-CALISMA-1") is None and principles.arm_for("TASK-OGRENME-ARA-001", "yontemler") is None
    monkeypatch.setattr(principles, "SALT", "baska-tuz")
    assert [principles.arm_for(t) for t in ids] != arms                       # tuz atamayı değiştirir
    monkeypatch.setattr(principles, "EXPERIMENT_ON", False)                   # tek anahtar: kapalıysa kimse kola atanmaz
    assert all(principles.arm_for(t) is None for t in ids)


def test_ilgili_arm_drops_low_score_weak_but_keeps_sourced_and_kontrol_is_unchanged(env):
    corpus(env)
    base = [p["id"] for p in principles.select(env.conn, None, 10, Q)]
    assert [p["id"] for p in principles.select(env.conn, None, 10, Q, arm="kontrol")] == base          # kontrol = bugünkü çıktı
    assert "ILK-ARA-B" in base[:6]                                              # düşük puanlı ZAYIF ilgi yerinde yükleniyordu
    ilgili = [p["id"] for p in principles.select(env.conn, None, 10, Q, arm="ilgili")]
    assert "ILK-ARA-B" not in ilgili and "ILK-ARA-A" in ilgili and "ILK-ARA-C" in ilgili      # düşük ZAYIF gitti; yüksek ZAYIF ve düşük puanlı KAYNAKLI kaldı
    assert {"ILK-ARA-N0", "ILK-ARA-N1", "ILK-ARA-N2"} <= set(ilgili)              # boşalan yer dengeli KAYNAKLI seçime gitti
    assert len(ilgili) == len(base) - 1                                          # elenen ZAYIF kuyruğa da girmedi
    _, info = principles.select_with_info(env.conn, None, 10, Q, "ilgili")
    assert info["altinda"] == 1


def test_without_query_both_arms_are_identical_and_rank_is_unchanged(env):
    corpus(env)
    a = [p["id"] for p in principles.select(env.conn, None, 10, None, arm="ilgili")]
    assert a == [p["id"] for p in principles.select(env.conn, None, 10, None, arm="kontrol")] == [p["id"] for p in principles.select(env.conn, None, 10)]
    assert principles.select_with_info(env.conn, None, 10, None, "ilgili")[1] == {"altinda": 0}
    docs = [("a", "kohort retention abonelik"), ("b", "retention başka"), ("c", "hiç ilgisi yok")]
    assert retrieval.rank(Q, docs, 5) == [i for i, _ in retrieval.rank_scored(Q, docs, 5)] == ["a", "b"]
    assert retrieval.rank_scored(Q, docs, 5)[0][1] > retrieval.rank_scored(Q, docs, 5)[1][1] > 0


def test_arm_is_recorded_in_audit_detail_and_only_there(env):
    corpus(env)
    tid = next(t for t in (f"TASK-OGRENME-ARA-{i}" for i in range(50)) if principles.arm_for(t) == "ilgili")
    lines, detail = principles.bundle_detail(env.conn, tid, None, 10, Q)
    assert detail["kol"] == "ilgili" and detail["ilgili"] == principles.ESIK_ORAN and detail["altinda"] == 1
    assert [x["id"] for x in detail["ilkeler"]] == [ln.split()[2] for ln in lines]                      # iz = yüklenen satırlar
    assert "ILK-ARA-B" not in [x["id"] for x in detail["ilkeler"]]
    assert "ilgili" not in " ".join(lines) and "kol" not in " ".join(ln.split(".")[0] for ln in lines if "kol:" in ln)
    other = principles.bundle_detail(env.conn, "TASK-CALISMA-1", None, 10, Q)[1]
    assert "kol" not in other and set(other) == {"ilkeler", "zayif"}                                    # deney dışı görev: kol yazılmaz
    audit.append(env.conn, env.clock, actor="t", kind="knowledge.bundle", subject=tid, decision="ALLOW", reason="x", detail={"item_id": "I"} | detail)
    assert D.collect(env.conn)["atanan"] == {"ilgili": 1, "kontrol": 0}


def test_scorer_is_blind_to_the_arm(env):
    """Puanlayıcı girdisi yalnız rapor metninden kodla seçilen iddialar ve sabit istemdir; demet/kol hiçbir yoldan girmez."""
    assert set(inspect.signature(rhythm._verify_task).parameters) == {"core", "vid", "src", "goal_id", "text"}
    assert set(inspect.signature(E.claims).parameters) == {"text", "n"} and set(inspect.signature(E.verify_block).parameters) == {"cs"}
    for arm in principles.ARMS:
        assert arm not in E.VERIFY_PROMPT.split() and "kol" not in E.VERIFY_PROMPT.lower().split()
    report = "\n".join(f"- Madde {i}: oran yüzde {10 + i} olarak ölçüldü, kaynak https://k.example/{i} sayfasında." for i in range(8))

    def verify_input(core):
        t = rhythm._verify_task(core, "TASK-DOGRULUK-X", "TASK-OGRENME-X", "GOAL-CORE-DEMO", report)
        from kernel import content
        m = [o for o in t["inputs"]["plan"] if o["op"] == "model"][0]
        return json.dumps(t, sort_keys=True, ensure_ascii=False), "\n".join(content.read_internal(core.conn, core.keys, i) for i in m["items"])
    plan_json, body = verify_input(env)
    assert body == E.verify_block(E.claims(report))                                                     # girdi yalnız rapordan türer: kol ne olursa olsun aynı
    assert all(f'"{a}"' not in plan_json and a not in body for a in principles.ARMS) and "ILK-" not in plan_json + body


def test_decision_rule_adopt_rollback_continue_and_insufficient():
    base = [60.0 + (i % 5) * 2 for i in range(30)]
    assert D.decide([x + 10 for x in base], base)["karar"] == "BENIMSE"
    assert D.decide(base, [x + 10 for x in base])["karar"] == "GERI_AL"
    noisy = [50.0, 90.0, 60.0, 80.0, 40.0, 95.0] * 5
    assert D.decide(noisy, list(reversed(noisy[1:] + [70.0])))["karar"] == "DEVAM"                       # aralık sıfırı kapsar
    thin = D.decide([80.0] * 19, [50.0] * 30)
    assert thin["karar"] == "DEVAM" and "yetersiz" in thin["neden"]                                     # 19 < 20: büyük farka rağmen karar yok
    assert D.decide([80.0] * 20, [50.0] * 20)["karar"] == "BENIMSE"
    assert D.decide(base, base) == D.decide(base, base)                                                  # tohum sabit: yeniden üretilebilir


def test_report_is_read_only_and_flags_a_vacuous_experiment(env):
    for i in range(3):
        tid = f"TASK-OGRENME-ARA-{i}"
        audit.append(env.conn, env.clock, actor="t", kind="knowledge.bundle", subject=tid, decision="ALLOW", reason="x", detail={"kol": "ilgili", "altinda": 0})
        env.conn.execute("INSERT INTO learning_evals (eval_id, set_id, rule_json, pairs_json, verdict, summary, created_ms) VALUES (?,?,?,?,?,?,?)",
                         (f"OLC-{i}", "dogruluk-v1", "{}", json.dumps({"report": tid, "oran": None if i == 0 else 70.0 + i}), "DOGRULUK", "s", i))
    env.conn.execute("INSERT INTO learning_evals (eval_id, set_id, rule_json, pairs_json, verdict, summary, created_ms) VALUES (?,?,?,?,?,?,?)",
                     ("OLC-9", "dogruluk-v1", "{}", json.dumps({"report": "TASK-OGRENME-ARA-1", "oran": 90.0}), "DOGRULUK", "s", 99))        # yeniden denetim: sonuncusu geçerli
    env.conn.commit()
    before = env.conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0]
    c = D.collect(env.conn)
    assert sorted(c["arms"]["ilgili"]) == [72.0, 90.0] and c["puansiz"] == 1
    txt = D.report(env.conn)
    assert "UYARI" in txt and "KARAR: DEVAM" in txt and env.conn.execute("SELECT COUNT(*) FROM audit_log").fetchone()[0] == before


def test_plan_gives_the_query_only_to_the_ilgili_arm_and_the_arms_then_differ(env):
    from domains.ventures import research
    q = "kohort retention abonelik kaybı nasıl ölçülür"
    ids = [f"TASK-OGRENME-ARA-{i}" for i in range(60)]
    t_il = next(t for t in ids if principles.arm_for(t) == "ilgili")
    t_ko = next(t for t in ids if principles.arm_for(t) == "kontrol")
    base = research.learning_plan(q)
    assert research.learning_plan(q, task_id=t_ko) == base and "query" not in base[1]               # kontrol: bugünkü plan, birebir
    p_il = research.learning_plan(q, task_id=t_il)
    assert p_il[1] == base[1] | {"query": q} and p_il[0] == base[0] and p_il[2:] == base[2:]       # fark yalnız sorgu; sorgu modele giden aynı soru metni
    assert research.learning_plan(q, task_id="TASK-CALISMA-1") == base                              # deney dışı görev etkilenmez
    corpus(env)
    kontrol = [x["id"] for x in principles.select(env.conn, None, 10, base[1].get("query"), arm="kontrol")]
    ilgili = [x["id"] for x in principles.select(env.conn, None, 10, p_il[1]["query"], arm="ilgili")]
    assert kontrol != ilgili and "ILK-ARA-B" not in ilgili                                           # artık kollar gerçekten ayrışıyor
