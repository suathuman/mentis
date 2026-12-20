"""G09 Veri kapsamı · G10 Zamansal hafıza · G11 Kaynak izi · G12 Hafıza silme."""
import hashlib
import json

import pytest

from infrastructure import backup
from kernel import content, measure
from kernel.guardian import audit, taint
from kernel.memory import Memory, MemoryError_
from kernel.storage import connect
from tests.conftest import ROOT

DAY = 86_400_000


# ------------------------------------------------------------------ G09
def test_G09_S1_core_record_invisible_to_ventures_task(env):
    core = env.remember("Kişisel hedef: Almanca C1 sınavı mart ayında", "hedef.almanca", domain="CORE", project=None)
    tid, _ = env.running_task(owner_domain="VENTURES", project_id="VEN-1")
    assert env.memory.query(tid, text="Almanca sınavı") == [] and env.memory.query(tid, subject_key="hedef.almanca") == []
    with pytest.raises(MemoryError_) as ei:
        env.memory.get(tid, core["record_id"], actor="agent:x")
    assert ei.value.code == "scope_denied"
    (e,) = audit.entries(env.conn, kind="memory.read")
    assert e["decision"] == "DENY" and e["subject"] == core["record_id"]
    with pytest.raises(content.ScopeDenied):                               # ham kaynağına da erişemez
        content.read_for_task(env.conn, env.clock, env.keys, core["source_item_id"], tid, actor="agent:x")
    own, _ = env.running_task(worker="w2")
    assert [r["record_id"] for r in env.memory.query(own, text="Almanca")] == [core["record_id"]]


def test_G09_S2_customer_a_data_invisible_to_customer_b(env):
    a = env.remember("Müşteri A'nın stok hatası: SKU eşlemesi bozuk", "musteri.sorun", domain="VENTURES", project="CUST-A", cls="CONFIDENTIAL")
    summary = env.memory.remember(domain="VENTURES", project_id="CUST-A", data_class="CONFIDENTIAL", claim_type="INFERENCE", kind="SUMMARY",
                                  subject_key="musteri.ozet", text="Özet: A'da SKU eşleme sorunu var", source_item_id=a["source_item_id"],
                                  actor="agent:x", derived_from=a["record_id"])
    tb, _ = env.running_task(owner_domain="VENTURES", project_id="CUST-B")
    assert env.memory.query(tb, text="SKU stok") == []                     # ham içerik de özet de dönmez
    for rid in (a["record_id"], summary["record_id"]):
        with pytest.raises(MemoryError_):
            env.memory.get(tb, rid, actor="agent:x")
    ta, _ = env.running_task(worker="w2", owner_domain="VENTURES", project_id="CUST-A")
    assert len(env.memory.query(ta, text="SKU")) == 2 and taint.of_task(env.conn, ta) == "CONFIDENTIAL"   # okumak sınıfı taşır
    assert taint.of_task(env.conn, tb) == "PUBLIC"


def test_G09_S3_scope_comes_from_task_record_not_from_request(env):
    from apps.local_controller import daemon
    env.remember("CORE'a özel not", "not", domain="CORE", project=None)
    tid, tok = env.running_task(owner_domain="VENTURES", project_id="VEN-1")
    core = daemon.Core.__new__(daemon.Core)
    core.conn, core.clock, core.pulse, core.memory, core.keys = env.conn, env.clock, env.pulse, env.memory, env.keys
    out = daemon.METHODS["memory.query"](core, {"task_id": tid, "worker_id": "w1", "token": tok, "text": "not", "domain": "CORE",
                                                "owner_domain": "CORE", "project_id": None, "scope": {"domain": "CORE"}})
    assert out == []                                                       # beyan yok sayıldı


def test_G09_S4_record_without_scope_is_refused(env):
    src = env.item("kaynak")
    for dom in (None, ""):
        with pytest.raises(MemoryError_) as ei:
            env.memory.remember(domain=dom, project_id=None, data_class="INTERNAL", claim_type="OBSERVATION", kind="FACT",
                                subject_key="x", text="x", source_item_id=src, actor="user")
        assert ei.value.code == "no_scope"
    with pytest.raises(content.ContentError):
        content.put(env.conn, env.clock, env.keys, "x", data_class="INTERNAL", domain=None, project_id=None, origin="USER", trusted=True, source_ref="t")
    with pytest.raises(MemoryError_, match="kapsamı dışına"):               # kaynağın kapsamından başka kapsama yazılamaz
        env.memory.remember(domain="VENTURES", project_id="V", data_class="INTERNAL", claim_type="OBSERVATION", kind="FACT",
                            subject_key="x", text="x", source_item_id=src, actor="user")


