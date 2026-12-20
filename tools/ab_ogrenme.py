"""MBS-009 §4: öğrenme araştırması A/B ölçümü (salt-okuma). Kol, model çağrısının mantıksal anahtarındaki `-abA`/`-abB` ekidir.
Kalite: rapordaki bağımsız alan adı ve birincil kaynak alan adı sayısı, damıtılan ilke sayısı. Tüketim: sayılan girdi, tur, API eşdeğeri USD, ikincil model girdisi.
Kullanım: .venv/bin/python tools/ab_ogrenme.py [--home ...]   (çıktıyı okumak için anahtar gerekir: rapor metni içerik deposundan okunur)"""
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
PRIMARY = re.compile(r"\.(edu|gov|ac\.[a-z]{2}|admin\.ch|europa\.eu)$|^(nber\.org|aeaweb\.org|cambridge\.org|pubsonline\.informs\.org|oecd\.org|ssrn\.com|arxiv\.org|"
                     r"doi\.org|jstor\.org|sciencedirect\.com|springer\.com|wiley\.com|hbr\.org|bfs\.admin\.ch|ec\.europa\.eu)$")


def main() -> int:
    from kernel import content
    from kernel.clock import Clock
    from kernel.guardian.keys import Keys, keystore_for
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", default=str(Path.home() / "Library/Application Support/MENTIS"))
    a = ap.parse_args()
    c = sqlite3.connect(f"file:{a.home}/control.db?mode=ro", uri=True)
    c.row_factory = sqlite3.Row
    keys = Keys(c, Clock(), keystore_for(Path(a.home)))
    arms: dict[str, list[dict]] = {}
    for r in c.execute("SELECT m.call_id, m.task_id, m.logical_key, m.input_tokens, m.output_tokens, m.output_item_id, "
                       "(SELECT detail_json FROM audit_log WHERE kind='model.call' AND subject=m.call_id ORDER BY seq DESC LIMIT 1) d "
                       "FROM model_calls m WHERE m.task_id LIKE 'TASK-OGRENME-%' AND m.state='SUCCEEDED' AND m.logical_key LIKE 'ogrenme-ab%'"):
        arm = re.search(r"-ab([AB])", r["logical_key"]).group(1)
        u = (json.loads(r["d"] or "{}").get("usage") or {})
        text = content.read_internal(c, keys, r["output_item_id"]) if r["output_item_id"] else ""
        doms = {re.sub(r"^www\.", "", d.lower()) for d in re.findall(r"https?://([^/\s)\]>]+)", text)}
        pr = c.execute("SELECT COUNT(*) FROM principles WHERE source_task_id=?", (r["task_id"],)).fetchone()[0] if c.execute(
            "SELECT 1 FROM pragma_table_info('principles') WHERE name='source_task_id'").fetchone() else None
        arms.setdefault(arm, []).append({"in": r["input_tokens"] or 0, "out": r["output_tokens"] or 0, "turns": u.get("turns"), "usd": u.get("api_cost_usd"),
                                         "sec": sum(v.get("inputTokens", 0) for k, v in (u.get("models") or {}).items() if "haiku" in k),
                                         "doms": len(doms), "prim": sum(1 for d in doms if PRIMARY.search(d)), "ilke": pr})
    out = {}
    for arm, xs in sorted(arms.items()):
        m = lambda k: round(st.mean([x[k] for x in xs if x[k] is not None]), 2) if any(x[k] is not None for x in xs) else None  # noqa: E731
        out[arm] = {"n": len(xs), **{k: m(k) for k in ("in", "out", "turns", "usd", "sec", "doms", "prim", "ilke")}}
    print(json.dumps(out, ensure_ascii=False, indent=1))
    if len(out) == 2 and min(v["n"] for v in out.values()) < 8:
        print("UYARI: kol başına en az 8 gözlem olmadan karar verilmez (rastgele değişkenlik)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
