"""N2 — Arşivden kaynaklı profil: alıntı kapısı → adı yazılı sağlayıcı → kaynak gösteren maddeler hafızaya (ADR-063)."""
import shutil

import pytest

from apps.local_controller import daemon
from kernel import archive, archive_index
from kernel import contracts as C
from kernel.guardian import control
from tests.fake_model import provider_record
from tests.test_archive_index import ARCH_PERM

CLASSES = ["PUBLIC", "INTERNAL", "CONFIDENTIAL"]


@pytest.fixture
def site(env, tmp_path, monkeypatch):
    root, src = tmp_path / "arsiv", tmp_path / "kendi"
    root.mkdir()
    src.mkdir()
    (src / "plan.md").write_text("Hedefim MAVIBALINA adında bir otomasyon hizmeti kurmak ve ilk müşteriyi bulmak.")
    (src / "cv.txt").write_text("Python ile veri temizleme ve SERCE entegrasyonları yaptım.")
    (src / "gizli.txt").write_text("Sunucu BAYKUS notu. password = Hunter2Hunter2")
    env.control("archive.set_root", {"path": str(root)})
    env.control("archive.source", {"source_id": "kendi", "root": str(src), "purpose": "test", "retention": "test"})
    archive.ingest(env.conn, env.clock, env.keys, "kendi")
    archive_index.build(env.conn, env.keys)
    env.control("archive.source_tier", {"source_id": "kendi", "tier": "EXCERPTABLE"})
    env.grant("PERM-ARSIV", **ARCH_PERM)

    def name(*provider_ids):
        d = tmp_path / "contracts"
        shutil.copytree(C.CONTRACTS, d)
        f = d / "egress_matrix.yaml"
        text = f.read_text()
        line = next(ln for ln in text.splitlines() if ln.startswith("named_providers_for_confidential:"))
        f.write_text(text.replace(line, f"named_providers_for_confidential: [{', '.join(provider_ids)}]"))
        monkeypatch.setattr(C, "CONTRACTS", d)
        env.control("egress.accept", {"hash": control.egress_file()["hash"]})
    env.name_providers = name
    return env