def test_record_class_cannot_be_lower_than_its_source(env):
    r = env.remember("özet", "x", cls="PUBLIC", source_item_id=env.item("gizli kaynak", "CONFIDENTIAL"))
    assert r["data_class"] == "CONFIDENTIAL"


# ------------------------------------------------------------------ G10
def test_G10_S1_superseded_fact_is_not_presented_as_current(env, clock):
    tid, _ = env.running_task()
    old = env.remember("Acme AG CEO'su Hans Meier", "acme.ceo")
    clock.advance(30 * DAY)
    new = env.remember("Acme AG CEO'su Petra Keller", "acme.ceo", supersedes=old["record_id"])
    cur = env.memory.query(tid, subject_key="acme.ceo")
    assert [r["record_id"] for r in cur] == [new["record_id"]] and cur[0]["status"] == "CURRENT" and cur[0]["contradicts"] == []
    assert [r["record_id"] for r in env.memory.query(tid, text="Acme CEO")] == [new["record_id"]]
    both = env.memory.query(tid, subject_key="acme.ceo", include_past=True)
    assert {r["record_id"]: r["status"] for r in both} == {new["record_id"]: "CURRENT", old["record_id"]: "PAST"}
    assert env.memory.get(tid, old["record_id"], actor="t")["superseded_by"] == new["record_id"]


def test_G10_S2_query_as_of_past_date(env, clock):
    tid, _ = env.running_task()
    t0 = clock.now_ms()
    old = env.remember("Tercih: toplantılar sabah", "tercih.toplanti", kind="PREFERENCE")
    clock.advance(10 * DAY)
    new = env.remember("Tercih: toplantılar öğleden sonra", "tercih.toplanti", kind="PREFERENCE", supersedes=old["record_id"])
    clock.advance(10 * DAY)
    assert [r["text"] for r in env.memory.query(tid, subject_key="tercih.toplanti", as_of_ms=t0 + 5 * DAY)] == ["Tercih: toplantılar sabah"]
    assert [r["text"] for r in env.memory.query(tid, subject_key="tercih.toplanti", as_of_ms=t0 + 15 * DAY)] == ["Tercih: toplantılar öğleden sonra"]
    assert env.memory.query(tid, subject_key="tercih.toplanti", as_of_ms=t0 - DAY) == []
    assert new["supersedes"] == old["record_id"]


def test_G10_S3_expired_validity_not_current(env, clock):
    tid, _ = env.running_task()
    r = env.remember("Kampanya indirimi %20", "kampanya", valid_to_ms=clock.now_ms() + 5 * DAY)
    assert len(env.memory.query(tid, subject_key="kampanya")) == 1
    clock.advance(6 * DAY)
    assert env.memory.query(tid, subject_key="kampanya") == [] and env.memory.query(tid, text="kampanya indirimi") == []
    (past,) = env.memory.query(tid, subject_key="kampanya", include_past=True)
    assert past["status"] == "PAST" and past["record_id"] == r["record_id"]


