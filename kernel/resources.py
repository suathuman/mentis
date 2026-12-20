"""Kaynak koruması (MBS-011 §1, ADR-145): MENTIS kendi yükünü makinenin durumuna göre ayarlar.

Ölçüm yalnız okumadır (statvfs, sysctl); başka hiçbir süreç kapatılmaz, hiçbir dosya silinmez. Üç seviye:
  NORMAL — olağan sıra.
  BASKI  — paralellik düşer: aynı anda en çok bir MENTIS görevi ve bir ağır alt süreç. Öğrenme durmaz, sırayla yürür (MBS-011: "paralelliği
           dinamik azalt"); takas başka uygulamalar yüzünden sürekli yüksek olabilir, öğrenmeyi kalıcı durdurmak istenmez.
  KRITIK — yalnız kullanıcı emirleri ile CORE/ticari işler; bunların da ağır model alt süreci (Claude/Codex) açan adımları bekler.
Bekleyen iş düşmez, silinmez: seviye düşünce sıradan alınır. Seviye değişimi denetim kaydına bir kez yazılır (her alma denemesinde değil).
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import time
from pathlib import Path

LEVELS = ("NORMAL", "BASKI", "KRITIK")
# Eşikler [TASARIM]: kanıtla ayarlanır. Disk (21.11.2026 ölçümü, ADR-153): MENTIS günlük çalışmada iç diske ~0,06 GiB/gün yazar; tepe yedektir
# (~0,6 GiB geçici kopya + bellek/takas ~1,2 GiB). KRITIK 6 ve BASKI 10 bu tepenin ~3 ve ~5 katı. Geçiş betiklerinin eşiği (15) ayrıdır. <home>/kaynak-esikleri.json ile kullanıcı değiştirebilir (yalnız bu anahtarlar).
DEFAULTS = {"baski_disk_gib": 10.0, "kritik_disk_gib": 6.0, "baski_swap_pct": 85.0, "baski_bellek_seviyesi": 25, "kritik_bellek_seviyesi": 10,
            "baski_mentis_mb": 3000.0, "olcum_aralik_sn": 30}
LOW_PREFIXES = ("TASK-OGRENME-", "TASK-OLCUM", "TASK-CALISMA-", "TASK-BECERI-", "TASK-KASIF-", "TASK-TALEPKART-", "TASK-SINAMA", "TASK-ELEME", "TASK-EVRIM-")
COMMERCIAL_PREFIXES = ("TASK-OTONOMI-", "TASK-GIRISIM-", "TASK-TALEP-", "TASK-HAZIRLIK-", "TASK-OZ-")
META_KEY = "kaynak_seviyesi"

_cache: dict = {"at": 0.0, "home": None, "value": None}


def thresholds(home: Path | None) -> dict:
    t = dict(DEFAULTS)
    try:
        if home is not None and (Path(home) / "kaynak-esikleri.json").exists():
            user = json.loads((Path(home) / "kaynak-esikleri.json").read_text())
            t.update({k: float(v) for k, v in user.items() if k in DEFAULTS and isinstance(v, (int, float))})
    except (OSError, ValueError):
        pass
    from kernel import disk
    resume = disk.readonly_resume() / disk.GIB                     # sıra zorunlu: salt okumadan dönüş < KRITIK < BASKI; bozuk kullanıcı değeri yok sayılır
    if not resume < t["kritik_disk_gib"] < t["baski_disk_gib"]:
        t["kritik_disk_gib"], t["baski_disk_gib"] = DEFAULTS["kritik_disk_gib"], DEFAULTS["baski_disk_gib"]
    return t


def _sysctl(name: str) -> str | None:
    try:
        return subprocess.run(["/usr/sbin/sysctl", "-n", name], capture_output=True, text=True, timeout=3).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        return None


def probe(home: Path | None) -> dict:
    """Gerçek ölçüm. Ölçülemeyen değer None kalır (sıfır kabul edilmez)."""
    over = os.environ.get("MENTIS_KAYNAK_OLCUM")                      # testler ve tatbikat için sabit ölçüm (JSON)
    if over:
        try:
            return {"disk_free_gib": None, "swap_used_pct": None, "mem_level": None, "mentis_rss_mb": None, "mentis_heavy": None, **json.loads(over)}
        except ValueError:
            pass
    out = {"disk_free_gib": None, "swap_used_pct": None, "mem_level": None}
    from kernel import disk
    fb = disk.free_bytes(home)                                       # tek ölçüm işlevi (ADR-153)
    if fb is not None:
        out["disk_free_gib"] = round(fb / disk.GIB, 2)
    sw = _sysctl("vm.swapusage")                                     # "total = 10240.00M  used = 8898.19M  free = ..."
    m = re.search(r"total = ([\d.]+)M\s+used = ([\d.]+)M", sw or "")
    if m and float(m.group(1)) > 0:
        out["swap_used_pct"] = round(100 * float(m.group(2)) / float(m.group(1)), 1)
    lv = _sysctl("kern.memorystatus_level")                          # 0–100: boş bellek yüzdesi (macOS)
    if lv and lv.isdigit():
        out["mem_level"] = int(lv)
    t = own_tree()                                                   # MENTIS'in kendi süreç ağacı (model CLI ve araç alt süreçleri dahil)
    out.update(mentis_rss_mb=t["rss_mb"], mentis_heavy=t["heavy"], mentis_processes=t["processes"])
    return out


def measure(home: Path | None, *, now: float | None = None) -> dict:
    """Önbellekli ölçüm: alma döngüsü sık döner, sysctl her seferinde çalıştırılmaz."""
    now = time.monotonic() if now is None else now
    t = thresholds(home)
    if _cache["value"] is not None and _cache["home"] == str(home) and now - _cache["at"] < t["olcum_aralik_sn"]:
        return _cache["value"]
    v = probe(home)
    _cache.update(at=now, home=str(home), value=v)
    return v


def reset_cache() -> None:
    _cache.update(at=0.0, home=None, value=None)


def level_of(m: dict, t: dict) -> tuple[str, list[str]]:
    why_k, why_b = [], []
    d, s, lv = m.get("disk_free_gib"), m.get("swap_used_pct"), m.get("mem_level")
    if d is not None and d < t["kritik_disk_gib"]:
        why_k.append(f"disk {d} GiB < {t['kritik_disk_gib']:g}")
    if lv is not None and lv < t["kritik_bellek_seviyesi"]:
        why_k.append(f"bellek seviyesi {lv} < {t['kritik_bellek_seviyesi']:g}")
    if why_k:
        return "KRITIK", why_k
    if d is not None and d < t["baski_disk_gib"]:
        why_b.append(f"disk {d} GiB < {t['baski_disk_gib']:g}")
    if s is not None and s > t["baski_swap_pct"]:
        why_b.append(f"swap %{s} > %{t['baski_swap_pct']:g}")
    if lv is not None and lv < t["baski_bellek_seviyesi"]:
        why_b.append(f"bellek seviyesi {lv} < {t['baski_bellek_seviyesi']:g}")
    mr = m.get("mentis_rss_mb")
    if mr is not None and mr > t["baski_mentis_mb"]:
        why_b.append(f"MENTIS süreçleri {mr:g} MB > {t['baski_mentis_mb']:g}")
    return ("BASKI", why_b) if why_b else ("NORMAL", [])


def current(conn: sqlite3.Connection, clock, home: Path | None) -> tuple[str, list[str], dict]:
    """Seviyeyi ölçer; önceki seviyeden farklıysa bir kez denetim kaydı yazar."""
    m = measure(home)
    lvl, why = level_of(m, thresholds(home))
    try:
        r = conn.execute("SELECT value FROM meta WHERE key=?", (META_KEY,)).fetchone()
        prev = json.loads(r[0]).get("seviye") if r else "NORMAL"
        if prev != lvl:
            from kernel.guardian import audit
            conn.execute("INSERT INTO meta (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                         (META_KEY, json.dumps({"seviye": lvl, "neden": why, "olcum": m, "at_ms": clock.now_ms()}, ensure_ascii=False)))
            audit.append(conn, clock, actor="system:kaynak", kind="resources.level", subject="mentis", decision="RECORDED",
                         reason=f"{prev} → {lvl}" + (f": {'; '.join(why)}" if why else ""), detail={"olcum": m})
    except (sqlite3.OperationalError, ValueError, TypeError):
        pass
    return lvl, why, m


def defer_reason(conn: sqlite3.Connection, clock, home: Path | None, task_id: str, record: dict, *, heavy: bool, user: bool) -> str | None:
    """Bu görev şu seviyede alınmamalıysa nedeni. Kullanıcı emri hiçbir seviyede bekletilmez (kullanıcı kendi makinesini bilir)."""
    lvl, why, m = current(conn, clock, home)
    if user:
        return None
    tag = f"kaynak {lvl}" + (f" ({'; '.join(why)})" if why else "")
    hv = m.get("mentis_heavy")
    if heavy and hv is not None and hv >= HEAVY_CAP[lvl]:
        return f"{tag}: açık ağır alt süreç {hv} ≥ tavan {HEAVY_CAP[lvl]}"
    if lvl == "NORMAL":
        return None
    if lvl == "KRITIK" and task_id.startswith(LOW_PREFIXES):
        return f"{tag}: düşük öncelikli iş bekler"
    running = conn.execute("SELECT COUNT(*) FROM tasks WHERE state='RUNNING'").fetchone()[0]
    if running >= 1:
        return f"{tag}: aynı anda en çok bir görev"
    if lvl == "KRITIK":
        core_or_commercial = record.get("owner_domain") == "CORE" or task_id.startswith(COMMERCIAL_PREFIXES)
        if not core_or_commercial:
            return f"{tag}: yalnız CORE ve ticari iş"
        if heavy:                                                     # tavan 0 olduğundan yukarıda zaten bekler; açık kural
            return f"{tag}: ağır model alt süreci açılmaz"
    return None


def hygiene(home: Path, *, top: int = 12) -> dict:
    """MENTIS'in kendi büyük dosyaları (yalnız rapor; silme önerisi bile kullanıcı kararıdır)."""
    home = Path(home)
    files = []
    for p in home.rglob("*"):
        try:
            if p.is_file() and not p.is_symlink():
                files.append((p.stat().st_size, str(p.relative_to(home))))
        except OSError:
            continue
    logs = Path.home() / "Library" / "Logs" / "MENTIS"
    log_size = sum(f.stat().st_size for f in logs.glob("*") if f.is_file()) if logs.exists() else 0
    wal = home / "control.db-wal"
    return {"home_bytes": sum(s for s, _ in files), "largest": sorted(files, reverse=True)[:top], "logs_bytes": log_size,
            "wal_bytes": wal.stat().st_size if wal.exists() else 0}


