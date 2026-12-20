"""Ritimler (ADR-074, docs/13 proaktif CORE, I-19): sistemin komut beklemeden, zamanı gelince kendi başlattığı işler.

Sınırlar:
- Ritmi sistem icat etmez: her ritim kullanıcının imzalı kontrol değişikliğiyle kaydedilir, kayıtlı ve etkin bir hedefe bağlıdır,
  amacını ve koşu başına maliyet tavanını taşır (I-19: gerekçesiz sürekli kayıt/maliyet yok).
- Ritim yetki vermez: ürettiği görev olağan yoldan geçer (hedef kuralı, izin, bütçe, geçitler). İzni olmayan görev yine reddedilir.
- Aynı dönem iki kez başlamaz (koşu kaydı tekildir). Küresel durdurma varken ritim iş başlatmaz.
- Üreteçler koddaki kapalı listedir; kayıt yalnızca adını seçer. Kayıt, kod çalıştıramaz.
"""
from __future__ import annotations

import copy
import datetime
import json
import re
import sqlite3
from pathlib import Path

from kernel import contracts as C
from kernel.clock import Clock
from kernel.guardian import audit, stop
from kernel.guardian.budget import Budget
from kernel.storage import tx

FIELDS = {"rhythm_id", "version", "goal_id", "domain", "purpose", "cadence", "generator", "after", "max_cost_rappen_per_run", "enabled"}
TERMINAL = ("COMPLETED", "FAILED", "CANCELLED")


class RhythmError(Exception):
    pass


# ---------------------------------------------------------------- üreteçler (kapalı liste)
def _dated(base: dict, task_id: str, objective: str, goal_id: str) -> dict:
    t = copy.deepcopy(base)
    t.update(task_id=task_id, objective=objective, goal_id=goal_id, state="CREATED", state_version=1)
    return t


def gen_kesif_gunluk(rec: dict, day: datetime.date, core) -> list[dict]:
    """Kayıtlı üç kaynaktan günlük okuma. Yalnızca Fetch Gateway; model yok, ileti yok, harcama yok."""
    base = C.load_yaml(C.ROOT / "ops/kesif/task-hn.yaml")
    stamp, g = day.strftime("%Y%m%d"), rec["goal_id"]
    url = "https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search"
    plan = [{"op": "compute", "steps": 1, "step_ms": 10}]
    for i in range(2):                                           # son 4 gün, iki pencere
        a, b = (day - datetime.timedelta(days=2 * i + 2)).isoformat(), (day - datetime.timedelta(days=2 * i)).isoformat()
        plan += [{"op": "fetch", "key": f"p{i}", "source_id": "SRC-UK-CF", "url": f"{url}?stages=tender&limit=40&publishedFrom={a}&publishedTo={b}", "as": f"p{i}"},
                 {"op": "ingest_signals", "from": f"$p{i}", "parser": "ocds_tender", "source_id": "SRC-UK-CF", "as": f"s{i}"},
                 {"op": "compute", "steps": 1, "step_ms": 16000}]
    uk = _dated(base, f"TASK-GUNLUK-UKCF-{stamp}", f"Günlük keşif {day}: resmî alım çağrıları (UK Contracts Finder)", g)
    uk["inputs"] = {"research": {"max_steps": 4, "max_seconds": 300, "budget_chf": 0}, "plan": plan}
    rm = _dated(base, f"TASK-GUNLUK-REMOTIVE-{stamp}", f"Günlük keşif {day}: sözleşmeli uzaktan ilanlar (Remotive)", g)
    rm["inputs"] = {"research": {"max_steps": 2, "max_seconds": 200, "budget_chf": 0}, "plan": [
        {"op": "compute", "steps": 1, "step_ms": 10},
        {"op": "fetch", "key": "s", "source_id": "SRC-REMOTIVE", "url": "https://remotive.com/api/remote-jobs?search=contract&limit=100", "as": "s"},
        {"op": "ingest_signals", "from": "$s", "parser": "remotive_contract", "source_id": "SRC-REMOTIVE", "as": "r"}]}
    hn = _dated(base, f"TASK-GUNLUK-HN-{stamp}", f"Günlük keşif {day}: Hacker News 'Who is hiring?' güncel başlık", g)
    hn["inputs"]["plan"][3]["contains"] = "Who is hiring?"
    return [uk, rm, hn]


def gen_strateji_haftalik(rec: dict, day: datetime.date, core) -> list[dict]:
    """Haftalık strateji: profil, fikirler, talep haritası ve kanıtlardan kaynaklı öneriler (model çağrısı; tavan kayıtta)."""
    base = C.load_yaml(C.ROOT / "ops/profil/task-strateji.yaml")
    y, w, _ = day.isocalendar()
    return [_dated(base, f"TASK-STRATEJI-{y}W{w:02d}", f"Haftalık strateji {y}-W{w:02d}: kanıta dayalı öneriler", rec["goal_id"])]


def run_puanlama(rec: dict, day: datetime.date, core, dep_ids: list[str] | None = None) -> str:
    """Fırsat adaylarını yeniden değerlendirir. Yerel hesap: model yok, ağ yok."""
    from domains.ventures import scoring
    from kernel import content
    items = [{"record_id": r["record_id"], "field": r["subject_key"].split(":")[1], "text": content.read_internal(core.conn, core.keys, r["text_item_id"])}
             for r in core.conn.execute("SELECT record_id, subject_key, text_item_id FROM memory_records WHERE subject_key LIKE 'profil:%'").fetchall()]
    res = scoring.score_all(core.conn, core.clock, items)
    oc = scoring.official_calls_status(core.conn, core.clock.now_ms())
    n = core.conn.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0]
    return f"{n} fırsat adayı değerlendirildi ({json.dumps(res, ensure_ascii=False)[:120]}); resmî çağrı: {oc['open']} açık, {oc['matched']} eşleşen"


def _core_task(task_id: str, objective: str, goal_id: str, plan: list[dict]) -> dict:
    rec = C.load_yaml(C.CONTRACTS / "examples/task.yaml")
    rec.update(task_id=task_id, parent_task_id=None, goal_id=goal_id, project_id="PRJ-DEMO", owner_domain="CORE", objective=objective, inputs={"plan": plan},
               required_capabilities=["sample_steps", "model_call"], requested_effects=["model_call"], external_communication=False, dependencies={"task_ids": [], "mode": "ALL_REQUIRED"},
               success_criteria={"evaluator": "sample_steps_evaluator", "rule": "hesap özeti yeniden hesaplanır"}, evidence_required=["result_artifact"], resource_policy_ref="CORE-DEMO",
               time_limit="bounded", retry_policy="RECONCILE_BEFORE_RETRY", checkpoint_required=True, authority_location="MAC", state="CREATED", state_version=1)
    return rec


def _week(day: datetime.date) -> str:
    y, w, _ = day.isocalendar()
    return f"{y}W{w:02d}"


def gen_oz_degerlendirme(rec: dict, day: datetime.date, core) -> list[dict]:
    """Haftalık öz değerlendirme: sistem misyonuna ve kendi durumuna bakıp gelişim önerileri yazar (bir model çağrısı)."""
    from domains.core import selfreview
    p = rec.get("_period") or _week(day)
    return [_core_task(f"TASK-OZ-{p}", f"Öz değerlendirme {p}: MENTIS kendi gelişim önerilerini üretir", rec["goal_id"], selfreview.task_plan())]


PROPOSAL_PAUSE_KEY = "ventures_proposals_paused"


def proposals_paused(conn, now_ms: int) -> dict | None:
    """Kullanıcının yeni girişim önerisi duraklatması (14.11.2026): yalnız ÖNERİ üretimini durdurur; keşif, kanıt toplama ve araştırma sürer."""
    r = conn.execute("SELECT value FROM meta WHERE key=?", (PROPOSAL_PAUSE_KEY,)).fetchone()
    try:
        v = json.loads(r["value"]) if r else None
    except (ValueError, TypeError):
        return None
    return v if v and int(v.get("until_ms", 0)) > now_ms else None


def gen_girisim_haftalik(rec: dict, day: datetime.date, core) -> list[dict]:
    """Haftalık girişim gözden geçirmesi: kanıta dayalı para kazanma yolları ve varsayımları (bir model çağrısı)."""
    from domains.ventures import portfolio
    if proposals_paused(core.conn, core.clock.now_ms()):
        return []
    p = rec.get("_period") or _week(day)
    return [_core_task(f"TASK-GIRISIM-{p}", f"Girişim önerileri {p}: kanıta dayalı para kazanma yolları", rec["goal_id"], portfolio.task_plan(conn=core.conn))]


def _apify_pages(core, task_id: str) -> list[str]:
    """Görevin Apify eylemlerinin topladığı sayfa metinleri (güvenilmeyen veri; yalnız alıntı karşılaştırması için okunur). Yalnız <home>/apify/veri altından."""
    root = (Path(core.home) / "apify" / "veri").resolve() if getattr(core, "home", None) else None
    out = []
    for r in core.conn.execute("SELECT result_json FROM actions WHERE task_id=? AND tool='apify.run_actor' AND outcome='SUCCEEDED'", (task_id,)).fetchall():
        try:
            f = Path(json.loads(r["result_json"] or "{}").get("path") or "").resolve()
            if root is None or f.parent != root:
                continue
            for it in json.loads(f.read_text())[:5]:
                if isinstance(it, dict):
                    out.append(str(it.get("markdown") or it.get("text") or "")[:400_000])
        except (OSError, ValueError):
            continue
    return out


def _api_pages(core, task_id: str) -> list[str]:
    """Görevin salt-okuma kamu API sorgularının yanıtları (güvenilmeyen veri; yalnız alıntı karşılaştırması için). Yalnız <home>/api/veri altından."""
    root = (Path(core.home) / "api" / "veri").resolve() if getattr(core, "home", None) else None
    out = []
    for r in core.conn.execute("SELECT result_json FROM actions WHERE task_id=? AND tool='api.read_query' AND outcome='SUCCEEDED'", (task_id,)).fetchall():
        try:
            f = Path(json.loads(r["result_json"] or "{}").get("path") or "").resolve()
            if root is None or f.parent != root:
                continue
            out.append(f.read_text()[:400_000])
        except (OSError, ValueError):
            continue
    return out