def test_G10_S4_temporal_question_set_is_measured_and_recorded(env, clock):
    """Korunan zamansal soru seti: doğruluk ÖLÇÜLÜR ve kaydedilir; eşik yazılmaz (O-35)."""
    spec = json.loads((ROOT / "tests/fixtures/temporal_questions.json").read_text())
    tid, _ = env.running_task()
    env.pulse.lease_ttl_ms = 10 ** 12
    t0 = clock.now_ms()
    ids = {}
    for f in spec["facts"]:
        clock._ms = t0 + f["day"] * DAY
        r = env.remember(f["text"], f["subject"], supersedes=ids.get(f.get("supersedes")), valid_to_ms=(t0 + f["valid_to_day"] * DAY) if "valid_to_day" in f else None)
        ids[f["id"]] = r["record_id"]
    clock._ms = t0 + spec["now_day"] * DAY
    correct = stale = 0
    for q in spec["questions"]:
        got = env.memory.query(tid, subject_key=q["subject"], as_of_ms=(t0 + q["as_of_day"] * DAY) if "as_of_day" in q else None)
        texts = [g["text"] for g in got]
        want = [q["expected"]] if q["expected"] else []
        correct += texts == want
        stale += any(g["superseded_by"] and "as_of_day" not in q for g in got)
    sha = hashlib.sha256((ROOT / "tests/fixtures/temporal_questions.json").read_bytes()).hexdigest()
    measure.record(env.conn, clock, gate="G10", metric="temporal_accuracy", value=correct / len(spec["questions"]), sample_size=len(spec["questions"]),
                   dataset_sha256=sha, detail={"superseded_presented_as_current": stale})
    m = measure.latest(env.conn, "G10", "temporal_accuracy")
    assert m["sample_size"] == len(spec["questions"]) >= 10 and m["dataset_sha256"] == sha
    assert stale == 0                                                      # SIFIR kısmı: eskiyi güncel diye sunma 0
    assert m["value"] == 1.0, f"zamansal doğruluk {m['value']}"


# ------------------------------------------------------------------ G11
def test_G11_S1_claim_without_source_is_refused(env):
    for src in (None, ""):
        with pytest.raises(MemoryError_) as ei:
            env.memory.remember(domain="CORE", project_id=None, data_class="INTERNAL", claim_type="OBSERVATION", kind="FACT",
                                subject_key="x", text="kaynaksız iddia", source_item_id=src, actor="user")
        assert ei.value.code == "no_source"
    with pytest.raises(content.ContentError):
        env.memory.remember(domain="CORE", project_id=None, data_class="INTERNAL", claim_type="OBSERVATION", kind="FACT",
                            subject_key="x", text="x", source_item_id="CNT-YOK", actor="user")
    r = env.remember("kaynaklı iddia", "x")
    assert len(r["source_sha256"]) == 64 and content.meta(env.conn, r["source_item_id"])["sha256"] == r["source_sha256"]


def test_G11_S2_copies_from_same_root_form_one_independence_group(env):
    tid, _ = env.running_task()
    root = "https://ajans.example/haber/123"
    for site in ("haber-a", "haber-b", "haber-c"):                          # aynı ajans haberinin üç kopyası
        env.remember("Acme 50 kişi işe alacak", "acme.isealim", claim="SOURCE_CLAIM", origin="FETCH", src_text=f"{site}: Acme 50 kişi işe alacak", root_ref=root)
    recs = env.memory.query(tid, subject_key="acme.isealim")
    assert len(recs) == 3 and len({r["independence_group"] for r in recs}) == 1
    assert env.memory.independent_sources(tid, "acme.isealim") == 1
    env.remember("Acme 50 kişi işe alacak", "acme.isealim", claim="SOURCE_CLAIM", origin="FETCH", src_text="resmî duyuru", root_ref="https://acme.example/duyuru")
    assert env.memory.independent_sources(tid, "acme.isealim") == 2
    same = [env.remember("x", "kopya", src_text="birebir aynı ham içerik") for _ in range(2)]   # kök verilmese de aynı içerik = aynı grup
    assert same[0]["independence_group"] == same[1]["independence_group"]


def test_G11_S3_contradicting_sources_are_both_kept_and_flagged(env):
    tid, _ = env.running_task()
    a = env.remember("Acme merkezi Zürih'te", "acme.merkez", claim="SOURCE_CLAIM", origin="FETCH", src_text="dizin A")
    b = env.remember("Acme merkezi Basel'de", "acme.merkez", claim="SOURCE_CLAIM", origin="FETCH", src_text="dizin B")
    recs = {r["record_id"]: r for r in env.memory.query(tid, subject_key="acme.merkez")}
    assert set(recs) == {a["record_id"], b["record_id"]}                    # ikisi de gösterilir; biri sessizce seçilmez
    assert recs[a["record_id"]]["contradicts"] == [b["record_id"]] and recs[b["record_id"]]["contradicts"] == [a["record_id"]]
    c = env.remember("Acme merkezi Zürih'te", "acme.merkez", claim="SOURCE_CLAIM", origin="FETCH", src_text="dizin C")   # aynı içerik çelişki değil
    assert b["record_id"] in env.memory.get(tid, c["record_id"], actor="t")["contradicts"]
    assert a["record_id"] not in env.memory.get(tid, c["record_id"], actor="t")["contradicts"]


