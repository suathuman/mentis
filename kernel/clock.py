"""Saat. Üretimde sistem saati; testte enjekte edilir.

Süreçler arası testlerde (yalnızca MENTIS_TEST_MODE=1 iken) MENTIS_CLOCK_FILE içindeki
milisaniye ofseti her okumada eklenir; uyku/uyanma sıçraması böyle benzetilir (G02-S6).
"""
from __future__ import annotations

import os
import time
from datetime import UTC, datetime
from pathlib import Path


class Clock:
    def now_ms(self) -> int:
        off = 0
        f = os.environ.get("MENTIS_CLOCK_FILE")
        if f and os.environ.get("MENTIS_TEST_MODE") == "1":
            try:
                off = int(Path(f).read_text().strip() or 0)
            except (OSError, ValueError):
                off = 0
        return time.time_ns() // 1_000_000 + off

    def iso(self, ms: int | None = None) -> str:
        return iso(self.now_ms() if ms is None else ms)


class FakeClock(Clock):
    def __init__(self, start_ms: int = 1_800_000_000_000):
        self._ms = start_ms

    def now_ms(self) -> int:
        return self._ms

    def advance(self, ms: int) -> None:
        self._ms += ms


def iso(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%dT%H:%M:%S.") + f"{ms % 1000:03d}Z"


def parse_iso(s: str) -> int:
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp() * 1000)