READ_TOOL_DIRS = {"apify.run_actor": "apify", "api.read_query": "api"}
REUSE_MAX_MS = 7 * 86_400_000          # önceki denemenin sonucu en çok bu kadar eskiyse yeniden kullanılır


def _claim_outputs(core, task_id: str, selections: list[dict]) -> dict[str, list[dict]]:
    """İddia → YALNIZ o iddia için seçilen aracın çıktıları (fix 1/7): [{"item", "text", "ref"}]. Bağ, seçimin plan anahtarıdır (fetch_log /
    actions logical_key). Metin aracın kendi sonuç dizininden ya da Fetch öğesinden okunur. Başarılı eylemin içe alınmış öğesi (.oge) yoksa
    bu SESSİZCE düşmez: denetim kaydı yazılır; alıntı yine denetlenir ama hafıza kaydı kaynak gösteremeyeceği için yazılmaz."""
    from kernel import content
    from kernel.guardian import audit
    out: dict[str, list[dict]] = {}
    home = Path(core.home) if getattr(core, "home", None) else None
    for s in selections:
        key, cid = s.get("key"), s.get("claim_id")
        if not key or not cid:
            continue
        src_tid = s.get("onceki_gorev") or task_id                      # yeniden kullanılan sonuç: önceki görevin aynı anahtarlı eylemi (fix 6)
        got = out.setdefault(cid, [])
        if s.get("tur") == "fetch":
            for r in core.conn.execute("SELECT item_id, source_id, host, path FROM fetch_log WHERE task_id=? AND logical_key=? AND state='DONE' AND item_id IS NOT NULL",
                                       (src_tid, key)).fetchall():
                try:
                    got.append({"item": r["item_id"], "text": content.read_internal(core.conn, core.keys, r["item_id"])[:400_000], "ref": f"{r['source_id']}:{r['host']}{r['path']}"})
                except Exception:  # noqa: BLE001, S112 — okunamayan öğe kanıt olamaz
                    continue
            continue
        for r in core.conn.execute("SELECT action_id, tool, result_json FROM actions WHERE logical_key=? AND task_id=? AND outcome='SUCCEEDED'",
                                   (f"{src_tid}:{key}", src_tid)).fetchall():
            if r["tool"] not in READ_TOOL_DIRS or home is None or r["tool"] != s.get("tool"):
                continue
            root = (home / READ_TOOL_DIRS[r["tool"]] / "veri").resolve()
            try:
                f = Path(json.loads(r["result_json"] or "{}").get("path") or "").resolve()
                text = f.read_text()[:400_000] if f.parent == root else ""
            except (OSError, ValueError):
                text = ""
            if r["tool"] == "apify.run_actor" and text:
                try:
                    text = "\n".join(str(it.get("markdown") or it.get("text") or "") for it in json.loads(text)[:5] if isinstance(it, dict))
                except ValueError:
                    text = ""
            side = root / f"{r['action_id']}.oge"
            item = side.read_text().strip() if side.exists() else None
            if item is None:
                audit.append(core.conn, core.clock, actor="system:otonomi_isle", kind="tool.result_unlinked", subject=r["action_id"], decision="RECORDED",
                             reason=f"{cid}: başarılı {r['tool']} eyleminin içe alınmış öğesi yok; hafıza kaydı kaynak gösteremez", detail={"task_id": task_id, "key": key})
            got.append({"item": item, "text": text, "ref": f"{r['tool']}:{s.get('target')}"})
    return out


def _reuse_prior_actions(core, wid: str, plan: list[dict], prior_tasks: list[str]) -> list[dict]:
    """fix 6: başarısız denemeden sonra aynı iddia için önceki görevde BAŞARIYLA biten okuma eylemi (aynı plan anahtarı, aynı araç) ve içe alınmış
    öğesi varsa eylem yeniden çalıştırılmaz (ücretli Apify çalıştırması iki kez ödenmez); model adımı önceki öğeyi kullanır. Seçim kaydına
    önceki görev yazılır: doğrulama ve hafıza kaynağı o görevin çıktısıdır. Denetim kaydı yazılır."""
    from domains.core import autonomy
    from kernel.guardian import audit
    home = Path(core.home) if getattr(core, "home", None) else None
    if home is None:
        return plan
    reuse, keep = {}, []
    for o in plan:
        if o.get("op") == "action" and o.get("tool") in READ_TOOL_DIRS:
            want = C.payload_hash(dict(o.get("payload") or {}, target=o["target"]))   # aynı hedef + aynı gövde; en çok REUSE_MAX_MS yaşında
            for prev in reversed(prior_tasks):
                r = core.conn.execute("SELECT action_id, record_json FROM actions WHERE logical_key=? AND task_id=? AND tool=? AND target_ref=? AND outcome='SUCCEEDED' "
                                      "AND created_ms>=? ORDER BY attempt DESC LIMIT 1",
                                      (f"{prev}:{o['key']}", prev, o["tool"], o["target"], core.clock.now_ms() - REUSE_MAX_MS)).fetchone()
                if r and json.loads(r["record_json"]).get("operation", {}).get("canonical_payload_hash") != want:
                    r = None
                side = home / READ_TOOL_DIRS[o["tool"]] / "veri" / f"{r['action_id']}.oge" if r else None
                if side is not None and side.exists():
                    reuse[o["key"]] = (prev, r["action_id"], side.read_text().strip(), o["as"])
                    break
            if o["key"] in reuse:
                continue
        keep.append(o)
    if not reuse:
        return plan
    by_as = {v[3]: v[2] for v in reuse.values()}
    keep = [dict(o, items=[by_as.get(i[1:], i) if i.startswith("$") else i for i in o.get("items", [])]) if o.get("op") == "model" else o for o in keep]
    sel = next((x for x in autonomy.work_items(core.conn) if x["id"] == wid), {}).get("secimler") or []
    autonomy._mark(core.conn, wid, secimler=[dict(s, onceki_gorev=reuse[s["key"]][0]) if s.get("key") in reuse else s for s in sel])
    for k, (prev, aid, _, _) in reuse.items():
        audit.append(core.conn, core.clock, actor="system:otonomi_ticari", kind="tool.result_reused", subject=aid, decision="RECORDED",
                     reason=f"{k}: önceki denemenin ({prev}) başarılı sonucu yeniden kullanıldı; eylem tekrarlanmadı", detail={"work_item": wid})
    return keep


def _rememberer(core, task_id: str, actor: str, outputs: dict[str, list[dict]]):
    """Doğrulanmış araç sonucunu kaynaklı hafızaya yazan geri çağrı (B5): kaynak = BU iddianın kendi aracının, alıntıyı içeren çıktı öğesi."""
    from domains.ventures import evidence
    from kernel import content
    from kernel.memory import Memory
    mem = Memory(core.conn, core.clock, core.keys, core.home)

    def remember(claim: dict, selections: list[dict]) -> str | None:
        q = evidence._norm(claim.get("alinti") or "")
        hit = next((o for o in outputs.get(claim["id"]) or [] if o["item"] and q and q in evidence._norm(o["text"])), None)
        if hit is None:
            return None
        m = content.meta(core.conn, hit["item"])
        arac = next((s["arac"] for s in selections if s.get("claim_id") == claim["id"]), "?")
        text = (f"{str(claim.get('iddia') or '')[:200]} — birebir alıntı: \"{str(claim.get('alinti') or '')[:300]}\" (kaynak: {m.get('source_ref') or hit['ref']}; "
                f"iddia bağlantısı: {claim.get('kaynak') or '-'}; araç: {arac}; doğrulayan: kod, görev {task_id})")
        r = mem.remember(domain=m["domain"], project_id=m["project_id"], data_class="PUBLIC", claim_type="SOURCE_CLAIM", kind="FACT",
                         subject_key=f"ticari_iddia:{claim['id']}", text=text, source_item_id=hit["item"], actor=actor, task_id=task_id)
        return r["record_id"]
    return remember


def _known_problems(core, days: int = 7) -> list[str]:
    """Son günlerin kâşif kartlarının problem başlıkları (en yeni önce). Okunamazsa boş liste (kâşif yine çalışır)."""
    from domains.ventures import portfolio as _pf
    out = []
    try:
        for r in core.conn.execute("SELECT task_id FROM tasks WHERE task_id LIKE 'TASK-KASIF-%' AND state='COMPLETED' ORDER BY created_ms DESC LIMIT ?", (days,)).fetchall():
            out += [c.get("problem") or "" for c in _pf.parse_problems(_last_output(core, r["task_id"]))]
    except Exception:  # noqa: BLE001
        return []
    return [t for t in out if t][: _pf.KNOWN_MAX]


def _fetch_pages(core, task_id: str) -> list[str]:
    """Görevin Fetch Gateway okumaları (imzalı ücretsiz kaynak; güvenilmeyen veri). Yalnız alıntı karşılaştırması için."""
    from kernel import content
    out = []
    for r in core.conn.execute("SELECT item_id FROM fetch_log WHERE task_id=? AND item_id IS NOT NULL", (task_id,)).fetchall():
        try:
            out.append(content.read_internal(core.conn, core.keys, r["item_id"])[:400_000])
        except Exception:  # noqa: BLE001, S112 — okunamayan sayfa karşılaştırmaya girmez; alıntı o sayfada doğrulanamaz
            continue
    return out


def _last_output(core, task_id: str) -> str:
    from kernel import content
    r = core.conn.execute("SELECT output_item_id FROM model_calls WHERE task_id=? AND state='SUCCEEDED' ORDER BY created_ms DESC LIMIT 1", (task_id,)).fetchone()
    return content.read_internal(core.conn, core.keys, r["output_item_id"]) if r else ""


def _all_outputs(core, task_id: str) -> list[str]:
    """Görevin bütün başarılı model çıktıları, en yeni önce (çok rollü görevler için)."""
    from kernel import content
    return [content.read_internal(core.conn, core.keys, r["output_item_id"]) for r in core.conn.execute(
        "SELECT output_item_id FROM model_calls WHERE task_id=? AND state='SUCCEEDED' AND output_item_id IS NOT NULL ORDER BY created_ms DESC", (task_id,)).fetchall()]


