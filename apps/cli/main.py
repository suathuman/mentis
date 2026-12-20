"""`mentis` komutu. Kullanıcı düzeyi işlemler buradadır: kurulum, görev, onay, izin, durdurma, bütçe, yedek.

Veritabanını doğrudan açar: kontrol süreci (mentisd) yanıt vermese de `mentis stop --global` çalışır.
Yetki değiştiren her komut imzalı R4 onayı ister (Touch ID ya da oturum parolası).
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path

from infrastructure import backup
from infrastructure.backup import tombstones
from kernel import bootstrap
from kernel import contracts as C
from kernel.capability_factory import tools
from kernel.clock import Clock
from kernel.gateways.action import ActionGateway, GatewayError
from kernel.guardian import audit, control, payloads, registry, risk, signer, stop
from kernel.guardian.approval import ApprovalRejected
from kernel.guardian.budget import ROOT as BUDGET_ROOT
from kernel.guardian.budget import Budget
from kernel.guardian.keys import Keys, KeyStore, WrongKey, keystore_for
from kernel.pulse import GoalRejected, Pulse
from kernel.storage import IntegrityFailure, check_integrity, connect, default_db_path, tx
from kernel.storage.migrate import migrate, schema_version


class App:
    def __init__(self, home: Path):
        self.home, self.clock = home, Clock()
        self.store: KeyStore = keystore_for(home)
        self._conn = None

    @property
    def conn(self):
        if self._conn is None:
            self._conn = connect(self.home / "control.db")
        return self._conn

    @property
    def keys(self) -> Keys:
        return Keys(self.conn, self.clock, self.store)

    @property
    def gateway(self) -> ActionGateway:
        tools.load_extra_adapters()
        return ActionGateway(self.conn, self.clock, self.keys, Pulse(self.conn, self.clock), self.home)

    def signer(self):
        return signer.signer_for(self.home)

    def control(self, kind: str, payload: dict, summary: str) -> None:
        """Kontrol düzlemi değişikliği: iste → özetini göster → imzala (kimlik doğrulama) → uygula."""
        ch = control.request(self.conn, self.clock, kind, payload, requested_by="user:cli")
        print(f"Kontrol düzlemi değişikliği (R4): {summary}\n  istek: {ch['change_id']}\n  özet:  {ch['binding_hash']}")
        s = self.signer()
        signed = s.sign(control.template(self.conn, self.clock, ch["change_id"], s.device_id), reason=f"MENTIS: {summary}")
        control.apply(self.conn, self.clock, ch["change_id"], signed)
        print("Uygulandı.")


def chf(rappen: int | None) -> str:
    return "—" if rappen is None else f"CHF {rappen / 100:.2f}"


# ---------------------------------------------------------------- komutlar
def cmd_init(app: App, a):
    s = None
    device = None
    if os.environ.get("MENTIS_TEST_SIGNER_KEY") and os.environ.get("MENTIS_TEST_MODE") == "1":
        device = json.loads(Path(os.environ["MENTIS_TEST_DEVICE_JSON"]).read_text())
    else:
        app.home.mkdir(parents=True, exist_ok=True, mode=0o700)
        s = signer.HelperSigner(app.home / ("device-auto.key" if a.autonomous else "device.key"), presence=not a.autonomous)
        caps = s.capabilities()
        if not caps.get("secure_enclave"):
            sys.exit("Bu Mac'te Secure Enclave kullanılamıyor; onay cihazı kurulamadı.")
        device = s.enroll()
    profile = "AUTONOMOUS" if a.autonomous else "STRICT"
    recovery = bootstrap.init(app.home, app.store, app.clock, device=device, profile=profile)
    print(f"MENTIS kuruldu: {app.home}\nOnay cihazı: {device['device_id']} ({device['kind']}) · onay kipi: {profile}\n")
    if a.recovery_key_file:                                   # anahtar ekrana/oturum kaydına düşmesin diye dosyaya (0600) yazılır
        f = Path(a.recovery_key_file)
        fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "w") as fh:
            fh.write("MENTIS KURTARMA ANAHTARI — kâğıda yaz, sonra BU DOSYAYI SİL. MENTIS bunu başka hiçbir yerde saklamaz.\n\n" + recovery + "\n")
        print(f"KURTARMA ANAHTARI şu dosyaya yazıldı (yalnızca sen okuyabilirsin): {f}\nKâğıda yaz ve dosyayı sil; dosya durdukça `mentis status` uyarır.")
        return
    print("KURTARMA ANAHTARI — yalnızca ŞİMDİ gösterilir, MENTIS bunu hiçbir yerde saklamaz:\n")
    print(f"    {recovery}\n")
    print("Kâğıda yaz ve Mac'ten ayrı bir yerde sakla. Bu anahtar da kaybolursa şifreli yedekler geri getirilemez.")


def cmd_profile(app: App, a):
    if a.sub == "show":
        t = risk.active(app.conn)
        print(f"Onay kipi: {t.profile} · politika: {t.policy_version}")
        for r, c in t.approval["classes"].items():
            print(f"  {r}: onay={c['approval']}, kimlik doğrulama={'evet' if c['user_presence'] else 'hayır'}")
    else:
        app.control("profile.set", {"profile": a.profile}, f"onay kipi → {a.profile}")


def cmd_migrate(app: App, a):
    r = migrate(app.home / "control.db")
    print(f"Şema sürümü {r['from']} → {r['to']}" + (f" (göç öncesi kopya: {r['snapshot']})" if r["snapshot"] else ""))


def cmd_yetenek(app: App, a):
    """Yetenek adayları (ADR-148): MENTIS'in kendi ihtiyacından MCP Registry'de bulup kodla değerlendirdiği araçlar. Yalnız okuma; kayıt yetki doğurmaz."""
    from domains.core import autonomy
    from domains.core import capability_discovery as D
    if a.sub == "ihtiyac":
        for n in D.needs(autonomy.work_items(app.conn), app.clock.now_ms()):
            print(f"{n['terim']:<20} {n['sayi']:>3} iddia  kanıt: {', '.join(n['kanit'])}")
        return
    rows = sorted(D.candidates(app.conn), key=lambda c: -c.get("puan", 0))[: a.n]
    if not rows:
        print("Henüz değerlendirilmiş aday yok (ihtiyaç yoksa keşif de yok).")
    for c in rows:
        print(f"{c['puan']:>3}  {c['ad']} {c['surum']} · {c['kimlik']} · ihtiyaç {c.get('ihtiyac')} · {c['durum']}\n     {c['aciklama'][:140]}"
              + (f"\n     plan: {c['bagdastirici_plani'][:160]}" if c.get("bagdastirici_plani") else ""))


def cmd_kaynak(app: App, a):
    """Kaynak koruması (ADR-145): seviye, ölçüm, MENTIS süreç ağacı ve kendi büyük dosyaları. Yalnız rapor: hiçbir şey silinmez, süreç kapatılmaz."""
    from kernel import resources as R
    m = R.probe(app.home)
    t = R.thresholds(app.home)
    lvl, why = R.level_of(m, t)
    gb = lambda b: f"{b / 2**30:.2f} GiB"                                    # noqa: E731
    print(f"Seviye: {lvl}" + (f" ({'; '.join(why)})" if why else ""))
    print(f"Disk boş: {m.get('disk_free_gib')} GiB · swap dolu: %{m.get('swap_used_pct')} · bellek seviyesi: {m.get('mem_level')} (ölçülemeyen: None, sıfır sayılmaz)")
    root = R.daemon_pid(app.home)
    tree = R.own_tree(root) if root else {"processes": 0, "rss_mb": 0, "heavy": 0, "detail": []}
    print(f"MENTIS süreç ağacı (çekirdek pid {root}): {tree['processes']} süreç, RSS {tree['rss_mb']} MB, ağır alt süreç {tree['heavy']} "
          f"(tavan NORMAL {R.HEAVY_CAP['NORMAL']} / BASKI {R.HEAVY_CAP['BASKI']} / KRITIK {R.HEAVY_CAP['KRITIK']}); sıkıştırılmış bellek ölçülmedi")
    for d in tree["detail"][:15]:
        print(f"  {d['pid']} ← {d['ppid']} · {d['rss_mb']} MB · {d['komut']}")
    h = R.hygiene(app.home)
    print(f"Ev dizini {gb(h['home_bytes'])} · WAL {gb(h['wal_bytes'])} · günlükler {gb(h['logs_bytes'])}. En büyük dosyalar (yalnız rapor):")
    for size, rel in h["largest"]:
        print(f"  {gb(size)}  {rel}")
    print(f"Eşikler: {json.dumps(t, ensure_ascii=False)} (değiştirmek: {app.home}/kaynak-esikleri.json)")
    from kernel import accounting
    b = accounting.breakdown(app.conn, app.clock.now_ms() - 24 * 3_600_000)["toplam"]
    f = lambda v: "ölçülmedi" if v is None else v                              # noqa: E731
    print(f"Model tüketimi (24 saat): sayılan girdi {b['sayilan_girdi']} (pay muhasebesi) · arka plan/ikincil model girdisi {f(b['ikincil_girdi'])} (paya girmez) · "
          f"liste fiyatı eşdeğeri USD {f(b['liste_usd'])} (ödenen değil) · kayıtlı gerçek gider CHF {f(b['gercek_chf'])} · dökümsüz çağrı {b['olculmeyen_cagri']}")


def cmd_status(app: App, a):
    conn = app.conn
    check_integrity(conn)
    print(f"Ev dizini: {app.home}\nŞema sürümü: {schema_version(conn)} · denetim kaydı: {audit.verify(conn)} satır, zincir sağlam")
    t = risk.active(conn)
    print(f"Politika: {t.policy_version}" + ("  [DİKKAT: risk_rules.yaml değişmiş; `mentis rules accept` onayı bekliyor]" if risk.file_differs(conn) else ""))
    stops = stop.active(conn)
    print("Durdurma: " + (", ".join(f"{s['level']}:{s['target']}" for s in stops) if stops else "yok"))
    for label, q in (("Görevler", "SELECT state, COUNT(*) n FROM tasks GROUP BY state"), ("Eylemler", "SELECT state, COUNT(*) n FROM actions GROUP BY state")):
        print(f"{label}: " + (", ".join(f"{r['state']}={r['n']}" for r in conn.execute(q)) or "yok"))
    b = Budget(conn, app.clock).status()
    print(f"Bütçe {b['period']}: kök {chf(b['root_limit_rappen'])}, sabit {chf(b['fixed_rappen'])}, rezerve {chf(b['reserved_rappen'])}, "
          f"harcanan {chf(b['spent_rappen'])}, kalan {chf(b['available_rappen'])}")
    for f in app.home.glob("KURTARMA-ANAHTARI*"):
        print(f"UYARI: kurtarma anahtarı dosyası hâlâ duruyor: {f} — kâğıda yaz ve sil.")
    print(f"Onay kipi: {t.profile}")
    lb = conn.execute("SELECT value FROM meta WHERE key='last_backup'").fetchone()
    print("Son yedek: " + (json.loads(lb["value"])["at"] if lb else "YOK"))


def cmd_task(app: App, a):
    pulse = Pulse(app.conn, app.clock)
    if a.sub == "create":
        rec = C.load_yaml(a.file)
        out = pulse.create_task(rec, agent_id=a.agent, actor="user:cli")
        print(f"Görev oluşturuldu: {out['task_id']} (CREATED). Guardian'ın kaydettiği etkiler: {sorted(registry.task_effects(app.conn, out['task_id']))}")
    elif a.sub == "list":
        for r in app.conn.execute("SELECT task_id, state, state_version, agent_id, project_id FROM tasks ORDER BY created_ms"):
            print(f"{r['task_id']}  {r['state']:<18} v{r['state_version']:<3} {r['agent_id']}  {r['project_id']}")
    else:
        print(json.dumps(pulse.get_task(a.id) | {"_runtime": pulse.runtime(a.id)}, ensure_ascii=False, indent=2))


def describe_action(app: App, action_id: str) -> str:
    gw = app.gateway
    v, rec = gw.view(action_id), gw.get(action_id)
    payload = payloads.get(app.conn, app.keys, rec["operation"]["encrypted_payload_ref"])
    preview = json.dumps(payload, ensure_ascii=False, indent=1)
    return (f"Eylem {action_id}\n  araç: {v['tool']}   hedef: {v['target_ref']}   risk: {v['risk']}\n"
            f"  görev: {v['task_id']}   ajan: {rec['requested_by']['agent_id']}\n"
            f"  kurallar: {rec['guardian_assessment']['matched_rules']}\n  neden onay: {v['reason']}\n"
            f"  içerik özeti: {rec['operation']['canonical_payload_hash']}\n"
            f"  içeriğin TAMAMI ({len(preview)} karakter):\n{preview}")


def cmd_approvals(app: App, a):
    rows = app.conn.execute("SELECT action_id FROM actions WHERE state='WAITING_APPROVAL' ORDER BY created_ms").fetchall()
    pend = app.conn.execute("SELECT change_id, kind FROM control_changes WHERE state='PENDING' ORDER BY created_ms").fetchall()
    if not rows and not pend:
        print("Onay bekleyen eylem yok.")
    for r in rows:
        print(describe_action(app, r["action_id"]) + "\n")
    for r in pend:
        print(f"Bekleyen kontrol değişikliği {r['change_id']}: {r['kind']} (yalnızca isteyen komut tamamlar)")


def cmd_approve(app: App, a):
    if a.action_id.startswith("ACT-MODEL-"):                 # model çağrısı onayı
        from kernel.gateways.model import ModelGateway
        mg = ModelGateway(app.conn, app.clock, app.keys, Pulse(app.conn, app.clock), app.home)
        v = mg.view(a.action_id)
        print(f"Model çağrısı {a.action_id}\n  sağlayıcı/model: {v['provider_id']}/{v['model']} · veri sınıfı: {v['data_class']} · tahmini maliyet: {chf(v['est_cost_rappen'])}\n  neden onay: {v['reason']}")
        s = app.signer()
        print(f"Onaylandı: {mg.approve(a.action_id, s.sign(mg.approval_template(a.action_id, s.device_id), reason='MENTIS: model çağrısı'))['state']}")
        return
    gw = app.gateway
    print(describe_action(app, a.action_id))
    s = app.signer()
    v = gw.view(a.action_id)
    signed = s.sign(gw.approval_template(a.action_id, s.device_id), reason=f"MENTIS: {v['tool']} → {v['target_ref']} ({v['risk']})")
    out = gw.approve(a.action_id, signed)
    print(f"Onaylandı ve tüketildi: {out['state']}")


def cmd_reject(app: App, a):
    print(f"Reddedildi: {app.gateway.reject(a.action_id, actor='user:cli')['state']}")


def cmd_permission(app: App, a):
    if a.sub == "grant":
        rec = C.load_yaml(a.file)
        C.validate("permission", rec)
        have = app.conn.execute("SELECT revoked_ms FROM permissions WHERE permission_id=? AND version=?", (rec.get("permission_id"), rec.get("version"))).fetchone()
        if have is not None:                                  # aynı sürüm zaten kayıtlı: istek açılmaz, yığın izi yerine açık bir ileti
            print(f"Zaten kayıtlı: {rec['permission_id']} v{rec['version']} ({'geçerli' if have['revoked_ms'] is None else 'iptal edilmiş'}). Değiştirmek için sürümü artır.")
            return
        app.control("permission.grant", {"record": rec}, f"izin ver: {rec['permission_id']} v{rec['version']} → {rec['actions_allowed']} @ {rec['resource']['targets']}")
    elif a.sub == "revoke":
        r = tombstones.revoke(app.conn, app.clock, app.keys, app.home, kind="permission", record_id=a.id, actor="user:cli", reason=a.reason)
        print(f"İptal edildi ({r['rows']} kayıt)." + ("" if r["mirrored_to_backup_target"] else " UYARI: iptal kaydı yedek hedefine yazılamadı; hedef bağlıyken `mentis backup create` çalıştır."))
    else:
        for p in registry.active_permissions(app.conn):
            print(f"{p['permission_id']} v{p['version']}  {p['resource']['provider']}  {p['actions_allowed']}  hedefler={p['resource']['targets']}  "
                  f"tavan={p['limits']['auto_risk_ceiling']}  bitiş={p['validity']['until']}")


def cmd_device(app: App, a):
    if a.sub == "list":
        for d in app.conn.execute("SELECT * FROM devices ORDER BY enrolled_ms"):
            print(f"{d['device_id']}  {d['kind']}  kullanıcı_varlığı={bool(d['presence_bound'])}  " + ("İPTAL" if d["revoked_ms"] else "geçerli"))
    else:
        r = tombstones.revoke(app.conn, app.clock, app.keys, app.home, kind="device", record_id=a.id, actor="user:cli", reason="kullanıcı iptal etti")
        print(f"Cihaz iptal edildi ({r['rows']} kayıt). Bu cihazın imzaladığı onaylar artık kabul edilmez.")


def cmd_project(app: App, a):
    root = str(Path(a.root).resolve())
    app.control("project.register", {"project_id": a.id, "root_path": root}, f"proje kökü: {a.id} → {root}")


def cmd_goal(app: App, a):
    if a.sub == "add":
        rec = C.load_yaml(a.file)
        app.control("goal.register", {"record": rec}, f"hedef: {rec.get('goal_id')} v{rec.get('version')} [{rec.get('domain')}] {str(rec.get('objective'))[:80]}")
        return
    for r in app.conn.execute("SELECT g.record_json, (SELECT COUNT(*) FROM tasks t WHERE t.goal_id=g.goal_id) n FROM goals g ORDER BY g.goal_id"):
        g = json.loads(r["record_json"])
        print(f"{g['goal_id']:<24} {g['domain']:<10} {g['status']:<8} v{g['version']} görev={r['n']:<4} {g['objective'][:90]}")
    orphan = app.conn.execute("SELECT goal_id, COUNT(*) n FROM tasks WHERE goal_id NOT IN (SELECT goal_id FROM goals) GROUP BY 1").fetchall()
    for o in orphan:
        print(f"{o['goal_id']:<24} KAYITSIZ   (eski kayıt) görev={o['n']}")


def cmd_calis(app: App, a):
    """Çalışma hattı (ADR-093): bir kaynağın tamamını öğren. `al <dizin> --ad <ad>`: dizindeki altyazı (.vtt) ve bilgi (.info.json) dosyalarını alır;
    `durum`: ilerleme. Notları ve sentezi öğrenme ritmi kendiliğinden üretir."""
    from domains.core import captions, study
    if a.sub == "sicil":
        for r in study.registry(app.conn):
            print(f"{r['collection']}: {r['videos']} video · tam döküm {r['full_transcript']} · altyazısız {r['no_captions']} · ön elemeden geçen {r['triaged']} · paketlenen {r['packed']} · bekleyen {r['waiting']}\n"
                  f"   not paketi {r['note_packs']} · yöntem {r['playbooks']} · ilke {r['principles']} · işte kullanılan {r['used_in_work']} · bağımsız doğrulanan {r['independently_verified']} · beceri taslağı {r['skill_drafts']} · sınanmış beceri {r['skills']}"
                  + (f"\n   konular: {', '.join(f'{k} {v}' for k, v in list(r['topics'].items())[:8])} · güncelliğe duyarlı {r['date_sensitive']}" if r["topics"] else ""))
        return
    if a.sub == "yonlendir":                                 # ADR-117: hiç başlamamış Claude not görevleri iptal edilir; sıradaki koşuda yönlendirmeyle yeniden açılır
        from domains.evolution import model_policy
        from kernel.gateways import model as _m
        from kernel.pulse import Pulse
        if not model_policy.available(app.conn, "openai_codex_cli", app.clock.now_ms()):
            raise SystemExit("Codex kullanılabilir değil (kayıt, izin ya da pay): önce tools/codex_izni.sh")
        pulse, n = Pulse(app.conn, app.clock), 0
        for r in app.conn.execute("SELECT p.task_id, t.record_json FROM study_packs p JOIN tasks t ON t.task_id=p.task_id WHERE p.level<2 AND t.state='READY' AND t.lease_owner IS NULL "
                                  "AND NOT EXISTS (SELECT 1 FROM model_calls m WHERE m.task_id=t.task_id)").fetchall():
            if _m.claude_bound((json.loads(r["record_json"]).get("inputs") or {}).get("plan")):
                pulse.transition(r["task_id"], "CANCELLED", actor="user:cli", system=True, reason="Codex'e yönlendirilmek üzere iptal (hiç çalışmadı; deneme hakkından sayılmaz)")
                n += 1
        app.conn.commit()
        print(f"{n} hiç başlamamış not görevi iptal edildi; sıradaki öğrenme koşusunda yönlendirmeyle yeniden açılacak.")
        return
    if a.sub == "dalga":
        r = study.pack_wave(app.conn, app.clock, app.keys, study.slug(a.ad), a.oran)
        app.conn.commit()
        print(r)
        return
    if a.sub == "durum":
        for s in study.status(app.conn):
            lv = s["levels"]
            print(f"{s['collection']}: {s['videos']} video ({s['missing']} altyazısız) · not {lv[0]['done']}/{lv[0]['total']}" + (f" ({lv[0]['failed']} başarısız)" if lv[0]["failed"] else "")
                  + f" · ara sentez {lv[1]['done']}/{lv[1]['total']} · büyük sentez {lv[2]['done']}/{lv[2]['total']} · harcanan CHF {s['spent_chf']:.2f}")
        return
    d, vids = Path(a.dizin), []
    for info in sorted(d.glob("*.info.json")):
        j = json.loads(info.read_text(encoding="utf-8"))
        vid = j["id"]
        vtts = sorted(d.glob(f"{vid}.*.vtt"), key=lambda p: ("orig" in p.name, p.name))          # elle yazılmış altyazı varsa o; yoksa özgün otomatik
        text = captions.plain_text(vtts[-1].read_text(encoding="utf-8", errors="replace")) if vtts else ""
        day = str(j.get("upload_date") or "")
        vids.append({"id": vid, "title": str(j.get("title") or vid)[:200], "url": j.get("webpage_url") or f"https://www.youtube.com/watch?v={vid}",
                     "date": f"{day[:4]}-{day[4:6]}-{day[6:]}" if len(day) == 8 else "", "text": text, "duration": j.get("duration"), "description": str(j.get("description") or "")})
    if not vids:
        raise SystemExit("Dizinde .info.json dosyası yok")
    if a.on_eleme:
        r = study.ingest_videos(app.conn, app.clock, app.keys, a.ad, vids)
        app.conn.commit()
        print(f"Kaydedildi: {r['videos']} videonun tam dökümü; {r['missing']} videonun altyazısı yok. Önce karar modeli her videoya konu ve değer puanı verecek, sonra en değerli %30 not edilecek (mentis calis sicil).")
        return
    try:
        r = study.ingest(app.conn, app.clock, app.keys, a.ad, vids)
    except ValueError as e:
        raise SystemExit(str(e)) from e
    app.conn.commit()
    print(f"Alındı: {r['videos']} video altyazısı {r['packs']} pakette; {r['missing']} videonun altyazısı yok. Notlar öğrenme ritminde yazılacak (mentis calis durum).")
    if r["estimate"]:
        print("Maliyet hesabı (fiyat tablosuyla tahmin; abonelikte ek nakit çıkışı olmayabilir):")
        for k, v in r["estimate"].items():
            print(f"  CHF {v:>6.2f}  {k}")


def cmd_yontem(app: App, a):
    """Yöntem kitaplığı (ADR-096): `ara "<sorgu>"` işe en ilgili yöntemleri gösterir; `damit` yazılmış çalışma notlarını yeniden tarar (model çağırmaz);
    `kullanim` hangi öğrenilen bilginin işlerde anıldığını gösterir."""
    from apps.cli import yap
    from domains.core import playbooks
    if a.sub == "beceri":
        from domains.core import skills
        print(skills.summary_line(app.conn))
        for r in skills.listing(app.conn):
            c = r["card"]
            print(f"\n{r['skill_id']} · {r['status']} · kısıt: {c['constraint']} · {c['title']}\n   amaç: {c['purpose']}\n   uygun: {c['applies']}\n   adımlar: " + " → ".join(c["steps"])[:600]
                  + f"\n   sınama: {c['test_plan'][:300]}\n   başarı: {c['success']} · durma: {c['stop']}\n   güncellik: {c['freshness'][:300]}")
        return
    if a.sub == "ara":
        for r in playbooks.search(app.conn, " ".join(a.text), a.n):
            print(f"{r['playbook_id']} · {r['title']}\n   {r['method'][:400]}\n   {r['url']}")
    elif a.sub == "kullanim":
        print(playbooks.summary_line(app.conn))
    else:
        n = 0
        from kernel import content
        for r in app.conn.execute("SELECT p.task_id, p.collection, p.input_items_json FROM study_packs p JOIN tasks t ON t.task_id=p.task_id WHERE p.level=0 AND t.state='COMPLETED'").fetchall():
            body = "\n".join(content.read_internal(app.conn, app.keys, i) for i in json.loads(r["input_items_json"]))
            n += playbooks.store(app.conn, app.clock, r["collection"], r["task_id"], yap.last_output(app, r["task_id"]) or "", playbooks.dates_from_pack(body))
        app.conn.commit()
        f = playbooks.freshness(app.conn, app.clock.now_ms())
        print(f"{n} yeni yöntem kitaplığa eklendi; toplam {f['total']}; tarihi bilinen {f['dated']}, {playbooks.STALE_MONTHS} aydan eski {f['stale']}")


def cmd_karar(app: App, a):
    """Odak ve karar kaydı (ADR-109): `odak` son odak kayıtlarını, `liste` kararları gösterir; `ekle` bir kararı dayanağıyla kaydeder; `kapat` sonucunu ve dersini yazar."""
    import time

    from domains.core import focus
    if a.sub == "ekle":
        did = focus.add_decision(app.conn, app.clock, {"baslik": a.baslik, "secenekler": a.secenek, "secilen": a.secilen, "neden": a.neden, "varsayimlar": a.varsayim or [], "beklenen": a.beklenen,
                                                       "gozden_gecirme_gun": a.gun}, actor="user:cli")
        app.conn.commit()
        print(f"Kaydedildi: {did}" if did else "Kaydedilmedi: başlık, en az iki seçenek, seçilen yol ve neden gerekli (ya da aynı karar bugün zaten kayıtlı).")
    elif a.sub == "kapat":
        ok = focus.close_decision(app.conn, app.clock, a.kimlik, a.sonuc, a.ders)
        app.conn.commit()
        print("Sonuç ve ders kaydedildi." if ok else "Kapatılamadı: kimlik bulunamadı, karar zaten kapalı ya da metin çok kısa.")
    else:
        d = focus.listing(app.conn)
        if a.sub == "odak":
            for f in d["focus"]:
                print(f"{time.strftime('%d.%m %H:%M', time.localtime(f['created_ms'] / 1000))} · evre: {f['phase']}\n   en değerli: {' | '.join(json.loads(f['top_json']))}\n   bırakılacak: {f['drop_text']}\n"
                      f"   gerekçe: {f['reason']}\n   ölçüt: {f['metric']}\n   önceki odağa ne oldu: {f['prior_outcome']}")
            print(f"{len(d['focus'])} odak kaydı." if d["focus"] else "Henüz odak kaydı yok; ilk öz değerlendirmede yazılacak.")
        else:
            for k in d["decisions"]:
                print(f"{k['decision_id']} · {time.strftime('%d.%m.%Y', time.localtime(k['created_ms'] / 1000))} · {'kapalı' if k['closed_ms'] else 'açık'} · {k['title']}\n   seçilen: {k['chosen']}\n   neden: {k['reason']}"
                      + (f"\n   sonuç: {k['outcome']}\n   ders: {k['lesson']}" if k["closed_ms"] else f"\n   beklenen: {k['expected']} · gözden geçirme: {time.strftime('%d.%m.%Y', time.localtime(k['review_at_ms'] / 1000))}"))
            print(f"{len(d['decisions'])} karar.")


def cmd_ogren(app: App, a):
    """Kullanıcı müfredata soru ekler (`mentis ogren "soru" --alan para --neden "..."`). Kullanıcının sorusu sıranın başına geçer; yine yalnız herkese açık
    bilgi araştırılır ve soru kişisel bilgi taşıyamaz. Ekleme yetki ya da tavan doğurmaz."""
    from domains.ventures import research
    added, bad = research.add_items(app.conn, app.clock, [{"track": a.alan, "question": " ".join(a.text), "why": a.neden}], origin="USER", actor="user:cli")
    app.conn.commit()
    print("Müfredata eklendi; sıradaki öğrenme koşusunda öncelikle araştırılacak." if added else f"Eklenmedi: {', '.join(bad)}")


def cmd_fikir(app: App, a):
    """Kullanıcı aklındakini paylaşır: fikir kaynaklı olarak hafızaya yazılır; strateji ve `mentis yap` onu kanıt olarak görür."""
    from domains.core import ideas
    if a.sil:
        from kernel.memory import Memory
        if not any(r["record_id"] == a.sil for r in ideas.listing(app.conn, app.keys)):
            raise SystemExit(f"Böyle bir fikir kaydı yok: {a.sil}")
        Memory(app.conn, app.clock, app.keys, app.home).delete(a.sil, actor="user:cli")
        print(f"Silindi: {a.sil} (kalıcı; yedekten dönüşte geri gelmez)")
        return
    if a.json:                                               # panel için: bütün fikirler durumlarıyla (yalnız yerel)
        print(json.dumps(ideas.board(app.conn, app.keys), ensure_ascii=False))
        return
    if a.asama:
        try:
            ideas.set_stage(app.conn, app.clock, a.asama[0], a.asama[1].upper(), actor=a.kim, note=a.acik or "")
        except ideas.IdeaError as e:
            raise SystemExit(str(e)) from e
        app.conn.commit()
        print(f"{a.asama[0]} → {ideas.STAGE_TR[a.asama[1].upper()]}")
        return
    if a.stdin:
        a.text = [sys.stdin.read()]
    if a.liste or not a.text:
        rows = ideas.listing(app.conn, app.keys)
        for r in rows:
            print(f"{r['subject_key'][6:21]}  {r['record_id']}  {' '.join(r['text'].split())[:150]}")
        print(f"{len(rows)} fikir kayıtlı. Yeni fikir: mentis fikir \"...\" · silmek: mentis fikir --sil <kayıt>" if rows else 'Henüz fikir yok. Örnek: mentis fikir "..."')
        return
    try:
        r = ideas.capture(app.conn, app.clock, app.keys, app.home, " ".join(a.text), kind=a.tur, intent=a.niyet, actor=a.kim)
    except ideas.IdeaError as e:
        raise SystemExit(str(e)) from e
    print(f"Kaydedildi: {r['record_id']} ({r['subject_key']}) · tür: {r['kind']} · niyet: {r['intent']} · aşama: {ideas.STAGE_TR[r['stage']]}\nBu bir talimat değil; sistemi bir işe yetkilendirmez. Strateji ve `mentis yap` bunu senin sözün olarak görür.")


def cmd_yama(app: App, a):
    """Yama önerisi (ADR-142): MENTIS kendi kaydettiği teknik sorun için izole kopyada yama ve test üretir; bağımsız gizli kabul testi
    değerlendirir. Sonuç öneridir: hiçbir ağaca uygulanmaz. Gizli testleri akıl hocası (ADR-089) kurar; model ve işçi görmez."""
    import shutil
    import subprocess

    from apps.cli import yap
    from apps.cli.yap import ROOT
    from domains.core import selfreview
    from domains.evolution import patchwork as P
    from kernel.ids import new_id
    if a.sub == "gizli":
        d = app.home / P.HIDDEN_ROOT / a.ref
        if d.exists():
            raise SystemExit(f"gizli test kümesi zaten var (üzerine yazılmaz): {a.ref}")
        files = [Path(f) for f in a.files]
        if not files or any(not f.name.startswith("test_") or f.suffix != ".py" or not f.is_file() for f in files):
            raise SystemExit("yalnız test_*.py dosyaları")
        d.mkdir(parents=True)
        for f in files:
            shutil.copy2(f, d / f.name)
            (d / f.name).chmod(0o400)
        print(f"Gizli test kümesi kuruldu: {a.ref} · özet {P.hidden_sha({f.name: (d / f.name).read_text(encoding='utf-8') for f in files})}")
        return
    if a.sub == "oner":
        reqs = selfreview.help_requests(app.conn)
        if not 1 <= a.yardim <= len(reqs):
            raise SystemExit(f"yardım isteği yok: {a.yardim} (mentis gelisim sorular)")
        h = reqs[a.yardim - 1]
        problem = f"{h['konu']}: {h['soru']}"                         # MENTIS'in kendi sözü; teşhis eklenmez
        P.hidden_set(app.home, a.gizli, a.sha)                            # özet tutmuyorsa görev açılmaz
        base = a.taban or subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
        tid = f"TASK-YAMA-{new_id('Y')[2:12]}"
        rec = yap.task_record(tid, f"Yama önerisi: {h['konu']}"[:300], P.task_plan(a.deneme, provider_id=a.provider), ["model_call"])
        import shlex
        rec["inputs"]["patch"] = {"problem": problem, "criterion": a.olcut, "base_rev": base, "hidden_ref": a.gizli, "hidden_sha256": a.sha,
                                  "visible": shlex.split(a.gorunur or ""),
                                  "help_request": {"no": a.yardim, "task": h.get("task"), "at_ms": h.get("at_ms")}}
        Pulse(app.conn, app.clock).create_task(rec, agent_id="sample_agent", actor="user:cli")
        app.conn.commit()
        print(f"Görev açıldı: {tid} (taban {base[:12]}). MENTIS kendi çalışanında yürütür; durum: mentis yama durum {tid}")
        return
    if a.sub == "durum":
        d = P.task_dir(app.home, a.task)
        st = app.conn.execute("SELECT state FROM tasks WHERE task_id=?", (a.task,)).fetchone()
        print(f"{a.task}: {st[0] if st else 'yok'}")
        from domains.evolution import autoeng
        pv = autoeng.provenance(app.conn, a.task)
        print(f"  köken: {pv['baslatan']} · {'MENTIS kendi başlattı (' + str(pv['kosu']) + ' · ' + str(pv.get('asama')) + ')' if pv['mentis_baslatti'] else 'MENTIS başarısı SAYILMAZ (kullanıcı/dış başlatma)'}")
        for r in app.conn.execute("SELECT kind, decision, reason FROM audit_log WHERE subject=? AND kind LIKE 'patch.%' ORDER BY seq", (a.task,)):
            print(f"  {r['kind']} {r['decision']}: {r['reason']}")
        cost = app.conn.execute("SELECT COUNT(*), COALESCE(SUM(input_tokens),0), COALESCE(SUM(output_tokens),0) FROM model_calls WHERE task_id=?", (a.task,)).fetchone()
        print(f"  model çağrısı: {cost[0]} · girdi {cost[1]} · çıktı {cost[2]} belirteç")
        if (d / "oneri.diff").exists():
            print(f"  ÖNERİ (uygulanmadı): {d / 'oneri.diff'} · teşhis: {d / 'teshis.md'}")


def cmd_gelisim(app: App, a):
    """Öz değerlendirme: MENTIS kendi gelişim önerilerini üretir; sen kabul ya da reddedersin. Öneri iş başlatmaz."""
    from apps.cli import yap
    from domains.core import selfreview
    from kernel.ids import new_id
    if a.sub == "oner":
        tid = f"TASK-OZ-{new_id('O')[2:12]}"
        Pulse(app.conn, app.clock).create_task(yap.task_record(tid, "Öz değerlendirme: MENTIS kendi gelişim önerilerini üretir", selfreview.task_plan(a.n, provider_id=a.provider, model=a.model), ["model_call"]),
                                             agent_id="sample_agent", actor="user:cli")
        print("MENTIS kendine bakıyor…", flush=True)
        if yap.run_tasks(app, [tid])[tid] != "COMPLETED":
            raise SystemExit(f"Öz değerlendirme başarısız: {yap.why_failed(app, tid)}")
        good, bad = selfreview.parse(yap.last_output(app, tid) or "")
        n = selfreview.store(app.conn, app.clock, good, task_id=tid, actor=f"agent:sample_agent:{tid}")
        from domains.ventures import research
        added, rej = research.add_items(app.conn, app.clock, selfreview.parse_learning(yap.last_output(app, tid) or ""), origin="SYSTEM", actor=f"agent:sample_agent:{tid}")
        from domains.core import focus
        fr = focus.store_from_review(app.conn, app.clock, yap.last_output(app, tid) or "", task_id=tid)       # elle koşuda da odak ve karar kaydı yazılır (ADR-109)
        print("  odak kaydı yazıldı (mentis karar odak)" if fr["focus"] else "  ODAK YAZILMADI: çıktıda geçerli odak yok")
        app.conn.commit()
        print(f"MENTIS kendi müfredatına {added} öğrenme sorusu ekledi" + (f" ({len(rej)} reddedildi: {', '.join(sorted(set(rej)))})" if rej else "") + ".")
        for b in bad:
            print(f"  atıldı — {b}")
        cost = app.conn.execute("SELECT COALESCE(SUM(actual_cost_rappen),0) FROM model_calls WHERE task_id=?", (tid,)).fetchone()[0]
        print(f"{n} yeni gelişim önerisi kaydedildi, {len(bad)} atıldı. Maliyet CHF {cost / 100:.2f}.\n")
    elif a.sub == "sorular":
        import datetime
        rows = selfreview.help_requests(app.conn)
        for i, r in enumerate(rows, 1):
            print(f"{i}. [{datetime.datetime.fromtimestamp(r['at_ms'] / 1000):%d.%m %H:%M}] {r['konu']} — {'yanıtlandı' if r.get('durum') == 'YANITLANDI' else 'AÇIK'}\n   {r['soru']}"
                  + (f"\n   YANIT: {r['yanit']}" if r.get("yanit") else ""))
        print(f"{len(rows)} soru." if rows else "MENTIS henüz akıl hocasına soru bırakmadı.")
        return
    elif a.sub == "yanitla":
        try:
            r = selfreview.answer_help(app.conn, app.clock, a.no, " ".join(a.text))
        except selfreview.SelfReviewError as e:
            raise SystemExit(str(e)) from e
        app.conn.commit()
        print(f"Yanıtlandı: {r['konu']}. MENTIS bunu bir sonraki öz değerlendirmesinde okuyacak.")
        return
    elif a.sub == "harita":
        print(f"{'alan':<44}{'kaynaklı ilke':>14}{'zayıf':>7}{'araştırılan':>13}{'sırada':>8}")
        for x in selfreview.competency_map(app.conn):
            print(f"{x['name']:<44}{x['sourced']:>14}{x['weak']:>7}{x['researched']:>13}{x['queued']:>8}")
        return
    elif a.sub == "teshis":
        for ln in selfreview.failure_lines(app.conn, limit=20):
            print(ln)
        for w in selfreview.permission_warnings(app.conn, app.clock.now_ms(), days=7):
            print(f"izin uyarısı: {w['permission_id']} " + ("SÜRESİ DOLDU" if w["expired"] else f"{w['days_left']} gün sonra bitiyor") + f" · {w['actions']} · hedef {w['goals']}")
        return
    elif a.sub in ("kabul", "reddet", "yapildi"):
        try:
            selfreview.set_status(app.conn, app.clock, a.id, {"kabul": "KABUL", "reddet": "REDDEDILDI", "yapildi": "YAPILDI"}[a.sub], actor="user:cli")
        except selfreview.SelfReviewError as e:
            raise SystemExit(str(e)) from e
        app.conn.commit()
        print(f"{a.id}: {a.sub}. Bu yalnızca bir işarettir; yetki ya da harcama doğurmaz.")
        return
    TR = {"ONERI": "öneri", "KABUL": "kabul edildi", "YAPILDI": "yapıldı", "REDDEDILDI": "reddedildi"}
    rows = selfreview.listing(app.conn)
    for r in rows:
        x = r["record"]
        print(f"{x['improvement_id']} · {TR[r['status']]} · {x['area']} · efor {x['effort']}\n   {x['title']}\n   neden: {x['why']}\n   beklenen etki: {x['expected_effect']}\n   ilk adım: {x['first_step']}"
              + (f"\n   senden gereken: {x['needs_user']}" if x.get("needs_user") else ""))
    if not rows:
        print("Henüz gelişim önerisi yok. Ürettirmek için: mentis gelisim oner")


def cmd_evrim(app: App, a):
    """Öz değişim hattı (ADR-088): bir yamayı yalıtılmış alanda dener; korunan çekirdeğe dokunmuyorsa ve bütün denetimler geçerse
    ana dala tek commit olarak alır. `geri-al` son öz değişimi geri alır. Yama dışarıdan verilir; bu komut yama üretmez."""
    from domains.evolution import selfchange as S
    from kernel.ids import new_id
    root = Path(__file__).resolve().parents[2]
    py = str(root / ".venv" / "bin" / "python")
    if a.sub == "geri-al":
        r = S.rollback(root)
        print(f"Geri alındı: {r['reverted'][:10]} → yeni commit {r['commit'][:10]}. Hizmeti yeniden başlat." if r["ok"] else f"Geri alınamadı: {r['reason']}")
        raise SystemExit(0 if r["ok"] else 1)
    checks = [[py, "tools/check_spec.py"], [py, "-m", "ruff", "check", "."], [py, "-m", "pytest", "-q", "-p", "no:cacheprovider", "tests"]]
    print("Yama yalıtılmış alanda deneniyor (tam denetim birkaç dakika sürer)…", flush=True)
    try:
        r = S.apply(root, Path(a.patch).read_text(encoding="utf-8"), a.baslik, check_cmds=checks, change_id=new_id("OZ")[3:13])
    except S.SelfChangeError as e:
        raise SystemExit(f"Hat hatası: {e}") from e
    if r["ok"]:
        print(f"Kabul edildi: {r['commit'][:10]} · dosyalar: {', '.join(r['paths'])}\nGeri almak için: mentis evrim geri-al")
    else:
        raise SystemExit(f"Reddedildi ({r['stage']}): {r['reason']}")


def cmd_olcum(app: App, a):
    """Öğrenme ölçümü: aynı soruyu ilkeli ve ilkesiz araştırır, raporları kodla hesaplanan ölçütlerle karşılaştırır (ADR-081)."""
    from apps.cli import arastir, yap
    from domains.evolution import research_eval as E
    from kernel import content
    from kernel.ids import new_id
    if a.sub == "dogruluk":
        pulse = Pulse(app.conn, app.clock)
        rows = app.conn.execute("SELECT m.task_id, m.output_item_id FROM model_calls m WHERE m.state='SUCCEEDED' AND (m.task_id LIKE 'TASK-OGRENME-%' OR m.task_id LIKE 'TASK-ARASTIRMA-%' OR m.task_id LIKE 'TASK-OLCUM-%') "
                                "AND m.task_id LIKE ? AND m.task_id NOT LIKE 'TASK-DOGRULUK-%' ORDER BY m.created_ms DESC LIMIT ?", (a.task or "%", a.n)).fetchall()
        jobs = []
        for r in rows:
            cs = E.claims(content.read_internal(app.conn, app.keys, r["output_item_id"]))
            if len(cs) < 4:
                print(f"{r['task_id']}: denetlenebilir iddia az ({len(cs)}); atlandı")
                continue
            item = content.put(app.conn, app.clock, app.keys, E.verify_block(cs), data_class="PUBLIC", domain="VENTURES", project_id=arastir.PROJECT, origin="DERIVED", trusted=False, source_ref=f"verify:{r['task_id']}")
            tid = f"TASK-DOGRULUK-{new_id('D')[2:10]}"
            rec = yap.task_record(tid, f"Doğruluk denetimi: {r['task_id']}", [{"op": "compute", "steps": 1, "step_ms": 10},
                {"op": "model", "key": "denetim", "purpose": arastir.PURPOSE, "provider_id": "claude_code_research", "model": a.model, "max_output_tokens": 1500, "as": "d", "items": [item], "instruction": E.VERIFY_PROMPT}], ["model_call"])
            rec.update(goal_id=arastir.GOAL, owner_domain="VENTURES", project_id=arastir.PROJECT, resource_policy_ref="VENTURES-ARASTIRMA")
            pulse.create_task(rec, agent_id="sample_agent", actor="user:cli")
            jobs.append((r["task_id"], tid, len(cs)))
        app.conn.commit()
        if not jobs:
            return
        print(f"{len(jobs)} raporun iddiaları bağlantıları açılarak denetleniyor…", flush=True)
        states = yap.run_tasks(app, [j[1] for j in jobs], timeout_s=3000)
        for src, tid, n in jobs:
            acc = E.accuracy(E.parse_verdicts(yap.last_output(app, tid) if states.get(tid) == "COMPLETED" else "", n))
            app.conn.execute("INSERT INTO learning_evals (eval_id, set_id, rule_json, pairs_json, verdict, summary, created_ms) VALUES (?,?,?,?,?,?,?)",
                             (new_id("OLC"), "dogruluk-v1", "{}", json.dumps({"report": src, "verify_task": tid, **acc}), "DOGRULUK", f"{src}: {acc['oran']} / 100 ({acc['denetlenen']} denetlenen iddia)", app.clock.now_ms()))
            from domains.core import principles
            down = principles.apply_accuracy(app.conn, app.clock, src, acc["oran"], actor="user:cli")
            print(f"  {src:<34} doğruluk {acc['oran']}" + (f" → {down} ilke ZAYIF'a düşürüldü" if down else "") + f" · destekliyor {acc['DESTEKLIYOR']} · kısmen {acc['KISMEN']} · desteklemiyor {acc['DESTEKLEMIYOR']} · açılamadı {acc['ACILAMADI']} · yanıtsız {acc['yanitsiz']}")
        app.conn.commit()
        return
    if a.sub == "deney":                                       # ADR-151: yalnız okuma; kolu kendiliğinden değiştirmez
        from domains.evolution import ilke_deneyi
        print(ilke_deneyi.report(app.conn))
        return
    if a.sub == "rapor":
        for r in app.conn.execute("SELECT m.task_id, m.output_item_id FROM model_calls m WHERE (m.task_id LIKE 'TASK-OGRENME-%' OR m.task_id LIKE 'TASK-ARASTIRMA-%' OR m.task_id LIKE 'TASK-OLCUM-%') AND m.state='SUCCEEDED' ORDER BY m.created_ms").fetchall():
            m = E.metrics(content.read_internal(app.conn, app.keys, r["output_item_id"]))
            print(f"{r['task_id']:<34} puan {E.score(m):>5}  alan adı {m['domains']:>2}  birincil {m['primary_links']:>2}  kaynaklı sayı satırı {m['sourced_number_lines']}/{m['number_lines']}  yöntem notu {'var' if m['method_note'] else 'yok'}  bulunamayan {m['not_found_items']}")
        for r in app.conn.execute("SELECT eval_id, set_id, verdict, summary FROM learning_evals ORDER BY created_ms").fetchall():
            print(f"ÖLÇÜM {r['eval_id']} [{r['set_id']}] {r['verdict']}: {r['summary']}")
        return
    s = E.load_set()
    qs, stamp, pairs, ids = s["questions"][:a.n], new_id("L")[2:10], [], []
    pulse = Pulse(app.conn, app.clock)
    for i, q in enumerate(qs):
        for tag, plan in zip(("I", "S"), E.plans(q), strict=True):          # I: ilkeli, S: ilkesiz
            tid = f"TASK-OLCUM-{stamp}-{i}{tag}"
            rec = yap.task_record(tid, f"Ölçüm {s['set_id']} ({'ilkeli' if tag == 'I' else 'ilkesiz'}): {q}", plan, ["model_call"])
            rec.update(goal_id=arastir.GOAL, owner_domain="VENTURES", project_id=arastir.PROJECT, resource_policy_ref="VENTURES-ARASTIRMA")
            pulse.create_task(rec, agent_id="sample_agent", actor="user:cli")
            ids.append(tid)
    print(f"Ölçüm başladı: {len(qs)} soru × 2 koşu (karar kuralı: en az {s['rule']['min_pairs']} çift, eşik ±{s['rule']['margin_points']} puan). Birkaç dakika sürer…", flush=True)
    states = yap.run_tasks(app, ids, timeout_s=3000)
    for i, q in enumerate(qs):
        sc = {}
        for tag in ("I", "S"):
            tid = f"TASK-OLCUM-{stamp}-{i}{tag}"
            text = yap.last_output(app, tid) if states.get(tid) == "COMPLETED" else None
            sc[tag] = E.score(E.metrics(text)) if text else None
        pairs.append({"question": q, "with": sc["I"], "without": sc["S"]})
        print(f"  {i + 1}. ilkeli {sc['I']} · ilkesiz {sc['S']} · {q[:70]}")
    r = E.record(app.conn, app.clock, s["set_id"], s["rule"], pairs, actor="user:cli")
    app.conn.commit()
    cost = app.conn.execute(f"SELECT COALESCE(SUM(actual_cost_rappen),0) FROM model_calls WHERE task_id LIKE 'TASK-OLCUM-{stamp}-%'").fetchone()[0]
    print(f"SONUÇ {r['verdict']}: {r['summary']}. Maliyet CHF {cost / 100:.2f}.\nBu ölçüt raporun doğruluğunu değil, iyi araştırmanın görünür izlerini ölçer.")


def cmd_ilkeler(app: App, a):
    """Öğrenilmiş ilkeler: öğrenme raporlarından damıtılır. `damit` var olan raporları yeniden tarar (model çağırmaz)."""
    from domains.core import principles
    from kernel import content
    if a.sub == "damit":
        n = 0
        for r in app.conn.execute("SELECT m.task_id, m.output_item_id FROM model_calls m WHERE m.task_id LIKE 'TASK-OGRENME-%' AND m.state='SUCCEEDED' ORDER BY m.created_ms").fetchall():
            n += principles.distill(app.conn, app.clock, r["task_id"], content.read_internal(app.conn, app.keys, r["output_item_id"]), actor="user:cli")
        app.conn.commit()
        print(f"{n} yeni ilke damıtıldı.")
    rows = principles.listing(app.conn)
    for p in rows:
        print(f"{p['id']} [{principles.TRACK_TR[p['track']]}; {'kaynaklı' if p['strength'] == 'KAYNAKLI' else 'ZAYIF'}] {p['rule']}\n   dayanak: {p['basis'][:140]}\n   geçerli olmadığı durum: {p['limit'][:160]}")
    print(f"{len(rows)} ilke. " + ", ".join(f"{principles.TRACK_TR[t]}: {v['total']}" for t, v in principles.counts(app.conn).items()))


def cmd_rhythm(app: App, a):
    """Ritimler: sistemin komut beklemeden, zamanı gelince başlattığı işler. Her ritim senin imzalı kaydındır."""
    from kernel import rhythm
    if a.sub == "add":
        rec = C.load_yaml(a.file)
        app.control("rhythm.register", {"record": rec}, f"ritim: {rec.get('rhythm_id')} v{rec.get('version')} → {rec.get('generator')} "
                    f"({(rec.get('cadence') or {}).get('every')}, koşu başına en çok CHF {rec.get('max_cost_rappen_per_run', 0) / 100:.2f}, {'açık' if rec.get('enabled', True) else 'kapalı'})")
        return
    rows = rhythm.listing(app.conn)
    for r in rows:
        rec, last = r["record"], r["last"]
        print(f"{rec['rhythm_id']:<24} {'açık' if r['enabled'] else 'kapalı':<7} {rec['cadence']['every']:<7} tavan CHF {rec['max_cost_rappen_per_run'] / 100:.2f}  hedef {rec['goal_id']}")
        print(f"   amaç: {rec['purpose']}")
        print(f"   son koşu: {last['period_key']} · {last['status']} · {last['summary']}" if last else "   son koşu: henüz yok")
    if not rows:
        print("Kayıtlı ritim yok. Örnekler: ops/ritim/ · eklemek için: mentis rhythm add <dosya>")


def cmd_serve(app: App, a):
    """Sürekli çalışan çekirdek: kontrol süreci + sandbox'taki işçi. İşçi ölürse yeniden başlatılır. Durdurmak: SIGTERM ya da `mentis service stop`."""
    import subprocess
    import threading
    import time

    from apps.local_controller.daemon import Daemon
    from kernel.rpc import Client, sock_path
    root, stopping, proc = Path(__file__).resolve().parents[2], threading.Event(), {}
    if app._conn is not None:
        app._conn.close()
        app._conn = None

    def keep_worker():
        delay = 2.0
        while not stopping.is_set():
            try:
                Client(sock_path(app.home), timeout=2).call("ping")
            except Exception:
                stopping.wait(1.0)
                continue
            try:                                                              # 20.11.2026: işçi hataları /dev/null'a gidiyordu; 10 saatlik döngünün nedeni
                lp = app.home / "isci.err.log"
                if lp.exists() and lp.stat().st_size > 5_000_000:                # büyüme sınırı: eski günlük bir kopya olarak tutulur (silinmez)
                    lp.replace(app.home / f"isci.err.log.{int(time.time())}")       # zaman damgalı ad: eski kopyanın üzerine yazılmaz
                errlog = open(lp, "a", encoding="utf-8")
            except OSError:
                errlog = open(os.devnull, "w")                                 # günlük açılamazsa işçi yine başlar
            p = proc["w"] = subprocess.Popen([str(root / "bin" / "mentis"), "--home", str(app.home), "worker", "--worker-id", "cekirdek-1", "--agent", "sample_agent"],
                                             cwd=root, stdout=subprocess.DEVNULL, stderr=errlog)   # görülemedi. Günlük ev dizininde (içerik yok, yalnız ret kodları)
            errlog.close()                                                    # alt süreç kendi kopyasını tutar
            started = time.monotonic()
            while p.poll() is None and not stopping.is_set():
                stopping.wait(1.0)
            if stopping.is_set():
                break
            delay = 2.0 if time.monotonic() - started > 120 else min(delay * 2, 60.0)   # hemen ölüyorsa bekleme uzar (yeniden başlatma fırtınası yok)
            print(f"işçi çıktı (kod {p.returncode}); {delay:.0f} sn sonra yeniden başlatılacak", file=sys.stderr, flush=True)
            stopping.wait(delay)

    threading.Thread(target=keep_worker, daemon=True).start()
    try:
        Daemon(app.home).serve()
    finally:
        stopping.set()
        w = proc.get("w")
        if w is not None and w.poll() is None:
            w.terminate()
            try:
                w.wait(10)
            except subprocess.TimeoutExpired:
                w.kill()


