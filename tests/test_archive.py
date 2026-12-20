"""Kişisel dijital arşiv (§8.2, ADR-059): şifreli, tekilleştirilmiş, artımlı; sır dosyaları alınmaz; sınıf RESTRICTED."""
import os

import pytest

from kernel import archive
from kernel.guardian.approval import ApprovalRejected
from kernel.guardian.keys import FileKeyStore, Keys


@pytest.fixture
def tree(tmp_path):
    r = tmp_path / "ev"
    (r / "belgeler").mkdir(parents=True)
    (r / "belgeler/not.txt").write_text("Çok özel günlük notu: ZEBRA-ISARET-42")
    (r / "belgeler/kopya.txt").write_text("Çok özel günlük notu: ZEBRA-ISARET-42")
    (r / "belgeler/bos.txt").write_text("")
    (r / "belgeler/buyuk.bin").write_bytes(os.urandom(3 * (1 << 20) + 17))
    (r / "proje/node_modules/x").mkdir(parents=True)
    (r / "proje/node_modules/x/index.js").write_text("gürültü")
    (r / "proje/.env").write_text("API_KEY=sk-COK-GIZLI-ANAHTAR")
    (r / "proje/id_rsa").write_text("-----BEGIN OPENSSH PRIVATE KEY-----")
    (r / ".ssh").mkdir()
    (r / ".ssh/config").write_text("Host x")
    (r / "Chrome").mkdir()
    (r / "Chrome/Login Data").write_text("parola deposu")
    (r / "Chrome/History").write_text("geçmiş")
    os.symlink(r / "belgeler/not.txt", r / "bag.txt")
    return r


@pytest.fixture
def arch(env, tree, tmp_path):
    root = tmp_path / "arsiv-koku"
    root.mkdir()
    env.control("archive.set_root", {"path": str(root)})
    env.control("archive.source", {"source_id": "ev", "root": str(tree), "purpose": "kişisel bağlam", "retention": "kullanıcı silene kadar"})
    return root


def test_ingest_encrypts_dedupes_and_skips_secrets(env, tree, arch):
    st = archive.ingest(env.conn, env.clock, env.keys, "ev")
    assert st["scanned"] == 8 and st["stored"] == 4 and st["deduplicated"] == 1          # iki aynı not tek blob
    assert st["secret_skipped"] == 3 and st["secret_dirs_skipped"] == 1 and st["noise_dirs_skipped"] == 1 and st["symlinks"] == 1
    rows = {r["rel_path"]: dict(r) for r in env.conn.execute("SELECT * FROM archive_files")}
    assert rows["proje/.env"]["sha256"] is None and rows["proje/.env"]["skip_reason"] == "secret"
    assert rows["Chrome/Login Data"]["skip_reason"] == "secret" and rows["Chrome/History"]["sha256"]
    assert "proje/node_modules/x/index.js" not in rows and ".ssh/config" not in rows and "bag.txt" not in rows
    blobs = list(arch.rglob("*.mar"))
    assert len(blobs) == 4
    for marker in (b"ZEBRA-ISARET-42", b"sk-COK-GIZLI", b"OPENSSH", b"parola deposu"):       # arşiv kökünde düz metin ve sır yok
        assert all(marker not in b.read_bytes() for b in blobs)
    sha = rows["belgeler/not.txt"]["sha256"]
    assert archive.read_blob(env.conn, env.keys, sha).decode() == "Çok özel günlük notu: ZEBRA-ISARET-42"
    assert archive.read_blob(env.conn, env.keys, rows["belgeler/buyuk.bin"]["sha256"]) == (tree / "belgeler/buyuk.bin").read_bytes()
    assert archive.read_blob(env.conn, env.keys, rows["belgeler/bos.txt"]["sha256"]) == b""
    assert archive.verify_sample(env.conn, env.keys, 10) == {"checked": 4, "ok": 4, "bad": 0}
    assert env.conn.execute("SELECT data_class FROM archive_sources").fetchone()[0] == "RESTRICTED"
    assert not list((arch / "tmp").glob("*"))


def test_ingest_is_incremental_and_picks_up_changes(env, tree, arch):
    archive.ingest(env.conn, env.clock, env.keys, "ev")
    again = archive.ingest(env.conn, env.clock, env.keys, "ev")
    assert again["stored"] == 0 and again["unchanged"] == 8
    (tree / "belgeler/not.txt").write_text("değişti")
    (tree / "belgeler/yeni.txt").write_text("yeni dosya")
    third = archive.ingest(env.conn, env.clock, env.keys, "ev")
    assert third["stored"] == 2 and third["unchanged"] == 7
    assert len(list(arch.rglob("*.mar"))) == 6                                             # eski sürümün blobu da durur


