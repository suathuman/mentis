"""`mentis ventures propose|portfolio|accept` — MENTIS'in kendi girişim önerileri ve kazanç tablosu (ADR-075).

`propose`: sistem, kullanıcının profilini, fikirlerini, teslimat kanıtlarını, talep haritasını ve pazarlama bilgisini kanıt olarak alır
ve para kazanma yolları ÖNERİR. Model yalnızca varsayımları ve dayanaklarını yazar; tahmin sayıları koddaki sabit hesapla üretilir.
Geçersiz ya da garanti içeren öneri kaydedilmez. Öneri hiçbir işi başlatmaz, yetki ya da harcama doğurmaz.
"""
from __future__ import annotations

from apps.cli import yap
from domains.ventures import portfolio
from domains.ventures.portfolio import parse
from kernel.ids import new_id


def cmd_propose(app, a) -> None:
    from kernel.pulse import Pulse
    tid = f"TASK-GIRISIM-{new_id('G')[2:12]}"
    ops = portfolio.task_plan(a.n, provider_id=a.provider, model=a.model, conn=app.conn)
    Pulse(app.conn, app.clock).create_task(yap.task_record(tid, "Girişim önerileri: kanıta dayalı para kazanma yolları ve varsayımları", ops, ["model_call"]), agent_id="sample_agent", actor="user:cli")
    print("MENTIS girişim önerilerini hazırlıyor…", flush=True)
    if yap.run_tasks(app, [tid])[tid] != "COMPLETED":
        raise SystemExit(f"Öneri görevi başarısız: {yap.why_failed(app, tid)}")
    from kernel import content
    outs = [content.read_internal(app.conn, app.keys, r["output_item_id"]) for r in app.conn.execute(      # en yeni önce: analist (kartlar), eleştirmen, kurucu
        "SELECT output_item_id FROM model_calls WHERE task_id=? AND state='SUCCEEDED' AND output_item_id IS NOT NULL ORDER BY created_ms DESC", (tid,)).fetchall()]
    good, bad = parse(next((o for o in outs if '"girisimler"' in o), outs[0] if outs else ""))
    saved, bad2 = portfolio.store_proposals(app.conn, app.clock, good, task_id=tid, actor=f"agent:sample_agent:{tid}")
    carded = portfolio.store_cards(app.conn, app.clock, next((portfolio.parse_cards(o) for o in outs if '"kartlar"' in o), {}), task_id=tid)
    gated = portfolio.apply_gate(app.conn, app.clock, actor=f"agent:sample_agent:{tid}")
    bad += bad2
    app.conn.commit()
    if carded or gated:
        print(f"  {carded} fırsat kartı yazıldı" + (f"; {gated} girişim kritik kanıt eksiği yüzünden fikir aşamasına alındı" if gated else ""))
    for b in bad:
        print(f"  atıldı — {b}")
    cost = app.conn.execute("SELECT COALESCE(SUM(actual_cost_rappen),0) FROM model_calls WHERE task_id=?", (tid,)).fetchone()[0]
    print(f"{saved} girişim önerisi kaydedildi, {len(bad)} atıldı. Maliyet CHF {cost / 100:.2f}. Tabloyu görmek için: mentis ventures portfolio")


def cmd_portfolio(app, a) -> None:
    o = portfolio.overview(app.conn, app.clock.now_ms())
    t, ft = o["targets"], o["forecast_total"]
    print(o["label"])
    print(f"Gerçekleşen: gelir CHF {o['realized']['revenue_chf']:.2f} · satış {o['realized']['sales']} · harcama CHF {o['spend_chf']['total']:.2f} / {o['spend_chf']['monthly_cap']} ({o['realized']['note']})")
    print(f"Hedef (aylık faaliyet kârı): 90. gün CHF {t.get('day_90')} · 180. gün CHF {t.get('day_180')} · aspirasyon CHF {t.get('stretch_day_90')} / {t.get('stretch_day_180')}")
    print("TAHMİN toplamı (aylık kâr): " + " · ".join(f"{s}: 90.g CHF {ft[s]['day_90']:.0f}, 180.g CHF {ft[s]['day_180']:.0f}" for s in ("kotumser", "beklenen", "iyimser")))
    for v in o["ventures"]:
        r, f = v["record"], v["forecast"]
        b, k, i = (f["scenarios"][s] for s in ("beklenen", "kotumser", "iyimser"))
        print(f"\n{r['venture_id']} v{r['version']} · {r['name']} · {v['stage_tr']} · {'kabul edildi' if v['accepted_by_user'] else 'öneri'} · köken {r['origin']}")
        print(f"   {r['summary']}")
        print(f"   ilk satış (gün): {i['first_sale_day']}–{k['first_sale_day']} (beklenen {b['first_sale_day']}) · aylık kâr TAHMİNİ 90.g: {k['day_90_monthly_profit_chf']:.0f} / {b['day_90_monthly_profit_chf']:.0f} / {i['day_90_monthly_profit_chf']:.0f}"
              f" · 180.g: {k['day_180_monthly_profit_chf']:.0f} / {b['day_180_monthly_profit_chf']:.0f} / {i['day_180_monthly_profit_chf']:.0f} (kötümser / beklenen / iyimser)")
        print(f"   güven: {f['confidence']} — {f['confidence_reason']} · harcanan CHF {v['realized']['spent_chf']:.2f}")
        for x in r.get("blockers") or []:
            print(f"   engel: {x}")
        print(f"   sıradaki adım: {r['next_step']}")
    if not o["ventures"]:
        print("\nHenüz girişim kaydı yok. MENTIS'e önerttirmek için: mentis ventures propose")
