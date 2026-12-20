"""İlk kurulum (`mentis init`). Bir kez çalışır: veritabanı, anahtarlar, kabul edilmiş kural tablosu, yerleşik
araç manifestleri, hedef kaydı, kök bütçe ve ilk onay cihazı. İlk cihaz "ilk kullanımda güven" ile kaydedilir;
sonraki her kontrol düzlemi değişikliği o cihazın imzalı R4 onayını ister."""
from __future__ import annotations

import json
from pathlib import Path

from kernel import contracts as C
from kernel.capability_factory import tools
from kernel.clock import Clock
from kernel.guardian import audit, control, registry, risk
from kernel.guardian.budget import ROOT, Budget
from kernel.guardian.keys import Keys, KeyStore
from kernel.storage import connect, tx
from kernel.storage.migrate import migrate


class AlreadyInitialized(Exception):
    pass


def init(home: Path, store: KeyStore, clock: Clock | None = None, *, device: dict | None = None, profile: str = "STRICT") -> str:
    """Kurtarma anahtarını döner (BİR KEZ gösterilir; hiçbir yere yazılmaz)."""
    clock = clock or Clock()
    home = Path(home)
    db = home / "control.db"
    migrate(db)
    conn = connect(db)
    try:
        keys = Keys(conn, clock, store)
        if keys.initialized():
            raise AlreadyInitialized(f"MENTIS zaten kurulu: {home}")
        auth = registry._authority("init")
        with tx(conn):
            recovery = keys.setup()
            risk.pin(conn, risk.RuleTable.from_file(), clock.now_ms(), "init")
            if profile not in risk.PROFILES:
                raise ValueError(f"bilinmeyen onay kipi: {profile}")
            conn.execute("INSERT INTO meta (key, value) VALUES ('approval_profile', ?)", (profile,))
            control.pin_egress(conn, control.egress_file())          # veri çıkış matrisi de kabul edilmiş içerik olarak tutulur
            for m in tools.builtin_manifests():
                registry.register_manifest(conn, clock, m, auth)
            goal = C.load_yaml(C.CONTRACTS / "examples/goal.yaml")
            C.validate("goal", goal)
            conn.execute("INSERT INTO goals (goal_id, schema_version, record_json, created_ms) VALUES (?,?,?,?)",
                         (goal["goal_id"], goal["schema_version"], json.dumps(goal, ensure_ascii=False), clock.now_ms()))
            env = goal["resource_envelope"]["monthly_total_spend_chf"]          # ADR-032: kök sınır hedef kaydından
            Budget(conn, clock).set_limit(ROOT, round(env["max"] * 100))
            if device:
                registry.enroll_device(conn, clock, authority=auth, **device)
            audit.append(conn, clock, actor="user:init", kind="init", subject=str(home), decision="RECORDED",
                         reason="ilk kurulum", policy_version=risk.active(conn).policy_version,
                         detail={"root_limit_rappen": round(env["max"] * 100), "device": device["device_id"] if device else None})
        return recovery
    finally:
        conn.close()
