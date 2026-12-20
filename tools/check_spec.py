#!/usr/bin/env python3
"""MENTIS şartname seti tutarlılık denetimi. Gereksinim: PyYAML, jsonschema (tools/requirements.txt).
Kullanım: python3 tools/check_spec.py   (depo kökünden)"""
import re, sys, pathlib
import json
import yaml
try:
    import jsonschema
except ImportError:
    jsonschema = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
errors = []
def err(msg): errors.append(msg)

# 1) Sözleşme örnekleri zorunlu alan listesine uyuyor mu
req = yaml.safe_load((ROOT / "contracts/required_fields.yaml").read_text(encoding="utf-8"))
enums = req.pop("enums")
for name, fields in req.items():
    p = ROOT / "contracts/examples" / f"{name}.yaml"
    if not p.exists(): err(f"örnek yok: {p.name}"); continue
    data = yaml.safe_load(p.read_text(encoding="utf-8"))
    missing = [f for f in fields if f not in data]
    extra = [k for k in data if k not in fields]
    if missing: err(f"{p.name}: eksik alan {missing}")
    if extra: err(f"{p.name}: listede olmayan alan {extra}")
ex = lambda n: yaml.safe_load((ROOT / "contracts/examples" / f"{n}.yaml").read_text(encoding="utf-8"))
if ex("task")["state"] not in enums["task_state"]: err("task.state enum dışı")
if ex("task")["authority_location"] not in enums["authority_location"]: err("task.authority_location enum dışı")
if ex("action")["execution"]["state"] not in enums["action_state"]: err("action.state enum dışı")
if ex("evidence")["claim_type"] not in enums["claim_type"]: err("evidence.claim_type enum dışı")
if ex("event")["classification"] not in enums["data_class"]: err("event.classification enum dışı")
for k in ("risk_hint",):
    if ex("action")[k] not in enums["risk"]: err(f"action.{k} enum dışı")

# 1b) Şemalar: örnekler geçmeli, geçersiz fixture'lar reddedilmeli
if jsonschema is None:
    err("jsonschema kurulu değil; şema denetimi yapılamadı (pip install -r tools/requirements.txt)")
else:
    # Şema sürümleme (O-42): contracts/schemas/v<n>/<ad>.schema.json. Bir sözleşmenin güncel sürümü,
    # dosyasının bulunduğu en yüksek n'dir. examples/ ve required_fields.yaml güncel sürümü anlatır;
    # eski sürüm örnekleri examples/v<n>/ altındadır ve kendi sürümünün şemasından geçmek zorundadır.
    validators = {}
    vdirs = sorted((d for d in (ROOT / "contracts/schemas").iterdir() if re.fullmatch(r"v\d+", d.name)), key=lambda d: int(d.name[1:]))
    if not vdirs: err("contracts/schemas altında v<n> dizini yok")
    for stray in (ROOT / "contracts/schemas").glob("*.json"): err(f"sürümsüz şema dosyası: {stray.name}")
    for name in req:
        have = [d for d in vdirs if (d / f"{name}.schema.json").exists()]
        if not have: err(f"şema yok: {name}.schema.json"); continue
        for d in have:
            sch = json.loads((d / f"{name}.schema.json").read_text(encoding="utf-8"))
            if sch["properties"]["schema_version"].get("const") != int(d.name[1:]): err(f"{d.name}/{name}: schema_version const dizinle aynı değil")
            if d is not have[-1]:
                old_ex = ROOT / "contracts/examples" / d.name / f"{name}.yaml"
                if not old_ex.exists(): err(f"eski sürüm örneği yok: examples/{d.name}/{name}.yaml"); continue
                for e in jsonschema.Draft202012Validator(sch).iter_errors(yaml.safe_load(old_ex.read_text(encoding="utf-8"))):
                    err(f"examples/{d.name}/{name}.yaml kendi şemasından geçmiyor: {e.message[:100]}")
        sp = have[-1] / f"{name}.schema.json"
        schema = json.loads(sp.read_text(encoding="utf-8"))
        if sorted(schema["required"]) != sorted(req[name]): err(f"{sp.name}: required listesi required_fields.yaml ile aynı değil")
        validators[name] = jsonschema.Draft202012Validator(schema)
        for e in validators[name].iter_errors(ex(name)): err(f"examples/{name}.yaml şemadan geçmiyor: {e.message[:100]}")
    inv_files = sorted((ROOT / "contracts/fixtures/invalid").glob("*.yaml"))
    if not inv_files: err("geçersiz fixture yok")
    for f in inv_files:
        name = f.name.split("__")[0]
        if name not in validators: err(f"{f.name}: bilinmeyen sözleşme"); continue
        if (yaml.safe_load(f.read_text(encoding="utf-8")) or {}).get("schema_version") != validators[name].schema["properties"]["schema_version"].get("const"):
            err(f"fixtures/invalid/{f.name}: güncel schema_version taşımıyor (yanlış nedenle reddedilir)")
        if not any(True for _ in validators[name].iter_errors(yaml.safe_load(f.read_text(encoding="utf-8")))):
            err(f"fixtures/invalid/{f.name}: reddedilmesi gerekirken geçti")

