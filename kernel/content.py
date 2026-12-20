"""İçerik deposu (ham kanıt arşivi). Her öğe şifreli durur ve sınıf, kapsam, köken, güven işareti taşır.

Okuma kuralları (G09): öğenin alanı görevin alanıyla aynı olmalı; öğe bir projeye özgüyse görev o projede olmalı.
Kapsam görev KAYDINDAN alınır, çağıranın beyanından değil. İşçiye verilen her öğe görevin bulaşma sınıfını yükseltir.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3

from kernel.clock import Clock
from kernel.guardian import audit, taint
from kernel.guardian.keys import Keys
from kernel.ids import new_id
from kernel.storage import record_always, tx

PURPOSE = "control_payloads"
ORIGINS = ("USER", "FETCH", "MODEL", "TOOL", "DERIVED")
BEGIN, END = "<<<GUVENILMEYEN_VERI", "GUVENILMEYEN_VERI_SONU>>>"


class ScopeDenied(Exception):
    code = "scope_denied"


class ContentError(Exception):
    code = "content_error"


UNTRUSTED_ROOTS = ("FETCH", "MODEL")


def put(conn: sqlite3.Connection, clock: Clock, keys: Keys, text: str, *, data_class: str | None, domain: str | None,
        project_id: str | None, origin: str, trusted: bool, source_ref: str, root_origin: str | None = None) -> str:
    """Kapsamsız ya da sınıfsız içerik yazılamaz. Dış içerik ve model çıktısı güvenilir işaretlenemez."""
    if not domain:
        raise ContentError("kapsamsız içerik yazılamaz (alan zorunlu)")
    if origin not in ORIGINS:
        raise ContentError(f"bilinmeyen köken: {origin}")
    if trusted and origin in ("FETCH", "MODEL"):
        raise ContentError("dış içerik ve model çıktısı güvenilir işaretlenemez")
    cls = data_class if data_class in taint.CLASSES else taint.unknown()      # sınıfı bilinmeyen veri en katı sınıf
    root = root_origin or origin                              # türetilmiş içerik kaynağının kökenini taşır
    if root not in ORIGINS:
        raise ContentError(f"bilinmeyen kök köken: {root}")
    if trusted and root in UNTRUSTED_ROOTS:
        raise ContentError("kökeni dış içerik ya da model olan içerik güvenilir işaretlenemez")
    item_id = new_id("CNT")
    raw = text.encode()
    if conn.execute("SELECT 1 FROM sqlite_master WHERE name='banned_hashes'").fetchone() and \
            conn.execute("SELECT 1 FROM banned_hashes WHERE sha256=?", (hashlib.sha256(raw).hexdigest(),)).fetchone():
        raise ContentError("bu içerik silinmiş; yeniden içe aktarılamaz")
    gen, nonce, ct = keys.seal(PURPOSE, raw, item_id)
    with tx(conn):
        conn.execute("INSERT INTO content_items (item_id, data_class, domain, project_id, origin, trusted, sha256, source_ref, key_generation,"
                     " nonce, ciphertext, created_ms, root_origin) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (item_id, cls, domain, project_id, origin, int(trusted), hashlib.sha256(raw).hexdigest(), source_ref,
                      gen, nonce, ct, clock.now_ms(), root))
    return item_id


def meta(conn: sqlite3.Connection, item_id: str) -> dict:
    r = conn.execute("SELECT item_id, data_class, domain, project_id, origin, trusted, sha256, source_ref, created_ms, root_origin "
                     "FROM content_items WHERE item_id=?", (item_id,)).fetchone()
    if r is None:
        raise ContentError(f"içerik yok: {item_id}")
    return dict(r)


def _text(conn: sqlite3.Connection, keys: Keys, item_id: str) -> str:
    r = conn.execute("SELECT key_generation, nonce, ciphertext FROM content_items WHERE item_id=?", (item_id,)).fetchone()
    if r is None:
        raise ContentError(f"içerik yok: {item_id}")
    return keys.open(PURPOSE, r["key_generation"], r["nonce"], r["ciphertext"], item_id).decode()


def in_scope(m: dict, task_row: sqlite3.Row) -> bool:
    rec = json.loads(task_row["record_json"])
    return m["domain"] == rec["owner_domain"] and (m["project_id"] is None or m["project_id"] == task_row["project_id"])


def check_scope(conn: sqlite3.Connection, clock: Clock, item_id: str, task_id: str, *, actor: str) -> dict:
    """Görevin kapsamı görev kaydından okunur. Kapsam dışı erişim reddedilir ve denetim kaydına düşer."""
    m = meta(conn, item_id)
    t = conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
    if t is None or not in_scope(m, t):
        record_always(conn, lambda c: audit.append(c, clock, actor=actor, kind="content.read", subject=item_id, decision="DENY",
                                                   reason="kapsam dışı erişim", detail={"task_id": task_id}))
        raise ScopeDenied(f"içerik bu görevin kapsamında değil: {item_id}")
    return m


def read_for_task(conn: sqlite3.Connection, clock: Clock, keys: Keys, item_id: str, task_id: str, *, actor: str) -> dict:
    """İşçiye içerik verir: kapsam denetimi + bulaşma sınıfının yükseltilmesi tek işlemde."""
    with tx(conn):
        m = check_scope(conn, clock, item_id, task_id, actor=actor)
        taint.raise_to(conn, task_id, m["data_class"])
        return m | {"text": _text(conn, keys, item_id), "trusted": bool(m["trusted"])}


def read_internal(conn: sqlite3.Connection, keys: Keys, item_id: str) -> str:
    """Yalnızca kontrol süreci içi kullanım (geçitler): işçiye dönmez."""
    return _text(conn, keys, item_id)


def wrap_untrusted(item_id: str, sha256: str, text: str) -> str:
    """Güvenilmeyen içeriği sınırlayıcılarla sarar; içerikteki sınırlayıcı taklitleri etkisizleştirilir."""
    safe = text.replace(BEGIN, "<<<_GUVENILMEYEN_VERI").replace(END, "GUVENILMEYEN_VERI_SONU_>>>")
    return f"{BEGIN} id={item_id} sha256={sha256}>>>\n{safe}\n{END}"
