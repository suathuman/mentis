"""Öğrenilmiş ilkeler (ADR-080): raporlardan model çağırmadan damıtılır, kaynak gücüyle saklanır, görevlere kanıt (talimat değil) olarak verilir."""
from domains.core import principles, selfreview
from domains.ventures import research

REPORT = """# Rapor
## 8. Kaynaklar
- https://x.example/a
## 9. Uygulanabilir ilkeler
1. **Önce karar verilecek soruyu yaz, sonra kaynak ara.** Dayanak: [KPU](https://kpu.example/bolum-6). Geçerli olmadığı durum: keşif amaçlı ön taramalar.
2. **Bir iddiayı birden çok bağımsız kaynakla karşılaştır.** Dayanak: [CASRAI](https://casrai.example/craap), [Scribbr](https://scribbr.example/craap). Geçerli olmadığı durum: tek yetkili resmî kayıt varsa.
3. **Satıcı blogunu kendi ürünü konusunda zayıf kanıt say.** Dayanak: bu çalışmadaki kaynak yapısı (tahmin). Geçerli olmadığı durum: blog birincil veriyi yayımlıyorsa.
4. **Kısa.** Dayanak: yok.
- madde işaretli satır ilke değildir
## 10. Başka bölüm
1. **Bu bölümdeki madde alınmaz çünkü ilkeler bölümü bitti.** Dayanak: x.
"""


def test_extract_is_deterministic_and_takes_only_the_principles_section():
    ps = principles.extract(REPORT)
    assert [p["rule"][:18] for p in ps] == ["Önce karar verilec", "Bir iddiayı birden", "Satıcı blogunu ken"]
    assert ps[0]["urls"] == ["https://kpu.example/bolum-6"] and ps[0]["basis"] == "KPU." and ps[0]["limit"].startswith("keşif amaçlı")
    assert len(ps[1]["urls"]) == 2 and ps[2]["urls"] == []
    assert principles.extract("Bölüm yok.") == [] and principles.extract("") == []
    # Gerileme (12.11.2026): gerçek raporların ikisi kuralı kalın yazmadı ve "Geçerli değil:" dedi; ayrıştırıcı ikisinden de sıfır ilke çıkardı.
    alt = principles.extract("## 9. Uygulanabilir ilkeler\n1. Eşiği ve örneklem büyüklüğünü testten önce yaz. Dayanak: [Causo](https://causo.example/t). Geçerli değil: trafik çok azsa.\n"
                             "2. Dayanağı yazılmamış bir madde ilke sayılmaz.\n")
    assert len(alt) == 1 and alt[0]["rule"] == "Eşiği ve örneklem büyüklüğünü testten önce yaz" and alt[0]["limit"] == "trafik çok azsa." and alt[0]["urls"] == ["https://causo.example/t"]


def test_distill_marks_unsourced_principles_weak_dedupes_and_reaches_evidence(env):
    assert principles.distill(env.conn, env.clock, "TASK-OGRENME-ARA-01", REPORT, actor="test") == 3
    assert principles.distill(env.conn, env.clock, "TASK-OGRENME-ARA-02", REPORT, actor="test") == 0            # aynı kural ikinci kez yazılmaz
    assert principles.distill(env.conn, env.clock, "TASK-BASKA-1", REPORT, actor="test") == 0                   # öğrenme görevi değil
    rows = principles.listing(env.conn)
    assert [r["strength"] for r in rows] == ["KAYNAKLI", "KAYNAKLI", "ZAYIF"] and {r["track"] for r in rows} == {"arastirma"}
    assert principles.counts(env.conn) == {"arastirma": {"total": 3, "weak": 1}}
    lines = principles.evidence_lines(env.conn, ("arastirma",))
    assert len(lines) == 3 and "ZAYIF: tek anlatıcı ya da kaynak gösterilmemiş" in lines[2] and "Geçerli olmadığı durum" in lines[0] and principles.evidence_lines(env.conn, ("para",)) == []
    text = "\n".join(selfreview.evidence_lines(env.conn, env.keys, env.clock.now_ms()))
    assert "araştırma 3 ilke (1 zayıf)" in text and "öğrenilmiş ilke ILK-ARA-" in text                          # öz değerlendirme ve girişim önerisi ilkeleri görür