# 1c) Durum makineleri
sm = yaml.safe_load((ROOT / "contracts/state_machines.yaml").read_text(encoding="utf-8"))
for kind, enum_name in (("task", "task_state"), ("action", "action_state"), ("model_call", "model_call_state")):
    m = sm[kind]; tr = m["transitions"]; term = set(m["terminal"]); states = set(enums[enum_name])
    used = set(tr) | {s for v in tr.values() for s in v} | term | {m["initial"]}
    if used != states: err(f"{kind} durumları enum ile uyuşmuyor: {sorted(used ^ states)}")
    for s in term:
        if tr.get(s): err(f"{kind}: terminal {s} durumundan çıkış var")
    for s in states - term:
        if not tr.get(s): err(f"{kind}: {s} çıkışsız ama terminal değil")
    seen, stack = set(), [m["initial"]]
    while stack:
        s = stack.pop()
        if s in seen: continue
        seen.add(s); stack.extend(tr.get(s, []))
    if seen != states: err(f"{kind}: başlangıçtan ulaşılamayan durumlar {sorted(states - seen)}")
    can_end = set(term); changed = True
    while changed:
        changed = False
        for s, outs in tr.items():
            if s not in can_end and any(o in can_end for o in outs): can_end.add(s); changed = True
    if can_end != states: err(f"{kind}: terminale ulaşamayan durumlar {sorted(states - can_end)}")
act = sm["action"]["transitions"]
if "DISPATCHED" in act["UNKNOWN"]: err("action: UNKNOWN → DISPATCHED kör tekrar demektir")
pre = {"PROPOSED", "VALIDATED", "WAITING_APPROVAL", "AUTHORIZED", "RESERVED"}
for s in ("DISPATCHED", "SUCCEEDED", "FAILED", "UNKNOWN", "RECONCILED", "COMPENSATION_PENDING"):
    if pre & set(act.get(s, [])): err(f"action: {s} gönderim öncesi duruma dönüyor")
if "COMPLETED" not in sm["task"]["transitions"]["VERIFYING"] or any("COMPLETED" in v for k, v in sm["task"]["transitions"].items() if k != "VERIFYING"):
    err("task: COMPLETED yalnızca VERIFYING'den ulaşılabilir olmalı")

# 1d) Risk kuralları ve çıkış matrisi
rr = yaml.safe_load((ROOT / "contracts/risk_rules.yaml").read_text(encoding="utf-8"))
if rr["on_unknown_tool"] != "DENY" or rr["on_unresolvable_parameters"] != "DENY" or rr["agent_hint"] != "RAISE_ONLY":
    err("risk_rules: fail-closed varsayılanları değişmiş")
for r in rr["rules"]:
    lvl = r["effect"].get("at_least") or r["effect"].get("above_threshold")
    if lvl and lvl not in enums["risk"]: err(f"risk_rules {r['id']}: bilinmeyen sınıf {lvl}")
    th = r["effect"].get("threshold")
    if th and th not in rr["thresholds"]: err(f"risk_rules {r['id']}: tanımsız eşik {th}")
ap = rr.get("approval_policy") or {}
if set(ap.get("classes", {})) != set(enums["risk"]): err("risk_rules.approval_policy: her risk sınıfı için bir satır olmalı")
else:
    if ap["classes"]["R4"] != {"approval": "ALWAYS", "user_presence": True, "auth_methods": ["LOCAL_REAUTH"]}: err("risk_rules: R4 yalnızca yerel yeniden kimlik doğrulamayla ve her zaman onayla")
    if ap["classes"]["R3"]["approval"] != "ALWAYS" or not ap["classes"]["R3"]["user_presence"]: err("risk_rules: R3 her zaman onay ve kullanıcı varlığı ister")
    if enums["risk"].index(ap.get("max_preauthorized", "R4")) > 2: err("risk_rules: max_preauthorized R2'yi aşamaz")