SERVICE_LABEL = "ch.mentis.cekirdek"


def cmd_service(app: App, a):
    """Çekirdeği oturum açılışında başlayan bir macOS kullanıcı hizmeti olarak kurar/kaldırır. Yönetici yetkisi istemez; yalnızca bu kullanıcıya aittir."""
    import plistlib
    import subprocess
    root = Path(__file__).resolve().parents[2]
    plist = Path.home() / "Library" / "LaunchAgents" / f"{SERVICE_LABEL}.plist"
    logs = Path.home() / "Library" / "Logs" / "MENTIS"
    dom = f"gui/{os.getuid()}"
    if a.sub == "install":
        logs.mkdir(parents=True, exist_ok=True)
        plist.parent.mkdir(parents=True, exist_ok=True)
        path = os.pathsep.join(dict.fromkeys([str(Path(x).parent) for x in (os.environ.get("MENTIS_CLAUDE_BIN") or "",) if x] +
                                             [str(Path.home() / ".local" / "bin"), "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"]))
        body = {"Label": SERVICE_LABEL, "ProgramArguments": [str(root / "bin" / "mentis"), "--home", str(app.home), "serve"], "WorkingDirectory": str(root),
                "RunAtLoad": True, "KeepAlive": {"SuccessfulExit": False}, "ThrottleInterval": 30, "ProcessType": "Background", "LowPriorityIO": True, "Nice": 5,
                "EnvironmentVariables": {"PATH": path, "MENTIS_TICK_MS": "1000", "LANG": "en_US.UTF-8"},
                "StandardOutPath": str(logs / "cekirdek.log"), "StandardErrorPath": str(logs / "cekirdek.err.log")}
        if plist.exists():
            subprocess.run(["launchctl", "bootout", dom, str(plist)], capture_output=True)
        plist.write_bytes(plistlib.dumps(body))
        r = subprocess.run(["launchctl", "bootstrap", dom, str(plist)], capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"hizmet yüklenemedi: {r.stderr.strip() or r.stdout.strip()}")
        print(f"Kuruldu ve başlatıldı: {plist}\nGünlük: {logs}/cekirdek.err.log · durum: mentis service status · kaldır: mentis service uninstall")
    elif a.sub in ("uninstall", "stop"):
        r = subprocess.run(["launchctl", "bootout", dom, str(plist)], capture_output=True, text=True)
        print("Durduruldu." if r.returncode == 0 else f"Çalışmıyordu ({r.stderr.strip()[:80]}).")
        if a.sub == "uninstall" and plist.exists():
            plist.rename(plist.with_suffix(".plist.kaldirildi"))          # dosya silinmez; yeniden adlandırılır
            print(f"Kaldırıldı (dosya saklandı): {plist.with_suffix('.plist.kaldirildi')}")
    else:
        r = subprocess.run(["launchctl", "print", f"{dom}/{SERVICE_LABEL}"], capture_output=True, text=True)
        if r.returncode != 0:
            print("Hizmet kurulu değil ya da yüklü değil. Kurmak için: mentis service install")
            return
        keep = [ln.strip() for ln in r.stdout.splitlines() if ln.strip().startswith(("state =", "pid =", "last exit code =", "runs ="))]
        print("Hizmet yüklü: " + " · ".join(keep))