def _model_perm(env, pid):
    env.grant(f"PERM-{pid}", resource={"provider": pid, "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]},
              actions_allowed=["model_call"], data={"maximum_sensitivity": "CONFIDENTIAL", "purpose": "profil", "external_transfer": True})


def test_profile_flow_only_named_provider_sees_excerpts_and_only_cited_items_are_stored(site):
    env = site
    fakes = env.model_setup(provider_record("adi_yazili", allowed_data_classes=CLASSES, priority=1),
                            provider_record("genel", allowed_data_classes=CLASSES, priority=0), grant=False)
    for pid in fakes:
        _model_perm(env, pid)
    env.name_providers("adi_yazili")
    tid, tok = env.running_task(requested_effects=["model_call", "archive_excerpt"])
    ev = daemon._archive_excerpts(env, {"task_id": tid, "queries": ["mavibalina", "serce", "baykus"], "max_excerpts": 10})
    assert ev["excerpts"] == 2                                                            # sırlı parça verilmedi
    fakes["adi_yazili"].script.append("\n".join([
        "- [hedef] MAVIBALINA adında bir otomasyon hizmeti kurmak istiyor (K1)",
        "- [yetenek] Python ile veri temizleme deneyimi var (K2)",
        "- [hedef] Ayda bir milyon kazanmak istiyor",                                    # kaynak yok: atılır
        "- [yetenek] Kuantum fiziği uzmanı (K7)"]))                                       # uydurma kaynak: atılır
    v = env.ask(tid, tok, ev["item_id"], instruction="Profil maddelerini çıkar.")
    assert v["state"] == "AUTHORIZED" and v["data_class"] == "CONFIDENTIAL" and v["provider_id"] == "adi_yazili"
    out = env.model.execute(v["call_id"], worker_id="w1", token=tok)
    assert out["state"] == "SUCCEEDED" and fakes["genel"].calls == []                     # daha öncelikli ama adı yazılı olmayan sağlayıcı görmedi
    sent = "\n".join(p["text"] for p in fakes["adi_yazili"].calls[0]["parts"])
    assert "MAVIBALINA" in sent and "Hunter2" not in sent and "BAYKUS" not in sent
    res = daemon._memory_remember_cited(env, {"task_id": tid, "text_item_id": out["output_item_id"], "evidence_item_id": ev["item_id"]})
    assert res == {"written": 2, "dropped": 2}
    recs = env.conn.execute("SELECT claim_type, data_class, subject_key FROM memory_records WHERE task_id=? ORDER BY subject_key", (tid,)).fetchall()
    assert [(r["claim_type"], r["data_class"]) for r in recs] == [("INFERENCE", "CONFIDENTIAL")] * 2
    assert recs[0]["subject_key"].startswith("profil:hedef:") and recs[1]["subject_key"].startswith("profil:yetenek:")


def test_without_named_provider_excerpts_go_nowhere(site):
    env = site
    (fake,) = env.model_setup(provider_record("genel", allowed_data_classes=CLASSES), grant=False).values()
    _model_perm(env, "genel")
    tid, tok = env.running_task(requested_effects=["model_call", "archive_excerpt"])
    ev = daemon._archive_excerpts(env, {"task_id": tid, "queries": ["mavibalina"]})
    v = env.ask(tid, tok, ev["item_id"])
    assert v["state"] == "DENIED" and "adı açıkça yazılmış" in v["reason"] and fake.calls == []


def test_archive_excerpt_rpc_refuses_without_permission(env, tmp_path):
    root = tmp_path / "a"
    root.mkdir()
    env.control("archive.set_root", {"path": str(root)})
    tid, _ = env.running_task()
    with pytest.raises(daemon.Refused):
        daemon._archive_excerpts(env, {"task_id": tid, "queries": ["x"]})


def test_strategy_bundle_and_cited_proposals(site):
    """Strateji: profil + talep + kanıt demeti yalnızca adı yazılı sağlayıcıya gider; kaynak göstermeyen öneri yazılmaz."""
    env = site
    (fake,) = env.model_setup(provider_record("adi_yazili", allowed_data_classes=CLASSES), grant=False).values()
    _model_perm(env, "adi_yazili")
    env.name_providers("adi_yazili")
    env.remember("Shopify mağazası için kâr paneli kurdu", "profil:proje:TASK-X:1", cls="CONFIDENTIAL", claim="OBSERVATION", kind="NOTE")
    tid, tok = env.running_task(requested_effects=["model_call"])
    b = daemon._strategy_bundle(env, {"task_id": tid, "worker_id": "w1", "token": tok})
    assert b["lines"] >= 2
    fake.script.append("- [teklif] E-ticaret mağazaları için kâr paneli kurulumu (K1)\n- [deney] Beş mağazaya ücretsiz denetim önerip yanıt oranını ölç (K1, K2)\n"
                       "- [teklif] Kaynaksız öneri\n- [risk] Uydurma kaynak (K99)\n- [hedef] Strateji alanı olmayan etiket (K1)")
    v = env.ask(tid, tok, b["item_id"], instruction="Öneri üret.")
    assert v["state"] == "AUTHORIZED" and v["data_class"] == "CONFIDENTIAL"
    out = env.model.execute(v["call_id"], worker_id="w1", token=tok)
    sent = "\n".join(p["text"] for p in fake.calls[0]["parts"])
    assert "[K1] profil/proje: Shopify mağazası için kâr paneli kurdu" in sent and "doğrulanmış gelir CHF 0" in sent
    res = daemon._memory_remember_cited(env, {"task_id": tid, "text_item_id": out["output_item_id"], "evidence_item_id": b["item_id"], "subject_prefix": "strateji"})
    assert res == {"written": 2, "dropped": 3}
    keys = [r[0] for r in env.conn.execute("SELECT subject_key FROM memory_records WHERE subject_key LIKE 'strateji:%' ORDER BY subject_key")]
    assert keys[0].startswith("strateji:deney:") and keys[1].startswith("strateji:teklif:")
    plain, tok2 = env.running_task(worker="w2", requested_effects=["write_note"])
    with pytest.raises(daemon.Refused):
        daemon._strategy_bundle(env, {"task_id": plain, "worker_id": "w2", "token": tok2})          # model etkisi olmayan görev alamaz