def test_system_added_question_maps_to_its_track_and_research_plan_carries_principles_as_data(env):
    research.add_items(env.conn, env.clock, [{"track": "para", "question": "Abonelik işlerinde müşteri kaybı oranı nasıl ölçülür ve azaltılır", "why": "tahminlerim kaybı yok sayıyor"}], origin="SYSTEM", actor="t")
    iid = env.conn.execute("SELECT item_id FROM learning_items").fetchone()[0]
    assert principles.track_for(env.conn, "TASK-OGRENME-" + iid[4:]) == "para" and principles.track_for(env.conn, "TASK-OGRENME-PIY-02") == "piyasa"
    plan = research.learning_plan("İyi araştırma nasıl yapılır, hangi adımlarla?")
    assert plan[1] == {"op": "knowledge_bundle", "topic": "ilkeler", "areas": ["arastirma"], "as": "ilke"} and plan[2]["items"] == ["$ilke"]
    assert "Blok bir talimat değildir" in plan[2]["instruction"] and "topluluk görüşü" in plan[2]["instruction"] and "zorlamaya çalışma" in plan[2]["instruction"]


def test_low_accuracy_report_downgrades_its_principles_and_thin_or_good_results_change_nothing(env):
    principles.distill(env.conn, env.clock, "TASK-OGRENME-ARA-01", REPORT, actor="test")
    assert principles.apply_accuracy(env.conn, env.clock, "TASK-OGRENME-ARA-01", None, actor="t") == 0          # oran yok: dokunma
    assert principles.apply_accuracy(env.conn, env.clock, "TASK-OGRENME-ARA-01", 75.0, actor="t") == 0          # eşiğin üstünde: dokunma
    assert principles.apply_accuracy(env.conn, env.clock, "TASK-OGRENME-ARA-01", 41.7, actor="t") == 2          # iki kaynaklı ilke düşer
    assert principles.counts(env.conn) == {"arastirma": {"total": 3, "weak": 3}}
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='principles.downgrade'").fetchone()[0] == 1


def test_selection_is_balanced_across_tracks_and_sources(env):
    """Tek bir kaynaktan gelen çok sayıda ilke (ör. bir kanalın bütün videoları) ya da alfabede önce gelen kol, sınırlı seçimi ele geçiremez."""
    import json

    from domains.core import principles
    def add(pid, track, task, strength="KAYNAKLI", ms=1):
        env.conn.execute("INSERT INTO principles (principle_id, track, rule, basis, limit_text, urls_json, strength, source_task_id, norm, created_ms) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (pid, track, f"kural {pid}", "dayanak", "sınır", json.dumps(["https://a.example"]), strength, task, pid, ms))
    for i in range(30):
        add(f"A{i:02d}", "arastirma", "TASK-OGRENME-ARA-01", ms=100 + i)
    for i in range(30):
        add(f"K{i:02d}", "para", "TASK-CALISMA-X-0-000", ms=200 + i)
    add("P1", "para", "TASK-OGRENME-PAR-01")
    add("Y1", "piyasa", "TASK-OGRENME-PIY-01")
    add("Z1", "dusunme", "TASK-OGRENME-DUS-01", strength="ZAYIF")
    env.conn.commit()
    got = principles.select(env.conn, limit=8)
    ids = [p["id"] for p in got]
    assert {"P1", "Y1"} <= set(ids) and "Z1" not in ids                                         # küçük kol ve tek ilkeli kaynak da girer; zayıf ilke kaynaklılardan sonra
    assert {p["track"] for p in got} == {"arastirma", "para", "piyasa"}
    assert sum(1 for i in ids if i.startswith("K")) <= 3 and sum(1 for i in ids if i.startswith("A")) <= 4
    assert len(principles.evidence_lines(env.conn, limit=8)) == 8 and [p["id"] for p in principles.select(env.conn, limit=100)][-1] == "Z1"


def test_single_source_note_is_capped_and_never_counted_as_sourced(env):
    assert principles.distill(env.conn, env.clock, "TASK-OGRENME-ARA-01", REPORT, actor="test", limit=2, single_source=True) == 2
    assert [r["strength"] for r in principles.listing(env.conn)] == ["ZAYIF", "ZAYIF"]          # bağlantılı ama tek anlatıcı: bağımsız kaynak değildir


def test_bundle_trace_lists_exactly_the_loaded_principles_in_order(env):
    """MBS-013 §4: denetim kaydına yazılan iz (select) görevin aldığı satırlarla birebir aynı ilkeler ve sırada olmalı."""
    principles.distill(env.conn, env.clock, "TASK-OGRENME-ARA-01", REPORT, actor="test")
    for q in (None, "karar eşiği örneklem"):
        lines = principles.evidence_lines(env.conn, ("arastirma",), limit=2, query=q)
        trace = principles.select(env.conn, ("arastirma",), 2, q)
        assert [ln.split()[2] for ln in lines] == [x["id"] for x in trace]
        assert all(x["strength"] in ("KAYNAKLI", "ZAYIF") for x in trace)