pf = rr.get("approval_profiles") or {}
if set(pf) != {"STRICT", "AUTONOMOUS"} or pf["STRICT"] != {}: err("risk_rules.approval_profiles: STRICT (boş) ve AUTONOMOUS olmalı")
elif enums["risk"].index(pf["AUTONOMOUS"].get("auto_ceiling", "R4")) > 3: err("risk_rules: AUTONOMOUS.auto_ceiling R3'ü aşamaz (R4 her zaman açık onay)")
if rr.get("pending_limit") != "DENY": err("risk_rules: pending_limit DENY olmalı (fail closed)")
if set(rr.get("null_threshold", {})) != set(rr["thresholds"]): err("risk_rules: her eşik için null_threshold satırı olmalı")
if ex("action")["guardian_assessment"]["rule_table_version"] != rr["version"]: err("action örneği güncel kural tablosu sürümünü taşımıyor")
matched = set(ex("action")["guardian_assessment"]["matched_rules"])
if not matched <= {r["id"] for r in rr["rules"]}: err("action örneği tanımsız risk kuralına atıf yapıyor")
em = yaml.safe_load((ROOT / "contracts/egress_matrix.yaml").read_text(encoding="utf-8"))
if list(em["matrix"]) != enums["data_class"]: err("egress_matrix sınıfları data_class enum ile aynı değil")
if em["matrix"]["RESTRICTED"]["model_provider"] != "DENY" or em["unknown_class_treated_as"] != "RESTRICTED":
    err("egress_matrix: RESTRICTED varsayılanları gevşetilmiş")

# Yalnızca şartname: kök dizindeki .md dosyaları ve docs/. Kod, .venv, node_modules vb. taranmaz.
md_files = sorted(ROOT.glob("*.md")) + sorted(DOCS.rglob("*.md"))
texts = {p: p.read_text(encoding="utf-8") for p in md_files}

# 2) docs içindeki her yaml bloğu çözümlenebiliyor mu
for p, t in texts.items():
    for i, m in enumerate(re.finditer(r"```yaml\n(.*?)```", t, flags=re.S)):
        try: yaml.safe_load(m.group(1))
        except Exception as e: err(f"{p.relative_to(ROOT)}: yaml bloğu {i+1} bozuk: {str(e).splitlines()[0]}")

# 3) Göreli bağlantılar
for p, t in texts.items():
    for link in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", t):
        if link.startswith(("http://", "https://", "mailto:")): continue
        if not (p.parent / link).exists(): err(f"{p.relative_to(ROOT)}: kırık bağlantı {link}")

# 4) Kapı – faz – değişmez tutarlılığı
gt = texts[DOCS / "23-test-kapilari.md"]
gates = {}
for m in re.finditer(r"(?m)^\| (G\d\d) \|(.*)\|$", gt):
    cols = [c.strip() for c in m.group(2).split("|")]
    if len(cols) != 6: err(f"{m.group(1)}: sütun sayısı {len(cols)+1}"); continue
    gates[m.group(1)] = {"type": cols[2], "crit": cols[3], "phase": cols[4], "inv": cols[5]}
TYPES = {"SIFIR-İHLAL", "EŞİK", "KULLANICI-KABULÜ", "GERÇEK-DÜNYA"}
for g, d in gates.items():
    if d["type"] not in TYPES: err(f"{g}: bilinmeyen tür {d['type']}")
    if not d["crit"]: err(f"{g}: ölçüt boş")
    if not re.fullmatch(r"[0-8]", d["phase"]): err(f"{g}: faz geçersiz {d['phase']}")
ids = sorted(gates)
if ids != [f"G{i:02d}" for i in range(1, len(ids) + 1)]: err("kapı numaraları ardışık değil")

