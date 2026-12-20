"""Adlandırılmış çökme noktaları (yalnızca test). MENTIS_TEST_MODE=1 ve MENTIS_CRASH_AT=<ad>[,<ad>]
ise süreç o noktada kendini SIGKILL ile öldürür: temizlik, flush, atexit çalışmaz.
MENTIS_CRASH_ONCE_DIR verilirse her nokta yalnızca bir kez ateşlenir (yeniden başlatılan süreç geçer)."""
from __future__ import annotations

import os
import signal
from pathlib import Path

SEEN: list[str] = []  # süreç içi testler için: geçilen noktalar


def crashpoint(name: str) -> None:
    if os.environ.get("MENTIS_TEST_MODE") != "1":
        return
    if len(SEEN) < 10_000:
        SEEN.append(name)
    if name not in os.environ.get("MENTIS_CRASH_AT", "").split(","):
        return
    once = os.environ.get("MENTIS_CRASH_ONCE_DIR")
    if once:
        marker = Path(once) / f"crashed.{name}"
        try:
            marker.touch(exist_ok=False)
        except FileExistsError:
            return
    os.kill(os.getpid(), signal.SIGKILL)
