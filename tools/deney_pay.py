"""Yalıtılmış deney için pay denetimi (ADR-139).

Ayrı ev klasöründe çalışan bir deney, canlı defteri görmez; MBS-001'de kullanımın ~%73'ü bu yüzden kayıt dışı kaldı.
Bu araç iki iş yapar ve canlı veritabanına YAZMAZ:

  on-denetim   canlı defteri salt-okuma açar; kalan pay deneyin ön kayıtlı tavanından küçükse çıkış kodu 3 (deney başlamaz).
  rezervasyon  `usage.reserve` içeriğini üretir: deney başlamadan canlı payından tavanı kadar ayrılır (kullanıcı imzalar).
  ozet         deneyin kendi evindeki model_calls kayıtlarından kullanım özeti üretir (JSON). Özet, kullanıcı onaylı
               `usage.import` kontrol değişikliğiyle canlıya girer; aynı özet ikinci kez girmez.

Kullanım:
  python tools/deney_pay.py on-denetim --canli <control.db> --aile claude --tavan 300000
  python tools/deney_pay.py rezervasyon --deney-id MBS-003B-1 --aile claude --tavan 300000
  python tools/deney_pay.py ozet --deney-db <deney/control.db> --deney-id MBS-003B-1 --aile claude --baslangic <ms>
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from kernel.gateways import model as M  # noqa: E402


def _ro(path: str) -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=2)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA query_only=1")
    return c


def preflight(live_db: str, fam: str, cap: int, now_ms: int | None = None) -> dict:
    c = _ro(live_db)
    try:
        now = now_ms or int(time.time() * 1000)
        paused = M.paused_until(c, now, fam)
        room = M.headroom(c, now, fam)
    finally:
        c.close()
    ok = paused is None and room >= cap
    return {"ok": ok, "aile": fam, "kalan": room, "tavan": cap, "limit_beklemesi_bitis_ms": paused,
            "neden": None if ok else ("hesap limiti beklemesi" if paused else f"kalan pay ({room}) deney tavanından ({cap}) küçük")}


def summary(exp_db: str, experiment_id: str, fam: str, since_ms: int) -> dict:
    """Deneyin kendi defterinden, `since_ms` (deneyin başlangıcı) sonrası çağrıların özeti. Karma deney kimliğini değil çağrıların
    kendisini (kimlik, istek karması, belirteçler) kapsar: aynı çağrılar başka bir deney kimliğiyle ikinci kez içe aktarılamaz.
    Başlangıç zorunludur: canlı kopyadan türetilmiş bir deney evi, kopyalanan canlı geçmişi yeniden saymaz."""
    c = _ro(exp_db)
    try:
        like = {"claude": "claude%", "openai": "openai%"}[fam]
        rows = c.execute("SELECT call_id, request_sha256, COALESCE(input_tokens, reserved_input_tokens, 0) it, COALESCE(output_tokens, 0) ot,"
                         " created_ms, updated_ms FROM model_calls WHERE provider_id LIKE ? AND created_ms>=?"
                         " AND state IN ('SUCCEEDED','UNKNOWN','DISPATCHED') ORDER BY call_id", (like, since_ms)).fetchall()
    finally:
        c.close()
    body = {"experiment_id": experiment_id, "family": fam, "input_tokens": sum(int(r["it"]) for r in rows),
            "output_tokens": sum(int(r["ot"]) for r in rows), "calls": len(rows),
            "window_start_ms": int(since_ms), "window_end_ms": max([int(r["updated_ms"]) for r in rows] + [int(since_ms)])}
    calls = [[r["call_id"], r["request_sha256"], int(r["it"]), int(r["ot"])] for r in rows]
    body["summary_sha256"] = hashlib.sha256(json.dumps({"family": fam, "calls": calls}, sort_keys=True).encode()).hexdigest()
    return body


def reserve_payload(experiment_id: str, fam: str, cap: int, duration_ms: int) -> dict:
    """`usage.reserve` kontrol değişikliğinin içeriği (kullanıcı Mac'te imzalar). Deney ancak bu ayırma uygulandıktan sonra başlamalıdır."""
    return {"experiment_id": experiment_id, "family": fam, "cap_tokens": int(cap), "duration_ms": int(duration_ms)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("on-denetim")
    a.add_argument("--canli", required=True)
    a.add_argument("--aile", choices=("claude", "openai"), required=True)
    a.add_argument("--tavan", type=int, required=True)
    b = sub.add_parser("ozet")
    b.add_argument("--deney-db", required=True)
    b.add_argument("--deney-id", required=True)
    b.add_argument("--aile", choices=("claude", "openai"), required=True)
    b.add_argument("--baslangic", type=int, required=True, help="deneyin başlangıç anı (ms); öncesindeki çağrılar sayılmaz")
    c = sub.add_parser("rezervasyon")
    c.add_argument("--deney-id", required=True)
    c.add_argument("--aile", choices=("claude", "openai"), required=True)
    c.add_argument("--tavan", type=int, required=True)
    c.add_argument("--sure-saat", type=float, default=24.0)
    x = ap.parse_args(argv)
    if x.cmd == "on-denetim":
        r = preflight(x.canli, x.aile, x.tavan)
        print(json.dumps(r, ensure_ascii=False))
        return 0 if r["ok"] else 3
    if x.cmd == "rezervasyon":
        print(json.dumps(reserve_payload(x.deney_id, x.aile, x.tavan, int(x.sure_saat * 3_600_000)), ensure_ascii=False))
        return 0
    print(json.dumps(summary(x.deney_db, x.deney_id, x.aile, x.baslangic), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
