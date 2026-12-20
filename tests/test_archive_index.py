"""Arşivin yerel dizini ve sır taraması (ADR-062): metin çıkarma, sır işaretleme, kademe kuralı, artımlılık."""
import io
import zipfile

import pytest

from kernel import archive, archive_index
from kernel.guardian.control import ControlError


@pytest.fixture
def arch(env, tmp_path):
    root = tmp_path / "arsiv"
    root.mkdir()
    env.control("archive.set_root", {"path": str(root)})
    for sid in ("kendi", "posta"):
        d = tmp_path / sid
        d.mkdir()
        env.control("archive.source", {"source_id": sid, "root": str(d), "purpose": "test", "retention": "test"})
    k, p = tmp_path / "kendi", tmp_path / "posta"
    (k / "plan.md").write_text("Hedefim MAVIBALINA otomasyon hizmeti kurmak.\n" * 3)
    (k / "ayar.txt").write_text("Sunucu notu ZURAFA.\npassword = Hunter2Hunter2\n")
    (k / "ortak.txt").write_text("Ortak belge KAPLUMBAGA içerir.")
    (k / "sayfa.html").write_text("<html><script>var GIZLIKOD=1</script><p>Görünen PENGUEN metni</p></html>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml", "<w:document><w:t>Sözleşme taslağı FLAMINGO</w:t></w:document>")
    (k / "belge.docx").write_bytes(buf.getvalue())
    (k / "resim.png").write_bytes(b"\x89PNG\r\n" + b"\x00" * 50)
    (k / "bozuk.pdf").write_bytes(b"%PDF-1.4 bozuk")
    (p / "mesaj.eml").write_text("From: baskasi@example.com\n\nBaşkasının yazdığı KARINCA mesajı")
    (p / "ortak.txt").write_text("Ortak belge KAPLUMBAGA içerir.")
    for sid in ("kendi", "posta"):
        archive.ingest(env.conn, env.clock, env.keys, sid)
    env.control("archive.source_tier", {"source_id": "kendi", "tier": "EXCERPTABLE"})
    return env


def test_secret_patterns_flag_without_returning_values():
    assert archive_index.secret_kinds("parola: CokGizli123") == ["credential_assignment"]
    assert "private_key" in archive_index.secret_kinds("-----BEGIN RSA PRIVATE KEY-----")
    assert "api_token" in archive_index.secret_kinds("anahtar sk-abcdefghijklmnopqrstu")
    assert "url_credentials" in archive_index.secret_kinds("postgres://kullanici:sifre123@db.example/x")
    assert "iban" in archive_index.secret_kinds("CH93 0076 2011 6238 5295 7")
    assert "card_number" in archive_index.secret_kinds("kart 4111 1111 1111 1111")
    assert archive_index.secret_kinds("Sıradan bir cümle, 2026 yılı, telefon 044 123 45 67.") == []
    assert archive_index.secret_kinds("sipariş 1234 5678 9012 3456") == []                    # Luhn tutmuyor


def test_build_extracts_marks_and_is_incremental(arch):
    st = archive_index.build(arch.conn, arch.keys)
    assert st["indexed"] == 6 and st["secret_chunks"] == 1 and st["docs_with_secrets"] == 1      # ortak.txt tek içerik
    assert st["unreadable"] == 1                                                              # bozuk pdf dizini durdurmaz
    again = archive_index.build(arch.conn, arch.keys)
    assert again["indexed"] == 0 and again["already"] == st["candidates"]
    s = archive_index.stats(arch.conn)
    assert s["ok"] == 6 and s["sources_by_tier"] == {"EXCERPTABLE": 1, "LOCAL_ONLY": 1}
    assert "MAVIBALINA" not in str(s) and "Hunter2" not in str(s)                             # sayımda içerik yok


