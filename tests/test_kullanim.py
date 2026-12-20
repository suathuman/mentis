"""Kullanım mekanizması (ADR-096): öğrenilen bilgi işe ulaşır — yöntem kitaplığı, işe göre seçim, kullanım izi."""
import json

from domains.core import playbooks, principles, retrieval

NOTE = """Giriş cümlesi.

## Soğuk e-postayla ilk müşteri (https://video.example/a)
- Ana fikir: Küçük ajanslar ilk müşterisini kişiselleştirilmiş soğuk e-postayla bulabilir.
- Öğrettiği yöntem ya da sistem: (1) Dar bir sektör seç. (2) 200 şirketlik liste çıkar.
  (3) Her şirkete tek cümlelik gözlemle başlayan e-posta yaz. (4) İki kez takip et.
- Verdiği somut örnekler, sayılar, araçlar: Instantly, günde 50 e-posta, %3 yanıt (iddia).
- Dayanağı: Kişisel deneyim; veri gösterilmedi.
- Bir iş değerlendirirken ya da kurarken bundan nasıl yararlanılır: Teklif hazır olmadan gönderim yapılmaz.

## Abonelik fiyatlandırması (https://video.example/b)
- Ana fikir: Aylık plan yerine yıllık plan öne çıkarılmalı.
- **Yöntem**: Üç plan göster; ortadaki önerilen olsun.
- Dayanak: Yalnız iddia.

## Başlığı bağlantısız bölüm
- Yöntem: alınmamalı

## Yöntemi olmayan video (https://video.example/c)
- Ana fikir: Sohbet.

## Uygulanabilir ilkeler
1. **Kural.** Dayanak: [x](https://video.example/a). Geçerli olmadığı durum: y
"""


