"""`mentis arastir "<soru>"` — web üzerinden kaynaklı pazar araştırması (ADR-078, ADR-077).

Araştırma, yalnızca web arama ve sayfa okuma araçları açık olan ayrı bir sağlayıcıyla yapılır. O sağlayıcı yalnızca PUBLIC veri alır:
soru metni arama servisine ve okunan sitelere gider. Bu yüzden soru kişisel ya da iç bilgi içeremez; görev başka hiçbir veri taşımaz.
Çıktı model çıkarımıdır ve güvenilmeyen içerikten derlenmiştir: her iddia kaynak bağlantısıyla gelir, kaynaksız iddia "bulunamadı" sayılır.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path

from apps.cli import yap
from domains.ventures.research import GOAL, PROJECT, PROMPT, PURPOSE
from kernel import contracts as C
from kernel.ids import new_id


def docs_dir() -> Path:
    d = Path(os.environ.get("MENTIS_RESEARCH_DIR") or "/Volumes/MENTIS SSD/MENTIS/dokumente/arastirma")
    if not d.parent.exists():
        d = yap.ROOT.parent / "MENTIS-arastirma"
    d.mkdir(parents=True, exist_ok=True)
    return d


def task_record(task_id: str, question: str, provider: str, model: str) -> dict:
    rec = yap.task_record(task_id, f"Pazar araştırması: {question}", [
        {"op": "compute", "steps": 1, "step_ms": 10},
        {"op": "model", "key": "arastirma", "purpose": PURPOSE, "provider_id": provider, "model": model, "max_output_tokens": 6000, "as": "rapor",
         "instruction": PROMPT.format(question=question)}], ["model_call"])
    rec.update(goal_id=GOAL, owner_domain="VENTURES", project_id=PROJECT, resource_policy_ref="VENTURES-ARASTIRMA")
    C.validate("task", rec)
    return rec


def cmd_arastir(app, a) -> None:
    from kernel.pulse import Pulse
    q = " ".join(a.question).strip()
    if not 15 <= len(q) <= 600:
        raise SystemExit("Soru 15–600 karakter olmalı.")
    from domains.ventures import research as _r
    why = _r.leaks(q, app.conn)
    if why:
        raise SystemExit(f"Soru {why}. Araştırma sorusu web'e gider; kişisel bilgiyi ve özel adları çıkarıp yeniden yaz.")
    from domains.core import router
    prior = None if getattr(a, "yenile", False) else router.prior_answer(app.conn, q, app.clock.now_ms())
    if prior and (old := yap.last_output(app, prior["task_id"])):           # ADR-146: aynı soru ≤14 gün önce yanıtlandı → model çağrısı yok
        router.note_reuse(app.conn, app.clock, prior["task_id"], prior, actor="user:cli")
        app.conn.commit()
        print(f"Bu soru {prior['yas_gun']} gün önce yanıtlandı ({prior['task_id']}); yeni model çağrısı yapılmadı. Taze araştırma için: --yenile\n\n{old}")
        return
    tid = f"TASK-ARASTIRMA-{new_id('A')[2:12]}"
    Pulse(app.conn, app.clock).create_task(task_record(tid, q, a.provider, a.model), agent_id="sample_agent", actor="user:cli")
    print("MENTIS web'de araştırıyor… (birkaç dakika sürebilir)", flush=True)
    if yap.run_tasks(app, [tid], timeout_s=1200)[tid] != "COMPLETED":
        raise SystemExit(f"Araştırma başarısız: {yap.why_failed(app, tid)}")
    text = yap.last_output(app, tid) or ""
    cost = app.conn.execute("SELECT COALESCE(SUM(actual_cost_rappen),0) FROM model_calls WHERE task_id=?", (tid,)).fetchone()[0]
    from domains.ventures import research
    links = research.count_links(text)
    f = docs_dir() / f"{time.strftime('%Y-%m-%d-%H%M')}-{re.sub(r'[^a-z0-9]+', '-', q.lower().translate(str.maketrans('çğıöşü', 'cgiosu')))[:50].strip('-')}.md"
    f.write_text(f"> Soru: {q}\n> Görev: {tid} · maliyet (liste fiyatı) CHF {cost / 100:.2f} · {links} ayrı bağlantı\n"
                 f"> Bu rapor web'den derlenmiş model çıkarımıdır; doğrulanmış olgu değildir. Kaynakları açıp denetle.\n\n{text}\n", encoding="utf-8")
    print(f"\n{text}\n\nBelge: {f}\nMaliyet (liste fiyatı): CHF {cost / 100:.2f} · {links} ayrı bağlantı"
          + ("" if links >= 3 else "\nUYARI: rapor üçten az kaynak gösteriyor; kanıt değeri düşük."))