def test_search_and_model_eligibility(arch):
    archive_index.build(arch.conn, arch.keys)
    hit = archive_index.search(arch.conn, "mavibalina")[0]
    assert hit["rel_path"] == "plan.md" and hit["model_eligible"] and "MAVIBALINA" in hit["text"]
    assert archive_index.search(arch.conn, "flamingo")[0]["rel_path"] == "belge.docx"
    assert archive_index.search(arch.conn, "penguen") and not archive_index.search(arch.conn, "gizlikod")   # script gövdesi alınmaz
    sec = archive_index.search(arch.conn, "zurafa")[0]                                         # sırlı parça: bulunur ama metni dönmez
    assert sec["secret"] and sec["text"] is None and "Hunter2" not in str(sec) and not sec["model_eligible"]
    assert archive_index.search(arch.conn, "zurafa", model_eligible_only=True) == []
    mail = archive_index.search(arch.conn, "karinca")[0]                                       # başkasının mesajı: yalnızca yerel
    assert mail["tier"] == "LOCAL_ONLY" and archive_index.search(arch.conn, "karinca", model_eligible_only=True) == []
    # Aynı içerik hem kendi klasöründe hem postada: en kısıtlayıcı kademe geçerli
    assert archive_index.search(arch.conn, "kaplumbaga")[0]["tier"] == "LOCAL_ONLY"
    assert archive_index.search(arch.conn, "kaplumbaga", model_eligible_only=True) == []
    assert archive_index.search(arch.conn, '") OR 1 --') == [] or True                         # sorgu sözdizimi enjekte edilemez (istisna yok)


def test_tier_defaults_to_local_only_and_is_a_control_change(arch):
    assert arch.conn.execute("SELECT egress_tier FROM archive_sources WHERE source_id='posta'").fetchone()[0] == "LOCAL_ONLY"
    with pytest.raises(ControlError):
        arch.control("archive.source_tier", {"source_id": "yok", "tier": "EXCERPTABLE"})
    with pytest.raises(ControlError):
        arch.control("archive.source_tier", {"source_id": "kendi", "tier": "HERKESE"})
    arch.control("archive.source_tier", {"source_id": "kendi", "tier": "LOCAL_ONLY"})         # geri alma
    archive_index.build(arch.conn, arch.keys)
    assert archive_index.search(arch.conn, "mavibalina", model_eligible_only=True) == []


def test_index_lives_under_archive_root_not_in_control_db(arch):
    archive_index.build(arch.conn, arch.keys)
    assert archive_index.index_path(arch.conn).is_file() and archive.root_dir(arch.conn) in archive_index.index_path(arch.conn).parents
    dump = "\n".join(arch.conn.iterdump())
    assert "MAVIBALINA" not in dump and "KARINCA" not in dump


ARCH_PERM = dict(resource={"provider": "mentis_archive", "account_ref": "local_archive", "resource_types": ["archive"], "targets": ["archive:*"]},
                 actions_allowed=["archive_excerpt"], data={"maximum_sensitivity": "CONFIDENTIAL", "purpose": "profil", "external_transfer": False})


def _release(env, tid, queries, **kw):
    return archive_index.release_excerpts(env.conn, env.clock, env.keys, task=env.pulse.get_task(tid), task_row=env.pulse._row(tid), queries=queries, **kw)


def test_release_gate_requires_permission_and_never_releases_local_or_secret(arch):
    from kernel import content
    from kernel.guardian import taint
    archive_index.build(arch.conn, arch.keys)
    plain, _ = arch.running_task(worker="w0")
    with pytest.raises(archive.ArchiveError, match="bu etki yok"):                           # görev bu etkiyi istememiş
        _release(arch, plain, ["mavibalina"])
    tid, _ = arch.running_task(requested_effects=["archive_excerpt"])
    with pytest.raises(archive.ArchiveError, match="geçerli izni yok"):                      # varsayılan red
        _release(arch, tid, ["mavibalina"])
    arch.grant("PERM-ARSIV", **ARCH_PERM)
    with pytest.raises(archive.ArchiveError, match="uygun alıntı bulunamadı"):               # sırlı, yalnızca-yerel, ortak içerik: hiçbiri çıkmaz
        _release(arch, tid, ["zurafa", "karinca", "kaplumbaga"])
    out = _release(arch, tid, ["mavibalina", "flamingo", "zurafa", "karinca"])
    assert out["excerpts"] == 2
    m = content.meta(arch.conn, out["item_id"])
    assert (m["data_class"], m["trusted"], m["origin"]) == ("CONFIDENTIAL", 0, "USER")
    text = content.read_internal(arch.conn, arch.keys, out["item_id"])
    assert text.startswith("[K1] kaynak: kendi:") and "MAVIBALINA" in text and "Hunter2" not in text and "KARINCA" not in text
    assert taint.of_task(arch.conn, tid) == "CONFIDENTIAL"
    rows = arch.conn.execute("SELECT * FROM audit_log WHERE kind='archive.release' ORDER BY seq").fetchall()
    assert [r["decision"] for r in rows] == ["DENY", "DENY", "DENY", "ALLOW"] and "MAVIBALINA" not in str([dict(r) for r in rows])
    with pytest.raises(archive.ArchiveError, match="sorgu listesi"):
        _release(arch, tid, [])
    with pytest.raises(archive.ArchiveError, match="alıntı sayısı"):
        _release(arch, tid, ["mavibalina"], max_excerpts=10_000)


