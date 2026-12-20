"""Korunan kullanıcı projeleri (kullanıcı kararı 19.11.2026, ADR-145).

Kullanıcının kendi projeleri MENTIS'in girişimi değildir. MENTIS bunları izleyebilir, izinli bilgiyi okuyabilir ve genel ders çıkarabilir; ama
müdahale etmez, geliştirmez, ticari olarak kullanmaz ve kendi girişimi saymaz. Bu kural kullanıcı açıkça yeniden izin verene kadar sürer.
Listeyi yalnız kullanıcı, imzalı kontrol düzlemi değişikliğiyle değiştirir (`mentis ventures korunan --ekle/--cikar` → kind 'ventures.protected.set', R4). Kayıt yoksa tohum liste geçerlidir.
"""
from __future__ import annotations

import json
import re
import sqlite3

META_KEY = "korunan_projeler"
SEED = [{"ad": "GLADSHEIM", "anahtarlar": ["GLADSHEIM"], "kapsam": "yalnız izleme ve genel öğrenme",
         "neden": "kullanıcının kendi projesi (kullanıcı kararı 19.11.2026)"}]


def items(conn: sqlite3.Connection) -> list[dict]:
    try:
        r = conn.execute("SELECT value FROM meta WHERE key=?", (META_KEY,)).fetchone()
    except sqlite3.OperationalError:
        return list(SEED)
    if r is None:
        return list(SEED)
    try:
        v = json.loads(r[0])
    except (ValueError, TypeError):
        return list(SEED)                                            # bozuk kayıt korumayı kaldırmaz
    return v if isinstance(v, list) else list(SEED)


def match(conn: sqlite3.Connection, *texts: str) -> str | None:
    """Metinlerden biri korunan bir projeyi anıyorsa projenin adı."""
    blob = " ".join(t for t in texts if isinstance(t, str)).upper()
    for p in items(conn):
        for k in p.get("anahtarlar") or [p.get("ad", "")]:
            if k and re.search(rf"(?<![A-Z0-9]){re.escape(k.upper())}(?![A-Z0-9])", blob):
                return p["ad"]
    return None


def matches_venture(conn: sqlite3.Connection, rec: dict) -> str | None:
    return match(conn, str(rec.get("venture_id") or ""), str(rec.get("name") or ""), str(rec.get("summary") or ""))


def proposed(conn: sqlite3.Connection, *, add: str | None = None, remove: str | None = None, reason: str) -> list[dict]:
    """Yeni liste önerisi (yazmaz). Uygulama yalnız imzalı kontrol düzlemi değişikliğiyle olur: kind 'ventures.protected.set' (R4)."""
    if not isinstance(reason, str) or len(reason.strip()) < 5:
        raise ValueError("neden yazılmalı")
    cur = items(conn)
    if add and not any(p["ad"] == add.strip().upper() for p in cur):
        cur.append({"ad": add.strip().upper(), "anahtarlar": [add.strip().upper()], "kapsam": "yalnız izleme ve genel öğrenme", "neden": reason.strip()[:200]})
    if remove:
        cur = [p for p in cur if p["ad"] != remove.strip().upper()]
    return cur


def apply_signed(conn: sqlite3.Connection, payload: dict) -> None:
    """Yalnız kernel/guardian/control.py çağırır (imza doğrulandıktan sonra)."""
    rows = payload.get("items")
    if not isinstance(rows, list) or not all(isinstance(p, dict) and isinstance(p.get("ad"), str) and p["ad"].strip() for p in rows):
        raise ValueError("korunan proje listesi geçersiz")
    clean = [{"ad": p["ad"].strip().upper(), "anahtarlar": [str(k).upper() for k in (p.get("anahtarlar") or [p["ad"]]) if str(k).strip()],
              "kapsam": str(p.get("kapsam") or "yalnız izleme ve genel öğrenme")[:120], "neden": str(p.get("neden") or "")[:200]} for p in rows]
    conn.execute("INSERT INTO meta (key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (META_KEY, json.dumps(clean, ensure_ascii=False)))


def prompt_line(conn: sqlite3.Connection) -> str:
    names = ", ".join(p["ad"] for p in items(conn))
    return ("\n- KENDİ GİRİŞİMLERİN: kullanıcının mevcut projelerinden bağımsız, farklı sektörlerde KENDİ özgün girişimlerini keşfet. "
            f"Şu projeler kullanıcıya aittir ve korunur; bunları ya da bunların bir türevini girişim olarak ÖNERME, geliştirme, ticari olarak kullanma: {names}."
            if names else "")