def cmd_tool(app: App, a):
    rec = C.load_yaml(a.file)
    app.control("tool.register", {"record": rec}, f"araç manifesti: {rec.get('tool_id')} v{rec.get('version')}")


def _level(a) -> tuple[str, str]:
    for level, val in (("TASK", a.task), ("AGENT", a.agent), ("PROJECT", a.project), ("TOOL", a.tool)):
        if val:
            return level, val
    if a.all:
        return "GLOBAL", "*"
    sys.exit("Düzey gerekli: --global | --task ID | --agent AD | --project ID | --tool AD")


def cmd_stop(app: App, a):
    level, target = _level(a)
    sid = stop.stop(app.conn, app.clock, level, target, actor="user:cli", reason=a.reason or "")
    print(f"DURDURULDU: {level}:{target} (kayıt {sid}). Yeni eylem başlamaz; gönderilmiş eylemler geri alınmaz, mutabakata girer.")
    rows = app.conn.execute("SELECT action_id, state, tool, target_ref FROM actions WHERE state IN ('DISPATCHED','UNKNOWN')").fetchall()
    for r in rows:
        print(f"  dış sonucu belirsiz: {r['action_id']} {r['state']} {r['tool']} → {r['target_ref']}")


def cmd_resume(app: App, a):
    level, target = _level(a)
    n = stop.resume(app.conn, app.clock, level, target, actor="user:cli")
    print(f"Durdurma kaldırıldı: {level}:{target} ({n} kayıt). Bekleyen her eylem baştan doğrulanacak; eski onaylar geçerli değil.")


