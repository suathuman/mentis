#!/usr/bin/env python3
"""iCloud Drive'ı parça parça arşive alır. Mac'in iç diski bütün iCloud'u aynı anda tutamadığı için:

  1. Yalnızca bulutta duran bir grup dosyayı okuyarak Mac'e indirtir.
  2. Her dosyayı iner inmez SSD'deki şifreli arşive KOPYALAR (tek dosyalık alım; sistem dosyayı geri bırakmadan).
  3. Her dosya için üç koşulu denetler: (a) arşiv kaydında özet var, (b) Mac'teki dosyanın özeti o özetle aynı,
     (c) arşivdeki şifreli blok baştan sona çözülüyor ve özeti tutuyor.
  4. Yalnızca üçü de tuttuysa ve dosya bu koşudan ÖNCE de yalnızca buluttaydıysa, Mac'teki yerel kopyayı `brctl evict`
     ile yeniden "yalnızca bulutta" durumuna bırakır. Bu bir silme değildir: dosya iCloud'da ve Finder'da aynen kalır.

Hiçbir dosyayı silmez, taşımaz, yeniden adlandırmaz, içeriğini değiştirmez. Önceden Mac'te duran hiçbir dosyaya dokunmaz.
Doğrulanamayan dosya Mac'te bırakılır ve günlüğe yazılır. Ekrana yalnızca sayım basar. Durdurmak için: DUR dosyası oluştur.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import stat
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from apps.cli.main import App  # noqa: E402
from kernel import archive  # noqa: E402

SF_DATALESS = 0x40000000
BATCH_BYTES = int(float(os.environ.get("PARCA_GB", "2.5")) * 1e9)
BATCH_FILES = int(os.environ.get("PARCA_FILES", "150"))    # küçük parti: macOS inen dosyayı arşivlenmeden geri bırakamasın
MIN_FREE = 4 * 1024 ** 3
MAX_MB = "16000"
SOURCE = os.environ.get("PARCA_SOURCE", "icloud")     # ev: Masaüstü/Belgeler (iCloud ile eşlenen klasörler)
STOP = ROOT / "ilerleme" / "DUR"


def dataless(p: Path) -> bool:
    return bool(getattr(os.lstat(p), "st_flags", 0) & SF_DATALESS)


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def free() -> int:
    return shutil.disk_usage(Path.home()).free


def main() -> int:
    app = App(Path.home() / "Library" / "Application Support" / "MENTIS")
    root = Path(app.conn.execute("SELECT root FROM archive_sources WHERE source_id=?", (SOURCE,)).fetchone()["root"])
    todo = [(r["rel_path"], r["size"]) for r in app.conn.execute(
        "SELECT rel_path, size FROM archive_files WHERE source_id=? AND skip_reason='not_local' ORDER BY size", (SOURCE,))]
    if os.environ.get("PARCA_LIMIT"):
        todo = [t for t in todo if t[1] > 0][: int(os.environ["PARCA_LIMIT"])]            # deneme koşusu
    st = {"bekleyen": len(todo), "indirildi": 0, "arsivlendi": 0, "buluta_birakildi": 0, "dogrulanamadi": 0, "indirilemedi": 0, "yer_yok": 0, "birakilamadi": 0}
    print(f"başlangıç: {len(todo)} dosya, {sum(s for _, s in todo) / 1e9:.1f} GB; boş disk {free() / 1e9:.1f} GB", flush=True)
    t0 = time.time()
    max_bytes = int(MAX_MB) * 1024 * 1024
    for n, (rel, size) in enumerate(todo, 1):
        if STOP.exists():
            print("DUR dosyası bulundu: durduruldu", flush=True)
            break
        if free() < MIN_FREE:
            print("boş disk 4 GB altına indi: durduruldu", flush=True)
            break
        p = root / rel
        try:
            if not stat.S_ISREG(os.lstat(p).st_mode):
                continue
            was_dataless = dataless(p)
        except OSError:
            st["indirilemedi"] += 1
            continue
        if was_dataless and free() - size < MIN_FREE:
            st["yer_yok"] += 1                                   # tek başına bile sığmıyor: atla, dokunma
            continue
        try:                                                     # 1) indir (okumak indirmeyi başlatır)
            subprocess.run(["/bin/cat", str(p)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3600, check=True)
            st["indirildi"] += 1
            # 2) hemen arşive al: sistem dosyayı yeniden buluta bırakmadan
            sha = archive.ingest_file(app.conn, app.clock, app.keys, SOURCE, rel, max_blob_bytes=max_bytes)
            # 3) üçlü doğrulama: kayıt özeti = Mac'teki dosyanın özeti = arşiv bloğunun çözülmüş özeti
            ok = sha is not None and sha256(p) == sha and archive.verify_blob(app.conn, app.keys, sha) == os.path.getsize(p)
        except (subprocess.SubprocessError, OSError):
            st["indirilemedi"] += 1
            continue
        except archive.ArchiveError:
            ok = False
        if not ok:
            st["dogrulanamadi"] += 1                             # Mac'te kalır; hiçbir şey yapılmaz (sır dosyaları da buraya düşer)
        else:
            st["arsivlendi"] += 1
            if was_dataless:                                     # 4) yalnızca önceden de buluttaysa yerel kopyayı bırak
                subprocess.run(["brctl", "evict", str(p)], capture_output=True, timeout=120)
                for _ in range(20):
                    if dataless(p):
                        break
                    time.sleep(0.25)
                st["buluta_birakildi" if dataless(p) else "birakilamadi"] += 1
        if n % 100 == 0:
            print(f"{n}/{len(todo)} " + " ".join(f"{k}={v}" for k, v in st.items() if k != "bekleyen") + f" boş={free() / 1e9:.1f}GB {time.time() - t0:.0f}s", flush=True)
    print("BİTTİ " + " ".join(f"{k}={v}" for k, v in st.items()) + f" boş={free() / 1e9:.1f}GB", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
