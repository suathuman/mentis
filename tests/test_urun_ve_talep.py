"""ADR-147 / MBS-012 §4: ürün hattı iskeleti ve O-3 talep deneyi hazırlığı. Ürün yalnız iç yapıttır (yayın yok); gizli testler ürün yazarına gitmez;
korunan/durdurulmuş girişime ürün ve talep paketi kurulmaz; paket CHF 0 / 21 gün, tek kanal, birincil kaynak ve offer-check ile kodla denetlenir."""
import json

import pytest

from domains.core import autonomy, focus
from domains.ventures import portfolio, products
from tests.test_portfolio import ven

GIZLI = "GIZLI-URUN-9931"
HIDDEN = {"test_gizli_urun.py": f"from urun.hesap import topla\nI = '{GIZLI}'\n\ndef test_topla():\n    assert topla(2, 3) == 5\n"}
URUN = ("Demo hesaplayıcı.\n```python\n# dosya: urun/hesap.py\ndef topla(a, b):\n    return a + b\n```\n"
        "```python\n# dosya: tests/test_oz_hesap.py\nfrom urun.hesap import topla\n\ndef test_t():\n    assert topla(1, 1) == 2\n```\n"
        "```markdown\n# dosya: urun/README.md\nDemo\n```\n")


def test_product_build_writes_internal_artifact_hidden_tests_never_reach_author(env):
    portfolio.upsert(env.conn, env.clock, ven("VEN-KENDI-URUN", name="Belge sınıflandırıcı"), actor="agent:test")
    seen, evals = [], []

    def complete(instr, data):
        seen.append(instr + data)
        return URUN

    def fake_eval(home, snap, files, hidden, visible):
        evals.append((sorted(files), sorted(hidden)))
        return {"passed": True, "summary": "gizli 1/1", "hidden": {"passed": True, "ran": True, "summary": "1 passed"}}
    r = products.build(complete, env.home, "VEN-KENDI-URUN", "toplama yapan demo", HIDDEN, evaluate=fake_eval)
    assert r["ok"] and (env.home / "urunler/VEN-KENDI-URUN/surum-1/urun/hesap.py").exists()
    assert json.loads((env.home / "urunler/VEN-KENDI-URUN/surum-1/SONUC.json").read_text())["yayinlanmadi"] is True
    assert all(GIZLI not in s for s in seen)                              # gizli kabul testi ürün yazarına gitmedi
    assert evals[0][1] == ["test_gizli_urun.py"]
    products.link(env.conn, env.clock, "VEN-KENDI-URUN", r["path"], r, actor="rhythm:test")
    assert products.links(env.conn, "VEN-KENDI-URUN")[0]["ok"] is True


def test_product_files_outside_allowed_paths_are_rejected():
    assert products.check_files({"kernel/x.py": "a=1"}) and products.check_files({"urun/a.py": "sk-" + "A" * 30})


def test_no_product_for_protected_or_stopped_venture(env):
    portfolio.upsert(env.conn, env.clock, ven("VEN-GLADSHEIM-SMM", name="Gladsheim Studio"), actor="agent:test")
    portfolio.upsert(env.conn, env.clock, ven("VEN-SUREKLI-TEST"), actor="agent:test")
    portfolio.stop(env.conn, env.clock, "VEN-SUREKLI-TEST", "kullanıcı kararıyla askı; kanıt yok", actor="user:cli", reason_class="kanit_yok")
    assert products.eligible(env.conn, "VEN-GLADSHEIM-SMM") and products.eligible(env.conn, "VEN-SUREKLI-TEST")
    with pytest.raises(products.ProductError):
        products.link(env.conn, env.clock, "VEN-SUREKLI-TEST", "x", {"ok": True}, actor="rhythm:test")