def cmd_rules(app: App, a):
    cur, f = risk.active(app.conn), risk.RuleTable.from_file()
    if a.sub == "status":
        print(f"Kabul edilmiş: {cur.policy_version}\nDosyadaki:     {f.policy_version}" + ("" if cur.hash == f.hash else "   ← FARKLI (Guardian eskisini kullanıyor)"))
    elif cur.hash == f.hash:
        print("Dosyadaki tablo zaten kabul edilmiş.")
    else:
        app.control("rules.accept", {"hash": f.hash}, f"risk kural tablosu v{cur.version} → v{f.version} ({f.policy_version})")


def _profile_items(app: App) -> list[dict]:
    from kernel import content
    out = []
    for r in app.conn.execute("SELECT record_id, subject_key, text_item_id FROM memory_records WHERE subject_key LIKE 'profil:%'").fetchall():
        out.append({"record_id": r["record_id"], "field": r["subject_key"].split(":")[1], "text": content.read_internal(app.conn, app.keys, r["text_item_id"])})
    return out


def cmd_talep(app: App, a):
    """MBS-015: talep hattı kartlarına kullanıcı kararı. Yalnız kayda yazar; hiçbir şey göndermez ya da başlatmaz."""
    from domains.ventures import talep_hatti
    if a.sub == "karar":
        try:
            talep_hatti.decide(app.conn, app.clock, a.card_id, a.karar, a.not_ or "", actor="user:cli")
        except ValueError as e:
            raise SystemExit(str(e)) from e
        app.conn.commit()
        print(f"{a.card_id}: {a.karar} kaydedildi. Bu yalnız bir kayıttır; hiçbir şey gönderilmedi ya da başlatılmadı.")
        return
    for c in talep_hatti.panel(app.conn, app.clock.now_ms()).get("kartlar", []):
        print(f"{c['card_id']}  {c['durum']:<16} {c['karar'] or '-':<15} {c['kullanici_karari'] or '-':<6} {c['alici'] or ''} · {c['baslik']}")


