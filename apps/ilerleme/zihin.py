"""MENTIS'in zihni (canlı): şu an ne üzerinde çalışıyor, neye odaklandı, ne öğrendi, ne planlıyor, kendine ne soruyor — akıl hocasının raporları değil,
sistemin kendi kayıtları. Yalnız okur (salt okunur bağlantı); şifreli içerik açılmaz, yalnız düz metin kayıtlar gösterilir."""
import json
import sqlite3
import time
from pathlib import Path

DB = Path.home() / "Library" / "Application Support" / "MENTIS" / "control.db"
KIND = (("TASK-CALISMA-", "video notu ya da sentez yazıyor"), ("TASK-OGRENME-", "web'de araştırıyor"), ("TASK-DOGRULUK-", "bir raporun iddialarını kaynaklarında denetliyor"),
        ("TASK-OLCUM2-", "öğrendiklerinin işe yarayıp yaramadığını ölçüyor"), ("TASK-OZ-", "kendini değerlendiriyor"), ("TASK-GIRISIM-", "girişim fikirlerini değerlendiriyor"),
        ("TASK-BECERI-", "bir yöntemi beceriye çeviriyor"), ("TASK-SINAMA-", "bir beceriyi sınıyor"), ("TASK-UYGULA-", "bir raporu işe çeviriyor"),
        ("TASK-TEKRAR-", "tekrar eden bilgileri ayıklıyor"), ("TASK-CAKISMA-", "bilgilerini kurallarına göre denetliyor"), ("TASK-ONELEME-", "videoları değerine göre sıralıyor"),
        ("TASK-ELEME", "iş ilanlarını eliyor"), ("TASK-YAP-", "senin bir emrini yürütüyor"), ("TASK-STRATEJI-", "strateji düşünüyor"))
WHO = {"openai_codex_cli": "Codex", "claude_code_research": "Claude (web)", "claude_code_cli": "Claude", "typesafe_jev": "Jev"}
TRACK = {"arastirma": "araştırma", "dusunme": "düşünme", "para": "para", "piyasa": "piyasa"}


def _ago(ms: int) -> str:
    m = max(0, int(time.time() - ms / 1000) // 60)
    return "az önce" if m < 1 else f"{m} dk önce" if m < 60 else f"{m // 60} sa önce" if m < 1440 else f"{m // 1440} gün önce"


def build(db: Path = DB) -> dict:
    c = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=10)
    c.row_factory = sqlite3.Row
    q = lambda s, *a: [dict(r) for r in c.execute(s, a).fetchall()]   # noqa: E731
    try:
        now = []
        for r in q("SELECT t.task_id, t.record_json, t.updated_ms, (SELECT provider_id FROM model_calls m WHERE m.task_id=t.task_id ORDER BY created_ms DESC LIMIT 1) p FROM tasks t WHERE t.state='RUNNING' ORDER BY t.updated_ms DESC LIMIT 8"):
            what = next((v for k, v in KIND if r["task_id"].startswith(k)), "çalışıyor")
            now.append({"ne": what, "ayrinti": json.loads(r["record_json"]).get("objective", "")[:220], "kim": WHO.get(r["p"] or "", "—"), "ne_zaman": _ago(r["updated_ms"])})
        waiting = {next((v for k, v in KIND if r["task_id"].startswith(k)), "diğer"): r["n"] for r in q(
            "SELECT task_id, COUNT(*) n FROM tasks WHERE state='READY' GROUP BY substr(task_id,1,13)")}
        f = q("SELECT * FROM focus_log ORDER BY created_ms DESC LIMIT 3")
        focus = [{"ne_zaman": _ago(x["created_ms"]), "evre": x["phase"], "en_degerli": json.loads(x["top_json"]), "birakilacak": x["drop_text"], "neden": x["reason"],
                  "olcut": x["metric"], "onceki_odaga_ne_oldu": x["prior_outcome"]} for x in f]
        from domains.core import focus as _focus
        a = _focus.allocation(c, int(time.time() * 1000))         # odağın kuyruğa etkisi (ADR-119): yalnız kısar
        allocation = None if a["phase"] is None else {"evre": a["phase"], "not_tavani": a["notes"], "ogrenme_carpani": a["learn"], "yeni_dalga": a["auto_pack"], "yalniz_girisim_sorulari": a["venture_only"]}
        learned = [{"kural": x["rule"], "alan": TRACK.get(x["track"], x["track"]), "guc": "kaynaklı" if x["strength"] == "KAYNAKLI" else "zayıf", "ne_zaman": _ago(x["created_ms"])}
                   for x in q("SELECT rule, track, strength, created_ms FROM principles ORDER BY created_ms DESC LIMIT 12")]
        methods = [{"baslik": x["title"], "yontem": x["method"][:300], "ne_zaman": _ago(x["created_ms"])} for x in q("SELECT title, method, created_ms FROM playbooks ORDER BY created_ms DESC LIMIT 6")]
        questions = [{"soru": x["question"], "neden": x["why"], "ne_zaman": _ago(x["created_ms"])} for x in q("SELECT question, why, created_ms FROM learning_items WHERE origin='SYSTEM' ORDER BY created_ms DESC LIMIT 8")]
        plans = [{"baslik": json.loads(x["record_json"]).get("title"), "neden": json.loads(x["record_json"]).get("why", "")[:300], "ilk_adim": json.loads(x["record_json"]).get("first_step", ""),
                  "senden_gereken": json.loads(x["record_json"]).get("needs_user"),
                  "yasam": (json.loads(x["record_json"]).get("yasam") or {}).get("durum")} for x in q("SELECT record_json FROM improvements WHERE status='ONERI' ORDER BY created_ms DESC LIMIT 6")]
        decisions = [{"baslik": x["title"], "secilen": x["chosen"], "neden": x["reason"], "durum": "kapandı" if x["closed_ms"] else "açık", "ders": x["lesson"]}
                     for x in q("SELECT * FROM decisions ORDER BY created_ms DESC LIMIT 6")]
        help_ = []
        r = c.execute("SELECT value FROM meta WHERE key='help_requests'").fetchone()
        if r:
            help_ = [{"konu": h["konu"], "soru": h["soru"], "durum": h.get("durum")} for h in json.loads(r["value"])[-4:]][::-1]
        skills = [{"baslik": x["title"], "durum": {"TASLAK": "taslak", "SINANDI": "sınamadan geçemedi", "VAKA_GECTI": "tek vakayı geçti, tam sınama bekliyor", "BECERI": "tam ölçek sınamasından geçti"}.get(x["status"], x["status"])}
                  for x in q("SELECT title, status FROM skills ORDER BY updated_ms DESC LIMIT 6")]
        last = [{"ne_zaman": _ago(x["created_ms"]), "ozet": x["summary"][:400]} for x in q("SELECT summary, created_ms FROM rhythm_runs WHERE rhythm_id='RTM-OGRENME-ISLE' ORDER BY created_ms DESC LIMIT 3")]
        counts = {k: c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for k, t in (("ilke", "principles"), ("yontem", "playbooks"), ("beceri", "skills"), ("karar", "decisions"))}
    finally:
        c.close()
    return {"su_an": now, "sirada": waiting, "odak": focus, "odak_etkisi": allocation, "son_ogrendikleri": learned, "son_yontemler": methods, "kendine_sorulari": questions, "planlari": plans,
            "kararlari": decisions, "akil_hocasina": help_, "becerileri": skills, "son_koşular": last, "sayilar": counts, "zaman": time.strftime("%H:%M:%S")}