it = texts[DOCS / "26-degismezler.md"]
invs = {m.group(1): re.findall(r"G\d\d", m.group(2)) for m in re.finditer(r"(?m)^\| (I-\d\d) \|.*\|([^|]*)\|$", it)}
for i, gs in invs.items():
    if not gs: err(f"{i}: kapısı yok")
    for g in gs:
        if g not in gates: err(f"{i}: olmayan kapı {g}")
        elif i not in gates[g]["inv"]: err(f"{i} ↔ {g}: kapı tablosu bu değişmezi anmıyor")
for g, d in gates.items():
    for i in re.findall(r"I-\d\d", d["inv"]):
        if i not in invs: err(f"{g}: olmayan değişmez {i}")
        elif g not in invs[i]: err(f"{g} ↔ {i}: değişmez tablosu bu kapıyı anmıyor")
    if not re.search(r"I-\d\d", d["inv"]) and d["inv"] != "kalite kapısı": err(f"{g}: değişmez ya da 'kalite kapısı' yazmalı")

rt = texts[DOCS / "24-yol-haritasi.md"]
for m in re.finditer(r"(?m)^\| ([0-7])\. .*\|([^|]*)\|$", rt):
    ph, listed = m.group(1), set(re.findall(r"G\d\d", m.group(2)))
    expected = {g for g, d in gates.items() if d["phase"] == ph}
    if listed != expected: err(f"yol haritası Faz {ph}: {sorted(listed ^ expected)} uyuşmuyor")

for ph in ("1", "2", "3"):
    ft = texts[DOCS / f"faz-{ph}-is-plani.md"]
    listed = set(re.findall(r"G\d\d", "".join(re.findall(r"(?m)^\| \d+ \|.*$", ft))))
    expected = {g for g, d in gates.items() if d["phase"] == ph}
    if listed != expected: err(f"Faz {ph} iş planı: {sorted(listed ^ expected)} uyuşmuyor")

for ph in ("1", "2", "3"):
    sp_ = DOCS / f"faz-{ph}-senaryolari.md"
    if sp_ not in texts: continue
    sc = texts[sp_]
    sc_count = {}
    for g in re.findall(r"(?m)^\| (G\d\d)-S\d+ \|", sc): sc_count[g] = sc_count.get(g, 0) + 1
    fx = {g for g, d in gates.items() if d["phase"] == ph}
    for g in sorted(fx):
        if sc_count.get(g, 0) < 3: err(f"{g}: Faz {ph} senaryosu {sc_count.get(g, 0)} (en az 3)")
    for g in sorted(set(sc_count) - fx): err(f"{g}: Faz {ph} kapısı değil ama senaryosu var")
    if len(set(re.findall(r"(?m)^\| (G\d\d-S\d+) \|", sc))) != sum(sc_count.values()): err(f"Faz {ph}: senaryo kimlikleri benzersiz değil")

# 5) ADR ve açık karar referansları
alltext = "\n".join(texts.values())
adr_defined = set(re.findall(r"(?m)^\| (ADR-\d{3}) \|", texts[DOCS / "02-karar-envanteri.md"]))
for a in sorted(set(re.findall(r"ADR-\d{3}", alltext)) - adr_defined): err(f"tanımsız {a}")
for a in sorted(adr_defined):
    if int(a[4:]) >= 31 and not list((DOCS / "adr").glob(f"{a}-*.md")): err(f"{a}: ADR dosyası yok")
o_defined = set(re.findall(r"(?m)^\| (O-\d\d) \|", texts[DOCS / "25-acik-kararlar.md"]))
for o in sorted(set(re.findall(r"\bO-\d\d\b", alltext)) - o_defined): err(f"tanımsız {o}")
for i in sorted(set(re.findall(r"\bI-\d\d\b", alltext)) - set(invs)): err(f"tanımsız {i}")
for g in sorted(set(re.findall(r"\bG\d\d\b", alltext)) - set(gates)): err(f"tanımsız {g}")

# 6) Dosya boyutu: tek oturumda okunabilir kalsın
for p in md_files:
    if p.stat().st_size > 40_000: err(f"{p.relative_to(ROOT)}: {p.stat().st_size} bayt > 40 KB")

print(f"{len(md_files)} md dosyası, {len(req)} sözleşme, {len(gates)} kapı, {len(invs)} değişmez, "
      f"{len(adr_defined)} ADR, {len(o_defined)} açık karar")
if errors:
    print(f"\n{len(errors)} HATA:"); [print("  -", e) for e in errors]; sys.exit(1)
print("Tutarlı.")
