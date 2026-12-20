"""Disk koruması tek yerde (ADR-153, MBS-015 ek kararı 21.11.2026).

Boş alan tek işlevle ölçülür (statvfs f_bavail × f_frsize; `df` "Avail" ile aynı). Günlük çalışma eşikleri:
  salt okuma tabanı   < 1,5 GiB → çekirdek yeni yazmayı durdurur (RPC yanıtı "salt_okuma"; işçi bunu kontrol süreci geçici yokmuş gibi karşılar)
  salt okumadan dönüş > 3 GiB   → olağan çalışma (arada gidip gelme olmasın diye iki ayrı eşik)
  disk bekçisi        < 2,5 GiB → yeni iş başlatılmaz (ADR-107)
  KRITIK / BASKI      < 6 / < 10 GiB → kernel/resources.py
Sıra zorunlu: taban < bekçi ≤ dönüş < KRITIK < BASKI. Geçiş (dağıtım) betiklerinin eşiği (15 GiB) burada değil, değişmedi.
Sistem dosya silmez, süreç kapatmaz; yalnız durur ve kayda düşer.
"""
from __future__ import annotations

import os
from pathlib import Path

GIB = 2 ** 30
READONLY_BELOW = int(1.5 * GIB)
READONLY_RESUME = 3 * GIB
GUARD_MIN_FREE = int(2.5 * GIB)
BACKUP_MEM_FACTOR = 3          # yedek: VACUUM INTO kopyası diskte + düz metin, şifreli blob ve doğrulama bellekte; takas aynı diskte


def free_bytes(path: Path | str | None) -> int | None:
    """Boş alan (bayt). Ölçülemezse None (sıfır kabul edilmez)."""
    try:
        st = os.statvfs(str(path) if path else "/")
    except OSError:
        return None
    return st.f_bavail * st.f_frsize


def _env_bytes(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def readonly_below() -> int:
    return _env_bytes("MENTIS_READONLY_BELOW_BYTES", READONLY_BELOW)


def readonly_resume() -> int:
    return max(_env_bytes("MENTIS_READONLY_RESUME_BYTES", READONLY_RESUME), readonly_below())


def guard_min_free() -> int:
    return _env_bytes("MENTIS_MIN_FREE_BYTES", GUARD_MIN_FREE)


def readonly_next(current: bool, free: int | None) -> bool:
    """Gecikmeli (histerezisli) geçiş: tabanın altına inince girer, dönüş eşiğinin üstüne çıkınca çıkar. Ölçülemeyen değer durumu değiştirmez."""
    if free is None:
        return current
    if not current and free < readonly_below():
        return True
    if current and free > readonly_resume():
        return False
    return current


def backup_room(free: int | None, db_bytes: int) -> bool:
    """Kendiliğinden yedek için yer var mı: yedekten sonra da salt okuma tabanının üstünde kalınmalı. Ölçülemezse yedek alınmaz."""
    if free is None:
        return False
    return free >= BACKUP_MEM_FACTOR * max(0, db_bytes) + readonly_below()