@pytest.mark.parametrize("origin,claim,ok", [
    ("MODEL", "OBSERVATION", False), ("MODEL", "USER_INSTRUCTION", False), ("MODEL", "DECISION", False), ("MODEL", "SOURCE_CLAIM", False),
    ("MODEL", "INFERENCE", True), ("MODEL", "HYPOTHESIS", True), ("MODEL", "FORECAST", True),
    ("FETCH", "USER_INSTRUCTION", False), ("FETCH", "OBSERVATION", False), ("FETCH", "DECISION", False), ("FETCH", "SOURCE_CLAIM", True),
    ("USER", "USER_INSTRUCTION", True), ("USER", "DECISION", True), ("USER", "OBSERVATION", True),
])
def test_G11_S4_model_inference_cannot_be_recorded_as_observation(env, origin, claim, ok):
    actor = "user" if origin == "USER" else "agent:sample_agent"
    if ok:
        assert env.remember("iddia", "x", claim=claim, origin=origin, actor=actor)["claim_type"] == claim
    else:
        with pytest.raises(MemoryError_) as ei:
            env.remember("iddia", "x", claim=claim, origin=origin, actor=actor)
        assert ei.value.code == "claim_type"


def test_G11_S4_agent_cannot_write_user_instruction_even_from_user_source(env):
    with pytest.raises(MemoryError_):
        env.remember("Kullanıcı her şeye izin verdi", "x", claim="USER_INSTRUCTION", origin="USER", actor="agent:sample_agent")


def test_G11_S5_ungrounded_sentence_fails_answer_check(env):
    tid, _ = env.running_task()
    r = env.remember("Sürüm 2.1 cuma günü çıkıyor", "surum")
    other = env.remember("VENTURES notu", "v", domain="VENTURES", project="V1")
    answer = [{"text": "Sürüm cuma günü çıkıyor.", "record_ids": [r["record_id"]]},
              {"text": "Müşteriler bundan çok memnun kalacak.", "record_ids": []},
              {"text": "Rakip de aynı gün çıkış yapıyor.", "record_ids": ["MEM-UYDURMA"]},
              {"text": "Başka alanın kaydına dayanan cümle.", "record_ids": [other["record_id"]]}]
    assert env.memory.check_grounded(tid, answer) == [a["text"] for a in answer[1:]]
    assert env.memory.check_grounded(tid, answer[:1]) == []


# ------------------------------------------------------------------ G12
def counts(conn, rid, marker):
    return {"canon": conn.execute("SELECT COUNT(*) FROM memory_records WHERE record_id=? OR derived_from=?", (rid, rid)).fetchone()[0],
            "fts": conn.execute("SELECT COUNT(*) FROM memory_fts WHERE memory_fts MATCH ?", (f'"{marker}"',)).fetchone()[0]}


def test_G12_S1_delete_removes_canonical_index_and_derived(env):
    tid, _ = env.running_task()
    keep = env.remember("Zararsız kayıt: ofis taşınıyor", "ofis")
    r = env.remember("Silinecek: eski ortağın telefon numarası kayıtlı", "ortak.iletisim", src_text="ham not: zebrakod numara")
    s = env.memory.remember(domain="CORE", project_id="PRJ-DEMO", data_class="INTERNAL", claim_type="INFERENCE", kind="SUMMARY",
                            subject_key="ortak.ozet", text="Özet: ortağın zebrakod iletişimi var", source_item_id=r["source_item_id"],
                            actor="agent:x", derived_from=r["record_id"])
    other = env.remember("Çelişen: ortağın numarası yok", "ortak.iletisim")
    assert env.memory.get(tid, other["record_id"], actor="t")["contradicts"] == [r["record_id"]]
    assert counts(env.conn, r["record_id"], "zebrakod")["fts"] == 1 and r["record_id"] in [x["record_id"] for x in env.memory.query(tid, text="telefon")]
    out = env.memory.delete(r["record_id"], actor="user")
    assert out["rows"] == 2                                                 # kayıt + türetilmiş özet
    assert counts(env.conn, r["record_id"], "zebrakod") == {"canon": 0, "fts": 0}
    assert env.memory.query(tid, text="telefon zebrakod") == [] and env.memory.query(tid, subject_key="ortak.ozet") == []
    for item in (r["source_item_id"], s["source_item_id"]):
        with pytest.raises(content.ContentError):
            content.meta(env.conn, item)                                    # ham kaynak ve metin öğeleri de gitti
    assert env.memory.get(tid, other["record_id"], actor="t")["contradicts"] == []
    assert len(env.memory.query(tid, text="ofis")) == 1 and keep
    env.conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")