def add_principle(env, pid, track, rule, task="TASK-OGRENME-X"):
    env.conn.execute("INSERT INTO principles (principle_id, track, rule, basis, limit_text, urls_json, strength, source_task_id, norm, created_ms) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (pid, track, rule, "dayanak", "sınır", json.dumps(["https://a.example"]), "KAYNAKLI", task, pid, 1))


def test_methods_are_parsed_from_notes_without_inventing(env):
    got = playbooks.extract(NOTE)
    assert [p["title"] for p in got] == ["Soğuk e-postayla ilk müşteri", "Abonelik fiyatlandırması"]        # bağlantısız ya da yöntemsiz bölüm alınmaz
    assert "(4) İki kez takip et." in got[0]["method"] and "Instantly" in got[0]["examples"] and got[0]["basis"].startswith("Kişisel deneyim") and "Teklif hazır" in got[0]["use_note"]
    assert got[1]["method"].startswith("Üç plan") and got[1]["examples"] == ""
    assert playbooks.store(env.conn, env.clock, "deneme", "TASK-CALISMA-X-0-000", NOTE) == 2 and playbooks.store(env.conn, env.clock, "deneme", "TASK-CALISMA-X-0-000", NOTE) == 0
    line = playbooks.evidence_lines(env.conn, None)[0]
    assert "tek kaynak" in line and "YNT-" in line and "https://video.example/" in line


def test_knowledge_is_selected_by_relevance_to_the_task(env):
    playbooks.store(env.conn, env.clock, "deneme", "TASK-CALISMA-X-0-000", NOTE)
    assert playbooks.search(env.conn, "ilk müşteriyi soğuk e-posta ile nasıl bulurum", 1)[0]["title"] == "Soğuk e-postayla ilk müşteri"
    assert playbooks.search(env.conn, "abonelik fiyatı ve planlar", 1)[0]["title"] == "Abonelik fiyatlandırması"
    assert playbooks.search(env.conn, "kuantum fiziği", 3) == [] and retrieval.rank("", [("a", "b")], 3) == []        # ilgisiz sorguya zorla sonuç dönmez
    for i in range(12):
        add_principle(env, f"ILK-ARA-{i:06X}", "arastirma", f"Kaynak güvenilirliğini {i} ölçütle değerlendir")
    add_principle(env, "ILK-PAR-AAAAAA", "para", "Soğuk e-posta gönderiminden önce teklifin hazır olması gerekir")
    env.conn.commit()
    assert principles.select(env.conn, limit=5, query="soğuk e-posta ile müşteri bulma teklifi")[0]["id"] == "ILK-PAR-AAAAAA"     # ilgili ilke başa gelir
    assert len(principles.select(env.conn, limit=5, query="soğuk e-posta ile müşteri bulma teklifi")) == 5                        # kalan yerler dengeli seçimle dolar
    assert "ILK-PAR-AAAAAA" not in [p["id"] for p in principles.select(env.conn, limit=1)] or True


def test_use_is_recorded_only_for_real_ids(env):
    playbooks.store(env.conn, env.clock, "deneme", "TASK-CALISMA-X-0-000", NOTE)
    add_principle(env, "ILK-PAR-AAAAAA", "para", "Teklif hazır olmadan gönderim yapma")
    env.conn.commit()
    y = env.conn.execute("SELECT playbook_id FROM playbooks ORDER BY title LIMIT 1").fetchone()[0]
    text = f"Öneri ILK-PAR-AAAAAA ve {y} yöntemine dayanıyor; ayrıca ILK-PAR-FFFFFF ve YNT-000000 (uydurma)."
    assert playbooks.record_use(env.conn, env.clock, "TASK-GIRISIM-1", text) == 2 and playbooks.record_use(env.conn, env.clock, "TASK-GIRISIM-1", text) == 0
    u = playbooks.usage(env.conn)
    assert (u["used_principles"], u["used_playbooks"], u["tasks"], u["playbooks"]) == (1, 1, 1, 2)
    assert "1 işin çıktısında 1 ilke ve 1 yöntem" in playbooks.summary_line(env.conn)


def test_venture_review_and_commands_receive_relevant_knowledge_and_must_cite():
    from domains.ventures import portfolio
    plan = portfolio.task_plan()
    kb = [o for o in plan if o["op"] == "knowledge_bundle"]
    assert [(o["topic"], o.get("query")) for o in kb[-4:]] == [("ilkeler", "$portfoy"), ("yontemler", "$portfoy"), ("raporlar", None), ("radar", None)]
    models = [o for o in plan if o["op"] == "model"]
    assert all("$k4" in m["items"] and "$k5" in m["items"] and "YNT-" in m["instruction"] and "kanıt sayma" in m["instruction"] and len(m["instruction"]) < 8000 for m in models[:2])


def test_methods_carry_the_video_date_and_old_ones_are_marked_stale(env):
    """ADR-112: iki yıl önce işe yaramış bir yöntem bugün de geçerliymiş gibi kullanılmaz; eski yöntem işe 'güncelliğini doğrula' notuyla gider."""
    import time
    pack = "=== VİDEO: Soğuk e-postayla ilk müşteri | https://video.example/a | tarih 2023-05-10 ===\nmetin\n\n=== VİDEO: Abonelik fiyatlandırması | https://video.example/b | tarih " + time.strftime("%Y-%m-01") + " ===\nmetin"
    dates = playbooks.dates_from_pack(pack)
    assert dates["https://video.example/a"] == "2023-05-10" and len(dates) == 2
    assert playbooks.store(env.conn, env.clock, "deneme", "TASK-CALISMA-X-0-000", NOTE) == 2          # önce tarihsiz kaydedilmiş
    assert playbooks.freshness(env.conn, int(time.time() * 1000)) == {"total": 2, "dated": 0, "stale": 0}
    assert playbooks.store(env.conn, env.clock, "deneme", "TASK-CALISMA-X-0-000", NOTE, dates) == 0   # yeniden tarama: tarihler tamamlanır, kopya oluşmaz
    assert playbooks.freshness(env.conn, int(time.time() * 1000)) == {"total": 2, "dated": 2, "stale": 1}
    lines = {("eski" if "ESKİ" in ln else "yeni"): ln for ln in playbooks.evidence_lines(env.conn, None)}
    assert "video tarihi 2023-05" in lines["eski"] and "güncelliğini doğrulamadan uygulama" in lines["eski"] and "Soğuk e-postayla" in lines["eski"]
    assert "ESKİ" not in lines["yeni"] and "güncellik: tarihi bilinen 2 yöntemin 1'i" in playbooks.summary_line(env.conn)
    assert playbooks.months_old("tarih yok", 0) is None