def test_tampered_or_truncated_blob_is_detected(env, tree, arch):
    archive.ingest(env.conn, env.clock, env.keys, "ev")
    sha = env.conn.execute("SELECT sha256 FROM archive_files WHERE rel_path='belgeler/buyuk.bin'").fetchone()[0]
    p = archive._blob_path(arch, sha)
    raw = bytearray(p.read_bytes())
    raw[len(raw) // 2] ^= 1
    p.write_bytes(bytes(raw))
    with pytest.raises(archive.ArchiveError):
        archive.read_blob(env.conn, env.keys, sha)
    raw[len(raw) // 2] ^= 1
    p.write_bytes(bytes(raw[: (1 << 20) + 200]))                                           # ilk parçadan sonra kesilmiş
    with pytest.raises(archive.ArchiveError):
        archive.read_blob(env.conn, env.keys, sha)


def test_archive_needs_registered_source_root_and_keys(env, tree, tmp_path):
    with pytest.raises(archive.ArchiveError):
        archive.ingest(env.conn, env.clock, env.keys, "ev")                                # kök ve kaynak yok
    from tests.env import SoftwareSigner
    weak = SoftwareSigner("weak", presence_bound=False)
    env.control("device.enroll", weak.device())
    with pytest.raises(ApprovalRejected):                                                  # kaynak kaydı kontrol düzlemi değişikliğidir
        env.control("archive.source", {"source_id": "ev", "root": str(tree), "purpose": "x", "retention": "x"}, signer=weak)
    root = tmp_path / "k"
    root.mkdir()
    env.control("archive.set_root", {"path": str(root)})
    env.control("archive.source", {"source_id": "ev", "root": str(tree), "purpose": "x", "retention": "x"})
    archive.ingest(env.conn, env.clock, env.keys, "ev")
    sha = env.conn.execute("SELECT sha256 FROM archive_blobs LIMIT 1").fetchone()[0]
    other = FileKeyStore(tmp_path / "baska.key")
    other.put(os.urandom(32))
    with pytest.raises(Exception):                                                         # noqa: B017 — başka kök anahtarla açılmaz
        archive.read_blob(env.conn, Keys(env.conn, env.clock, other), sha)


def test_archive_survives_recovery_with_recovery_key(env, tree, arch, tmp_path):
    """Mac kaybı: yedek + kurtarma anahtarı ile arşiv blobları yeniden açılır (anahtar veri anahtarından türetilir)."""
    from infrastructure import backup
    from kernel.storage import connect
    archive.ingest(env.conn, env.clock, env.keys, "ev")
    sha = env.conn.execute("SELECT sha256 FROM archive_files WHERE rel_path='belgeler/not.txt'").fetchone()[0]
    target = tmp_path / "yedek"
    target.mkdir()
    f = backup.create(env.conn, env.clock, env.keys, env.home, target)
    env.conn.close()
    new_home, new_store = tmp_path / "yeni-mac", FileKeyStore(tmp_path / "yeni.key")
    backup.restore(f, new_home, new_store, env.clock, recovery_key=env.recovery_key)
    c = connect(new_home / "control.db")
    assert archive.read_blob(c, Keys(c, env.clock, new_store), sha).decode().endswith("ZEBRA-ISARET-42")
    c.close()


def test_verify_blob_streams_and_detects_tampering(env, arch, tree):
    archive.ingest(env.conn, env.clock, env.keys, "ev")
    sha, size = env.conn.execute("SELECT sha256, size FROM archive_files WHERE rel_path='belgeler/buyuk.bin'").fetchone()
    assert archive.verify_blob(env.conn, env.keys, sha) == size == 3 * (1 << 20) + 17          # çok parçalı blok, bellekte biriktirmeden
    p = archive._blob_path(archive.root_dir(env.conn), sha)
    raw = bytearray(p.read_bytes())
    raw[len(raw) // 2] ^= 1
    p.write_bytes(bytes(raw))
    with pytest.raises(archive.ArchiveError):
        archive.verify_blob(env.conn, env.keys, sha)


def test_previously_skipped_files_are_reconsidered_when_reason_no_longer_holds(env, arch, tree):
    """Boyut sınırı yüzünden atlanan dosya, sınır yükseltilince alınır (aynı kural 'yalnızca bulutta' için de geçerli)."""
    first = archive.ingest(env.conn, env.clock, env.keys, "ev", max_blob_bytes=1 << 20)
    assert first["too_large"] == 1
    again = archive.ingest(env.conn, env.clock, env.keys, "ev", max_blob_bytes=1 << 20)
    assert again["too_large"] == 0 and again["stored"] == 0                                    # neden sürüyor: değişmedi sayılır
    raised = archive.ingest(env.conn, env.clock, env.keys, "ev", max_blob_bytes=8 << 20)
    assert raised["stored"] == 1
    assert env.conn.execute("SELECT sha256 IS NOT NULL, skip_reason FROM archive_files WHERE rel_path='belgeler/buyuk.bin'").fetchone()[:] == (1, None)


def test_ingest_file_archives_one_file_immediately_with_same_rules(env, arch, tree):
    sha = archive.ingest_file(env.conn, env.clock, env.keys, "ev", "belgeler/not.txt")
    assert sha and archive.read_blob(env.conn, env.keys, sha).decode().endswith("ZEBRA-ISARET-42") and archive.verify_blob(env.conn, env.keys, sha) > 0
    row = env.conn.execute("SELECT sha256, skip_reason FROM archive_files WHERE rel_path='belgeler/not.txt'").fetchone()
    assert (row["sha256"], row["skip_reason"]) == (sha, None)
    assert archive.ingest_file(env.conn, env.clock, env.keys, "ev", "proje/.env") is None            # sır dosyası
    assert archive.ingest_file(env.conn, env.clock, env.keys, "ev", ".ssh/config") is None           # sır klasörü
    assert archive.ingest_file(env.conn, env.clock, env.keys, "ev", "bag.txt") is None               # simgesel bağ
    assert archive.ingest_file(env.conn, env.clock, env.keys, "ev", "belgeler/buyuk.bin", max_blob_bytes=1 << 20) is None
    with pytest.raises(archive.ArchiveError):
        archive.ingest_file(env.conn, env.clock, env.keys, "ev", "../disari.txt")
    full = archive.ingest(env.conn, env.clock, env.keys, "ev")                                       # sonraki tam tarama kaydı bozmaz
    assert env.conn.execute("SELECT sha256 FROM archive_files WHERE rel_path='belgeler/not.txt'").fetchone()[0] == sha and full["unreadable"] == 0