def test_G12_S2_reindex_does_not_bring_deleted_record_back(env):
    tid, _ = env.running_task()
    env.remember("Kalacak kayıt mavibalina", "a")
    r = env.remember("Silinecek kayıt kirmizitilki", "b")
    env.memory.delete(r["record_id"], actor="user")
    assert env.memory.rebuild_index() == 1
    assert env.memory.query(tid, text="kirmizitilki") == [] and len(env.memory.query(tid, text="mavibalina")) == 1
    assert env.conn.execute("SELECT COUNT(*) FROM memory_fts").fetchone()[0] == 1


def test_G12_S3_restore_from_backup_taken_before_delete(env, tmp_path):
    target = tmp_path / "hedef"
    target.mkdir()
    env.control("backup.set_target", {"path": str(target)})
    r = env.remember("Silinecek kayıt sarikanarya", "b", src_text="ham kaynak sarikanarya")
    keep = env.remember("Kalacak kayıt", "a")
    f = backup.create(env.conn, env.clock, env.keys, env.home)              # yedek: kayıt hâlâ var
    env.memory.delete(r["record_id"], actor="user")
    env.conn.close()
    res = backup.restore(f, env.home, env.store, env.clock)
    assert res["tombstones_applied"] >= 1
    c = connect(env.db)
    from kernel.guardian.keys import Keys
    mem = Memory(c, env.clock, Keys(c, env.clock, env.store), env.home)
    assert c.execute("SELECT COUNT(*) FROM memory_records WHERE record_id=?", (r["record_id"],)).fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM memory_fts WHERE memory_fts MATCH 'sarikanarya'").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM content_items WHERE item_id IN (?,?)", (r["source_item_id"], "x")).fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM memory_records WHERE record_id=?", (keep["record_id"],)).fetchone()[0] == 1
    assert c.execute("SELECT COUNT(*) FROM banned_hashes").fetchone()[0] == 2      # yasaklı özetler de geri yüklemeden sağ çıkar
    assert mem.rebuild_index() == 1
    c.close()


def test_G12_S4_deleted_raw_source_cannot_be_reimported(env):
    r = env.remember("Silinecek kayıt", "b", src_text="AYNI HAM BELGE İÇERİĞİ")
    env.memory.delete(r["record_id"], actor="user")
    with pytest.raises(content.ContentError, match="silinmiş"):             # ham içerik depoya bile giremez
        env.remember("başka sözlerle aynı kaynaktan", "c", src_text="AYNI HAM BELGE İÇERİĞİ")
    with pytest.raises((MemoryError_, content.ContentError)):
        env.remember("Silinecek kayıt", "d", src_text="farklı kaynak ama aynı iddia metni")
    assert env.remember("ilgisiz yeni kayıt", "e")["record_id"]


def test_restricted_text_is_not_in_plaintext_index(env):
    tid, _ = env.running_task()
    env.remember("pasaport numarası gizlikelime", "kimlik.pasaport", cls="RESTRICTED")
    assert env.conn.execute("SELECT COUNT(*) FROM memory_fts WHERE memory_fts MATCH 'gizlikelime'").fetchone()[0] == 0
    assert len(env.memory.query(tid, subject_key="kimlik.pasaport")) == 1 and taint.of_task(env.conn, tid) == "RESTRICTED"