def run_oz_isle(rec: dict, day: datetime.date, core, dep_ids: list[str]) -> str:
    """Öz değerlendirme çıktısını denetleyip gelişim önerisi olarak kaydeder; sistemin kendine sorduğu öğrenme sorularını müfredata ekler.
    Geçersiz ya da sınır gevşeten öneri atılır."""
    from domains.core import selfreview
    from domains.ventures import research
    saved, dropped, learned, asked, extra = 0, 0, 0, 0, ""
    for tid in dep_ids:
        text = _last_output(core, tid)
        good, bad = selfreview.parse(text)
        n_new = selfreview.store(core.conn, core.clock, good, task_id=tid, actor=f"rhythm:{rec['rhythm_id']}")
        saved += n_new
        dropped += len(bad)
        fresh = sum(1 for g in good if not core.conn.execute("SELECT 1 FROM improvements WHERE improvement_id=?", (g["improvement_id"],)).fetchone())
        if fresh:                                                 # sessiz atlama görünür olsun (MBS-003A)
            extra += f"; kuyruk dolu ({selfreview.open_count(core.conn)}/{selfreview.MAX_OPEN}): {fresh} geçerli öneri kaydedilmedi"
        if bad:
            extra += "; atılma nedenleri: " + " | ".join(b[:120] for b in bad[:3])
        learned += research.add_items(core.conn, core.clock, selfreview.parse_learning(text), origin="SYSTEM", actor=f"rhythm:{rec['rhythm_id']}")[0]
        asked += selfreview.store_help(core.conn, core.clock, text, task_id=tid)
        from domains.core import focus
        fr = focus.store_from_review(core.conn, core.clock, text, task_id=tid)
        extra += ("; odak kaydı yazıldı" if fr["focus"] else "; ODAK YAZILMADI (çıktıda geçerli odak yok)") + (f"; {fr['decisions']} karar kaydedildi" if fr["decisions"] else "") + (f"; {fr['closed']} karar sonuçlandı" if fr["closed"] else "")
    return f"{saved} yeni gelişim önerisi kaydedildi, {dropped} atıldı; {learned} öğrenme sorusu müfredata eklendi; akıl hocasına {asked} soru bırakıldı" + extra


def run_girisim_isle(rec: dict, day: datetime.date, core, dep_ids: list[str]) -> str:
    """Girişim önerisi çıktısını denetleyip portföye öneri olarak kaydeder."""
    from domains.ventures import portfolio, research
    saved, dropped, asked, used, carded, gated = 0, 0, 0, 0, 0, 0
    for tid in dep_ids:
        outs = _all_outputs(core, tid)                            # en yeni önce: analist (kartlar), eleştirmen (girişimler), kurucu
        text = next((o for o in outs if '"girisimler"' in o), outs[0] if outs else "")
        cards = next((portfolio.parse_cards(o) for o in outs if '"kartlar"' in o), {})
        good, bad = portfolio.parse(text)
        n, bad2 = portfolio.store_proposals(core.conn, core.clock, good, task_id=tid, actor=f"rhythm:{rec['rhythm_id']}")
        saved, dropped = saved + n, dropped + len(bad) + len(bad2)
        asked += research.add_items(core.conn, core.clock, portfolio.parse_questions(text), origin="SYSTEM", actor=f"rhythm:{rec['rhythm_id']}")[0]
        from domains.core import playbooks
        used += playbooks.record_use(core.conn, core.clock, tid, text)
        carded += portfolio.store_cards(core.conn, core.clock, cards, task_id=tid)
        gated += portfolio.apply_gate(core.conn, core.clock, actor=f"rhythm:{rec['rhythm_id']}")
    return f"{saved} girişim önerisi kaydedildi, {dropped} atıldı; {asked} pazar sorusu müfredata eklendi; çıktıda {used} öğrenilmiş ilke/yöntem kimliğiyle kullanıldı; {carded} fırsat kartı yazıldı" + (f"; {gated} girişim kritik kanıt eksiği yüzünden fikir aşamasına alındı" if gated else "")


def _research_calls_left(core) -> int | None:
    """Araştırma sağlayıcısının bugün kalan çağrısı: izin sınırı − son 24 saatteki kullanım − sırada bekleyen araştırma görevleri. Sınır bulunamazsa None
    (karar Guardian'ındır). Amaç: sınır dolunca görev üretip boşa düşürmemek — düşen öğrenme sorusu yeniden sorulmuyor (ADR-092)."""
    from kernel.guardian import registry
    use, best = registry.permission_usage(core.conn, core.clock.now_ms()), None
    for p in registry.active_permissions(core.conn):
        lim = (p.get("limits") or {}).get("calls_per_day")
        if (p.get("resource") or {}).get("provider") == "claude_code_research" and lim is not None:
            best = max(best or 0, lim - use.get(p["permission_id"], {}).get("calls_today", 0))
    if best is None:
        return None
    return max(0, best - _claude_backlog(core))


CLAUDE_BACKLOG_MAX = 8


def _claude_backlog(core) -> int:
    """Claude'a gidecek ve henüz bitmemiş görev sayısı (bütün türler: notlar, beceri, rapor sonrası dahil)."""
    from kernel.gateways import model as _m
    return sum(1 for r in core.conn.execute(f"SELECT record_json FROM tasks WHERE state NOT IN {TERMINAL}").fetchall()
               if _m.claude_bound((json.loads(r["record_json"]).get("inputs") or {}).get("plan")))


REUSE_KEY = "learning_reused"            # ADR-146: son 14 günde aynı soruya verilmiş yanıt varsa öğrenme görevi açılmaz (kayıt: soru → önceki görev)