def cmd_ventures(app: App, a):
    """Fırsat değerlendirmesi ve deney kaydı. Değerlendirme boyut boyut gösterilir; tek skor hüküm vermez."""
    from domains.ventures import scoring
    if a.sub == "triage":
        r = scoring.triage(app.conn, app.clock, a.n)
        app.conn.commit()
        print(f"{r['employment_ads']} aday tam zamanlı iş ilanı: hizmet talebi sayılmadı, kısa listeye alınmadı.")
        if not r["shortlist"]:
            print("Kısa liste BOŞ: havuzda hizmet talebi niteliğinde, yetenek kanıtıyla eşleşen aday yok.")
        print(f"{r['capability_gap']} aday profile eşlenmedi: atılmadı, 'yetenek açığı' olarak duruyor (değeri keşifte ölçülür).")
        print(f"{r['discarded']} aday süresi geçtiği için elendi (kayıtları duruyor); {r['remaining']} aday kaldı. Kısa liste (karar değildir; teklif için I-27 kanıtı ayrıca gerekir):")
        for i, x in enumerate(r["shortlist"], 1):
            print(f"  {i}. teslim {x['teslim']} · uyum {x['uyum']} · bütçe {x['butce']} · {x['demand_status']} · {x['title']}")
        return
    if a.sub == "stop":
        from domains.ventures import portfolio
        try:
            portfolio.stop(app.conn, app.clock, a.id, " ".join(a.reason), actor="user:cli", reason_class=a.sinif)
        except portfolio.PortfolioError as e:
            raise SystemExit(str(e)) from e
        app.conn.commit()
        print(f"Durduruldu: {a.id}. Kayıt duruyor; toplam tahmine artık girmiyor.")
        return
    if a.sub == "devam":
        from domains.ventures import portfolio
        try:
            st = portfolio.reopen(app.conn, app.clock, a.id, " ".join(a.reason), actor="user:cli")
        except portfolio.PortfolioError as e:
            raise SystemExit(str(e)) from e
        app.conn.commit()
        print(f"Yeniden açıldı: {a.id} → {st}. Ret kaydı ve geçmiş duruyor.")
        return
    if a.sub == "ticari-ac":
        from domains.core import autonomy as _au
        if not _au.release_ticari(app.conn, app.clock, a.id, " ".join(a.reason), actor="user:cli"):
            raise SystemExit(f"{a.id}: kilitli ticari doğrulama yok ya da gerekçe kısa (en az 10 karakter)")
        app.conn.commit()
        print(f"Ticari doğrulama kilidi açıldı: {a.id}. Önceki turlar geçmişte duruyor; yeni tur 1'den sayılır.")
        return
    if a.sub == "korunan":
        from domains.ventures import protected
        if a.ekle or a.cikar:
            try:
                new = protected.proposed(app.conn, add=a.ekle, remove=a.cikar, reason=" ".join(a.neden))
            except ValueError as e:
                raise SystemExit(str(e)) from e
            app.control("ventures.protected.set", {"items": new, "neden": " ".join(a.neden)},
                        f"korunan projeler → {', '.join(p['ad'] for p in new) or '(boş)'}")
        for p in protected.items(app.conn):
            print(f"{p['ad']} · {p.get('kapsam', '')} · {p.get('neden', '')}")
        return
    if a.sub == "ticari":
        from domains.evolution import commercial_ab as ab
        tag = a.etiket
        if a.islem == "baslat":
            print("sıraya alındı:", ", ".join(ab.start(app.conn, app.clock, app.keys, tag)) or "—", "| ölçüt özeti", ab.criteria_sha())
        elif a.islem == "hakem":
            import secrets as _s
            print("hakem görevi:", ab.judge(app.conn, app.clock, app.keys, tag, _s.randbelow(10**9)))
        else:
            print(json.dumps(ab.result(app.conn, app.keys, tag), ensure_ascii=False, indent=2))
        return
    if a.sub == "sinav":
        from domains.evolution import exams
        if a.islem == "baslat":
            from kernel.pulse import Pulse as _P
            made = []
            for e in (a.sinav or sorted(exams.EXAMS)):
                comps = exams.component_items(app.conn, app.clock, app.keys, e) if exams.EXAMS[e].get("bilesenler") else None
                for arm in (("yontemsiz",) if exams.EXAMS[e].get("tek_kol") else exams.ARMS):
                    t = exams.make_task(e, arm, app.clock, comps)
                    if app.conn.execute("SELECT 1 FROM tasks WHERE task_id=?", (t["task_id"],)).fetchone():
                        continue
                    _P(app.conn, app.clock).create_task(t, agent_id="sample_agent", actor="user:cli")
                    made.append(t["task_id"])
            app.conn.commit()
            print(f"{len(made)} sınav görevi sıraya alındı (Codex; testler modele gösterilmez): " + ", ".join(made))
        elif a.islem == "beceri":
            got = exams.register_skills(app.conn, app.clock)
            print(f"{len(got)} sınav bileşeni beceri olarak kaydedildi: {', '.join(got) or '—'}")
        elif a.islem == "bilesen":
            out = Path("/Volumes/MENTIS SSD/MENTIS/dokumente/bilesenler")
            if not out.parent.is_dir():
                raise SystemExit("SSD takılı değil: bileşenler yalnız SSD'ye yazılır")
            for d in exams.export_components(app.conn, app.keys, out):
                print("yazıldı:", d)
        else:
            print(exams.text(app.conn))
        return
    if a.sub == "olcum7":
        from domains.evolution import weekly
        print(weekly.text(weekly.metrics(app.conn, app.keys, app.clock.now_ms(), a.gun)))
        return
    if a.sub == "talep-hatti-kaydet":                   # MBS-015: kullanıcı çalıştırır; kod bu kaydı kendiliğinden yazmaz
        from domains.ventures import portfolio, talep_hatti
        try:
            msg = talep_hatti.register(app.conn, app.clock, actor="user:cli")
        except portfolio.PortfolioError as e:
            raise SystemExit(str(e)) from e
        app.conn.commit()
        print(msg)
        return
    if a.sub == "talep-pilot":
        from domains.ventures import demand
        from kernel.pulse import Pulse as _P
        t = demand.make_task(app.clock, "GOAL-VENTURES-PROFIT", a.gun)
        if app.conn.execute("SELECT 1 FROM tasks WHERE task_id=?", (t["task_id"],)).fetchone():
            raise SystemExit(f"Bugünün pilot görevi zaten var: {t['task_id']}")
        _P(app.conn, app.clock).create_task(t, agent_id="sample_agent", actor="user:cli")
        app.conn.commit()
        print(f"Pilot görevi sıraya alındı: {t['task_id']} — {sum(1 for o in t['inputs']['plan'] if o['op'] == 'fetch')} istek, mevcut UK Contracts Finder izniyle; model yok, harcama yok.")
        return
    if a.sub == "talep":
        from domains.ventures import demand
        rows, cov = demand.collect(app.conn, app.keys)
        agg = demand.aggregate(rows)
        print(f"{cov['responses']} yanıt, {len(rows)} tekil kayıt ({cov['duplicates']} yineleme atıldı), {cov['truncated']} günlük pencere 100'de kesildi (eksik sayım), {cov['failed']} başarısız. "
              "Kaynak: UK Contracts Finder (OGL v3.0), yalnız UK kamu alımı. Kazanılmış sözleşme gerçekleşmiş ödeme değildir; çerçeve tavanları toplama girmez.")
        print(f"{'CPV':<5}{'alıcı':>6}{'kayıt':>7}{'gerçek £ toplam':>16}{'ortanca':>10}{'hariç':>6}{'<100k':>7}{'KOBİ%':>6}{'tedar.':>7}{'lider%':>7}  örnek kategori")
        for g in agg[:a.n]:
            print(f"{g['cpv2']:<5}{g['alici']:>6}{g['kayit']:>7}{g['sozlesme_toplam_gbp']:>16,}{(g['ortanca_gbp'] or 0):>10,}{g['cerceve_tavan_haric'] + g['aykiri_haric']:>6}{g['kucuk_sozlesme']:>7}"
                  f"{str(g['kobi_kazanan_pct'] if g['kobi_kazanan_pct'] is not None else '—'):>6}{g['tedarikci']:>7}{str(g['en_buyuk_tedarikci_pct'] if g['en_buyuk_tedarikci_pct'] is not None else '—'):>7}  {g['ornek_kategori'][:48]}")
        return
    if a.sub == "avantaj":
        from domains.core import advantages
        inv = advantages.inventory(app.conn, app.keys)
        md = advantages.markdown(inv)
        import time as _time
        out = Path("/Volumes/MENTIS SSD/MENTIS/dokumente/avantaj-envanteri.md")
        if out.parent.is_dir():
            if out.exists():                                     # eski sürüm silinmez: tarihli kopyası bırakılır
                out.rename(out.with_name(f"avantaj-envanteri-{_time.strftime('%Y%m%d-%H%M%S', _time.localtime(out.stat().st_mtime))}.md"))
            out.write_text(md, encoding="utf-8")
            print(f"Yazıldı: {out}")
        print(md if a.tam else "Sayılar: " + ", ".join(f"{k} {v}" for k, v in inv["sayilar"].items()))
        return
    if a.sub == "duraklat":
        from kernel import rhythm as _rh
        from kernel.storage import tx as _tx
        if len(a.neden) == 1 and a.neden[0].isdigit():                # 'duraklat 0' gün sayısıdır, neden değil (19.11'de 0 neden sanılıp 7 gün duraklatıldı)
            a.gun, a.neden = int(a.neden[0]), []
        until = app.clock.now_ms() + max(0, a.gun) * 86_400_000
        with _tx(app.conn):
            app.conn.execute("INSERT INTO meta (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                             (_rh.PROPOSAL_PAUSE_KEY, json.dumps({"until_ms": until, "reason": " ".join(a.neden) or "kullanıcı kararı"}, ensure_ascii=False)))
            audit.append(app.conn, app.clock, actor="user:cli", kind="ventures.proposals_pause", subject="RTM-GIRISIM", decision="RECORDED", reason=f"{a.gun} gün; keşif ve araştırma sürer")
        print(f"Yeni girişim önerisi {a.gun} gün duraklatıldı (0 = kaldır). Keşif, kanıt toplama, hazırlık paketi ve araştırma sürüyor.")
        return
    if a.sub == "tekil":
        from domains.ventures import portfolio as _pf
        r = _pf.backfill(app.conn, app.clock, actor="user:cli")
        print(f"{scoring.reopen_capability_gaps(app.conn, app.clock)} fırsat adayı 'profile eşlenmiyor' diye atılmıştı: yetenek açığı olarak yeniden aday yapıldı.")
        print(f"{r['classified']} durdurma sınıflandı, {r['linked']} mükerrer kayıt kanonik kayda bağlandı (hiçbir kayıt silinmedi).")
        for k, n in _pf.rejection_summary(app.conn).items():
            print(f"  {k:18} {n}  — {_pf.REJECT_CLASSES.get(k, '')}")
        for r2 in app.conn.execute("SELECT alias_id, canonical_id FROM venture_links").fetchall():
            print(f"  {r2['alias_id']} → {r2['canonical_id']}")
        return
    if a.sub == "kart":
        from domains.ventures import portfolio as _pf
        c = _pf.card(app.conn, a.venture_id)
        if not c:
            raise SystemExit("Bu girişimin fırsat kartı henüz yok (bir sonraki girişim gözden geçirmesinde yazılır).")
        print(_pf.card_line(app.conn, a.venture_id))
        for k, v in c["criteria"].items():
            print(f"  {v['level']:<11} {_pf.CARD[k]}: {v['value'] or '—'}" + (f"  [{v['ref']}]" if v["ref"] else ""))
        return
    if a.sub in ("propose", "portfolio", "accept"):
        from apps.cli import girisim
        from domains.ventures import portfolio
        if a.sub == "accept":
            portfolio.accept(app.conn, app.clock, a.id, actor="user:cli")
            app.conn.commit()
            print(f"Kabul edildi: {a.id}. Bu yalnızca bir işarettir; yetki ya da harcama doğurmaz.")
            return
        return (girisim.cmd_propose if a.sub == "propose" else girisim.cmd_portfolio)(app, a)
    if a.sub == "talep-paketi":
        from domains.core import autonomy
        pk = autonomy.packages(app.conn, a.id)
        if not pk:
            raise SystemExit(f"{a.id} için talep deneyi paketi yok")
        p = pk[-1]
        print(f"{a.id} · {p['durum']} · kanal {p['deney']['channel'][:120]}\n  fiyat {p['fiyat']['min']}–{p['fiyat']['max']} {p['fiyat']['currency']} · CHF 0 · 21 gün\n"
              f"  kaynaklar: {', '.join(p['kaynaklar'])}\n  başarı: {p['deney']['go_criterion']}\n  durdurma: {p['deney']['stop_criterion']}")
        if a.yaz:
            import yaml as _y
            d = Path(a.yaz)
            d.mkdir(parents=True, exist_ok=True)
            (d / f"EXP-{a.id}.yaml").write_text(_y.safe_dump(p["deney"], allow_unicode=True, sort_keys=False), encoding="utf-8")
            (d / f"TEKLIF-{a.id}.md").write_text(p["teklif_metni"] + "\n", encoding="utf-8")
            print(f"  yazıldı: {d}/EXP-{a.id}.yaml ve TEKLIF-{a.id}.md. Başlatmak senin kararın: mentis ventures experiment-create … · yayını sen yaparsın.")
        return
    if a.sub == "urun":
        from domains.ventures import products
        for x in products.links(app.conn, a.id) or [{"path": "yok", "ok": False}]:
            print(f"{a.id}: {x['path']} · {'kabulden geçti' if x['ok'] else 'geçmedi/yok'} · yayınlanmadı")
        return
    if a.sub == "offer-check":
        from domains.ventures import marketing
        found = marketing.check_offer(Path(a.file).read_text(encoding="utf-8"))
        for f in found:
            print(f"{f['level']:<6} {f['principle']:<10} {f['rule']:<22} {f['message']}")
        errs = sum(1 for f in found if f["level"] == "HATA")
        print(f"{errs} hata, {len(found) - errs} uyarı. Bu tarama sözcük eşleştirmesidir; metnin ikna gücünü ya da doğruluğunu ölçmez.")
        if errs:
            raise SystemExit(1)
        return
    if a.sub == "marketing":
        from collections import Counter

        from domains.ventures import marketing
        d = marketing.load()
        print(f"Pazarlama bilgi tabanı v{d['version']} ({d['updated']}): {len(d['principles'])} ilke")
        for area, n in Counter(p["area"] for p in d["principles"]).items():
            print(f"  {area:<14} {n}")
        print("Kanıt düzeyi: " + ", ".join(f"{k}={v}" for k, v in Counter(p["evidence"] for p in d["principles"]).items()))
        print(d["note"])
        return
    if a.sub == "score":
        print(json.dumps(scoring.score_all(app.conn, app.clock, _profile_items(app)), ensure_ascii=False, indent=1))
    elif a.sub == "demand":
        print(f"{'beceri alanı':<14}{'ilan':>5}{'ücretli':>9}{'uzaktan':>9}{'profil kanıtı':>15}{'teslimat kanıtı':>17}  durum")
        for d in scoring.demand_map(app.conn, _profile_items(app)):
            print(f"{d['skill']:<14}{d['demand']:>5}{d['with_budget']:>9}{d['remote']:>9}{d['profile_evidence']:>15}{d['delivery_proofs']:>17}  {d['fit']}")
    elif a.sub == "top":
        rows = [(json.loads(r["assessment_json"]), r["opp_id"]) for r in app.conn.execute(
            "SELECT * FROM opportunity_scores WHERE scorer_version=(SELECT MAX(scorer_version) FROM opportunity_scores)").fetchall()]
        for ass, oid in sorted(rows, key=lambda x: x[0]["sort_key"], reverse=True)[: a.n]:
            d = ass["dimensions"]

            def fmt(k, d=d):
                return "—" if d[k]["score"] is None else str(d[k]["score"])
            print(f"{oid}  uyum={fmt('stratejik_sinerji')} bütçe={fmt('butce')} aciliyet={fmt('aciliyet')} niyet={fmt('talep_ve_odeme_niyeti')} "
                  f"bilinen boyut={ass['known_dimensions']}/{ass['total_dimensions']}\n    {d['stratejik_sinerji']['reason']} · {d['butce']['reason']}")
    elif a.sub == "revalidate":
        print(json.dumps(scoring.revalidate_signals(app.conn, app.clock, app.keys, a.parser), ensure_ascii=False))
    elif a.sub == "measure":
        for d in scoring.demand_by_source_month(app.conn, tuple(a.skills)):
            print(f"{d['source_id']:<14}{d['month']}  ilan={d['signals']:>3}  ücret anan={d['with_budget']:>3}")
    elif a.sub == "experiment-start":
        scoring.start_experiment(app.conn, app.clock, a.id)
        print("Deney başladı:", a.id)
    elif a.sub == "experiment-close":
        scoring.close_experiment(app.conn, app.clock, a.id, outcome=a.outcome, result=json.loads(a.result))
        print("Deney kapandı:", a.id, a.outcome)
    elif a.sub == "experiment-create":
        print("Deney kaydedildi:", scoring.create_experiment(app.conn, app.clock, C.load_yaml(Path(a.file))))
    else:
        for r in app.conn.execute("SELECT * FROM experiments ORDER BY created_ms").fetchall():
            rec = json.loads(r["record_json"])
            print(f"{r['experiment_id']}  {r['status']}  bütçe CHF {rec['budget_chf']} · {rec['max_days']} gün\n    hipotez: {rec['hypothesis']}\n    devam: {rec['go_criterion']} · dur: {rec['stop_criterion']}")


def cmd_evolution(app: App, a):
    """EVOLUTION: korunan test setiyle ölçüm. Değerlendirilen yöntem yalnızca soruyu görür; puanı değerlendirici verir."""
    import hashlib

    from domains.evolution import bench
    from kernel import content
    if a.sub == "register-set":
        sha = hashlib.sha256(Path(a.file).read_bytes()).hexdigest()
        app.control("evalset.register", {"set_id": a.set_id, "path": str(Path(a.file).resolve()), "sha256": sha, "metric_id": a.metric, "min_samples": a.min_samples, "margin": a.margin},
                    f"korunan test seti {a.set_id}: ölçüt {a.metric}, asgari örnek {a.min_samples}, marj {a.margin}")
    elif a.sub == "run-from-task":
        calls = {r["logical_key"].split("#")[0]: r for r in app.conn.execute("SELECT * FROM model_calls WHERE task_id=? AND state='SUCCEEDED'", (a.task_id,)).fetchall()}

        def answer(q):
            r = calls.get(q["id"])
            if r is None:
                return "", 0                                     # yanıt üretilmemiş vaka başarısız sayılır
            return content.read_internal(app.conn, app.keys, r["output_item_id"]), int(r["actual_cost_rappen"] or 0)
        out = bench.run(app.conn, app.clock, a.set_id, a.method, answer)
        print(json.dumps({k: out[k] for k in ("run_id", "method", "sample_size", "score", "cost_rappen", "valid")}, ensure_ascii=False))
    elif a.sub == "compare":
        print(json.dumps(bench.compare(app.conn, a.champion, a.challenger), ensure_ascii=False))
    else:
        for r in app.conn.execute("SELECT run_id, set_id, method, sample_size, score, cost_rappen FROM eval_runs ORDER BY ran_ms").fetchall():
            print(f"{r['run_id']}  {r['set_id']}  {r['method']:<22} n={r['sample_size']} skor={r['score']:.2f} maliyet={chf(r['cost_rappen'])}")


def cmd_source(app: App, a):
    """Kaynak kaydı (Source Registry): kayıt bir kontrol düzlemi değişikliğidir."""
    if a.sub == "register":
        rec = C.load_yaml(Path(a.file))
        app.control("source.register", {"record": rec}, f"kaynak {rec['source_id']}: {rec['name']} — {rec['allowed_hosts']} · durum {rec['status']}")
    else:
        for r in app.conn.execute("SELECT source_id, status, record_json FROM sources ORDER BY source_id").fetchall():
            rec = json.loads(r["record_json"])
            print(f"{r['source_id']}  {r['status']}  {rec['category']}  {rec['allowed_hosts']}  sınır={rec['rate_limit_per_minute']}/dk  yeniden doğrulama={rec['next_review_at']}")


def cmd_egress(app: App, a):
    """Veri çıkış matrisi: dosyadaki sözleşme ile Guardian'ın kullandığı (kabul edilmiş) içerik."""
    from kernel.guardian import control
    f = control.egress_file()
    row = app.conn.execute("SELECT value FROM meta WHERE key='egress_matrix'").fetchone()
    pinned = json.loads(row["value"]) if row else {"hash": None, "data": {}}
    cur, same = pinned["data"], pinned["hash"] == f["hash"]
    if a.sub == "status":
        print(f"Kabul edilmiş — gizli (CONFIDENTIAL) veri için adı yazılı sağlayıcılar: {cur.get('named_providers_for_confidential')}")
        print("Dosyadaki sözleşme aynı." if same else f"Dosyadaki sözleşme FARKLI: {f['data']['named_providers_for_confidential']} (Guardian eskisini kullanıyor)")
    elif same:
        print("Dosyadaki çıkış matrisi zaten kabul edilmiş.")
    else:
        app.control("egress.accept", {"hash": f["hash"]}, f"veri çıkış matrisi: gizli veri için sağlayıcılar {f['data']['named_providers_for_confidential']}")


def cmd_budget(app: App, a):
    b = Budget(app.conn, app.clock)
    if a.sub == "status":
        print(json.dumps(b.open_period(), indent=2))
    elif a.sub == "fixed":
        costs = {}
        for item in a.items:
            name, _, val = item.partition("=")
            costs[name] = round(float(val) * 100)
        app.control("fixed_costs.set", {"costs": costs}, f"sabit giderler: { {k: chf(v) for k, v in costs.items()} }")
    else:
        app.control("budget.set_limit", {"path": a.path, "limit_rappen": round(float(a.chf) * 100)}, f"bütçe sınırı {a.path} = CHF {a.chf}")


def cmd_backup(app: App, a):
    if a.sub == "target":
        p = Path(a.dir).resolve()
        p.mkdir(parents=True, exist_ok=True)
        app.control("backup.set_target", {"path": str(p)}, f"yedek hedefi: {p}")
    elif a.sub == "create":
        out = backup.create(app.conn, app.clock, app.keys, app.home)
        print(f"Şifreli yedek alındı ve geri okunarak doğrulandı: {out}")
    elif a.sub == "verify":
        f = Path(a.file) if a.file else backup.latest(backup.target_dir(app.conn))
        h = backup.verify(f, lambda p, g: app.keys.data_key(p, g)[1])
        print(f"Yedek sağlam: {f.name} · {h['created_at']} · şema {h['schema_version']}")
    elif a.sub == "tatbikat":
        f = Path(a.file) if a.file else backup.latest(backup.target_dir(app.conn))
        scratch = Path(a.scratch) if a.scratch else backup.target_dir(app.conn) / "tatbikat"
        r = backup.drill(f, lambda p, g: app.keys.data_key(p, g)[1], app.conn, scratch)
        print(f"Geri yükleme tatbikatı: {'GEÇTİ' if r['passed'] else 'KALDI'} · {r['file']} · şema {r['schema']} · bütünlük {'tamam' if r['integrity_ok'] else 'BOZUK'} · "
              f"{r['tables']} tablo, {r['rows']} satır (canlı {r['live_rows']}) · {r['seconds']} sn")
        if r["missing_in_live"]:
            print("  canlıda olmayan tablo:", ", ".join(r["missing_in_live"]))
        if r["fewer_in_live"]:
            print("  canlıda yedekten az satırlı tablo (yedekten sonra silinmiş olabilir):", ", ".join(r["fewer_in_live"][:12]))
        with tx(app.conn):
            audit.append(app.conn, app.clock, actor="user:cli", kind="backup.drill", subject=r["file"], decision="RECORDED" if r["passed"] else "FAILED",
                         reason=f"geri yükleme tatbikatı: {r['tables']} tablo, {r['rows']} satır, {r['seconds']} sn")
    else:
        rk = None
        if a.recovery:
            rk = os.environ.get("MENTIS_RECOVERY_KEY") or getpass.getpass("Kurtarma anahtarı: ")
        new_device = None
        if rk and not os.environ.get("MENTIS_TEST_SIGNER_KEY"):
            app.home.mkdir(parents=True, exist_ok=True, mode=0o700)
            new_device = signer.HelperSigner(app.home / "device.key").enroll()
        elif rk and os.environ.get("MENTIS_TEST_DEVICE_JSON"):
            new_device = json.loads(Path(os.environ["MENTIS_TEST_DEVICE_JSON"]).read_text())
        if app._conn is not None:
            app._conn.close()
            app._conn = None
        r = backup.restore(Path(a.file), app.home, app.store, app.clock, recovery_key=rk, new_device=new_device,
                           allow_older=a.allow_older)
        print(f"Geri yüklendi: {a.file}\n  yedek sırası: {r['backup_seq']} · yedeğin zamanı: {r['backup_created_at']} · geri dönüş süresi: {r['rto_ms']} ms\n"
              f"  uygulanan silme/iptal kaydı: {r['tombstones_applied']} · mutabakata giren eylem: {len(r['reconciling'])}")
        if r["replaced_file"]:
            print(f"  önceki veritabanı silinmedi: {r['replaced_file']}")
        print("  GLOBAL durdurma kondu. Gözden geçirdikten sonra: mentis resume --global")
        if r["recovery_key"]:
            print(f"\nYENİ KURTARMA ANAHTARI — yalnızca ŞİMDİ gösterilir (eskisi artık geçersiz):\n\n    {r['recovery_key']}\n")


def cmd_model(app: App, a):
    from kernel.gateways import claude_cli
    if a.sub in ("register-claude", "register-research", "register-jev", "register-codex"):
        from kernel.gateways import codex_cli, jev
        rec = {"register-claude": claude_cli.provider_record, "register-jev": jev.provider_record, "register-codex": codex_cli.provider_record,
               "register-research": claude_cli.research_provider_record}[a.sub]()
        app.control("model_provider.register", {"record": rec}, f"model sağlayıcısı: {rec['name']} — veri sınıfları {rec['allowed_data_classes']}")
    elif a.sub == "basari":
        from domains.evolution import model_policy
        print(f"{'iş türü':<26}{'sağlayıcı / model':<44}{'çağrı':>6}{'başarı':>8}{'işlenmedi':>10}{'ort. rappen':>12}{'ort. sn':>8}")
        for r in model_policy.performance(app.conn, a.gun):
            print(f"{r['kind']:<26}{(r['provider'] + ' / ' + r['model'])[:42]:<44}{r['calls']:>6}{str(r['success_pct']) + '%':>8}{r['not_processed']:>10}{str(r['avg_rappen'] if r['avg_rappen'] is not None else '—'):>12}"
                  f"{str(r['avg_seconds'] if r['avg_seconds'] is not None else '—'):>8}")
        print("Başarı: yanıt veren çağrıların payı (hesap limiti yüzünden işlenmeyenler paydadan çıkarılır). Çıktının doğruluğu ayrı ölçülür.")
    elif a.sub == "providers":
        for r in app.conn.execute("SELECT record_json FROM model_providers"):
            p = json.loads(r["record_json"])
            print(f"{p['provider_id']}  {p['status']}  sınıflar={p['allowed_data_classes']}  modeller={[m['model_id'] for m in p['models']]}")
    else:
        for r in app.conn.execute("SELECT call_id, state, provider_id, model, data_class, input_tokens, output_tokens, est_cost_rappen, actual_cost_rappen, "
                                  "last_reason FROM model_calls ORDER BY created_ms DESC LIMIT ?", (a.n,)):
            print(f"{r['call_id']}  {r['state']:<10} {r['provider_id']}/{r['model']}  {r['data_class']}  giriş={r['input_tokens']} çıkış={r['output_tokens']}  "
                  f"tahmin={chf(r['est_cost_rappen'])} gerçek={chf(r['actual_cost_rappen'])}  {r['last_reason']}")


def cmd_archive(app: App, a):
    from kernel import archive
    if a.sub == "root":
        p = Path(a.dir).resolve()
        p.mkdir(parents=True, exist_ok=True)
        app.control("archive.set_root", {"path": str(p)}, f"arşiv kökü: {p}")
    elif a.sub == "source":
        app.control("archive.source", {"source_id": a.id, "root": a.root, "purpose": a.purpose, "retention": a.retention, "exclude": a.exclude or []},
                    f"arşiv kaynağı {a.id}: {a.root} ({a.purpose})")
    elif a.sub == "ingest":
        import time
        t0 = time.monotonic()
        last = [0.0]

        def prog(st):
            if time.monotonic() - last[0] > 30:
                last[0] = time.monotonic()
                print(f"  … {st['scanned']} dosya, {st['stored']} yeni, {st['bytes_stored'] / 1e9:.2f} GB yazıldı", flush=True)
        st = archive.ingest(app.conn, app.clock, app.keys, a.id, max_blob_bytes=a.max_mb * 1024 * 1024, progress=prog)
        print(json.dumps(st | {"seconds": round(time.monotonic() - t0, 1)}))
    elif a.sub == "verify":
        print(json.dumps(archive.verify_sample(app.conn, app.keys, a.n)))
    elif a.sub == "tier":
        app.control("archive.source_tier", {"source_id": a.id, "tier": a.tier, "prefixes": a.prefix or []},
                    f"arşiv kaynağı {a.id} kademesi: {a.tier}" + (f" (yalnızca: {', '.join(a.prefix)})" if a.prefix else ""))
    elif a.sub == "index":
        import time

        from kernel import archive_index
        last = [time.monotonic()]

        def iprog(st):
            if time.monotonic() - last[0] > 30:
                last[0] = time.monotonic()
                print(f"  … {st['indexed']} belge dizinlendi, {st['chunks']} parça, {st['secret_chunks']} sırlı parça", flush=True)
        print(json.dumps(archive_index.build(app.conn, app.keys, source_id=a.source, limit=a.limit, progress=iprog)))
    elif a.sub == "index-chats":
        from kernel import archive_index
        print(json.dumps(archive_index.index_chat_export(app.conn, app.keys, a.source), ensure_ascii=False))
    elif a.sub == "index-status":
        from kernel import archive_index
        print(json.dumps(archive_index.stats(app.conn), ensure_ascii=False, indent=1))
    elif a.sub == "search":
        from kernel import archive_index
        for r in archive_index.search(app.conn, a.query, limit=a.n, model_eligible_only=a.eligible):
            print(f"[{r['tier']}{' · SIR' if r['secret'] else ''}] {r['source_id']}:{r['rel_path']}\n    {r['snippet']}")
    else:
        print(json.dumps(archive.status(app.conn), ensure_ascii=False, indent=1))


def cmd_delete(app: App, a):
    r = tombstones.delete_record(app.conn, app.clock, app.keys, app.home, kind=a.kind, record_id=a.id, actor="user:cli")
    print(f"Silindi ({r['rows']} kayıt); silme kaydı günlüğe yazıldı." + ("" if r["mirrored_to_backup_target"] else " UYARI: yedek hedefine yazılamadı."))


def cmd_audit(app: App, a):
    if a.sub == "verify":
        print(f"Denetim zinciri sağlam: {audit.verify(app.conn)} kayıt")
    else:
        for e in audit.entries(app.conn)[-a.n:]:
            print(f"{e['seq']:>5} {e['at']} {e['actor']:<18} {e['kind']:<20} {e['decision']:<17} {e['subject'][:40]:<40} {e['reason'][:80]}")


def cmd_daemon(app: App, a):
    from apps.local_controller.daemon import Daemon
    Daemon(app.home).serve()


def cmd_ui(app: App, a):
    f = app.home / "ui.json"
    if not f.exists():
        sys.exit("Ekran sunucusu çalışmıyor: önce `mentis daemon`.")
    info = json.loads(f.read_text())
    if a.print_url:
        print(info["url"])
    else:
        import subprocess
        subprocess.run(["/usr/bin/open", info["url"]], check=False)
        print(f"Ekran açıldı: http://127.0.0.1:{info['port']}/")


def cmd_worker(app: App, a):
    """İşçi işletim sistemi sandbox'ında başlar: ağ kapalı, MENTIS ev dizini kapalı. Tek yolu kontrol soketidir."""
    from workers.mac_local import sandbox
    args = ["--worker-id", a.worker_id or f"mac-local-{os.getpid()}"] + (["--agent-id", a.agent] if a.agent else [])
    if app._conn is not None:
        app._conn.close()
    argv = sandbox.worker_command(app.home, *args)
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[2])}
    os.execve(argv[0], argv, env)


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="mentis", description="MENTIS — kullanıcı komutları")
    ap.add_argument("--home", default=os.environ.get("MENTIS_HOME"))
    sp = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, **kw):
        p = sp.add_parser(name, **kw)
        p.set_defaults(fn=fn)
        return p

    ini = add("init", cmd_init, help="ilk kurulum")
    ini.add_argument("--autonomous", action="store_true", help="özerk kip: kimlik doğrulama (Touch ID) istenmez (ADR-058)")
    ini.add_argument("--recovery-key-file", help="kurtarma anahtarını ekrana basmak yerine bu dosyaya (0600) yaz")
    prof = add("profile", cmd_profile, help="onay kipi").add_subparsers(dest="sub", required=True)
    prof.add_parser("show")
    prof.add_parser("set").add_argument("profile", choices=list(risk.PROFILES))
    add("migrate", cmd_migrate, help="veritabanı göçü")
    add("status", cmd_status, help="özet durum")
    add("kaynak", cmd_kaynak, help="kaynak koruması: seviye, MENTIS süreçleri, kendi büyük dosyaları (yalnız rapor)")
    yt = add("yetenek", cmd_yetenek, help="yetenek keşfi: ihtiyaçlar ve değerlendirilmiş aday araçlar (yalnız okuma)").add_subparsers(dest="sub", required=True)
    yt.add_parser("ihtiyac")
    yt.add_parser("adaylar").add_argument("-n", type=int, default=15)
    add("daemon", cmd_daemon, help="kontrol sürecini ön planda başlat")
    add("ui", cmd_ui, help="durum ekranını tarayıcıda aç").add_argument("--print-url", action="store_true")
    w = add("worker", cmd_worker, help="yerel işçiyi başlat")
    w.add_argument("--worker-id")
    w.add_argument("--agent")
    t = add("task", cmd_task).add_subparsers(dest="sub", required=True)
    c = t.add_parser("create")
    c.add_argument("file")
    c.add_argument("--agent", default="sample_agent")
    t.add_parser("list")
    t.add_parser("show").add_argument("id")
    add("approvals", cmd_approvals, help="onay bekleyenler")
    add("approve", cmd_approve).add_argument("action_id")
    add("reject", cmd_reject).add_argument("action_id")
    p = add("permission", cmd_permission).add_subparsers(dest="sub", required=True)
    p.add_parser("grant").add_argument("file")
    r = p.add_parser("revoke")
    r.add_argument("id")
    r.add_argument("--reason", default="kullanıcı iptal etti")
    p.add_parser("list")
    dv = add("device", cmd_device, help="onay cihazları").add_subparsers(dest="sub", required=True)
    dv.add_parser("list")
    dv.add_parser("revoke").add_argument("id")
    from apps.cli.arastir import cmd_arastir
    aa = add("arastir", cmd_arastir, help='web üzerinden kaynaklı pazar araştırması: mentis arastir "soru" (soru kişisel bilgi içermemeli)')
    aa.add_argument("question", nargs="+")
    aa.add_argument("--yenile", action="store_true", help="aynı soru son 14 günde yanıtlanmış olsa da taze araştır (ADR-146)")
    aa.add_argument("--model", default="claude-sonnet-5-5")
    aa.add_argument("--provider", default="claude_code_research")
    ca = add("calis", cmd_calis, help="bir kaynağın tamamını öğren (ör. bir kanalın bütün altyazıları): mentis calis al <dizin> --ad <ad> · mentis calis durum").add_subparsers(dest="sub", required=True)
    cal = ca.add_parser("al")
    cal.add_argument("dizin")
    cal.add_argument("--ad", required=True)
    cal.add_argument("--on-eleme", action="store_true", help="videoları tek tek kaydet; önce karar modeli puanlasın, en değerliler not edilsin (büyük kanallar için)")
    ca.add_parser("durum")
    ca.add_parser("sicil", help="kaynak sicili: kaynak başına erişim, işleme ve kullanım durumu")
    ca.add_parser("yonlendir", help="hiç başlamamış Claude not görevlerini Codex'e yönlendirilmek üzere yeniden sıraya al")
    dw = ca.add_parser("dalga", help="ön elemesi bitmiş kaynağın bir sonraki payını paketle")
    dw.add_argument("ad")
    dw.add_argument("--oran", type=float, default=0.6)
    yn = add("yontem", cmd_yontem, help='yöntem kitaplığı: mentis yontem ara "<sorgu>" · damit · kullanim').add_subparsers(dest="sub", required=True)
    ya = yn.add_parser("ara")
    ya.add_argument("text", nargs="+")
    ya.add_argument("-n", type=int, default=5)
    yn.add_parser("beceri", help="beceri merdiveni: taslaklar ve sınanmış beceriler")
    yn.add_parser("damit")
    yn.add_parser("kullanim")
    kr = add("karar", cmd_karar, help="odak ve karar kaydı: mentis karar odak · liste · ekle · kapat").add_subparsers(dest="sub", required=True)
    kr.add_parser("odak")
    kr.add_parser("liste")
    ke = kr.add_parser("ekle")
    ke.add_argument("baslik")
    ke.add_argument("--secenek", action="append", required=True)
    ke.add_argument("--secilen", required=True)
    ke.add_argument("--neden", required=True)
    ke.add_argument("--varsayim", action="append")
    ke.add_argument("--beklenen", default="belirtilmedi")
    ke.add_argument("--gun", type=int, default=14)
    kk = kr.add_parser("kapat")
    kk.add_argument("kimlik")
    kk.add_argument("--sonuc", required=True)
    kk.add_argument("--ders", required=True)
    og = add("ogren", cmd_ogren, help='müfredata soru ekle (öncelikli araştırılır): mentis ogren "soru" --alan para --neden "..."')
    og.add_argument("text", nargs="+")
    og.add_argument("--alan", choices=["arastirma", "dusunme", "para", "piyasa"], default="para")
    og.add_argument("--neden", default="Kullanıcı bu konunun öğrenilmesini istedi")
    fk = add("fikir", cmd_fikir, help='aklındakini paylaş: mentis fikir "..." · liste: mentis fikir --liste')
    fk.add_argument("text", nargs="*")
    fk.add_argument("--liste", action="store_true")
    fk.add_argument("--sil", metavar="KAYIT", help="bir fikri kalıcı olarak sil")
    fk.add_argument("--niyet", choices=["sakla", "arastir", "degerlendir", "uygula"], help="sakla: yalnız kayıt · arastir: müfredata soru olarak girer · degerlendir · uygula (yetki vermez)")
    fk.add_argument("--tur", choices=["is_fikri", "proje", "kisisel_hedef", "arastirma_konusu", "ozellik_istegi", "kaynak", "dusunce"])
    fk.add_argument("--asama", nargs=2, metavar=("KAYIT", "ASAMA"), help="bir fikrin aşamasını değiştir (ör. onaylandi, duraklatildi, reddedildi)")
    fk.add_argument("--acik", help="aşama değişikliğinin notu")
    fk.add_argument("--kim", default="user:cli", help=argparse.SUPPRESS)
    fk.add_argument("--json", action="store_true", help=argparse.SUPPRESS)
    fk.add_argument("--stdin", action="store_true", help="metni standart girdiden oku")
    ge = add("gelisim", cmd_gelisim, help="öz değerlendirme: MENTIS kendi gelişim önerilerini üretir").add_subparsers(dest="sub", required=True)
    go_ = ge.add_parser("oner")
    go_.add_argument("-n", type=int, default=6)
    go_.add_argument("--provider", default="claude_code_cli")
    go_.add_argument("--model", default=None)
    ge.add_parser("liste")
    ge.add_parser("sorular", help="MENTIS'in akıl hocasına (Claude Code oturumu) bıraktığı sorular")
    gy = ge.add_parser("yanitla", help="MENTIS'in bıraktığı bir soruyu yanıtla (yanıt onun kanıtına girer)")
    gy.add_argument("no", type=int)
    gy.add_argument("text", nargs="+")
    ge.add_parser("harita", help="yetkinlik haritası: hangi alanda ne kadar öğrenildi, boşluk nerede (ücretsiz)")
    ge.add_parser("teshis", help="başarısız görevlerin neden analizi (ücretsiz)")
    for n in ("kabul", "reddet", "yapildi"):
        ge.add_parser(n).add_argument("id")
    ya = add("yama", cmd_yama, help="yama önerisi: MENTIS kendi teknik sorununa izole kopyada yama üretir; gizli kabul testi değerlendirir (uygulanmaz)").add_subparsers(dest="sub", required=True)
    yg = ya.add_parser("gizli", help="akıl hocası: gizli kabul testlerini kur (model ve işçi görmez)")
    yg.add_argument("ref")
    yg.add_argument("files", nargs="+")
    yo = ya.add_parser("oner", help="MENTIS'in bir yardım isteğinden yama görevi aç")
    yo.add_argument("--yardim", type=int, required=True)
    yo.add_argument("--gizli", required=True)
    yo.add_argument("--sha", required=True)
    yo.add_argument("--gorunur", default="", help="görünür testler tek metin olarak (ör. \"tests/test_rhythm.py -k 'not serve_runs'\")")
    yo.add_argument("--olcut", default=None, help="akıl hocasının sözle kabul ölçütü (ADR-089; teşhis içermez)")
    yo.add_argument("--taban", default=None)
    yo.add_argument("--deneme", type=int, default=3)
    yo.add_argument("--provider", default="openai_codex_cli")
    ya.add_parser("durum").add_argument("task")
    ev = add("evrim", cmd_evrim, help="öz değişim hattı: yamayı yalıtılmış alanda dene, kapılardan geçerse al; geri alma").add_subparsers(dest="sub", required=True)
    eu = ev.add_parser("uygula")
    eu.add_argument("patch")
    eu.add_argument("--baslik", required=True)
    ev.add_parser("geri-al")
    ol = add("olcum", cmd_olcum, help="öğrenme ölçümü: ilkeler araştırmayı iyileştiriyor mu").add_subparsers(dest="sub", required=True)
    ol.add_parser("rapor", help="var olan raporların ölçütleri ve geçmiş ölçümler (ücretsiz)")
    ol.add_parser("deney", help="ilke yükleme deneyi (ADR-151): kol başına n, ortalama, fark, %%90 aralık ve önceden yazılı karar (yalnız okuma)")
    od = ol.add_parser("dogruluk", help="raporlardaki iddiaları bağlantıları açarak denetle (rapor başına bir araştırma çağrısı)")
    od.add_argument("-n", type=int, default=3)
    od.add_argument("--task", default=None, help="yalnızca bu görev kimliği kalıbı (ör. TASK-OGRENME-%%)")
    od.add_argument("--model", default="claude-sonnet-5-5")
    ol.add_parser("arastirma", help="ilkeli/ilkesiz karşılaştırma koşusu (her soru iki araştırma)").add_argument("-n", type=int, default=4)
    il = add("ilkeler", cmd_ilkeler, help="öğrenilmiş ilkeler (öğrenme raporlarından damıtılır)").add_subparsers(dest="sub", required=True)
    il.add_parser("liste")
    il.add_parser("damit")
    rh = add("rhythm", cmd_rhythm, help="ritimler: sistemin kendiliğinden başlattığı işler").add_subparsers(dest="sub", required=True)
    rh.add_parser("add").add_argument("file")
    rh.add_parser("list")
    add("serve", cmd_serve, help="sürekli çalışan çekirdek (kontrol süreci + işçi)")
    sv = add("service", cmd_service, help="çekirdeği oturum açılışında başlayan hizmet olarak yönet").add_subparsers(dest="sub", required=True)
    for n in ("install", "uninstall", "stop", "status"):
        sv.add_parser(n)
    go = add("goal", cmd_goal, help="kullanıcı hedefleri (her görev kayıtlı bir hedefe bağlıdır)").add_subparsers(dest="sub", required=True)
    go.add_parser("add").add_argument("file")
    go.add_parser("list")
    pr = add("project", cmd_project).add_subparsers(dest="sub", required=True).add_parser("add")
    pr.add_argument("id")
    pr.add_argument("root")
    add("tool", cmd_tool).add_subparsers(dest="sub", required=True).add_parser("register").add_argument("file")
    for name, fn in (("stop", cmd_stop), ("resume", cmd_resume)):
        s = add(name, fn)
        s.add_argument("--global", dest="all", action="store_true")
        for flag in ("task", "agent", "project", "tool"):
            s.add_argument(f"--{flag}")
        s.add_argument("--reason")
    ru = add("rules", cmd_rules).add_subparsers(dest="sub", required=True)
    ru.add_parser("status")
    ru.add_parser("accept")
    from apps.cli.yap import PLANNER_MODEL, cmd_yap
    yp = add("yap", cmd_yap, help='düz yazıyla emir: mentis yap "Doucée için ne yaptığımı özetle"')
    yp.add_argument("command", nargs="*")
    yp.add_argument("--devam", action="store_true", help="yarıda kalmış son emri sürdür")
    yp.add_argument("--yes", action="store_true", help="planı sormadan yürüt")
    yp.add_argument("--provider", default="claude_code_cli")
    yp.add_argument("--planner-model", default=PLANNER_MODEL)
    ve = add("ventures", cmd_ventures, help="fırsat değerlendirmesi ve deneyler").add_subparsers(dest="sub", required=True)
    ve.add_parser("score")
    ve.add_parser("demand")
    ve.add_parser("top").add_argument("-n", type=int, default=8)
    ve.add_parser("experiment-create").add_argument("file")
    ve.add_parser("experiments")
    ve.add_parser("offer-check", help="teklif metnini pazarlama kurallarına göre tara (yasak iddia = HATA)").add_argument("file")
    vtp = ve.add_parser("talep-paketi", help="MENTIS'in hazırladığı talep deneyi paketi (CHF 0, 21 gün); --yaz ile deney kaydı ve teklif metni dosyaya (yayın SENDE)")
    vtp.add_argument("id")
    vtp.add_argument("--yaz")
    ve.add_parser("urun", help="girişimin ürün hattı yapıtları (yayınlanmamış iç sürümler)").add_argument("id")
    ve.add_parser("marketing", help="pazarlama bilgi tabanının özeti")
    vp = ve.add_parser("propose", help="MENTIS kanıta dayalı girişim önerileri üretsin (varsayımlarıyla)")
    vp.add_argument("-n", type=int, default=4)
    vp.add_argument("--provider", default="claude_code_cli")
    vp.add_argument("--model", default=None)
    ve.add_parser("portfolio", help="girişimler, tahminler, harcama ve hedefe uzaklık")
    vk = ve.add_parser("kart", help="bir girişimin fırsat kartı: 18 ölçüt, her biri kanıt düzeyiyle")
    vk.add_argument("venture_id")
    ve.add_parser("accept", help="bir girişim önerisini kabul et").add_argument("id")
    ve.add_parser("triage", help="fırsat adaylarını yetenek kanıtına göre ele ve kısa liste çıkar").add_argument("-n", type=int, default=5)
    vs = ve.add_parser("stop", help="bir girişimi nedeniyle durdur (kayıt silinmez)")
    vs.add_argument("id")
    vs.add_argument("reason", nargs="+")
    vs.add_argument("--sinif", default=None, help="ret sınıfı: kanit_yok, olumsuz_kanit, mukerrer, kullanici_citasi, teslim_edilemez, kapsam_disi, kullanici_reddi")
    vdv = ve.add_parser("devam", help="durdurulmuş girişimi yeniden aç (yalnız kullanıcı; ret kaydı ve geçmiş korunur)")
    vdv.add_argument("id")
    vdv.add_argument("reason", nargs="+")
    vta = ve.add_parser("ticari-ac", help="kullanıcı kararı: tükenmiş/kilitli girişimin ticari doğrulamasını yeniden aç (sayaç geçmişte kalır)")
    vta.add_argument("id")
    vta.add_argument("reason", nargs="+")
    vko = ve.add_parser("korunan", help="korunan kullanıcı projeleri (MENTIS girişimi sayılmaz; yalnız izleme ve genel öğrenme)")
    vko.add_argument("--ekle")
    vko.add_argument("--cikar")
    vko.add_argument("neden", nargs="*")
    vti = ve.add_parser("ticari", help="ticari karar karşılaştırması: yöntemli/yöntemsiz plan, kör hakem, kod denetimi")
    vti.add_argument("islem", choices=["baslat", "hakem", "sonuc"])
    vti.add_argument("--etiket", default="1")
    vsn = ve.add_parser("sinav", help="üretim sınavları: A otomasyon, B uygulama, C ticari hazırlık; yöntemli/yöntemsiz kollar")
    vsn.add_argument("islem", choices=["baslat", "sonuc", "bilesen", "beceri"])
    vsn.add_argument("--sinav", nargs="*", choices=["A", "B", "C", "D", "E", "F", "G"])
    ve.add_parser("olcum7", help="yedi günlük ölçüm: kart kalitesi, beceri sınaması, bilgi şişmesi, sağlayıcı verimi, disk").add_argument("--gun", type=int, default=7)
    ve.add_parser("talep-hatti-kaydet", help="VEN-TALEP-HATTI iç hat kaydını yaz (kullanıcı anahtarı; hat bu kayıt olmadan çalışmaz)")
    ve.add_parser("talep-pilot", help="UK Contracts Finder'dan son N günün sözleşme+ihale kayıtlarını mevcut izinle çek (salt okunur)").add_argument("--gun", type=int, default=12)
    ve.add_parser("talep", help="toplu talep tablosu: CPV kategorisi başına farklı alıcı, kanıt düzeyi, değer").add_argument("-n", type=int, default=20)
    ve.add_parser("avantaj", help="izinli kayıtlardan kodla avantaj envanteri: doğrulanmış / geliştirilebilir / varsayım").add_argument("--tam", action="store_true")
    vd = ve.add_parser("duraklat", help="yeni girişim önerisi üretimini N gün duraklat (keşif ve araştırma sürer); 0 kaldırır")
    vd.add_argument("--gun", type=int, default=7)
    vd.add_argument("neden", nargs="*")
    ve.add_parser("tekil", help="durdurmaları sınıfla ve mükerrer girişimleri kanonik kayda bağla (silmez)")
    ve.add_parser("revalidate", help="sıkılaştırılmış ayrıştırıcıyla eski sinyalleri yeniden sına").add_argument("parser")
    me = ve.add_parser("measure")
    me.add_argument("skills", nargs="+")
    ve.add_parser("experiment-start").add_argument("id")
    ec = ve.add_parser("experiment-close")
    ec.add_argument("id")
    ec.add_argument("outcome", choices=["DONE", "STOPPED", "INSUFFICIENT_EVIDENCE"])
    ec.add_argument("result", help="JSON: ölçülen değerler ve dersler")
    tk = add("talep", cmd_talep, help="talep hattı kartları (MBS-015): liste ve kullanıcı kararı").add_subparsers(dest="sub", required=True)
    tk.add_parser("liste", help="son kartlar")
    tkk = tk.add_parser("karar", help="bir karta KABUL/RET yaz (yalnız kayıt; hiçbir şey gönderilmez)")
    tkk.add_argument("card_id")
    tkk.add_argument("karar", choices=["KABUL", "RET"])
    tkk.add_argument("--not", dest="not_", default="")
    ev = add("evolution", cmd_evolution, help="ölçülmüş iyileşme: korunan test seti koşuları").add_subparsers(dest="sub", required=True)
    rs = ev.add_parser("register-set")
    rs.add_argument("set_id")
    rs.add_argument("file")
    rs.add_argument("--metric", required=True)
    rs.add_argument("--min-samples", type=int, required=True)
    rs.add_argument("--margin", type=float, required=True)
    rt = ev.add_parser("run-from-task", help="bir görevin model yanıtlarını korunan sette puanla")
    rt.add_argument("set_id")
    rt.add_argument("method")
    rt.add_argument("task_id")
    cp = ev.add_parser("compare")
    cp.add_argument("champion")
    cp.add_argument("challenger")
    ev.add_parser("runs")
    sr = add("source", cmd_source, help="dış kaynak kaydı").add_subparsers(dest="sub", required=True)
    sr.add_parser("register").add_argument("file")
    sr.add_parser("list")
    eg = add("egress", cmd_egress, help="veri çıkış matrisi").add_subparsers(dest="sub", required=True)
    eg.add_parser("status")
    eg.add_parser("accept")
    b = add("budget", cmd_budget).add_subparsers(dest="sub", required=True)
    b.add_parser("status")
    b.add_parser("fixed").add_argument("items", nargs="*", metavar="AD=CHF")
    lim = b.add_parser("limit")
    lim.add_argument("path", default=BUDGET_ROOT)
    lim.add_argument("chf")
    bk = add("backup", cmd_backup).add_subparsers(dest="sub", required=True)
    bk.add_parser("target").add_argument("dir")
    bk.add_parser("create")
    bk.add_parser("verify").add_argument("file", nargs="?")
    dr = bk.add_parser("tatbikat", help="geri yükleme tatbikatı: yedeği geçici klasörde aç, bütünlüğü ve sayıları denetle (gerçek kurulum değişmez)")
    dr.add_argument("file", nargs="?")
    dr.add_argument("--scratch", default=None)
    rs = bk.add_parser("restore")
    rs.add_argument("file")
    rs.add_argument("--recovery", action="store_true", help="kurtarma anahtarıyla (yeni cihaz / temiz hesap)")
    rs.add_argument("--allow-older", action="store_true", help="bu Mac'in aldığı en yeni yedekten eski bir yedeğe bilerek dön")
    mo = add("model", cmd_model, help="model sağlayıcıları ve çağrıları").add_subparsers(dest="sub", required=True)
    mo.add_parser("register-claude")
    mo.add_parser("register-codex", help="ikinci yazan model (Codex CLI, kullanıcının ChatGPT aboneliği): yalnızca PUBLIC ve INTERNAL veri; araçsız")
    mb = mo.add_parser("basari", help="iş türü ve model başına gerçek başarı, maliyet ve süre")
    mb.add_argument("--gun", type=int, default=7)
    mo.add_parser("register-jev", help="karar modeli sağlayıcısı (TypeSafe Jev): yalnızca PUBLIC veri; seçim, puan ve olasılık döndürür")
    mo.add_parser("register-research", help="web araştırma sağlayıcısı: yalnızca PUBLIC veri, yalnızca arama ve okuma")
    mo.add_parser("providers")
    mo.add_parser("calls").add_argument("-n", type=int, default=10)
    ar = add("archive", cmd_archive, help="kişisel dijital arşiv").add_subparsers(dest="sub", required=True)
    ar.add_parser("root").add_argument("dir")
    so = ar.add_parser("source")
    so.add_argument("id")
    so.add_argument("root")
    so.add_argument("--purpose", required=True)
    so.add_argument("--retention", default="kullanıcı silene kadar")
    so.add_argument("--exclude", action="append")
    ing = ar.add_parser("ingest")
    ing.add_argument("id")
    ing.add_argument("--max-mb", type=int, default=256)
    ar.add_parser("verify").add_argument("-n", type=int, default=20)
    ti = ar.add_parser("tier", help="kaynağın alıntıları modele gidebilir mi")
    ti.add_argument("id")
    ti.add_argument("tier", choices=["LOCAL_ONLY", "EXCERPTABLE"])
    ti.add_argument("--prefix", action="append", help="alıntıya açık alt klasör (yinelenebilir); verilmezse kaynağın tamamı")
    ixp = ar.add_parser("index", help="yerel arama dizinini kur/güncelle")
    ixp.add_argument("--source")
    ixp.add_argument("--limit", type=int)
    ar.add_parser("index-status")
    ar.add_parser("index-chats", help="sohbet dışa aktarımını sohbet sohbet dizine al").add_argument("source")
    se = ar.add_parser("search", help="yerel arama (sonuç yalnızca bu terminale yazılır)")
    se.add_argument("query")
    se.add_argument("-n", type=int, default=10)
    se.add_argument("--eligible", action="store_true", help="yalnızca modele gidebilecek parçalar")
    ar.add_parser("status")
    d = add("delete", cmd_delete, help="kalıcı silme (silme günlüğüne yazılır)")
    d.add_argument("kind", choices=sorted(tombstones.DELETABLE))
    d.add_argument("id")
    au = add("audit", cmd_audit).add_subparsers(dest="sub", required=True)
    au.add_parser("verify")
    au.add_parser("tail").add_argument("-n", type=int, default=20)
    return ap