def _pkg(**over):
    d = {"hypothesis": "Küçük muhasebe büroları belge sınıflandırma için aylık sabit ücret öder", "segment": "1-20 çalışanlı muhasebe büroları",
         "offer": "Aylık belge sınıflandırma paketi", "channel": {"tur": "pazar_yeri", "ad": "Upwork", "gerekce": "alıcı ilan veriyor; yapay zekâ kuralı açık",
                                                              "kaynaklar": ["https://support.upwork.com/hc/en-us/articles/fees"]},
         "price_range": {"min": 90, "max": 250, "currency": "CHF"}, "metric": "nitelikli talep sayısı", "go_criterion": "21 günde en az 3 nitelikli talep",
         "stop_criterion": "21 günde sıfır nitelikli talep", "evidence_to_collect": ["haftalık talep"], "budget_chf": 0, "max_days": 21,
         "teklif_metni": "Belgelerinizi kategorilere ayırıp aylık rapor halinde teslim ediyoruz. Kapsam ve fiyat önceden yazılı olarak netleşir; aylık iptal edilebilir."}
    d.update(over)
    return "rapor...\n" + json.dumps({"talep_deneyi": d}, ensure_ascii=False)


def test_package_valid_only_with_chf0_21days_single_channel_source_and_clean_offer(env):
    assert autonomy.experiment_package(env.conn, _pkg(), {})["ok"]
    for bad in ({"budget_chf": 20}, {"max_days": 30}, {"channel": {"tur": "eposta", "ad": "x", "kaynaklar": ["https://a.b/c"]}},
                {"channel": {"tur": "pazar_yeri", "ad": "x", "kaynaklar": []}}, {"price_range": {"min": 0, "max": 10}},
                {"teklif_metni": "Garantili sonuç! %100 başarı garantisi veriyoruz, kesin kazanç ve hemen zengin olun. " * 2}):
        r = autonomy.experiment_package(env.conn, _pkg(**bad), {})
        assert not r["ok"], bad


def test_package_step_stores_package_and_opens_user_publish_item_not_publishing(env):
    portfolio.upsert(env.conn, env.clock, ven("VEN-KENDI-URUN", name="Belge sınıflandırıcı"), actor="agent:test")
    did = focus.add_decision(env.conn, env.clock, {"baslik": f"{autonomy.TICARI_TITLE}: VEN-KENDI-URUN talep deneyi hazırlığı", "secenekler": ["paketi hazırla", "bekle"], "secilen": "paketi hazırla",
                                                   "neden": "test nedeni yeterince uzun", "varsayimlar": ["x"], "beklenen": "paket", "gozden_gecirme_gun": 1}, actor="autonomy:test")
    autonomy._save(env.conn, autonomy.WORK_KEY, [{"id": "OTI-TALEP", "sinif": "A", "tur": autonomy.TICARI, "hedef": "VEN-KENDI-URUN", "is": "talep_deneyi_hazirligi",
                                                  "durum": "GOREVDE", "decision_id": did, "odaklar": ["F"], "at_ms": env.clock.now_ms(), "metin": "x"}])
    r = autonomy.apply_ticari(env.conn, env.clock, did, _pkg(), task_state="COMPLETED")
    assert r["verdict"] == "PAKET_HAZIR"
    p = autonomy.packages(env.conn, "VEN-KENDI-URUN")[-1]
    assert p["durum"] == "KULLANICI_YAYIN_ONAYI_BEKLIYOR" and p["deney"]["budget_chf"] == 0 and p["deney"]["max_days"] == 21
    c = [w for w in autonomy.work_items(env.conn) if w["sinif"] == "C" and "yayın onayı" in w["metin"]]
    assert c                                                             # yayın kullanıcıda
    assert not env.conn.execute("SELECT COUNT(*) FROM actions").fetchone()[0]   # hiçbir dış eylem yok


def test_talep_item_only_for_mentis_own_active_venture(env):
    portfolio.upsert(env.conn, env.clock, ven("VEN-KENDI-URUN"), actor="agent:test")
    portfolio.upsert(env.conn, env.clock, ven("VEN-GLADSHEIM-SMM", name="Gladsheim Studio"), actor="agent:test")
    w = {"id": "x", "hedef": "VEN-KENDI-URUN", "odaklar": ["F"]}
    t = autonomy._talep_item(env.conn, w, "DEVAM", "KRR-1", env.clock)
    assert t and t["is"] == "talep_deneyi_hazirligi" and t["sinif"] == "A"
    assert autonomy._talep_item(env.conn, w, "YENI_ARASTIRMA", "KRR-1", env.clock) is None
    assert autonomy._talep_item(env.conn, dict(w, hedef="VEN-GLADSHEIM-SMM"), "DEVAM", "KRR-1", env.clock) is None
