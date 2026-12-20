"""3B Universe'ün graf verisi (docs/17). Her düğüm gerçek bir kayda bağlıdır: plan adımı, hedef, arşiv kaynağı, proje klasörü,
profil maddesi, görev, model çağrısı, bütçe. Kayıt yoksa düğüm yoktur; süs düğümü üretilmez.

Yalnızca yerel ekrana (127.0.0.1) hizmet eder. Profil maddelerinin metni kullanıcının kendi ekranında gösterilir;
arşiv içeriği, sır ve dosya içeriği buraya girmez.
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

from apps.ilerleme import durum

HOME = Path.home() / "Library" / "Application Support" / "MENTIS"
AREAS = {"CORE": "CORE — kişisel hedef ve projeler", "VENTURES": "VENTURES — doğrulanmış kâr", "EVOLUTION": "EVOLUTION — ölçülmüş iyileşme",
         "GUARDIAN": "Guardian — yetki ve kanıt"}
FIELD_TR = {"hedef": "Hedefler", "yetenek": "Yetenekler", "proje": "Projeler", "varlik": "Varlıklar", "deneyim": "Deneyim", "tercih": "Tercihler", "kisit": "Kısıtlar"}


def _area_of(text: str) -> str:
    t = text.upper()
    for key in ("VENTURES", "EVOLUTION", "CORE"):
        if key in t:
            return key
    return "GUARDIAN"


def build(home: Path = HOME, state: dict | None = None) -> dict:
    nodes: dict[str, dict] = {}
    edges: list[dict] = []

    def node(nid, kind, label, **kw):
        nodes[nid] = {"id": nid, "kind": kind, "label": label, **kw}

    def edge(a, b, kind="link"):
        if a in nodes and b in nodes:
            edges.append({"s": a, "t": b, "kind": kind})

    state = state or durum.load()
    node("mentis", "core", "MENTIS", detail=state.get("mission", ""), size=5)
    for k, v in AREAS.items():
        node(f"area:{k}", "area", k, detail=v, size=3.2)
        edge("mentis", f"area:{k}")
    t = state.get("targets", {})
    for key, lab in (("profit_day90_chf", "90. gün hedefi"), ("profit_day180_chf", "180. gün hedefi")):
        if key in t:
            node(f"target:{key}", "target", f"{lab}: CHF {t[key]:,}".replace(",", "'"), detail=f"Doğrulanmış aylık faaliyet kârı şu an: CHF {t.get('verified_profit_chf', 0)}", size=2.2, status="planned")
            edge("area:VENTURES", f"target:{key}")
    for ph in state.get("phases", []):
        for st in ph["steps"]:
            nid = f"step:{st['id']}"
            node(nid, "step", f"{st['id']} · {st['title']}", status=st["status"], size=1.6 if st["status"] != "active" else 2.4,
                 detail=f"Amaç: {st['purpose']}\nHedefe etkisi: {st['impact']}\nKontrol: {st['verify']}" + (f"\nAçık kalan: {st['note']}" if st.get("note") else ""))
            edge(f"area:{_area_of(st.get('area', ''))}", nid)
    # İstasyonlar: evrende iki sabit durak. Ayrıntıları yan bölmede açılır (apps/ilerleme/stations.py).
    node("station:kazanc", "station", "KAZANÇ İSTASYONU", size=3.6, detail="Girişimler, varsayımlardan hesaplanan tahminler, gerçekleşen gelir ve harcama. Tahmin gerçekleşmiş gelir değildir.")
    node("station:gelisim", "station", "GELİŞİM İSTASYONU", size=3.6, detail="MENTIS'in kendini geliştirmesi: fazlar, yetenek kanıtları, bilgi tabanları, ritimler, ölçümler.")
    edge("mentis", "station:kazanc")
    edge("mentis", "station:gelisim")
    edge("station:kazanc", "area:VENTURES")
    edge("station:gelisim", "area:EVOLUTION")
    db = home / "control.db"
    out_meta = {"install": db.exists(), "profile_items": 0}
    try:
        from domains.ventures import marketing
        kb = marketing.load()
        node("kb:pazarlama", "knowledge", f"Bilgi: Pazarlama ({len(kb['principles'])} ilke)", size=2.0, status="done", detail=f"Pazarlama bilgi tabanı v{kb['version']} · {kb['updated']}\n{kb['note']}")
        edge("station:gelisim", "kb:pazarlama")
    except Exception as e:  # bilgi tabanı okunamazsa ekran yine açılır; neden görünür kalır
        out_meta["knowledge_error"] = f"{type(e).__name__}: {e}"
    if db.exists():
        conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            _install(conn, home, node, edge, nodes, out_meta)
            _stations(conn, node, edge)
        finally:
            conn.close()
    counts: dict[str, int] = {}
    for n in nodes.values():
        counts[n["kind"]] = counts.get(n["kind"], 0) + 1
    return {"nodes": list(nodes.values()), "edges": edges, "counts": counts, "meta": out_meta, "generated_at": durum.now_iso()}


def _stations(conn, node, edge) -> None:
    """Girişimler ve ritimler: yalnızca kayıtlardan. Girişim düğümünün boyutu beklenen 180. gün TAHMİNİNE göredir; etiket bunu açıkça söyler."""
    def has(table):
        return conn.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone() is not None
    if has("ventures"):
        from domains.ventures import portfolio
        for r in conn.execute("SELECT record_json, stage, accepted_by_user FROM ventures").fetchall():
            rec = json.loads(r["record_json"])
            if r["stage"] == "IC_HAT":                              # iç hat (MBS-015): gelir girişimi değil, tahmin düğümü yok
                continue
            f = portfolio.forecast(rec)
            exp = f["scenarios"]["beklenen"]["day_180_monthly_profit_chf"]
            nid = f"venture:{rec['venture_id']}"
            node(nid, "venture", rec["name"][:44], size=1.6 + min(2.4, max(0.0, exp) ** 0.5 / 28), status="closed" if r["stage"] == "DURDURULDU" else "next" if r["accepted_by_user"] else None,
                 detail=f"{portfolio.STAGE_TR[r['stage']]} · {'kabul edildi' if r['accepted_by_user'] else 'öneri'}\n{rec['summary']}\n\nTAHMİN (gerçekleşmiş gelir değildir) — 180. gün aylık kâr: "
                        f"{f['scenarios']['kotumser']['day_180_monthly_profit_chf']:.0f} / {exp:.0f} / {f['scenarios']['iyimser']['day_180_monthly_profit_chf']:.0f} CHF (kötümser / beklenen / iyimser)\n"
                        f"Güven: {f['confidence']} — {f['confidence_reason']}\nSıradaki adım: {rec['next_step']}")
            edge("station:kazanc", nid)
    if has("rhythms"):
        for r in conn.execute("SELECT rhythm_id, record_json, enabled FROM rhythms").fetchall():
            rec = json.loads(r["record_json"])
            last = conn.execute("SELECT period_key, status FROM rhythm_runs WHERE rhythm_id=? ORDER BY created_ms DESC LIMIT 1", (r["rhythm_id"],)).fetchone()
            nid = f"rhythm:{r['rhythm_id']}"
            node(nid, "rhythm", r["rhythm_id"].replace("RTM-", "Ritim: "), size=1.5, status=("bad" if last and last["status"] == "FAILED" else "done" if last else "planned") if r["enabled"] else "closed",
                 detail=f"{rec['purpose']}\nSıklık: {rec['cadence']['every']} · koşu başına en çok CHF {rec['max_cost_rappen_per_run'] / 100:.2f}\nSon koşu: " + (f"{last['period_key']} · {last['status']}" if last else "henüz yok"))
            edge("station:gelisim", nid)


def _install(conn, home, node, edge, nodes, meta) -> None:
    def has(table):
        return conn.execute("SELECT 1 FROM sqlite_master WHERE name=?", (table,)).fetchone() is not None

    projects: dict[str, str] = {}
    if has("archive_sources"):
        cols = {r[1] for r in conn.execute("PRAGMA table_info(archive_sources)")}
        for s in conn.execute("SELECT * FROM archive_sources").fetchall():
            r = conn.execute("SELECT COUNT(*) n, SUM(sha256 IS NOT NULL) stored, SUM(skip_reason='not_local') cloud FROM archive_files WHERE source_id=?", (s["source_id"],)).fetchone()
            tier = s["egress_tier"] if "egress_tier" in cols else "LOCAL_ONLY"
            nid = f"src:{s['source_id']}"
            node(nid, "source", s["source_id"], status="open" if tier == "EXCERPTABLE" else "closed", size=1.2 + min(3.0, (r["n"] or 0) ** 0.5 / 180),
                 detail=f"Arşiv kaynağı · {r['n'] or 0} dosya, {r['stored'] or 0} içerik alındı, {r['cloud'] or 0} yalnızca bulutta\n"
                        f"Kademe: {'alıntısı modele gidebilir' if tier == 'EXCERPTABLE' else 'yalnızca yerel'}")
            edge("area:CORE", nid)
            px = json.loads(s["excerpt_prefixes_json"]) if "excerpt_prefixes_json" in cols else []
            if tier == "EXCERPTABLE":
                q = "SELECT substr(rel_path,1,instr(rel_path||'/','/')-1) top, COUNT(*) n FROM archive_files WHERE source_id=? AND sha256 IS NOT NULL GROUP BY top HAVING n>=5 ORDER BY n DESC LIMIT 30"
                for p in conn.execute(q, (s["source_id"],)).fetchall():
                    name = p["top"].strip()
                    if not name or name.startswith(".") or (px and p["top"] not in px):
                        continue
                    pid = f"proj:{s['source_id']}:{name}"
                    node(pid, "project", name, size=1.1 + min(2.2, p["n"] ** 0.5 / 60), detail=f"Proje klasörü · {p['n']} dosya arşivde · kaynak: {s['source_id']}")
                    edge(nid, pid)
                    projects[name.lower()] = pid
                    sub_q = ("SELECT substr(r, 1, instr(r||'/','/')-1) sub, COUNT(*) n FROM (SELECT substr(rel_path, ?) r FROM archive_files "
                             "WHERE source_id=? AND sha256 IS NOT NULL AND rel_path LIKE ? ESCAPE '\\') WHERE instr(r,'/')>0 GROUP BY sub HAVING n>=8 ORDER BY n DESC LIMIT 9")
                    like = p["top"].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "/%"
                    for sp in conn.execute(sub_q, (len(p["top"]) + 2, s["source_id"], like)).fetchall():
                        sname = sp["sub"].strip()
                        if not sname or sname.startswith((".", "_")) or sname in ("node_modules", "dist", "build", "venv", "__pycache__"):
                            continue
                        sid = f"sub:{s['source_id']}:{name}/{sname}"
                        node(sid, "folder", sname, size=.75 + min(1.2, sp["n"] ** 0.5 / 70), detail=f"Alt klasör · {sp['n']} dosya arşivde · proje: {name}")
                        edge(pid, sid)
    if has("memory_records"):
        try:
            from apps.cli.main import App
            from kernel import content
            app = App(home)
            rows = conn.execute("SELECT subject_key, text_item_id FROM memory_records WHERE subject_key LIKE 'profil:%' ORDER BY subject_key").fetchall()
            for r in rows:
                field = r["subject_key"].split(":")[1]
                fid = f"field:{field}"
                if fid not in nodes:
                    node(fid, "field", FIELD_TR.get(field, field), size=2.2, detail="Kendi belgelerinden çıkarılmış, kaynak gösteren maddeler (çıkarım; doğrulanmış olgu değil)")
                    edge("area:CORE", fid)
                text = re.sub(r"\s*\(kanıt:.*$", "", content.read_internal(app.conn, app.keys, r["text_item_id"]))
                nid = f"prof:{r['subject_key']}"
                node(nid, "profile", text[:60] + ("…" if len(text) > 60 else ""), size=0.9, detail=text + "\n\nTür: model çıkarımı, kaynak gösteriyor")
                edge(fid, nid)
                low = text.lower()
                for name, pid in projects.items():
                    if len(name) >= 4 and re.search(r"(?<!\w)" + re.escape(name.split("-")[0]) + r"(?!\w)", low):
                        edge(nid, pid, "mention")
                meta["profile_items"] += 1
            ST = {"teklif": "Teklif önerileri", "segment": "Müşteri segmentleri", "deney": "Deney önerileri", "risk": "Riskler", "sonraki_adim": "Sonraki adımlar"}
            srows = conn.execute("SELECT subject_key, text_item_id FROM memory_records WHERE subject_key LIKE 'strateji:%' ORDER BY rowid").fetchall()
            if srows:
                node("strategy", "field", "Strateji", size=2.6, detail="Sistemin kendi ürettiği, kanıt gösteren öneriler (model çıkarımı; karar değil)")
                edge("area:VENTURES", "strategy")
            for r in srows:
                field = r["subject_key"].split(":")[1]
                fid = f"sfield:{field}"
                if fid not in nodes:
                    node(fid, "field", ST.get(field, field), size=1.9, detail="Strateji önerileri")
                    edge("strategy", fid)
                text = re.sub(r"\s*\(kanıt:.*$", "", content.read_internal(app.conn, app.keys, r["text_item_id"]))
                nid = f"strat:{r['subject_key']}"
                node(nid, "strategy", text[:56] + ("…" if len(text) > 56 else ""), size=1.1, status="waiting_user" if field == "sonraki_adim" and text.startswith("Kişi") else None,
                     detail=text + "\n\nTür: sistemin önerisi; kanıt gösteriyor, karar değil")
                edge(fid, nid)
        except Exception as e:                               # anahtar erişilemiyorsa profil düğümleri çizilmez; neden görünür
            meta["profile_error"] = str(e)[:200]
    if has("tasks"):
        for tk in conn.execute("SELECT task_id, state, record_json FROM tasks ORDER BY created_ms DESC LIMIT 60").fetchall():
            rec = json.loads(tk["record_json"])
            nid = f"task:{tk['task_id']}"
            st = {"COMPLETED": "done", "FAILED": "bad", "CANCELLED": "bad"}.get(tk["state"], "active")
            node(nid, "task", tk["task_id"], status=st, size=1.2, detail=f"Görev · {tk['state']}\n{rec.get('objective', '')}")
            edge(f"area:{rec.get('owner_domain', 'CORE') if rec.get('owner_domain') in AREAS else 'CORE'}", nid)
    if has("model_calls"):
        for mc in conn.execute("SELECT call_id, task_id, state, model, data_class, actual_cost_rappen, input_tokens, output_tokens FROM model_calls ORDER BY created_ms DESC LIMIT 60").fetchall():
            nid = f"call:{mc['call_id']}"
            node(nid, "model_call", (mc["model"] or "model") + " · " + mc["state"], status="done" if mc["state"] == "SUCCEEDED" else "bad", size=0.9,
                 detail=f"Model çağrısı · {mc['state']} · veri sınıfı {mc['data_class']}\n{mc['input_tokens'] or 0} giriş / {mc['output_tokens'] or 0} çıkış belirteci · "
                        f"maliyet CHF {(mc['actual_cost_rappen'] or 0) / 100:.2f}")
            edge(f"task:{mc['task_id']}", nid)
    if has("opportunities") and has("signal_facts"):
        SK = {"ai_ml": "Yapay zekâ / ML", "javascript": "JavaScript / web", "backend": "Arka uç", "devops": "DevOps / bulut", "marketing": "Pazarlama",
              "data": "Veri", "automation": "Otomasyon", "python": "Python", "mobile": "Mobil", "design": "Tasarım", "ecommerce": "E-ticaret"}
        rows = conn.execute("SELECT o.opp_id, o.record_json, f.facts_json FROM opportunities o LEFT JOIN signal_facts f USING (opp_id) ORDER BY o.created_ms DESC LIMIT 150").fetchall()
        if rows:
            node("demand", "field", "Talep sinyalleri", size=2.4, detail=f"Gerçek kaynaklardan okunmuş {len(rows)} fırsat adayı. Hepsi varsayım (HYPOTHESIS): ilan, kanıtlanmış talep değildir.")
            edge("area:VENTURES", "demand")
        for r in rows:
            rec, facts = json.loads(r["record_json"]), json.loads(r["facts_json"] or "{}")
            nid = f"opp:{r['opp_id']}"
            title = rec.get("problem_hypothesis", "")
            node(nid, "opportunity", title[:48] + ("…" if len(title) > 48 else ""), size=1.0, status="next" if rec.get("demand_status") != "HYPOTHESIS" else None,
                 detail=f"Fırsat adayı · {rec.get('demand_status')} · {rec.get('status')}\n{title}\n\nUzaktan: {'evet' if facts.get('remote') else 'belirtilmemiş'} · "
                        f"Bütçe: {facts.get('budget_mentioned') or 'anılmamış'} · Tür: {', '.join(facts.get('terms', [])) or '—'}")
            edge("demand", nid)
            for sk in facts.get("skills", []):
                sid = f"skill:{sk}"
                if sid not in nodes:
                    node(sid, "skill", SK.get(sk, sk), size=1.6, detail="İlanlarda geçen beceri alanı (anahtar sözcük eşleşmesi; kabaca bir gösterge)")
                edge(nid, sid, "mention")
    if has("model_calls"):
        spent = conn.execute("SELECT COALESCE(SUM(actual_cost_rappen),0) FROM model_calls").fetchone()[0]
        node("budget", "budget", f"Bütçe: CHF {spent / 100:.2f} / 300", size=2.0, detail="Aylık toplam harcama tavanı CHF 300 (her şey dahil). Gösterilen: model çağrılarının kayıtlı maliyeti.")
        edge("area:GUARDIAN", "budget")