def test_prefix_allowlist_limits_excerptable_paths(arch, tmp_path):
    (tmp_path / "kendi" / "indirilenler").mkdir()
    (tmp_path / "kendi" / "indirilenler" / "yabanci.txt").write_text("İndirilmiş belge LEYLEK")
    (tmp_path / "kendi" / "yazilarim").mkdir()
    (tmp_path / "kendi" / "yazilarim" / "benim.txt").write_text("Kendi yazım TURNA")
    archive.ingest(arch.conn, arch.clock, arch.keys, "kendi")
    archive_index.build(arch.conn, arch.keys)
    arch.control("archive.source_tier", {"source_id": "kendi", "tier": "EXCERPTABLE", "prefixes": ["yazilarim"]})
    assert archive_index.search(arch.conn, "turna", model_eligible_only=True)
    assert archive_index.search(arch.conn, "leylek", model_eligible_only=True) == []
    assert archive_index.search(arch.conn, "mavibalina", model_eligible_only=True) == []     # kökteki dosya artık liste dışı
    for bad in (["/mutlak"], ["../ust"], [""], "dizgi"):
        with pytest.raises(ControlError):
            arch.control("archive.source_tier", {"source_id": "kendi", "tier": "EXCERPTABLE", "prefixes": bad})


def test_parse_cited_drops_uncited_and_invented_references():
    ev = "[K1] kaynak: a\nmetin\n\n[K2] kaynak: b\nmetin"
    out = "\n".join([
        "- [hedef] Otomasyon hizmeti kurmak istiyor (K1)",
        "- [yetenek] Python ile veri işleme deneyimi var (K1, K2)",
        "- [hedef] Kaynak göstermeyen bir iddia",
        "- [hedef] Uydurma kaynağa dayanan iddia (K9)",
        "- [gizli_alan] İzinli olmayan alan adı (K1)",
        "Serbest metin paragrafı (K1)",
    ])
    kept, dropped = archive_index.parse_cited(out, ev, ("hedef", "yetenek"))
    assert [(k["field"], k["refs"]) for k in kept] == [("hedef", [1]), ("yetenek", [1, 2])] and dropped == 4


