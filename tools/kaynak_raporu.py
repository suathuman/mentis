"""MBS-010 §4: kaynak tüketimi görev türü × sağlayıcı (salt-okuma). Ayrı sütunlar: MENTIS'in saydığı girdi (pay muhasebesi), ana modelin yeni girdi /
önbellek okuma / önbellek yazma / çıktı, ikincil (arka plan, ör. Haiku) model girdisi, tur ve API eşdeğeri USD. Sağlayıcının GERÇEK kotası bu değildir:
abonelik kotasının bu bileşenleri nasıl saydığı belgelenmemiştir [DOĞRULANACAK]; burada yalnız MENTIS'in gördüğü kullanım dökümü raporlanır.
Kullanım dökümü (ADR-137) 18.11.2026'dan önceki çağrılarda yoktur: o çağrılar 'olculmeyen' sayılır (sıfır değil). Hesap: kernel/accounting.py (ADR-146)."""
from __future__ import annotations

import argparse
import json
import sqlite3
import time
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=str(Path.home() / "Library/Application Support/MENTIS"))
    ap.add_argument("--saat", type=int, default=24)
    a = ap.parse_args()
    c = sqlite3.connect(f"file:{a.home}/control.db?mode=ro", uri=True)
    since = int(time.time() * 1000) - a.saat * 3_600_000
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from kernel import accounting
    print(json.dumps({"pencere_saat": a.saat, **accounting.breakdown(c, since)}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