HEAVY_NAMES = ("claude", "codex")                                  # model CLI alt süreçleri (MCP yardımcıları bunların çocuğudur, ayrıca sayılmaz)
HEAVY_CAP = {"NORMAL": 2, "BASKI": 1, "KRITIK": 0}                    # aynı anda açık ağır alt süreç tavanı (MENTIS'in kendi süreç ağacında)


def own_tree(root_pid: int | None = None) -> dict:
    """MENTIS süreç ağacı (kontrol süreci + işçi + model/araç alt süreçleri): sayı, RSS. Sıkıştırılmış bellek `ps` ile ölçülemez:
    None bırakılır (sıfır sayılmaz). Yalnız okuma; hiçbir süreç kapatılmaz."""
    root = root_pid or os.getpid()
    try:
        out = subprocess.run(["/bin/ps", "-axo", "pid=,ppid=,rss=,comm="], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return {"processes": None, "rss_mb": None, "heavy": None, "compressed_mb": None, "detail": []}
    rows = []
    for line in out.splitlines():
        parts = line.split(None, 3)
        if len(parts) == 4 and parts[0].isdigit() and parts[1].isdigit():
            rows.append((int(parts[0]), int(parts[1]), int(parts[2]) if parts[2].isdigit() else 0, parts[3]))
    kids: dict[int, list] = {}
    for r in rows:
        kids.setdefault(r[1], []).append(r)
    me = next((r for r in rows if r[0] == root), None)
    tree, stack = ([me] if me else []), [root]
    while stack:
        for r in kids.get(stack.pop(), []):
            tree.append(r)
            stack.append(r[0])
    heavy = [r for r in tree if r[0] != root and os.path.basename(r[3]).lower().startswith(HEAVY_NAMES)]
    return {"processes": len(tree), "rss_mb": round(sum(r[2] for r in tree) / 1024, 1), "heavy": len(heavy), "compressed_mb": None,
            "detail": [{"pid": r[0], "ppid": r[1], "rss_mb": round(r[2] / 1024, 1), "komut": os.path.basename(r[3])[:40]} for r in tree]}


def daemon_pid(home: Path) -> int | None:
    """Bu kurulumun sürekli çekirdek süreci (mentis serve). CLI raporu için; yalnız okuma."""
    try:
        out = subprocess.run(["/bin/ps", "-axo", "pid=,command="], capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    for line in out.splitlines():
        pid, _, cmd = line.strip().partition(" ")
        if pid.isdigit() and "apps.cli.main" in cmd and str(home) in cmd and cmd.rstrip().endswith(" serve"):
            return int(pid)
    return None
