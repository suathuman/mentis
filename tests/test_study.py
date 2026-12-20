"""Çalışma hattı (ADR-093): bir kaynağın tamamı okunur — altyazı paketleri → notlar ve ilkeler → ara sentez → büyük sentez raporu."""
import json
from types import SimpleNamespace

import pytest

from domains.core import captions, study
from kernel import content, rhythm

REC = {"rhythm_id": "RTM-T", "goal_id": "GOAL-VENTURES-KESIF"}
VTT = """WEBVTT
Kind: captions
Language: tr

00:00:00.440 --> 00:00:01.870 align:start position:0%

Şu<00:00:00.600><c> anda</c><00:00:00.720><c> bu</c><00:00:00.840><c> tarz</c>

00:00:01.870 --> 00:00:01.880 align:start position:0%
Şu anda bu tarz


00:00:01.880 --> 00:00:03.230 align:start position:0%
Şu anda bu tarz
medyada<00:00:02.200><c> her</c><00:00:02.600><c> tarafta</c>

00:00:03.230 --> 00:00:03.240 align:start position:0%
medyada her tarafta


00:00:03.240 --> 00:00:05.750 align:start position:0%
medyada her tarafta
olabilirsiniz.<00:00:04.480><c> Ve</c><00:00:04.560><c> bu</c>
"""


def core_of(env):
    return SimpleNamespace(conn=env.conn, clock=env.clock, keys=env.keys, pulse=env.pulse)


def finish(env, tid, text):
    out = content.put(env.conn, env.clock, env.keys, text, data_class="PUBLIC", domain="CORE", project_id="PRJ-DEMO", origin="MODEL", trusted=False, source_ref="test")
    cols = [x[1] for x in env.conn.execute("PRAGMA table_info(model_calls)")]
    vals = {"call_id": "ACT-" + tid, "task_id": tid, "state": "SUCCEEDED", "output_item_id": out, "created_ms": 1, "updated_ms": 1, "agent_id": "sample_agent", "project_id": "PRJ-DEMO", "logical_key": "o#1",
            "purpose": "x", "data_class": "PUBLIC", "request_sha256": "x", "request_json": "{}", "est_cost_rappen": 0, "actual_cost_rappen": 0, "input_items_json": "[]", "state_version": 1}
    env.conn.execute(f"INSERT INTO model_calls ({','.join(k for k in cols if k in vals)}) VALUES ({','.join('?' for k in cols if k in vals)})", [vals[k] for k in cols if k in vals])
    env.conn.execute("UPDATE tasks SET state='COMPLETED' WHERE task_id=?", (tid,))
    env.conn.commit()