def _reused(core, it: dict) -> bool:
    """Aynı soru son 14 günde yanıtlandıysa True (model çağrısı yapılmaz; yeniden kullanım bir kez denetim kaydına yazılır)."""
    from domains.core import router
    prior = router.prior_answer(core.conn, it.get("question") or "", core.clock.now_ms())
    if not prior:
        return False
    r = core.conn.execute("SELECT value FROM meta WHERE key=?", (REUSE_KEY,)).fetchone()
    try:
        seen = json.loads(r["value"]) if r else {}
    except (ValueError, TypeError):
        seen = {}
    if seen.get(it["id"]) != prior["task_id"]:
        seen[it["id"]] = prior["task_id"]
        core.conn.execute("INSERT INTO meta (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (REUSE_KEY, json.dumps(seen, ensure_ascii=False)))
        router.note_reuse(core.conn, core.clock, it["id"], prior, actor="rhythm:RTM-OGRENME")
    return True


def _research_task(tid: str, objective: str, goal_id: str, plan: list[dict]) -> dict:
    from domains.ventures import research
    t = _core_task(tid, objective[:300], goal_id, plan)
    t.update(owner_domain="VENTURES", project_id=research.PROJECT, resource_policy_ref="VENTURES-ARASTIRMA")
    return t


def _verify_task(core, vid: str, src: str, goal_id: str, text: str) -> dict | None:
    """Doğruluk denetimi görevi: iddialar kodla seçilir ve veri bloğu olarak verilir; denetçi bağlantıları açıp hüküm verir. Dörtten az iddia varsa None."""
    from domains.evolution import research_eval as E
    from domains.ventures import research
    from kernel import content
    cs = E.claims(text)
    if len(cs) < 4:
        return None
    item = content.put(core.conn, core.clock, core.keys, E.verify_block(cs), data_class="PUBLIC", domain="VENTURES", project_id=research.PROJECT, origin="DERIVED", trusted=False, source_ref=f"verify:{src}")
    return _research_task(vid, f"Doğruluk denetimi: {src}", goal_id, [
        {"op": "compute", "steps": 1, "step_ms": 10},
        {"op": "model", "key": "denetim", "purpose": research.PURPOSE, "provider_id": "claude_code_research", "model": "claude-sonnet-5-5", "max_output_tokens": 1500, "as": "d",
         "items": [item], "instruction": E.VERIFY_PROMPT}])


def _measurement_tasks(rec: dict, core, room: int | None) -> list[dict]:
    """Sürekli ölçüm (ADR-092): sistem 'ilkeler işimi iyileştiriyor mu' sorusunu kendi döngüsünde, önceden kayıtlı kuralla ölçer. Koşu başına: biten ölçüm
    raporlarının denetimi (en çok 2) ve sıradaki BİR soru çifti (ilkeli + ilkesiz). Set bitince ya da hüküm yazılınca hiçbir şey üretmez."""
    from domains.evolution import research_eval as E
    from kernel.ids import new_id
    pr = E.v2_progress(core.conn)
    if pr["decided"]:
        return []
    out = []
    for r in core.conn.execute("SELECT t.task_id FROM tasks t WHERE t.task_id LIKE 'TASK-OLCUM2-%' AND t.state='COMPLETED' ORDER BY t.task_id").fetchall():
        vid = E.v2_verify_id(r["task_id"])
        if len(out) == 2 or (room is not None and len(out) >= room):
            break
        if core.conn.execute("SELECT 1 FROM tasks WHERE task_id=?", (vid,)).fetchone() or core.conn.execute("SELECT 1 FROM learning_evals WHERE set_id=? AND json_extract(pairs_json,'$.report')=?", (E.V2_ACC, r["task_id"])).fetchone():
            continue
        t = _verify_task(core, vid, r["task_id"], rec["goal_id"], _last_output(core, r["task_id"]))
        if t is None:                                          # denetlenecek kadar iddia yok: kol kullanılamaz olarak kesinleşir
            core.conn.execute("INSERT INTO learning_evals (eval_id, set_id, rule_json, pairs_json, verdict, summary, created_ms) VALUES (?,?,?,?,?,?,?)",
                              (new_id("OLC"), E.V2_ACC, "{}", json.dumps({"report": r["task_id"], "oran": None}), "DOGRULUK", f"{r['task_id']}: denetlenebilir iddia az", core.clock.now_ms()))
            continue
        out.append(t)
    if pr["next"] is not None and (room is None or room - len(out) >= 2):
        q, ids = pr["set"]["questions"][pr["next"]], E.v2_ids(pr["next"])
        for tag, plan in zip(("I", "S"), E.plans(q), strict=True):
            out.append(_research_task(ids[tag], f"Ölçüm {pr['set']['set_id']} ({'ilkeli' if tag == 'I' else 'ilkesiz'}): {q}", rec["goal_id"], plan))
    return out


VALIDATION = re.compile(r"alt segment|ülke başına ayrı kanıt|ödeme kanıtı|PRB-\d", re.I)   # kullanıcı (14.11): ana darboğaz ticari doğrulama


def gen_ogrenme_gunluk(rec: dict, day: datetime.date, core) -> list[dict]:
    """Öğrenme (ADR-079): müfredatta henüz araştırılmamış soruları web araştırma sağlayıcısıyla araştırır (koşuda en çok `research.LEARN_PER_DAY`).
    Önce ölçüm (ADR-092), sonra öğrenme, sonra öğrenme raporlarının denetimi; toplam, iznin bugün kalan çağrısını aşmaz."""
    from domains.core import study
    from domains.ventures import research
    left = _research_calls_left(core)
    from domains.core import focus as _focus
    prof = _focus.allocation(core.conn, core.clock.now_ms())     # MENTIS'in güncel odağı üretim hacmini kısar; yükseltemez (ADR-119)
    if prof["auto_pack"]:
        study.auto_pack(core.conn, core.clock, core.keys)         # ön elemesi biten kaynağın en değerli videoları paketlenir (ADR-105)
    study.advance(core.conn, core.clock)
    from domains.evolution import model_policy as _mp
    codex = _mp.available(core.conn, "openai_codex_cli", core.clock.now_ms())          # Codex kullanılabilirse notlar ona gider ve Claude araştırma payını tüketmez (ADR-117)
    n_study = _focus.cap(study.PER_RUN_CODEX if codex else (study.PER_RUN if left is None else min(study.PER_RUN, left)), prof["notes"])
    out = [_research_task(p["task_id"], f"Çalışma: {p['title']}", rec["goal_id"], study.plan(p, core.conn, core.clock.now_ms()))   # kullanıcının verdiği kaynak önce gelir (ADR-093)
           for p in study.pending(core.conn)[:n_study]]
    for f in study.followup_pending(core.conn, core.clock):                                                   # rapor bitti: öğrenileni işe çevirme adımı (ADR-101)
        if left is None or left - len(out) >= 1 or codex:
            out.append(_research_task(f["task_id"], f"Rapor sonrası: {f['collection']} — doğrulama soruları ve gelişim önerileri", rec["goal_id"], study.followup_plan(f["item"], core.conn, core.clock.now_ms())))
    from domains.core import (
        skills,  # beceri merdiveni (ADR-113): koşu başına bir yöntem beceri taslağına çevrilir
    )
    if left is None or left - len(out) >= 1 or codex:
        q = skills.chain_query(core.conn, core.keys)              # problem önce + yetenek zinciri; eski girişim kayıtları seçimi yönlendirmez (ADR-131)
        for sk in skills.pending(core.conn, q):
            item = __import__("kernel.content", fromlist=["x"]).put(core.conn, core.clock, core.keys, sk["text"], data_class="PUBLIC", domain="VENTURES", project_id=research.PROJECT, origin="DERIVED", trusted=False,
                                                                     source_ref=f"skill:{sk['playbook_id']}")
            out.append(_research_task(sk["task_id"], f"Beceri taslağı: {sk['playbook_id']}", rec["goal_id"], skills.plan(item, core.conn, core.clock.now_ms())))
    if codex:                                                     # beceri sınaması (ADR-118): Codex uygular, karar modeli değerlendirir; Claude kotası kullanılmaz
        for sk in skills.test_pending(core.conn):
            body = json.dumps({"beceri_taslagi": {k: sk["card"][k] for k in ("title", "purpose", "applies", "steps", "test_plan", "success", "stop")}, "ornek_vaka": skills.case_text(core.conn)}, ensure_ascii=False)
            item = __import__("kernel.content", fromlist=["x"]).put(core.conn, core.clock, core.keys, body, data_class="PUBLIC", domain="VENTURES", project_id=research.PROJECT, origin="DERIVED", trusted=False,
                                                                     source_ref=f"skilltest:{sk['skill_id']}")
            out.append(_research_task(sk["task_id"], f"Beceri sınaması ({'tam ölçek' if sk.get('full') else 'tek vaka'}): {sk['skill_id']}", rec["goal_id"], skills.test_plan(item, sk.get("full", False))))
    if codex:                                                     # profilden bağımsız keşif (ADR-124): günde bir kâşif görevi, Codex'te; Claude kotası kullanılmaz
        from domains.ventures import portfolio as _pf
        kid = f"TASK-KASIF-{datetime.datetime.fromtimestamp(core.clock.now_ms() / 1000).date().isoformat()}"
        if not core.conn.execute("SELECT 1 FROM tasks WHERE task_id=?", (kid,)).fetchone():
            known, kitem = _known_problems(core), None
            if known:                                             # 20.11.2026: bilinen liste talimata gömülünce sınırı (8.000) aştı → öğe olarak verilir
                kitem = __import__("kernel.content", fromlist=["x"]).put(core.conn, core.clock, core.keys, _pf.known_block(known).strip(), data_class="PUBLIC",
                                                                          domain="VENTURES", project_id=research.PROJECT, origin="DERIVED", root_origin="MODEL",
                                                                          trusted=False, source_ref=f"kasif-bilinen:{kid}")
            out.append(_research_task(kid, "Keşif: profilden bağımsız, bugün para ödenen ama iyi çözülmemiş problemler", rec["goal_id"], _pf.scout_plan("openai_codex_cli", known_item=kitem)))
    if codex:                                                     # iç hazırlık paketi (ADR-125): güçlü kanıtlı problem kartlarına, Codex'te; hiçbir şey gönderilmez
        from domains.ventures import portfolio as _pf
        from kernel import content as _ct
        for pc in _pf.prep_candidates(core.conn, core.keys, datetime.datetime.fromtimestamp(core.clock.now_ms() / 1000).date().isoformat()):
            item = _ct.put(core.conn, core.clock, core.keys, json.dumps(pc["card"], ensure_ascii=False), data_class="PUBLIC", domain="VENTURES", project_id=research.PROJECT, origin="DERIVED",
                           trusted=False, source_ref=f"prep:{pc['task_id']}")
            out.append(_research_task(pc["task_id"], f"İç hazırlık paketi: {pc['card']['problem'][:200]}", rec["goal_id"], _pf.prep_plan(item)))
    out += _measurement_tasks(rec, core, None if left is None else left - len(out))
    busy = any(t["task_id"].startswith("TASK-CALISMA-") for t in out)
    n = (research.LEARN_PER_DAY if busy else research.LEARN_WHEN_FREE) - (2 if any(t["task_id"].startswith("TASK-OLCUM2-") for t in out) else 0)   # ölçüm çifti iki yer kullanır; çalışma hattı boşken kapasite öğrenmeye geçer
    n = int(n * prof["learn"])
    n = n if left is None else max(0, min(n, left - len(out)))
    pending = [dict(it, _tid=t) for it in research.all_items(core.conn) if (t := research.learn_tid(core.conn, it))]
    if prof["venture_only"]:                                      # sınama/uygulama evresi: kullanıcının soruları ve sistemin girişim (para) soruları
        pending = [it for it in pending if it.get("origin") == "USER" or (it.get("origin") == "SYSTEM" and it.get("track") == "para")]
    pending.sort(key=lambda it: it.get("origin") != "USER")       # kullanıcının eklediği soru sıranın başındadır (kararlı sıralama)
    mine = [it for it in reversed(pending) if it.get("origin") == "USER"][:n]      # kullanıcının EN SON eklediği soru en önce (güncel isteği beklemesin)
    valid = [it for it in pending if it not in mine and it.get("origin") == "SYSTEM" and VALIDATION.search(it.get("why") or "")]   # ticari doğrulama soruları ikinci (ADR-136)
    for it in [x for x in (mine + valid + [it for it in _gap_first(core, pending, n) if it not in mine and it not in valid]) if not _reused(core, x)][:n] if n else []:
        deep = it.get("origin") == "SYSTEM" and it["track"] == "para"       # sistemin girişimleri için kendi sorduğu pazar soruları: en güçlü model (model politikası)
        out.append(_research_task(it["_tid"], f"Öğrenme {it['id']} [{it['track']}]: {it['question']}", rec["goal_id"], research.learning_plan(it["question"], deep=deep, arm=research.ab_arm(it["_tid"]), task_id=it["_tid"])))
    out += _verification_tasks(rec, core, None if left is None else max(0, left - len(out)))
    from domains.ventures import (
        screen,  # fırsat eleme (ADR-095): ayrı sağlayıcı ve izin; araştırma kotasını kullanmaz
    )
    if screen.enabled(core.conn):
        from kernel import content as _content
        for p in screen.pending(core.conn):                       # durum, ilanın KENDİ metnidir (ADR-103)
            item = _content.put(core.conn, core.clock, core.keys, p["text"], data_class="PUBLIC", domain="VENTURES", project_id=research.PROJECT, origin="DERIVED", trusted=False, source_ref=f"screen:{p['opp_id']}")
            out.append(_research_task(p["task_id"], f"Fırsat eleme: {p['opp_id']}", rec["goal_id"], screen.plan(item)))
        from domains.core import dedupe  # tekrar tespiti (ADR-115): aynı kuralı söyleyen ilkeler eşleştirilir
        for p in dedupe.pending(core.conn, core.clock):
            item = _content.put(core.conn, core.clock, core.keys, p["text"], data_class="PUBLIC", domain="VENTURES", project_id=research.PROJECT, origin="DERIVED", trusted=False, source_ref=f"dedupe:{p['principle_id']}")
            out.append(_research_task(p["task_id"], f"Tekrar tespiti: {p['principle_id']}", rec["goal_id"], dedupe.plan(item, p["candidates"])))
        for p in study.triage_pending(core.conn):                 # video ön elemesi (ADR-105): konu ve değer puanı; en değerliler önce not edilir
            item = _content.put(core.conn, core.clock, core.keys, p["text"], data_class="PUBLIC", domain="VENTURES", project_id=research.PROJECT, origin="DERIVED", trusted=False, source_ref=f"triage:{p['collection']}:{p['video_id']}")
            out.append(_research_task(p["task_id"], f"Video ön elemesi: {p['collection']} {p['video_id']}", rec["goal_id"], study.triage_plan(item)))
        from domains.core import (
            constraints,  # çakışma denetimi (ADR-099): her ilke ve yöntem bir kez karar modeline sorulur
        )
        from kernel import content
        for p in constraints.pending(core.conn):
            item = content.put(core.conn, core.clock, core.keys, p["text"], data_class="PUBLIC", domain="VENTURES", project_id=research.PROJECT, origin="DERIVED", trusted=False, source_ref=f"flagcheck:{p['ref']}")
            out.append(_research_task(p["task_id"], f"Çakışma denetimi: {p['ref']}", rec["goal_id"], constraints.plan(item)))
    from domains.ventures import (
        radar,  # pazar radarı (ADR-104): günde bir tarama; kaynak kaydı ve çekme izni yoksa kapalıdır
    )
    today = datetime.datetime.fromtimestamp(core.clock.now_ms() / 1000).date()
    if radar.enabled(core.conn) and not core.conn.execute("SELECT 1 FROM tasks WHERE task_id=?", (radar.task_id(today),)).fetchone():
        t = _dated(C.load_yaml(C.ROOT / "ops/kesif/task-ukcf.yaml"), radar.task_id(today), f"Pazar radarı {today}: Apify Store araç listesi (kullanıcı sayısı, fiyat modeli, yorum)", rec["goal_id"])
        t["inputs"] = {"research": {"max_steps": 2 * len(radar.QUERIES) + 2, "max_seconds": 900, "budget_chf": 0}, "plan": radar.plan()}
        out.append(t)
    if codex:                                                     # talep hattı (MBS-015): en SONDA eklenir ki ölçüm/öğrenme bütçesini (left - len(out)) daraltmasın; hata öğrenme ritmini bozmaz
        from domains.ventures import talep_hatti
        try:
            out += talep_hatti.generate(core, rec, _research_task)
        except Exception as e:  # noqa: BLE001 — hat hatası öğrenme ritmini durdurmaz; denetim kaydına yazılır
            talep_hatti.log_error(core, rec, "generate", e)

    def fast(t: dict) -> bool:                                   # karar modeli görevleri saniyeler sürer: dakikalar süren yazma görevlerinin arkasında beklemesinler
        return any(o.get("provider_id") == "typesafe_jev" for o in t["inputs"].get("plan", []) if isinstance(o, dict))
    from kernel.gateways import (
        model as _m,  # Claude limitte, günlük pay dolu ya da bekleyen Claude işi birikmişken yeni Claude işi üretilmez (ADR-116)
    )
    if _m.claude_blocked(core.conn, core.clock.now_ms()) or _claude_backlog(core) >= CLAUDE_BACKLOG_MAX:
        out = [t for t in out if not _m.claude_bound(t["inputs"].get("plan"))]
    for fam in ("claude", "openai"):                                             # MBS-010 §4: öğrenme payı dolduysa o aileye yeni öğrenme görevi üretilmez
        if _m.learning_blocked(core.conn, core.clock.now_ms(), fam, "TASK-OGRENME-"):
            out = [t for t in out if not (t["task_id"].startswith(_m.LEARNING_PREFIXES) and fam in _m.families(t["inputs"].get("plan")))]
    if _m.blocked(core.conn, core.clock.now_ms(), "openai"):                     # Codex limitte ya da payı dolu: ona giden yeni iş de üretilmez
        out = [t for t in out if "openai" not in _m.families(t["inputs"].get("plan"))]
    return [t for t in out if fast(t)] + [t for t in out if not fast(t)]


def _gap_first(core, pending: list[dict], n: int) -> list[dict]:
    """Boşluk önce (ADR-091): koşudaki yerlerin yarısı yetkinlik haritasının EN ZAYIF alanlarına düşen sorulara verilir (alan başına bir soru),
    kalanı müfredat sırasıyla dolar. Sıra yalnızca hangi sorunun önce araştırılacağını değiştirir; soru sayısı, izin ve tavan aynıdır."""
    from domains.core import selfreview
    picked = []
    for a in selfreview.competency_map(core.conn):               # en az kaynaklı ilkesi olan alan başta
        if len(picked) >= n // 2:
            break
        hit = next((it for it in pending if it not in picked and any(k in it["question"].lower() for k in a["keys"])), None)
        if hit:
            picked.append(hit)
    return (picked + [it for it in pending if it not in picked])[:n]


VERIFY_PER_RUN = 2


def _verification_tasks(rec: dict, core, room: int | None = None) -> list[dict]:
    """Ölçüm döngüde (ADR-086): henüz denetlenmemiş en yeni öğrenme raporları için doğruluk denetimi görevleri (koşu başına en çok 2)."""
    out = []
    for r in core.conn.execute("SELECT m.task_id, m.output_item_id FROM model_calls m WHERE m.task_id LIKE 'TASK-OGRENME-%' AND m.state='SUCCEEDED' ORDER BY m.created_ms DESC LIMIT 40").fetchall():
        if len(out) == VERIFY_PER_RUN or (room is not None and len(out) >= room):
            break
        vid = "TASK-DOGRULUK-" + r["task_id"].removeprefix("TASK-OGRENME-")
        if core.conn.execute("SELECT 1 FROM tasks WHERE task_id=?", (vid,)).fetchone():
            continue
        from kernel import content
        t = _verify_task(core, vid, r["task_id"], rec["goal_id"], content.read_internal(core.conn, core.keys, r["output_item_id"]))
        if t:
            out.append(t)
    return out


def run_ogrenme_isle(rec: dict, day: datetime.date, core, dep_ids: list[str]) -> str:
    """Öğrenme raporlarını dosyaya yazar (SSD takılı değilse çalışma klasörünün yanına). Rapor model çıkarımıdır; kaynak bağlantıları sayılır."""
    import os

    from domains.ventures import research
    d = Path(os.environ.get("MENTIS_LEARNING_DIR") or "/Volumes/MENTIS SSD/MENTIS/dokumente/ogrenme")
    if not d.parent.exists():
        d = C.ROOT.parent / "MENTIS-ogrenme"
    d.mkdir(parents=True, exist_ok=True)
    from domains.core import principles
    done, weak, distilled, checked, lowered, studied, final_report, screened, methods, flagged, proposals, questions, market, triaged, drafted, deduped, tested = 0, 0, 0, 0, 0, 0, None, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
    found: list[int] = []
    repeats = 0
    prepped: list[str] = []
    talep: list[str] = []
    for tid in dep_ids:
        if tid.startswith("TASK-TALEPKART-"):              # talep hattı (MBS-015): seçim/kart/döviz/taslak/haftalık; model çıktısı kodla doğrulanıp kaydedilir, hiçbir şey gönderilmez
            from domains.ventures import talep_hatti
            try:
                got = talep_hatti.consume(core, rec, tid, d.parent / "talep", _last_output, _fetch_pages)
            except Exception as e:  # noqa: BLE001 — hat hatası öğrenme raporlarının işlenmesini durdurmaz
                talep_hatti.log_error(core, rec, "consume", e)
                got = f"{tid}: işlenemedi ({type(e).__name__})"
            if got:
                talep.append(got)
            continue
        if tid.startswith("TASK-RADAR-"):                  # tarama görevi model çağırmaz: çektiği yanıtlar kodla pazar kaydına çevrilir (ADR-104)
            from domains.ventures import radar
            market += radar.ingest(core.conn, core.clock, core.keys, tid)
            continue
        text = _last_output(core, tid)
        if not text:
            continue
        if tid.startswith("TASK-TEKRAR-"):                 # tekrar tespitinin yanıtı; adaylar görev planında saklıdır
            from domains.core import dedupe
            cands = (core.pulse.get_task(tid)["inputs"]["plan"][0].get("candidates") or [])
            deduped += dedupe.store(core.conn, core.clock, tid, text, cands)
            continue
        if tid.startswith("TASK-HAZIRLIK-"):               # iç hazırlık paketi dosyaya yazılır; gönderilmez (ADR-125)
            hd = d.parent / "hazirlik"
            hd.mkdir(parents=True, exist_ok=True)
            f = hd / f"{tid.removeprefix('TASK-HAZIRLIK-')}.md"
            if not f.exists():                                    # var olan dosyanın üzerine yazılmaz
                f.write_text(f"# İç hazırlık paketi — {tid}\n\n> GÖNDERİLMEDİ. Model çıkarımıdır; [DOĞRULANACAK] ve [VARSAYIM] etiketli her şey doğrulanmadan kullanılmaz.\n\n{text}\n")
            prepped.append(f.name)
            continue
        if tid.startswith("TASK-KASIF-"):                  # kâşifin problem kartları: doğrulama soruları müfredata (en çok 3; haftalık sınır research.add_items'ta)
            from domains.ventures import portfolio as _pf
            prev = [t for t in _known_problems(core, 8) if t not in {c.get("problem") for c in _pf.parse_problems(text)}]
            cards = [c for c in _pf.parse_problems(text) if not _pf.is_repeat(c, prev)]        # tekrar eden kart sayılmaz ve soru üretmez (MBS-010 §8)
            repeats += len(_pf.parse_problems(text)) - len(cards)
            qs = [{"track": "para", "question": c["dogrulama_sorusu"], "why": f"{c['id']} problem kartının ödeme kanıtı"} for c in cards if len(c["dogrulama_sorusu"]) >= 15][:3]
            questions += research.add_items(core.conn, core.clock, qs, origin="SYSTEM", actor=f"rhythm:{rec['rhythm_id']}")[0]
            found.append(len(cards))
            continue
        if tid.startswith("TASK-SINAMA-"):                 # beceri sınaması: hakemin kararı (son çıktı) ve uygulayıcının çıktısı (önceki)
            from domains.core import skills
            outs = _all_outputs(core, tid)
            tested += skills.test_store(core.conn, core.clock, tid, outs[0] if outs else "", outs[1] if len(outs) > 1 else "")
            continue
        if tid.startswith("TASK-BECERI-"):                 # beceri taslağı: doğrulanıp kaydedilir
            from domains.core import skills
            drafted += skills.store(core.conn, core.clock, tid, text)
            continue
        if tid.startswith("TASK-ONELEME-"):                # karar modelinin video puanı
            from domains.core import study
            triaged += study.triage_store(core.conn, tid, text)
            continue
        if tid.startswith("TASK-UYGULA-"):                 # rapor sonrası adımın çıktısı: kendi soruları ve gelişim önerileri
            from domains.core import selfreview
            good, _bad = selfreview.parse(text)
            proposals += selfreview.store(core.conn, core.clock, good, task_id=tid, actor=f"rhythm:{rec['rhythm_id']}")
            questions += research.add_items(core.conn, core.clock, selfreview.parse_learning(text), origin="SYSTEM", actor=f"rhythm:{rec['rhythm_id']}")[0]
            selfreview.store_help(core.conn, core.clock, text, task_id=tid)
            continue
        if tid.startswith("TASK-CAKISMA-"):                # çakışma denetiminin yanıtı
            from domains.core import constraints
            flagged += constraints.store(core.conn, core.clock, tid, text)
            continue
        if tid.startswith("TASK-ELEME2-"):                  # karar modelinin etiketi: doğrulanıp kaydedilir
            from domains.ventures import screen
            screened += screen.store(core.conn, core.clock, tid, text)
            continue
        if tid.startswith("TASK-CALISMA-"):                # çalışma notu ya da sentezi: dosyaya yazılır; notlardan ilke damıtılır
            from domains.core import study
            pk = study.pack_of(core.conn, tid)
            if pk:
                sd = d.parent / "calisma" / pk["collection"]
                sd.mkdir(parents=True, exist_ok=True)
                name = "RAPOR.md" if pk["level"] == 2 else f"{'not' if pk['level'] == 0 else 'ara-sentez'}-{pk['pack_id'].rsplit(':', 1)[1]}.md"
                (sd / name).write_text(f"> {pk['title']}\n> Görev: {tid} · tek bir kaynağın anlattıklarından derlenmiş model çıkarımıdır; doğrulanmış olgu değildir\n\n{text}\n", encoding="utf-8")
                studied += 1
                if pk["level"] == 0:
                    distilled += principles.distill(core.conn, core.clock, tid, text, actor=f"rhythm:{rec['rhythm_id']}", limit=principles.NOTE_LIMIT, single_source=True)
                    from domains.core import playbooks
                    from kernel import content as _c
                    body = "\n".join(_c.read_internal(core.conn, core.keys, i) for i in json.loads(pk["input_items_json"]))
                    methods += playbooks.store(core.conn, core.clock, pk["collection"], tid, text, playbooks.dates_from_pack(body))
                if pk["level"] == 2:
                    final_report = str(sd / name)
            continue
        if tid.startswith("TASK-OLCUM2-"):                 # ölçüm raporu: öğrenme raporu değildir, ilke damıtılmaz (iki kol da kirlenmesin)
            continue
        if tid.startswith("TASK-DOGRULUK-"):               # denetim çıktısı: doğruluk kaydı ve düzeltme halkası
            from domains.evolution import research_eval as E
            from kernel.ids import new_id
            olcum = tid.startswith("TASK-DOGRULUK-M-")
            src = "TASK-OLCUM2-" + tid.removeprefix("TASK-DOGRULUK-M-") if olcum else "TASK-OGRENME-" + tid.removeprefix("TASK-DOGRULUK-")
            n = len(E.claims(_last_output(core, src)))
            acc = E.accuracy(E.parse_verdicts(text, n))
            core.conn.execute("INSERT INTO learning_evals (eval_id, set_id, rule_json, pairs_json, verdict, summary, created_ms) VALUES (?,?,?,?,?,?,?)",
                              (new_id("OLC"), E.V2_ACC if olcum else "dogruluk-v1", "{}", json.dumps({"report": src, "verify_task": tid, **acc}), "DOGRULUK",
                               f"{src}: {acc['oran']} / 100 ({acc['denetlenen']} denetlenen iddia)", core.clock.now_ms()))
            if not olcum:
                lowered += principles.apply_accuracy(core.conn, core.clock, src, acc["oran"], actor=f"rhythm:{rec['rhythm_id']}")
                checked += 1
            continue
        links = research.count_links(text)
        obj = core.pulse.get_task(tid)["objective"]
        (d / f"{tid[13:].lower()}.md").write_text(f"> {obj}\n> Görev: {tid} · {links} ayrı bağlantı · web'den derlenmiş model çıkarımıdır, doğrulanmış olgu değildir\n\n{text}\n", encoding="utf-8")
        done, weak = done + 1, weak + (links < 3)
        distilled += principles.distill(core.conn, core.clock, tid, text, actor=f"rhythm:{rec['rhythm_id']}")
    left = sum(1 for it in research.all_items(core.conn) if research.learn_tid(core.conn, it))
    from domains.evolution import research_eval as E
    pr, olcum = E.v2_progress(core.conn), ""
    if not pr["decided"] and pr["final"]:                    # set bitti: hüküm önceden yazılı kuralla, bir kez
        v = E.record(core.conn, core.clock, pr["set"]["set_id"], pr["set"]["rule"], pr["usable"], actor=f"rhythm:{rec['rhythm_id']}")
        olcum = f"; ÖLÇÜM SONUCU {v['verdict']}: {v['summary']}"
    elif not pr["decided"] and pr["launched"]:
        olcum = f"; ölçüm: {pr['launched']}/{pr['total']} soru başladı, {len(pr['usable'])} kullanılabilir çift"
    return (f"{done} öğrenme raporu yazıldı ({weak} tanesi üçten az kaynaklı); {distilled} yeni ilke damıtıldı; {checked} raporun doğruluğu denetlendi"
            + (f" ({lowered} ilke zayıfa düşürüldü)" if lowered else "") + f"; müfredatta kalan soru: {left}" + olcum
            + (f"; çalışma: {studied} not/sentez yazıldı, {methods} yöntem kitaplığa eklendi" if studied else "") + (f"; {screened} fırsat karar modeliyle elendi" if screened else "") + (f"; {flagged} bilgi kısıt çakışması için denetlendi" if flagged else "") + (f"; rapor sonrası: {questions} yeni araştırma sorusu, {proposals} gelişim önerisi" if questions or proposals else "") + (f"; pazar radarı: {market} kayıt güncellendi" if market else "") + (f"; keşif: {sum(found)} yeni problem kartı yazıldı" + (f" ({repeats} tekrar sayılmadı)" if repeats else "") if found else "") + (f"; {len(prepped)} iç hazırlık paketi yazıldı (gönderilmedi)" if prepped else "") + (f"; {triaged} video ön elemeden geçti" if triaged else "") + (f"; {drafted} beceri taslağı yazıldı" if drafted else "") + (f"; {tested} beceri masa başı sınandı" if tested else "") + (f"; {deduped} ilke tekrar için karşılaştırıldı" if deduped else "") + (f"; ÇALIŞMA RAPORU HAZIR: {final_report}" if final_report else "") + (f"; talep hattı: {' | '.join(talep)[:200]}" if talep else ""))


def gen_otonomi(rec: dict, day: datetime.date, core) -> list[dict]:
    """Otonomi döngüsü (MBS-003A): kendi durumundan kodla tespit edilen eksiklik → karar kaydı → olağan yoldan görev. Eksiklik yoksa iş yok.
    Ayrıca son odak işlerini yürütme sınıfına (A/B/C) ayırır ve yanlış öneri işaretlerini yeniden denetler (MBS-003A.2)."""
    from domains.core import autonomy
    autonomy.route_focus(core.conn, core.clock)
    autonomy.recheck_marks(core.conn, core.clock)
    gap = autonomy.detect(core.conn, core.clock.now_ms())
    made = autonomy.plan_task(core.conn, core.clock, core.keys, gap) if gap else None
    if not made:
        return []
    did, tid, plan = made
    return [_core_task(tid, f"Otonomi {did}: dolu öneri kuyruğunu gözden geçir (yalnız geri alınabilir işaretler)", rec["goal_id"], plan)]


def gen_otonomi_ticari(rec: dict, day: datetime.date, core) -> list[dict]:
    """MBS-003A.2: odak işlerinden kodla A sınıfına ayrılan en değerli ticari doğrulama → karar → kaynaklı araştırma görevi (VENTURES, PUBLIC soru)."""
    from domains.core import autonomy
    autonomy.route_focus(core.conn, core.clock)
    autonomy.reassess_ticari(core.conn, core.clock, lambda tid: _last_output(core, tid))   # MBS-008: eski kuralla verilmiş DEVAM'lar aynı raporla; sonuç karar kaydında
    from domains.core import capability_discovery as D
    autonomy.open_tool_need(core.conn, core.clock, D.tool_needs(autonomy.work_items(core.conn), core.clock.now_ms()), goal_id=rec["goal_id"])   # v21: ihtiyaç → araç seçimi
    w = autonomy.pick_ticari(core.conn)
    made = autonomy.plan_ticari(core.conn, core.clock, w, goal_id=rec["goal_id"]) if w else None
    if not made:
        return []
    did, tid, q, plan = made
    if w.get("is") == "arac_kullanimi" and w.get("onceki_gorevler"):
        plan = _reuse_prior_actions(core, w["id"], plan, w["onceki_gorevler"])
    t = _research_task(tid, f"Otonomi {did}: {w['hedef']} — {autonomy.STEP_TR.get(w.get('is', 'arastirma'))}", rec["goal_id"], plan)
    t["requested_effects"] = sorted(set(t["requested_effects"]) | plan_effects(plan))     # Guardian kaydına yalnız bu görev için, yalnız planın istediği
    return [t]


# Plan adımı → görevin Guardian kaydına istenecek etki. Etkiyi Guardian VERMEZ: izin, risk ve onay geçitte ayrıca denetlenir; burada yalnız
# planın gerçekten kullandığı adım istenir (fazlası yok). v21: imzalı ücretsiz kaynağın 'fetch' adımı etkisiz kalıyor, Fetch Gateway no_effect ile
# reddediyordu (B1); salt-okuma kamu API sorgusu (api.read_query) PERM-VENTURES-API-OKUMA kapsamındadır.
EFFECT_OF_TOOL = {"apify.run_actor": "run_actor", "api.read_query": "read_query"}


def plan_effects(plan: list[dict]) -> set[str]:
    out = set()
    for o in plan:
        if o.get("op") in ("fetch", "fetch_each"):
            out.add("fetch")
        elif o.get("op") == "action" and o.get("tool") in EFFECT_OF_TOOL:
            out.add(EFFECT_OF_TOOL[o["tool"]])
    return out


def run_otonomi_isle(rec: dict, day: datetime.date, core, dep_ids: list[str]) -> str:
    """Otonomi görevinin çıktısını kodla doğrular ve iş türüne göre sonuç, ders ve sonraki kararı yazar."""
    from domains.core import autonomy
    out = []
    for tid in dep_ids:
        if not tid.startswith("TASK-OTONOMI-"):
            continue
        did = tid.removeprefix("TASK-OTONOMI-").removesuffix("-R1")
        st = core.conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()
        title = (core.conn.execute("SELECT title FROM decisions WHERE decision_id=?", (did,)).fetchone() or {"title": ""})["title"]
        if title.startswith(autonomy.TICARI_TITLE):
            actor = f"rhythm:{rec['rhythm_id']}"
            w = next((x for x in autonomy.work_items(core.conn) if x.get("decision_id") == did), {})
            outs = _claim_outputs(core, tid, w.get("secimler") or []) if w.get("is") == "arac_kullanimi" else {}
            r = autonomy.apply_ticari(core.conn, core.clock, did, _last_output(core, tid), task_state=st["state"] if st else None,
                                      pages=(_apify_pages(core, tid) + _fetch_pages(core, tid) + _api_pages(core, tid)) or None,
                                      claim_pages={c: [o["text"] for o in v] for c, v in outs.items()},
                                      actor=actor, remember=_rememberer(core, tid, actor, outs) if getattr(core, "home", None) else None, goal_id=rec.get("goal_id"))
            out.append(f"{did}: {r['verdict']}, {r['prices']} kaynaklı fiyat, {r['domains']} alan adı, {len(r['rejected'])} ret; sonraki karar {r['next_decision']}")
            continue
        r = autonomy.apply(core.conn, core.clock, did, _last_output(core, tid), task_state=st["state"] if st else None)
        out.append(f"{did}: {'ölçüt karşılandı' if r['met'] else 'ölçüt karşılanmadı'}, kuyruk {r['before']}→{r['after']}, {len(r['applied'])} işaret, {len(r['rejected'])} ret; sonraki karar {r['next_decision']}")
    return "; ".join(out) or "işlenecek otonomi görevi yok"


def gen_oto_muhendislik(rec: dict, day: datetime.date, core) -> list[dict]:
    """Otonom mühendislik (MBS-012 §2, ADR-147): MENTIS'in KENDİ öz değerlendirmesinden doğan geliştirici kalemi → sorun tanımı → bağımsız gizli
    kabul testleri (yama yokken) → yama önerisi (O-2) → hüküm. Her tikte bir aşama; aynı anda tek koşu. Yama hiçbir ağaca uygulanmaz."""
    from apps.local_controller.daemon import _repo_root
    from domains.evolution import autoeng

    def state(tid):
        r = core.conn.execute("SELECT state FROM tasks WHERE task_id=?", (tid,)).fetchone()
        return r["state"] if r else None
    out = []
    for t in autoeng.advance(core.conn, core.clock, core.keys, core.home, _repo_root(), rhythm_id=rec["rhythm_id"], period=rec.get("_period") or str(day),
                             task_state=state, last_output=lambda tid: _last_output(core, tid)):
        task = _core_task(t["task_id"], t["objective"], rec["goal_id"], t["plan"])
        if t.get("patch"):
            task["inputs"]["patch"] = t["patch"]
        out.append(task)
    return out


def gen_yetenek_kesfi(rec: dict, day: datetime.date, core) -> list[dict]:
    """Yetenek keşfi (ADR-148): yönlendiricinin araç bulamadığı iddialardan ihtiyaç → MCP Registry araması (yalnız Fetch, GET). İhtiyaç yoksa iş yok."""
    from domains.core import autonomy
    from domains.core import capability_discovery as D
    found = D.needs(autonomy.work_items(core.conn), core.clock.now_ms())
    if not found:
        return []
    base = C.load_yaml(C.ROOT / "ops/kesif/task-hn.yaml")
    t = _dated(base, f"TASK-YETENEK-{day.strftime('%Y%m%d')}", f"Yetenek keşfi {day}: {', '.join(n['terim'] for n in found)} (MCP Registry, salt-okuma)", rec["goal_id"])
    t["inputs"] = {"research": {"max_steps": len(found) + 1, "max_seconds": 120, "budget_chf": 0}, "plan": D.plan(found)}
    return [t]


def run_yetenek_isle(rec: dict, day: datetime.date, core, dep_ids: list[str]) -> str:
    """Registry yanıtlarını kodla puanlar ve aday kaydına yazar. Model, kurulum, uzak çağrı yok."""
    from domains.core import capability_discovery as D
    out = []
    for tid in dep_ids:
        if not tid.startswith("TASK-YETENEK-"):
            continue
        r = core.conn.execute("SELECT record_json FROM tasks WHERE task_id=?", (tid,)).fetchone()
        plan = json.loads(r["record_json"]).get("inputs", {}).get("plan", []) if r else []
        terms = [re.search(r"search=([^&]+)", o.get("url", "")).group(1) for o in plan if o.get("op") == "fetch" and "search=" in o.get("url", "")]
        cands = D.evaluate(_fetch_pages(core, tid), terms, core.clock.now_ms())
        n = D.record(core.conn, core.clock, cands, task_id=tid)
        made = D.promote(core.conn, core.clock, cands, actor=f"rhythm:{rec['rhythm_id']}", task_id=tid)     # B4: aday → karar + geliştirici kalemi
        out.append(f"{tid}: {len(cands)} aday değerlendirildi, {n} yeni kayıt, {sum(1 for c in cands if c['bagdastirici_plani'])} bağdaştırıcı planına uygun"
                   + (f"; {len(made)} karar + geliştirici kalemi açıldı" if made else ""))
    return "; ".join(out) or "işlenecek yetenek keşfi görevi yok"


GENERATORS = {"kesif_gunluk": ("tasks", gen_kesif_gunluk), "strateji_haftalik": ("tasks", gen_strateji_haftalik), "puanlama": ("inline", run_puanlama),
              "oz_degerlendirme": ("tasks", gen_oz_degerlendirme), "oz_isle": ("inline", run_oz_isle),
              "girisim_haftalik": ("tasks", gen_girisim_haftalik), "girisim_isle": ("inline", run_girisim_isle),
              "ogrenme_gunluk": ("tasks", gen_ogrenme_gunluk), "ogrenme_isle": ("inline", run_ogrenme_isle),
              "otonomi": ("tasks", gen_otonomi), "otonomi_isle": ("inline", run_otonomi_isle),
              "otonomi_ticari": ("tasks", gen_otonomi_ticari), "oto_muhendislik": ("tasks", gen_oto_muhendislik),
              "yetenek_kesfi": ("tasks", gen_yetenek_kesfi), "yetenek_isle": ("inline", run_yetenek_isle)}


# ---------------------------------------------------------------- kayıt
def validate(rec: dict) -> None:
    if not isinstance(rec, dict) or set(rec) - FIELDS or not {"rhythm_id", "version", "goal_id", "domain", "purpose", "cadence", "generator", "max_cost_rappen_per_run"} <= set(rec):
        raise RhythmError("ritim kaydının alanları hatalı")
    cad = rec["cadence"]
    if not re.fullmatch(r"RTM-[A-Z0-9-]{3,40}", str(rec["rhythm_id"])) or not isinstance(rec["version"], int) or rec["version"] < 1:
        raise RhythmError("ritim kimliği ya da sürümü hatalı")
    if rec["generator"] not in GENERATORS:
        raise RhythmError(f"bilinmeyen üreteç: {rec['generator']}")
    if not isinstance(rec["purpose"], str) or len(rec["purpose"]) < 20:
        raise RhythmError("ritmin amacı yazılmalı (I-19: gerekçesiz sürekli iş yok)")
    if isinstance(cad, dict) and cad.get("every") == "interval":      # sürekli döngü (ADR-085): her `minutes` dakikada bir dönem
        if set(cad) != {"every", "minutes"} or not isinstance(cad["minutes"], int) or isinstance(cad["minutes"], bool) or not 10 <= cad["minutes"] <= 1440:
            raise RhythmError("aralıklı ritim 10–1440 dakika olmalı")
    elif not isinstance(cad, dict) or set(cad) - {"every", "not_before_hour", "weekday"} or cad.get("every") not in ("daily", "weekly") \
            or not isinstance(cad.get("not_before_hour", 0), int) or not 0 <= cad.get("not_before_hour", 0) <= 23 \
            or (cad["every"] == "weekly" and cad.get("weekday") not in range(7)) or (cad["every"] == "daily" and "weekday" in cad):
        raise RhythmError("ritim sıklığı hatalı")
    if not isinstance(rec["max_cost_rappen_per_run"], int) or isinstance(rec["max_cost_rappen_per_run"], bool) or not 0 <= rec["max_cost_rappen_per_run"] <= 500:
        raise RhythmError("koşu başına maliyet tavanı 0–500 rappen olmalı")
    if "after" in rec and not re.fullmatch(r"RTM-[A-Z0-9-]{3,40}", str(rec["after"])):
        raise RhythmError("'after' bir ritim kimliği olmalı")
    if not isinstance(rec.get("enabled", True), bool):
        raise RhythmError("'enabled' doğru/yanlış olmalı")


def register(conn: sqlite3.Connection, clock: Clock, rec: dict, authority_ref: str) -> None:
    validate(rec)
    g = conn.execute("SELECT record_json FROM goals WHERE goal_id=?", (rec["goal_id"],)).fetchone()
    g = json.loads(g["record_json"]) if g else None
    if g is None or g["status"] != "ACTIVE" or g["domain"] != rec["domain"]:
        raise RhythmError("ritim kayıtlı, etkin ve aynı alandaki bir hedefe bağlı olmalı")
    old = conn.execute("SELECT version FROM rhythms WHERE rhythm_id=?", (rec["rhythm_id"],)).fetchone()
    if old and rec["version"] <= old["version"]:
        raise RhythmError(f"ritim sürümü artmalı: v{old['version']} kayıtlı")
    conn.execute("INSERT INTO rhythms (rhythm_id, version, record_json, enabled, registered_ms, registered_by) VALUES (?,?,?,?,?,?) "
                 "ON CONFLICT(rhythm_id) DO UPDATE SET version=excluded.version, record_json=excluded.record_json, enabled=excluded.enabled, "
                 "registered_ms=excluded.registered_ms, registered_by=excluded.registered_by",
                 (rec["rhythm_id"], rec["version"], json.dumps(rec, ensure_ascii=False), 1 if rec.get("enabled", True) else 0, clock.now_ms(), authority_ref))


# ---------------------------------------------------------------- yürütme
def period_key(rec: dict, now_ms: int) -> tuple[str, datetime.date] | None:
    """Bu an için ritmin dönemi; henüz zamanı gelmediyse None. Yerel saat kullanılır."""
    now = datetime.datetime.fromtimestamp(now_ms / 1000)
    cad = rec["cadence"]
    if cad["every"] == "interval":
        bucket = (now.hour * 60 + now.minute) // cad["minutes"] * cad["minutes"]
        return f"{now.date().isoformat()}T{bucket // 60:02d}{bucket % 60:02d}", now.date()
    if now.hour < cad.get("not_before_hour", 0):
        return None
    if cad["every"] == "daily":
        return now.date().isoformat(), now.date()
    y, w, wd = now.date().isocalendar()
    return (f"{y}-W{w:02d}", now.date()) if wd - 1 >= cad["weekday"] else None


RETRY, RETRY_AFTER_MS = "#r1", 3_600_000


def _retry_ids(conn, clock, rec: dict, key: str, prev: dict) -> list[str] | None:
    """Başarısız dönem bir kez yeniden denenir (ADR-091; sistemin kendi gözlemi: haftalık strateji düştü ve hafta boyunca boş kaldı).
    Yalnız günlük/haftalık ritimde, başarısızlıktan en az bir saat sonra, yalnız başarısız görevler için. Döndürdüğü: yeniden denenecek görev
    kimlikleri ([] = koşunun tamamı); None = yeniden deneme yok. Bağlı ritim, öncülünün yeniden denemesi varsa onu izler."""
    if rec["cadence"]["every"] == "interval" or conn.execute("SELECT 1 FROM rhythm_runs WHERE rhythm_id=? AND period_key=?", (rec["rhythm_id"], key + RETRY)).fetchone():
        return None
    if rec.get("after"):
        return [] if conn.execute("SELECT 1 FROM rhythm_runs WHERE rhythm_id=? AND period_key=?", (rec["after"], key + RETRY)).fetchone() else None
    if clock.now_ms() - prev["created_ms"] < RETRY_AFTER_MS:
        return None
    if prev["status"] == "FAILED":
        return []
    ids = json.loads(prev["task_ids_json"] or "[]")
    if prev["status"] != "CREATED" or not ids:
        return None
    st = {r["task_id"]: r["state"] for r in conn.execute(f"SELECT task_id, state FROM tasks WHERE task_id IN ({','.join('?' * len(ids))})", ids).fetchall()}
    bad = [i for i in ids if st.get(i) in ("FAILED", "CANCELLED")]
    return bad if bad and all(s in TERMINAL for s in st.values()) else None


def _record(conn, clock, rid, key, status, task_ids, summary) -> None:
    conn.execute("INSERT INTO rhythm_runs (rhythm_id, period_key, status, task_ids_json, summary, created_ms) VALUES (?,?,?,?,?,?)",
                 (rid, key, status, json.dumps(task_ids), summary[:500], clock.now_ms()))
    audit.append(conn, clock, actor=f"rhythm:{rid}", kind="rhythm.run", subject=f"{rid}:{key}", decision="RECORDED" if status in ("CREATED", "DONE") else "DENY",
                 reason=f"{status}: {summary[:200]}", detail={"task_ids": task_ids})


CATCH_UP_MS = 7 * 86_400_000


def _unprocessed(conn, clock, rid: str, dep_rid: str) -> tuple[str, list[str]] | None:
    """Öncül ritmin, bu ritimce henüz işlenmemiş ve bütün işleri bitmiş EN ESKİ koşusu (son yedi gün). Yoksa None."""
    rows = conn.execute("SELECT d.period_key, d.task_ids_json FROM rhythm_runs d WHERE d.rhythm_id=? AND d.created_ms>? AND NOT EXISTS "
                        "(SELECT 1 FROM rhythm_runs m WHERE m.rhythm_id=? AND m.period_key=d.period_key) ORDER BY d.created_ms", (dep_rid, clock.now_ms() - CATCH_UP_MS, rid)).fetchall()
    for r in rows:
        ids = json.loads(r["task_ids_json"] or "[]")
        if not ids or not conn.execute(f"SELECT COUNT(*) FROM tasks WHERE task_id IN ({','.join('?' * len(ids))}) AND state NOT IN {TERMINAL}", ids).fetchone()[0]:
            return r["period_key"], ids
    return None


def _user_prefixes() -> tuple[str, ...]:
    from kernel.gateways.model import USER_PREFIXES  # döngüsel içe aktarmayı önlemek için geç
    return USER_PREFIXES


def tick(core) -> list[dict]:
    """Zamanı gelen ritimleri başlatır. Kontrol sürecinin döngüsünden seyrek aralıkla çağrılır. Döndürdüğü: bu çağrıda yazılan koşular."""
    conn, clock, out = core.conn, core.clock, []
    if stop.blocking(conn):                                       # küresel durdurma: ritim yeni iş başlatmaz (I-21)
        return out
    for row in conn.execute("SELECT rhythm_id, record_json FROM rhythms WHERE enabled=1 ORDER BY rhythm_id").fetchall():
        rec, rid = json.loads(row["record_json"]), row["rhythm_id"]
        only = None
        if rec.get("after"):                                      # bağlı ritim: öncülünün İŞLENMEMİŞ en eski koşusunu işler (işleri bitmişse)
            found = _unprocessed(conn, clock, rid, rec["after"])  # dönem geçmiş olsa da: işler saat içinde bitmeyince çıktılar işlenmeden kalıyordu (ADR-106)
            if found is None:
                continue
            key, ids = found
            day = datetime.datetime.fromtimestamp(clock.now_ms() / 1000).date()
            rec["_period"] = re.sub(r"[^0-9A-Za-z]", "", key)
        else:
            pk = period_key(rec, clock.now_ms())
            if pk is None:
                continue
            key, day = pk
            rec["_period"] = re.sub(r"[^0-9A-Za-z]", "", key)
            prev = conn.execute("SELECT * FROM rhythm_runs WHERE rhythm_id=? AND period_key=?", (rid, key)).fetchone()
            if prev:
                only = _retry_ids(conn, clock, rec, key, dict(prev))
                if only is None:
                    continue
                key += RETRY        # görev kimlikleri döneme özgüdür (aralıklı ritimde gün içinde birden çok koşu)
        dep_ids = ids if rec.get("after") else []
        kind, fn = GENERATORS[rec["generator"]]
        try:
            with tx(conn):
                cap = rec["max_cost_rappen_per_run"]
                avail = Budget(conn, clock).status()["available_rappen"]
                if cap and avail is not None and avail < cap:
                    _record(conn, clock, rid, key, "SKIPPED", [], f"bütçe yetersiz: kalan {avail} rappen, tavan {cap}")
                elif kind == "inline":
                    _record(conn, clock, rid, key, "DONE", dep_ids, fn(rec, day, core, dep_ids))   # işlenen görevler kayıtta görünür (MBS-003A)
                else:
                    ids = []
                    for t in fn(rec, day, core):
                        if only is not None:                      # yeniden deneme: yalnız başarısız görevler, yeni kimlikle
                            if only and t["task_id"] not in only:
                                continue
                            t["task_id"] += "-R1"
                        C.validate("task", t)
                        if t["goal_id"] != rec["goal_id"] or t["owner_domain"] != rec["domain"]:
                            raise RhythmError("üretilen görev ritmin hedefi ve alanı dışında")
                        if t["task_id"].startswith(_user_prefixes()):     # ADR-139: kullanıcı komutu kimliği MENTIS payına takılmaz; ritim onu taşıyamaz
                            raise RhythmError("ritim kullanıcı komutu kimliğiyle görev üretemez")
                        if not conn.execute("SELECT 1 FROM tasks WHERE task_id=?", (t["task_id"],)).fetchone():
                            core.pulse.create_task(t, agent_id="sample_agent", actor=f"rhythm:{rid}")
                        ids.append(t["task_id"])
                    _record(conn, clock, rid, key, "CREATED", ids, f"{len(ids)} görev")
        except Exception as e:  # tek ritmin hatası diğerlerini durdurmaz; hemen yeniden denenmez (fırtına yok; en çok bir kez, bir saat sonra), kayıt görünür
            with tx(conn):
                _record(conn, clock, rid, key, "FAILED", [], f"{type(e).__name__}: {e}")
        out.append(dict(conn.execute("SELECT * FROM rhythm_runs WHERE rhythm_id=? AND period_key=?", (rid, key)).fetchone()))
    return out


def effective(conn: sqlite3.Connection, run: dict) -> tuple[str, str]:
    """Koşunun gerçek durumu. Görev başlatan ritmin kaydı 'CREATED' yazılır ve sonra değişmez; asıl sonuç görevlerin durumudur:
    hepsi tamamlandıysa DONE, biri başarısızsa FAILED, sürüyorsa RUNNING. (Sistem 'CREATED'ı takılma sanıyordu.)"""
    ids = json.loads(run.get("task_ids_json") or "[]")
    if run["status"] != "CREATED" or not ids:
        return run["status"], run["summary"]
    st = [r["state"] for r in conn.execute(f"SELECT state FROM tasks WHERE task_id IN ({','.join('?' * len(ids))})", ids).fetchall()]
    done, bad = sum(1 for s in st if s == "COMPLETED"), sum(1 for s in st if s in ("FAILED", "CANCELLED"))
    status = "FAILED" if bad else "DONE" if done == len(ids) else "RUNNING"
    return status, f"{len(ids)} görev: {done} tamamlandı, {bad} başarısız, {len(ids) - done - bad} sürüyor"


def listing(conn: sqlite3.Connection) -> list[dict]:
    out = []
    for r in conn.execute("SELECT * FROM rhythms ORDER BY rhythm_id").fetchall():
        last = conn.execute("SELECT period_key, status, summary, task_ids_json FROM rhythm_runs WHERE rhythm_id=? ORDER BY created_ms DESC LIMIT 1", (r["rhythm_id"],)).fetchone()
        last = dict(last) if last else None
        if last:
            last["status"], last["summary"] = effective(conn, last)
        out.append({"record": json.loads(r["record_json"]), "enabled": bool(r["enabled"]), "last": last})
    return out
