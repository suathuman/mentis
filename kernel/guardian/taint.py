"""Görev bulaşma sınıfı (O-48). Veri sınıfını ajan beyan etmez: kontrol süreci, işçiye verdiği içerikten türetir.
Ajanın beyanı yalnızca YÜKSELTEBİLİR."""
from __future__ import annotations

import sqlite3

from kernel import contracts as C

CLASSES = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]


def unknown() -> str:
    return C.load_yaml(C.CONTRACTS / "egress_matrix.yaml")["unknown_class_treated_as"]


def rank(cls: str | None) -> int:
    """Sınıfı bilinmeyen veri en katı sınıf sayılır."""
    return CLASSES.index(cls) if cls in CLASSES else CLASSES.index(unknown())


def highest(*classes: str | None) -> str:
    return CLASSES[max(rank(c) for c in classes)] if classes else unknown()


def of_task(conn: sqlite3.Connection, task_id: str) -> str:
    r = conn.execute("SELECT taint_class FROM tasks WHERE task_id=?", (task_id,)).fetchone()
    return r["taint_class"] if r else unknown()


def raise_to(conn: sqlite3.Connection, task_id: str, cls: str | None) -> str:
    """Göreve verilen içeriğin sınıfını işler. Yalnızca yükseltir; alt görevler üst görevin sınıfını devralır."""
    new = highest(of_task(conn, task_id), cls)
    conn.execute("UPDATE tasks SET taint_class=? WHERE task_id=?", (new, task_id))
    return new


def effective(conn: sqlite3.Connection, task_id: str, declared: str | None) -> str:
    """Bir çıkış isteğinin sınıfı: en yüksek(görevin bulaşma sınıfı, beyan). Beyan yoksa: bilinmeyen = en katı."""
    return highest(of_task(conn, task_id), declared if declared is not None else unknown())