def main(argv=None) -> int:
    a = parser().parse_args(argv)
    app = App(Path(a.home) if a.home else default_db_path().parent)
    try:
        a.fn(app, a)
        return 0
    except signer.UserCancelled as e:
        print(f"Onay verilmedi: {e}", file=sys.stderr)
        return 3
    except (ApprovalRejected, GatewayError) as e:
        print(f"Reddedildi ({e.code}): {e}", file=sys.stderr)
        return 1
    except GoalRejected as e:
        print(f"Görev açılmadı: {e}\nKayıtlı hedefler: mentis goal list · yeni hedef: mentis goal add <dosya>", file=sys.stderr)
        return 1
    except backup.TooManyAttempts as e:
        print(str(e), file=sys.stderr)
        return 5
    except WrongKey as e:
        print(f"Anahtar yanlış: {e}", file=sys.stderr)
        return 4
    except IntegrityFailure as e:
        print(f"VERİTABANI BOZUK — çalışmaya devam edilmiyor: {e}\nRunbook 2 (geri yükleme): docs/runbooks/README.md", file=sys.stderr)
        return 6
    except (bootstrap.AlreadyInitialized, backup.BackupError, control.ControlError, signer.SignerError, FileNotFoundError,
            C.ContractError, ValueError) as e:
        print(f"Hata: {e}", file=sys.stderr)
        return 1
    finally:
        if app._conn is not None:
            app._conn.close()


if __name__ == "__main__":
    raise SystemExit(main())