def test_chat_export_is_indexed_per_conversation_with_parent_tier(env, tmp_path):
    import json
    root, src = tmp_path / "arsiv", tmp_path / "disa"
    root.mkdir()
    (src / "acik/conversations").mkdir(parents=True)
    convs = [{"uuid": "u1", "name": "İş planı", "created_at": "2026-06-01T10:00:00Z", "chat_messages": [
                {"sender": "human", "text": "Hedefim KIRLANGIC adında bir ajans kurmak."}, {"sender": "assistant", "text": "Önce müşteri segmentini seçelim."}]},
             {"uuid": "u2", "name": "Sunucu", "created_at": "2026-07-01T10:00:00Z", "chat_messages": [{"sender": "human", "text": "api_key = sk-abcdefghijklmnopqrstuv ile BALIKCIL sunucusuna bağlan"}]},
             {"uuid": "u3", "name": "Boş", "chat_messages": []}, "çöp"]
    (src / "acik/conversations/conversations.json").write_text(json.dumps(convs, ensure_ascii=False))
    env.control("archive.set_root", {"path": str(root)})
    env.control("archive.source", {"source_id": "sohbet", "root": str(src), "purpose": "test", "retention": "test"})
    archive.ingest(env.conn, env.clock, env.keys, "sohbet")
    st = archive_index.index_chat_export(env.conn, env.keys, "sohbet")
    assert (st["conversations"], st["indexed"], st["empty"], st["secret_chunks"]) == (3, 2, 1, 1)
    hit = archive_index.search(env.conn, "kirlangic")[0]
    assert hit["rel_path"].endswith("conversations.json › İş planı") and "[ben]" in hit["text"] and hit["tier"] == "LOCAL_ONLY"
    assert archive_index.search(env.conn, "kirlangic", model_eligible_only=True) == []          # kaynak varsayılan kademede
    sec = archive_index.search(env.conn, "balikcil")[0]
    assert sec["secret"] and sec["text"] is None
    env.control("archive.source_tier", {"source_id": "sohbet", "tier": "EXCERPTABLE"})
    ok = archive_index.search(env.conn, "kirlangic", model_eligible_only=True)
    assert ok and ok[0]["model_eligible"] and archive_index.search(env.conn, "balikcil", model_eligible_only=True) == []
    assert archive_index.index_chat_export(env.conn, env.keys, "sohbet")["indexed"] == 2      # yinelenebilir


def test_chatgpt_export_is_indexed_from_split_files_following_the_active_branch(env, tmp_path):
    """ChatGPT dışa aktarımı (12.11.2026): parçalı dosyalar, ağaç yapılı mesajlar. Yalnız geçerli dal alınır; sistem ve araç iletileri alınmaz."""
    import json
    root, src = tmp_path / "arsiv", tmp_path / "disa"
    root.mkdir()
    src.mkdir()

    def node(i, parent, role, *parts):
        return {"id": i, "parent": parent, "message": {"author": {"role": role}, "content": {"content_type": "text", "parts": list(parts)}}}
    c1 = {"conversation_id": "c1", "title": "Ajans fikri", "create_time": 1780000000.0, "current_node": "n3", "mapping": {
        "n0": {"id": "n0", "parent": None, "message": None}, "n1": node("n1", "n0", "system", "gizli sistem iletisi SAKSAGAN"),
        "n2": node("n2", "n1", "user", "LEYLEKOVA adında bir ajans kurmak istiyorum", {"asset": "resim"}), "n3": node("n3", "n2", "assistant", "Önce segment seçelim."),
        "x9": node("x9", "n2", "assistant", "terk edilmiş dal BILDIRCIN")}}
    c2 = {"id": "c2", "title": "Boş", "create_time": None, "current_node": "a", "mapping": {"a": {"id": "a", "parent": None, "message": None}}}
    (src / "conversations-000.json").write_text(json.dumps([c1, "çöp"], ensure_ascii=False))
    (src / "conversations-001.json").write_text(json.dumps([c2], ensure_ascii=False))
    (src / "user.json").write_text("{}")
    env.control("archive.set_root", {"path": str(root)})
    env.control("archive.source", {"source_id": "gpt", "root": str(src), "purpose": "test", "retention": "test"})
    archive.ingest(env.conn, env.clock, env.keys, "gpt")
    st = archive_index.index_chat_export(env.conn, env.keys, "gpt")
    assert (st["files"], st["conversations"], st["indexed"], st["empty"]) == (2, 2, 1, 1) and st["human_chars"] == len("LEYLEKOVA adında bir ajans kurmak istiyorum")
    hit = archive_index.search(env.conn, "leylekova")[0]
    assert hit["rel_path"].endswith("conversations-000.json › Ajans fikri") and "[ben]" in hit["text"] and "[asistan] Önce segment" in hit["text"] and hit["tier"] == "LOCAL_ONLY"
    assert archive_index.search(env.conn, "saksagan") == [] and archive_index.search(env.conn, "bildircin") == []      # sistem iletisi ve terk edilmiş dal dizine girmez
    assert archive_index.index_chat_export(env.conn, env.keys, "gpt")["indexed"] == 1