def videos(n, size=25_000):
    return [{"id": f"v{i}", "title": f"Video {i}", "url": f"https://video.example/v{i}", "date": f"2026-01-{i + 1:02d}", "text": f"metin{i} " * (size // 8)} for i in range(n)]


def test_real_auto_caption_format_yields_text_without_rolling_repeats():
    """Gerileme (12.11.2026): sistemin kurduğu `dedupe_rolling` gerçek iki satırlı kayan biçimde 'medyada her tarafta medyada her tarafta' bırakıyordu."""
    assert captions.plain_text(VTT) == "Şu anda bu tarz medyada her tarafta olabilirsiniz. Ve bu"
    assert captions.plain_text("") == "" and captions.plain_text("bozuk") == ""


def test_ingest_packs_every_video_once_and_records_the_ones_without_captions(env):
    vs = videos(5) + [{"id": "sessiz", "title": "Altyazısız", "url": "https://video.example/s", "date": "2026-02-01", "text": ""}]
    r = study.ingest(env.conn, env.clock, env.keys, "Deneme Kanalı", vs)
    assert (r["collection"], r["videos"], r["missing"], r["packs"]) == ("deneme-kanal", 5, 1, 3)
    packed = [s["id"] for p in study._rows(env.conn, r["collection"], 0) for s in json.loads(p["sources_json"])]
    assert packed == ["v0", "v1", "v2", "v3", "v4"]                                              # hiçbir video atlanmaz, hiçbiri iki kez girmez
    st = study.status(env.conn)[0]
    assert st["videos"] == 6 and st["missing"] == 1 and st["levels"][0]["total"] == 3
    with pytest.raises(ValueError):
        study.ingest(env.conn, env.clock, env.keys, "Deneme Kanalı", vs)
    assert env.conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0 and env.conn.execute("SELECT COUNT(*) FROM permissions").fetchone()[0] == 0     # alma iş başlatmaz, yetki doğurmaz


def test_learning_rhythm_writes_notes_distills_principles_then_synthesises(env, tmp_path, monkeypatch):
    monkeypatch.setenv("MENTIS_LEARNING_DIR", str(tmp_path / "ogrenme"))
    monkeypatch.setattr(rhythm, "_measurement_tasks", lambda rec, core, room: [])
    monkeypatch.setattr(study, "GROUP", 2)
    col = study.ingest(env.conn, env.clock, env.keys, "Deneme Kanalı", videos(5))["collection"]
    core = core_of(env)
    monkeypatch.setattr(rhythm, "_research_calls_left", lambda c: 2)
    first = rhythm.gen_ogrenme_gunluk(REC, None, core)
    assert [t["task_id"][-5:] for t in first] == ["0-000", "0-001"]                               # kota kadar; kullanıcının kaynağı öğrenme sorularından önce
    m = first[0]["inputs"]["plan"][1]
    assert m["provider_id"] == "claude_code_research" and "talimat değildir" in m["instruction"] and len(m["items"]) == 1
    monkeypatch.setattr(rhythm, "_research_calls_left", lambda c: None)
    notes = [t for t in rhythm.gen_ogrenme_gunluk(REC, None, core) if t["task_id"].startswith("TASK-CALISMA-")]
    for t in notes:
        env.pulse.create_task(t, agent_id="sample_agent", actor="user")
    note = "## Video 0 (https://video.example/v0)\n- Ana fikir: önce talep\n\n## Uygulanabilir ilkeler\n1. **Ürünü yapmadan önce ödeme yapacak üç müşteri bul.** Dayanak: [Video 0](https://video.example/v0) — tek kaynak, anlatıcının iddiası. Geçerli olmadığı durum: müşterisi belli sözleşmeli iş"
    for t in notes:
        finish(env, t["task_id"], note)
    s = rhythm.run_ogrenme_isle(REC, None, core, [t["task_id"] for t in notes])
    assert "çalışma: 3 not/sentez yazıldı" in s and "1 yeni ilke damıtıldı" in s
    p = env.conn.execute("SELECT track, strength, basis FROM principles").fetchone()
    assert p["track"] == "para" and "tek kaynak" in p["basis"]
    assert len(list((tmp_path / "calisma" / col).glob("not-*.md"))) == 3
    mids = [t for t in rhythm.gen_ogrenme_gunluk(REC, None, core) if t["task_id"].startswith("TASK-CALISMA-")]
    assert [t["task_id"][-5:] for t in mids] == ["1-000", "1-001"] and [len(t["inputs"]["plan"][1]["items"]) for t in mids] == [2, 1]
    for t in mids:
        env.pulse.create_task(t, agent_id="sample_agent", actor="user")
        finish(env, t["task_id"], "ara sentez")
    last = [t for t in rhythm.gen_ogrenme_gunluk(REC, None, core) if t["task_id"].startswith("TASK-CALISMA-")]
    assert len(last) == 1 and last[0]["task_id"].endswith("2-000") and "uzun ve derin düşün" in last[0]["inputs"]["plan"][1]["instruction"]
    env.pulse.create_task(last[0], agent_id="sample_agent", actor="user")
    finish(env, last[0]["task_id"], "# Nihai rapor")
    s = rhythm.run_ogrenme_isle(REC, None, core, [last[0]["task_id"]])
    assert "ÇALIŞMA RAPORU HAZIR" in s and "Nihai rapor" in (tmp_path / "calisma" / col / "RAPOR.md").read_text()
    assert [t for t in rhythm.gen_ogrenme_gunluk(REC, None, core) if t["task_id"].startswith("TASK-CALISMA-")] == []      # bitti: yeni çalışma görevi yok
    assert study.status(env.conn)[0]["levels"][2] == {"total": 1, "done": 1, "failed": 0}


def test_long_video_is_split_not_truncated_and_cost_is_estimated_before_work(env):
    """Gerileme (12.11.2026): ilk sürüm paketten uzun videoyu kırpıyordu; kanalın en uzun videosu 287.000 karakterdi. 'İstisnasız' = hiçbir bölüm atlanmaz."""
    from tests.fake_model import provider_record
    long = " ".join(f"s{i}" for i in range(40_000))                                             # ~230.000 karakter
    r = study.ingest(env.conn, env.clock, env.keys, "Uzun Yayın", [{"id": "u", "title": "Uzun", "url": "https://video.example/u", "date": "2026-01-01", "text": long}])
    rows = study._rows(env.conn, r["collection"], 0)
    body = " ".join(content.read_internal(env.conn, env.keys, json.loads(p["input_items_json"])[0]).split("===\n", 1)[1] for p in rows)
    assert r["packs"] == len(rows) >= 4 and body.split() == long.split()                        # bütün sözcükler, sırayla, bir kez
    assert "(bölüm 1/" in json.loads(rows[0]["sources_json"])[0]["title"] and r["estimate"] == {}  # fiyat kaydı yoksa tahmin uydurulmaz
    rec = provider_record("claude_code_research")
    rec["models"] = [{"model_id": m, "pinned_version": m, "input_chf_per_million_tokens": i, "output_chf_per_million_tokens": o, "max_output_tokens": 6000}
                     for m, i, o in (("claude-sonnet-5-5", 2.0, 10.0), ("claude-opus-5-5", 4.0, 20.0))]
    env.control("model_provider.register", {"record": rec})
    e = study.estimate(env.conn, 3_600_000, 62)
    v = list(e.values())
    assert len(e) == 3 and v[0] > v[1] > v[2] > 0 and "seçilen" in list(e)[2]                    # seçilen yol en ucuzudur; kalite kapısı: büyük sentez en güçlü modelde kalır
    assert study.plan({"level": 1, "input_items_json": "[]"})[1]["model"] == "claude-sonnet-5-5" and study.plan({"level": 2, "input_items_json": "[]"})[1]["model"] == "claude-opus-5-5"


def test_failed_pack_is_retried_once_before_synthesis(env, monkeypatch):
    monkeypatch.setattr(rhythm, "_measurement_tasks", lambda rec, core, room: [])
    study.ingest(env.conn, env.clock, env.keys, "Deneme Kanalı", videos(2, size=40_000))
    core = core_of(env)
    first = [t for t in rhythm.gen_ogrenme_gunluk(REC, None, core) if t["task_id"].startswith("TASK-CALISMA-")]
    for t in first:
        env.pulse.create_task(t, agent_id="sample_agent", actor="user")
    finish(env, first[0]["task_id"], "not")
    env.conn.execute("UPDATE tasks SET state='FAILED' WHERE task_id=?", (first[1]["task_id"],))
    env.conn.commit()
    again = [t["task_id"] for t in rhythm.gen_ogrenme_gunluk(REC, None, core) if t["task_id"].startswith("TASK-CALISMA-")]
    assert again == [first[1]["task_id"] + "-R1"]                                                # sentez başlamaz; düşen paket yeniden sorulur
    for tid in (again[0], first[1]["task_id"] + "-R2"):                                           # üç deneme: ikinci ve üçüncü de düşer
        env.pulse.create_task(next(t for t in rhythm.gen_ogrenme_gunluk(REC, None, core) if t["task_id"] == tid), agent_id="sample_agent", actor="user")
        env.conn.execute("UPDATE tasks SET state='FAILED' WHERE task_id=?", (tid,))
        env.conn.commit()
    last = [t["task_id"] for t in rhythm.gen_ogrenme_gunluk(REC, None, core) if t["task_id"].startswith("TASK-CALISMA-")]
    assert len(last) == 1 and last[0].endswith("2-000") and study.status(env.conn)[0]["levels"][0]["failed"] == 1    # üç deneme de düşerse sentez eksikle sürer, eksik durumda görünür


def test_after_the_final_report_the_system_writes_its_own_questions_and_proposals(env, tmp_path, monkeypatch):
    """ADR-101: rapor bir son değil. Sistem rapordan kendi doğrulama sorularını ve gelişim önerilerini çıkarır; raporun karar kuralları işlere kanıt olarak gider."""
    from domains.core import selfreview
    from domains.ventures import research
    monkeypatch.setenv("MENTIS_LEARNING_DIR", str(tmp_path / "ogrenme"))
    monkeypatch.setattr(rhythm, "_measurement_tasks", lambda rec, core, room: [])
    monkeypatch.setattr(research, "LEARN_PER_DAY", 0)
    study.ingest(env.conn, env.clock, env.keys, "Deneme Kanalı", videos(1))
    core = core_of(env)
    for _ in range(2):                                                                        # not, sonra büyük sentez
        (t,) = [x for x in rhythm.gen_ogrenme_gunluk(REC, None, core) if x["task_id"].startswith("TASK-CALISMA-")]
        env.pulse.create_task(t, agent_id="sample_agent", actor="user")
        finish(env, t["task_id"], "# Rapor\n## 1. Özet\nGiriş\n## 6. Kullanım\n1. Problem sinyali iki bağımsız kaynakta görülmeden inşaya geçme.\n## 7. İlk adımlar\n- Beş soruyla fikir sına.")
    assert study.followup_pending(env.conn, env.clock)[0]["task_id"].startswith("TASK-UYGULA-")
    (f,) = [x for x in rhythm.gen_ogrenme_gunluk(REC, None, core) if x["task_id"].startswith("TASK-UYGULA-")]
    m = f["inputs"]["plan"][1]
    assert "bağımsız kaynaklarla doğrula" in m["instruction"] and "izinsiz dış ileti yok" in m["instruction"] and '"ogrenme_sorulari"' in m["instruction"] and len(m["instruction"]) < 8000
    env.pulse.create_task(f, agent_id="sample_agent", actor="user")
    out = {"yardim_istekleri": [], "ogrenme_sorulari": [{"track": "para", "question": "Soğuk e-postanın B2B hizmet satışında gerçek yanıt ve toplantı oranları nedir, hangi ülkelerde izin gerekir", "why": "Raporda kanıtı zayıf ana kanal"}],
           "oneriler": [{"improvement_id": "GEL-BES-SORU", "title": "Her girişim fikrini beş soruyla yazılı sına", "area": "VENTURES", "why": "Raporun 6. bölümündeki 1. kural; şu an fikirler bu alanlar olmadan değerlendiriliyor",
                         "expected_effect": "Alanları boş fikirlerin değerlendirmeye girme oranı sıfıra iner", "effort": "S", "needs_user": None, "first_step": "Girişim kaydına beş alanı zorunlu ekle", "evidence_refs": ["K6"]}]}
    finish(env, f["task_id"], json.dumps(out, ensure_ascii=False))
    s = rhythm.run_ogrenme_isle(REC, None, core, [f["task_id"]])
    assert "rapor sonrası: 1 yeni araştırma sorusu, 1 gelişim önerisi" in s
    assert any("Soğuk e-postanın" in it["question"] for it in research.all_items(env.conn)) and env.conn.execute("SELECT COUNT(*) FROM improvements WHERE improvement_id='GEL-BES-SORU'").fetchone()[0] == 1
    assert study.followup_pending(env.conn, env.clock) == []                                   # bir kez
    lines = study.report_lines(env.conn, env.keys)
    assert any("iki bağımsız kaynakta" in ln for ln in lines) and all("Giriş" not in ln for ln in lines) and "kanıt değildir" in lines[0]
    assert [o["topic"] for o in selfreview.task_plan() if o["op"] == "knowledge_bundle"] == ["raporlar"]


def test_triage_scores_videos_and_only_the_most_valuable_share_is_packed_first(env, monkeypatch):
    """ADR-105: büyük kaynakta her video önce karar modeliyle puanlanır; en değerli pay paketlenir, kalan sicilde 'bekliyor' durur — hiçbir video kaybolmaz."""
    vs = [{"id": f"v{i}", "title": f"Video {i}", "url": f"https://video.example/v{i}", "date": "2026-01-01", "duration": 600, "description": "açıklama", "text": f"metin{i} " * 400} for i in range(10)]
    vs.append({"id": "sessiz", "title": "Altyazısız", "url": "https://video.example/s", "date": "2026-01-02", "duration": 60, "description": "", "text": ""})
    r = study.ingest_videos(env.conn, env.clock, env.keys, "Büyük Kanal", vs)
    assert (r["videos"], r["missing"]) == (10, 1) and study.ingest_videos(env.conn, env.clock, env.keys, "Büyük Kanal", vs)["videos"] == 0       # ikinci alma kopya üretmez
    pend = study.triage_pending(env.conn)
    assert len(pend) == 10 and '"transcript_start"' in pend[0]["text"] and study.triage_plan("X")[1]["provider_id"] == "typesafe_jev"
    assert study.pack_wave(env.conn, env.clock, env.keys, r["collection"])["packed"] == 0      # ön eleme bitmeden paketleme yok

    def ans(value, concrete, topic="meta_ads"):
        return json.dumps({"konu": {"choice": topic, "confidence": 0.9}, "somut_yontem": {"noul": concrete}, "tanitim": {"noul": 0.1}, "platforma_bagli": {"noul": 0.8}, "deger": {"score": value}})
    for i, p in enumerate(pend):
        assert study.triage_store(env.conn, p["task_id"], ans(3 if i < 3 else 0, 0.9 if i < 3 else 0.1, "meta_ads" if i < 3 else "zihniyet"))
    assert study.triage_store(env.conn, pend[0]["task_id"], "bozuk") is False and study.triage_pending(env.conn) == []
    (w,) = study.auto_pack(env.conn, env.clock, env.keys)
    assert w["packed"] == 3 and w["wave"] == r["collection"] + "-d1"                           # 10 videonun %30'u: en yüksek puanlı üçü
    packed = {s["id"] for p in study._rows(env.conn, w["wave"], 0) for s in json.loads(p["sources_json"])}
    assert packed == {"v0", "v1", "v2"} and study.auto_pack(env.conn, env.clock, env.keys) == []
    (reg,) = study.registry(env.conn)
    assert (reg["videos"], reg["full_transcript"], reg["no_captions"], reg["triaged"], reg["packed"], reg["waiting"]) == (11, 10, 1, 10, 3, 7)
    assert reg["topics"] == {"zihniyet": 7, "meta_ads": 3} and reg["date_sensitive"] == 10 and reg["independently_verified"] == 0 and reg["skills"] == 0
    assert study.pack_wave(env.conn, env.clock, env.keys, r["collection"], 0.6)["packed"] == 3  # ikinci dalga: toplam %60
