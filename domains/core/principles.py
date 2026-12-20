"""Öğrenilmiş ilkeler (ADR-080): öğrenme raporlarından damıtma ve görevlere kanıt olarak verme.

Damıtma model çağırmaz: raporun "Uygulanabilir ilkeler" bölümündeki numaralı maddeler sabit bir kalıpla ayrıştırılır (kural, dayanak,
geçerli olmadığı durum, bağlantılar). İlke web'den derlenmiş bir rapordan geldiği için GÜVENİLMEYEN veridir: görevlere talimat
olarak değil, kanıt bloğu olarak verilir (I-08). Kaynak bağlantısı göstermeyen ilke "ZAYIF" işaretlenir ve öyle sunulur.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3

from domains.ventures import research
from kernel.clock import Clock
from kernel.guardian import audit
from kernel.storage import tx

ITEM = re.compile(r"^\s*\d+[.)]\s+(.+)$")
BOLD = re.compile(r"^\*\*(.+?)\*\*\s*(.*)$")
LIMIT = re.compile(r"Geçerli\s+(?:olmadığı\s+durum|değil)\s*:", re.I)
SECTION = re.compile(r"^#{1,4}\s*(?:9\.?\s*)?Uygulanabilir ilkeler", re.I)
TRACK_OF = {"ARA": "arastirma", "DUS": "dusunme", "PAR": "para", "PIY": "piyasa"}
TRACK_TR = {"arastirma": "araştırma", "dusunme": "düşünme ve karar", "para": "para ve iş modeli", "piyasa": "piyasa ve gündem"}


def extract(report: str) -> list[dict]:
    """Rapordaki ilke maddeleri. Bölüm yoksa ya da kalıba uymuyorsa boş liste döner: uydurma yok."""
    out, on = [], False
    for line in (report or "").splitlines():
        if SECTION.match(line):
            on = True
            continue
        if on and line.startswith("#"):
            break
        m = ITEM.match(line) if on else None
        if not m:
            continue
        body = m.group(1).strip()
        b = BOLD.match(body)
        if b:                                                 # kural kalın yazılmış
            rule, rest = b.group(1), b.group(2)
        elif re.search(r"Dayanak\s*:", body, re.I):           # kalın değil: kural, "Dayanak:" sözcüğüne kadar olan kısımdır
            rule, rest = re.split(r"Dayanak\s*:", body, maxsplit=1, flags=re.I)
            rest = "Dayanak: " + rest
        else:
            continue                                          # dayanağı yazılmamış madde ilke sayılmaz
        rule = rule.strip().rstrip(".")
        lim = LIMIT.split(rest, maxsplit=1)
        basis = re.sub(r"^\s*Dayanak\s*:\s*", "", lim[0], flags=re.I).strip()
        urls = sorted(set(research.LINK.findall(rest)))
        if 12 <= len(rule) <= 300:
            out.append({"rule": rule, "basis": re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", basis)[:300] or "belirtilmemiş",
                        "limit": (lim[1].strip() if len(lim) > 1 else "belirtilmemiş")[:300], "urls": urls[:6]})
    return out


def track_for(conn: sqlite3.Connection, task_id: str) -> str | None:
    if task_id.startswith("TASK-CALISMA-"):                    # çalışma hattı notları (ADR-093): girişimcilik ve para içeriği
        return "para"
    key = re.sub(r"-R\d+$", "", task_id.removeprefix("TASK-OGRENME-"))
    if key[:3] in TRACK_OF and not key.startswith(("S-", "U-")):
        return TRACK_OF[key[:3]]
    r = conn.execute("SELECT track FROM learning_items WHERE item_id=?", (f"OGR-{key}",)).fetchone()
    return r["track"] if r else None


NOTE_LIMIT = 3          # tek bir video notundan en çok bu kadar ilke (14.11.2026: 30 not 273 ilke üretti; 3013 ilkenin 25'i işte kullanıldı)


def distill(conn: sqlite3.Connection, clock: Clock, task_id: str, report: str, *, actor: str, limit: int | None = None, single_source: bool = False) -> int:
    """Bir öğrenme raporunun ilkelerini kaydeder. Aynı kural ikinci kez yazılmaz.
    `single_source`: tek bir anlatıcının notu (video). Bağlantısı olsa da bağımsız kaynak sayılmaz: ilke ZAYIF yazılır. `limit`: en çok kaç ilke (ilk yazılanlar)."""
    track = track_for(conn, task_id)
    if track is None:
        return 0
    n = 0
    with tx(conn):
        for p in extract(report):
            if limit is not None and n >= limit:
                break
            norm = re.sub(r"[^a-z0-9çğıöşü]+", " ", p["rule"].lower()).strip()
            if conn.execute("SELECT 1 FROM principles WHERE norm=?", (norm,)).fetchone():
                continue
            pid = f"ILK-{track[:3].upper()}-{hashlib.sha256(norm.encode()).hexdigest()[:6].upper()}"
            conn.execute("INSERT INTO principles (principle_id, track, rule, basis, limit_text, urls_json, strength, source_task_id, norm, created_ms) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (pid, track, p["rule"], p["basis"], p["limit"], json.dumps(p["urls"]), "KAYNAKLI" if p["urls"] and not single_source else "ZAYIF", task_id, norm, clock.now_ms()))
            n += 1
        if n:
            audit.append(conn, clock, actor=actor, kind="principles.distill", subject=task_id, decision="RECORDED", reason=f"{n} ilke damıtıldı ({track})")
    return n


def listing(conn: sqlite3.Connection, tracks: tuple[str, ...] | None = None) -> list[dict]:
    rows = conn.execute("SELECT * FROM principles ORDER BY strength, track, created_ms DESC").fetchall()      # kaynaklı ilkeler önce; her kolda en yeni önce
    return [{"id": r["principle_id"], "track": r["track"], "rule": r["rule"], "basis": r["basis"], "limit": r["limit_text"], "urls": json.loads(r["urls_json"]), "strength": r["strength"],
             "task": r["source_task_id"]} for r in rows if not tracks or r["track"] in tracks]


def _interleave(groups: list[list]) -> list:
    out, i = [], 0
    while any(groups):
        g = groups[i % len(groups)]
        if g:
            out.append(g.pop(0))
        i += 1
    return out


# --- ADR-151: ilke yükleme deneyi (MBS-013 §4) -----------------------------------------------------------------------------------
EXPERIMENT_ON = True            # TEK ANAHTAR: False ise hiçbir görev kola atanmaz, select bugünkü haliyle çalışır (geri alma = bu satır)
SALT = "ilke-ilgili-v1"           # önceden kayıtlı tuz: atama sha256(görev kimliği + tuz) ile belirlenir; değiştirmek atamayı yeniden dağıtır
ESIK_ORAN = 0.5                 # "ilgili" kolunda ZAYIF ilke, ilgi puanı o sıralamadaki EN İYİ puanın bu oranından azsa yüklenmez. Canlı veride KALİBRE EDİLMEDİ
ARMS = ("kontrol", "ilgili")


def arm_for(task_id: str, topic: str | None = "ilkeler") -> str | None:
    """Görevin deney kolu. Yalnız öğrenme hattı görevleri (TASK-OGRENME-*) ve `ilkeler` konusu: sonuç ölçütü (doğruluk denetimi) yalnız orada var.
    Atama deterministik sözde-rastgele: sha256(görev + tuz) ilk baytının biti. Kayıt dışı görev None alır (denetim kaydına `kol` yazılmaz)."""
    if not EXPERIMENT_ON or topic != "ilkeler" or not task_id.startswith("TASK-OGRENME-"):
        return None
    return ARMS[hashlib.sha256(f"{task_id}|{SALT}".encode()).digest()[0] & 1]


def select_with_info(conn: sqlite3.Connection, tracks: tuple[str, ...] | None = None, limit: int = 40, query: str | None = None, arm: str | None = None) -> tuple[list[dict], dict]:
    """`select` + deney bilgisi. `arm` None ya da "kontrol": bugünkü seçim, birebir.
    "ilgili": işe ilgi yerlerinde (yerlerin %60'ı) puanı en iyi puanın ESIK_ORAN'ından düşük ZAYIF ilke yüklenmez; KAYNAKLI ilkelere dokunulmaz.
    Boşalan yer, ilgi sırasındaki bir sonraki uygun ilkeye (KAYNAKLI ya da eşiği geçen ZAYIF), o da yoksa dengeli seçime gider (kaynaklı önce). Elenen ZAYIF ilke
    dengeli seçimin kuyruğunda da YER ALMAZ: müdahale temiz kalsın. Sorgu yoksa ilgi yeri yoktur: iki kol aynıdır (`altinda` 0)."""
    from domains.core import dedupe
    dup = {x for v in dedupe.duplicates(conn).values() for x in v}       # başka bir ilkenin tekrarı olan kayıt işe ayrıca verilmez (ADR-115)
    rows, out = [p for p in listing(conn, tracks) if p["id"] not in dup], []
    info = {"altinda": 0}
    if query:                                                  # işe göre seçim (ADR-096): yerlerin %60'ı işle en ilgili ilkelere, kalanı dengeli seçime
        from domains.core import retrieval
        by_id = {p["id"]: p for p in rows}
        slots = (limit * 3) // 5
        docs = [(p["id"], f"{p['rule']} {p['basis']} {p['limit']}") for p in rows]
        if arm == "ilgili":
            scored = retrieval.rank_scored(query, docs, len(docs))
            cut = ESIK_ORAN * scored[0][1] if scored else 0.0
            low = {i for i, sc in scored if sc < cut and by_id[i]["strength"] == "ZAYIF"}
            info["altinda"] = sum(1 for i, _ in scored[:slots] if i in low)
            out = [by_id[i] for i, _ in scored if i not in low][:slots]
            rows = [p for p in rows if p["id"] not in low]
        else:
            scored = retrieval.rank_scored(query, docs, slots)
            cut = ESIK_ORAN * scored[0][1] if scored else 0.0     # yalnız kayıt için: kontrol kolu eşiğin altında kaç ZAYIF yükledi
            info["altinda"] = sum(1 for i, sc in scored if sc < cut and by_id[i]["strength"] == "ZAYIF")
            out = [by_id[i] for i, _ in scored]
        rows = [p for p in rows if p not in out]
    for strength in ("KAYNAKLI", "ZAYIF"):
        by_track: dict[str, dict[str, list]] = {}
        for p in rows:
            if p["strength"] == strength:
                by_track.setdefault(p["track"], {}).setdefault(p["task"], []).append(p)
        out += _interleave([_interleave(list(src.values())) for src in by_track.values()])
    return out[:limit], info


def select(conn: sqlite3.Connection, tracks: tuple[str, ...] | None = None, limit: int = 40, query: str | None = None, arm: str | None = None) -> list[dict]:
    """Bir işe verilecek ilkeler: DENGELİ seçim (12.11.2026). Eski sıra (kol adı, sonra en yeni) sınır dolunca bütün bir kolu ve tek bir kaynaktan
    gelen yüzlerce ilkenin gölgesinde kalan eski ilkeleri dışarıda bırakıyordu. Yeni sıra: kaynaklı ilkeler önce; kollar sırayla; her kolun içinde
    kaynak görevler sırayla (en yeni görev önce). Böylece hiçbir kol ve hiçbir tek kaynak (ör. bir kanalın bütün videoları) seçimi ele geçiremez.
    `arm`: deney kolu (ADR-151); None = bugünkü davranış."""
    return select_with_info(conn, tracks, limit, query, arm)[0]


def bundle_detail(conn: sqlite3.Connection, task_id: str, tracks: tuple[str, ...] | None, limit: int, query: str | None) -> tuple[list[str], dict]:
    """`knowledge.bundle` (ilkeler) için kanıt satırları ve denetim kaydı ayrıntısı. Satırlar ve iz AYNI seçimden gelir. Kol yalnız denetim kaydına yazılır:
    kanıt bloğunun metnine, kaynak göstergesine ve dönüş değerine GİRMEZ (puanlayıcı kolu görmemeli)."""
    arm = arm_for(task_id)
    sel, info = select_with_info(conn, tracks, limit, query, arm)
    lines = evidence_lines(conn, tracks, limit, query, arm=arm)
    trace = [{"id": x["id"], "guc": x["strength"]} for x in sel]
    detail = {"ilkeler": trace, "zayif": sum(x["guc"] == "ZAYIF" for x in trace)}
    if arm:
        detail |= {"kol": arm, "altinda": info["altinda"], "ilgili": ESIK_ORAN}
    return lines, detail


def evidence_lines(conn: sqlite3.Connection, tracks: tuple[str, ...] | None = None, limit: int = 40, query: str | None = None, arm: str | None = None) -> list[str]:
    """Görevlere kanıt olarak verilecek satırlar. Güç düzeyi ve sınır her satırda; ilke bir talimat değildir."""
    from domains.core import constraints
    warn = constraints.warnings(conn)                           # kullanıcı kısıtıyla çelişen ilke 'KULLANMA' notuyla gider (ADR-099)
    from domains.core import dedupe
    sup = dedupe.support(conn)

    def rep(pid: str) -> str:
        s_ = sup.get(pid)
        return f" (aynı kural {s_['repeats']} kayıtta daha geçiyor; {s_['groups']} ayrı kaynak grubu — tekrar, bağımsız doğrulama değildir)" if s_ else ""
    return [f"öğrenilmiş ilke {p['id']} [{TRACK_TR[p['track']]}; {'kaynaklı' if p['strength'] == 'KAYNAKLI' else 'ZAYIF: tek anlatıcı ya da kaynak gösterilmemiş; bağımsız doğrulanmadı'}] {p['rule']}. "
            f"Dayanak: {p['basis']}. Geçerli olmadığı durum: {p['limit']}" + rep(p["id"]) + warn.get(p["id"], "") for p in select(conn, tracks, limit, query, arm)]


def counts(conn: sqlite3.Connection) -> dict:
    return {r["track"]: {"total": r["n"], "weak": r["w"]} for r in conn.execute("SELECT track, COUNT(*) n, SUM(strength='ZAYIF') w FROM principles GROUP BY track").fetchall()}


ACCURACY_FLOOR = 60.0


def apply_accuracy(conn: sqlite3.Connection, clock: Clock, task_id: str, oran: float | None, *, actor: str) -> int:
    """Düzeltme halkası (ADR-080 halka 6): doğruluk denetiminde eşiğin altında kalan rapordan damıtılan ilkeler ZAYIF'a düşürülür.
    Oran verilemediyse (az örneklem) hiçbir şey değişmez. Yükseltme yapılmaz: tek denetim, bir ilkeyi 'kaynaklı' yapmaya yetmez."""
    if oran is None or oran >= ACCURACY_FLOOR:
        return 0
    with tx(conn):
        n = conn.execute("UPDATE principles SET strength='ZAYIF' WHERE source_task_id=? AND strength!='ZAYIF'", (task_id,)).rowcount
        if n:
            audit.append(conn, clock, actor=actor, kind="principles.downgrade", subject=task_id, decision="RECORDED", reason=f"doğruluk {oran} < {ACCURACY_FLOOR}: {n} ilke ZAYIF'a düşürüldü")
    return n
