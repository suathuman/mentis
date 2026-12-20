"""Risk türetme (ADR-036, G41). Riski yalnızca Guardian hesaplar; ajan ipucu yalnızca yükseltebilir.

Kural tablosu contracts/risk_rules.yaml'dır; Guardian dosyayı değil, veritabanında KABUL EDİLMİŞ içeriği
kullanır. Dosya değiştiyse yeni içerik R4 onayıyla kabul edilene kadar eski tablo geçerlidir.
Kuralların `when` alanı düzyazıdır; her kural kimliğinin kodda bir yüklemi vardır ve eşleşme birebir
denetlenir (O-45): yüklemi olmayan kural ya da kuralı olmayan yüklem açık hatadır.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
from dataclasses import dataclass, field

import yaml

from kernel import contracts as C

RISKS = ["R0", "R1", "R2", "R3", "R4"]
DATA_CLASSES = ["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]


class Deny(Exception):
    """Fail closed: parametre eksik, çözümlenemiyor ya da manifestle çelişiyor."""


class RuleTableError(Exception):
    pass


def rank(r: str) -> int:
    return RISKS.index(r)


# Yüklemler: gözlenen gerçeklerden (facts) hesaplanır; ajanın beyanından değil.
PREDICATES = {
    "external_recipient": lambda f, t: f["external"] and f["target_ref"] is not None,
    "money_movement": lambda f, t: f["money"],
    "irreversible_external": lambda f, t: f["external"] and f["irreversible"],
    "restricted_data_leaves": lambda f, t: f["external"] and f["data_class"] == "RESTRICTED",
    "first_time_target": lambda f, t: f["external"] and f["first_time_target"],
    "bulk_operation": lambda f, t: f["recipient_count"] > t.bulk_threshold(),
    "control_plane_change": lambda f, t: f["control_plane"],
    "entity_binding_commitment": lambda f, t: f["entity_binding"],
}


@dataclass(frozen=True)
class Assessment:
    level: str
    matched_rules: list[str]
    force_approval: bool
    effects: str
    reversibility: str
    rule_table_version: int

    def block(self) -> dict:
        return {"level": self.level, "effects": self.effects, "reversibility": self.reversibility,
                "rule_table_version": self.rule_table_version, "matched_rules": self.matched_rules}


PROFILES = ("STRICT", "AUTONOMOUS")


@dataclass(frozen=True)
class RuleTable:
    content: str
    data: dict = field(compare=False)
    hash: str = ""
    profile: str = "STRICT"

    @classmethod
    def parse(cls, content: str, profile: str = "STRICT") -> RuleTable:
        data = yaml.safe_load(content)
        if profile not in PROFILES:
            raise RuleTableError(f"bilinmeyen onay kipi: {profile}")
        t = cls(content=content, data=data, hash="sha256:" + hashlib.sha256(content.encode()).hexdigest(), profile=profile)
        t.check()
        return t

    @classmethod
    def from_file(cls) -> RuleTable:
        return cls.parse((C.CONTRACTS / "risk_rules.yaml").read_text(encoding="utf-8"))

    def check(self) -> None:
        d = self.data
        ids = [r["id"] for r in d["rules"]]
        if set(ids) != set(PREDICATES) or len(ids) != len(set(ids)):
            raise RuleTableError(f"kural–yüklem eşleşmesi birebir değil: {sorted(set(ids) ^ set(PREDICATES))}")
        if d["on_unknown_tool"] != "DENY" or d["on_unresolvable_parameters"] != "DENY" or d["agent_hint"] != "RAISE_ONLY":
            raise RuleTableError("fail-closed varsayılanları değişmiş")
        if d.get("pending_limit") != "DENY":
            raise RuleTableError("pending_limit DENY olmalı")
        ap = d["approval_policy"]
        if set(ap["classes"]) != set(RISKS) or ap["classes"]["R4"]["auth_methods"] != ["LOCAL_REAUTH"]:
            raise RuleTableError("approval_policy eksik ya da R4 uzaktan onaya açılmış")
        if any(ap["classes"][r]["approval"] != "ALWAYS" or not ap["classes"][r]["user_presence"] for r in ("R3", "R4")):
            raise RuleTableError("R3/R4 her zaman onay ve kullanıcı varlığı ister")
        if rank(ap["max_preauthorized"]) > rank("R2"):
            raise RuleTableError("max_preauthorized R2'yi aşamaz")
        pf = d.get("approval_profiles") or {}
        if set(pf) != set(PROFILES) or pf["STRICT"] != {}:
            raise RuleTableError("approval_profiles: STRICT (boş) ve AUTONOMOUS tanımlı olmalı")
        if rank(pf["AUTONOMOUS"].get("auto_ceiling", "R4")) > rank("R3"):
            raise RuleTableError("AUTONOMOUS.auto_ceiling R3'ü aşamaz: R4 her zaman açık onay ister")

    @property
    def version(self) -> int:
        return self.data["version"]

    @property
    def policy_version(self) -> str:
        base = f"rules-v{self.version}-{self.hash[7:19]}"
        return base if self.profile == "STRICT" else f"{base}-{self.profile.lower()}"      # kip değişirse eski onaylar geçersiz

    @property
    def _pf(self) -> dict:
        return self.data["approval_profiles"][self.profile]

    @property
    def approval(self) -> dict:
        """Etkin onay politikası: temel tablo + kurulumun onay kipi (ADR-058)."""
        ap = json.loads(json.dumps(self.data["approval_policy"]))
        if self.profile == "AUTONOMOUS":
            ceiling = self._pf["auto_ceiling"]
            ap["max_preauthorized"] = ceiling
            ap["auto_ceiling"] = ceiling
            for r, cls_ in ap["classes"].items():
                if not self._pf.get("user_presence", True):
                    cls_["user_presence"] = False
                if rank(r) <= rank(ceiling):
                    cls_["approval"] = "ABOVE_PERMISSION_CEILING"
        return ap

    def force_on_null(self, threshold: str) -> bool:
        base = self.data["null_threshold"][threshold]["force_approval"]
        return self._pf.get("force_approval_on_null", {}).get(threshold, base) if self.profile != "STRICT" else base

    def bulk_threshold(self) -> int:
        v = self.data["thresholds"]["bulk_recipient_count"]
        return self.data["null_threshold"]["bulk_recipient_count"]["threshold_becomes"] if v is None else v

    def derive(self, manifest: dict, facts: dict, risk_hint: str | None) -> Assessment:
        d = self.data
        base = rank(manifest["default_risk_floor"])
        if risk_hint is not None:                            # RAISE_ONLY: ipucu yalnızca yükseltir
            base = max(base, rank(risk_hint))
        matched, raises, force = [], 0, False
        for rule in d["rules"]:
            if not PREDICATES[rule["id"]](facts, self):
                continue
            matched.append(rule["id"])
            eff = rule["effect"]
            if "at_least" in eff:
                base = max(base, rank(eff["at_least"]))
            if "above_threshold" in eff:
                th = d["thresholds"][eff["threshold"]]
                if th is None:
                    nt = d["null_threshold"][eff["threshold"]]
                    base = max(base, rank(nt["treat_as"]))
                    force = force or self.force_on_null(eff["threshold"])
                elif facts["amount_rappen"] > th * 100:
                    base = max(base, rank(eff["above_threshold"]))
            if "raise_by" in eff:
                raises += eff["raise_by"]
                th_name = eff.get("threshold")
                if th_name and d["thresholds"][th_name] is None:
                    force = force or self.force_on_null(th_name)
        level = RISKS[min(base + raises, len(RISKS) - 1)]
        return Assessment(level=level, matched_rules=matched, force_approval=force,
                          effects="EXTERNAL" if manifest["external"] else "INTERNAL",
                          reversibility=manifest["reversibility"], rule_table_version=self.version)


def observe(manifest: dict, operation: dict, payload: dict, *, first_time_target: bool, cost_rappen: int | None,
            unknown_class: str = "RESTRICTED", floor_class: str = "PUBLIC") -> dict:
    """Gerçek parametrelerden gerçekler. Çelişki veya çözümlenemeyen parametre → Deny."""
    if not isinstance(payload, dict):
        raise Deny("payload çözümlenemedi")
    target = payload.get("target")
    if target != operation.get("target_ref"):
        raise Deny("eylemin hedefi payload'daki hedefle aynı değil")
    if target is not None:
        if not isinstance(target, str) or "\x00" in target or ".." in target.replace("\\", "/").split("/"):
            raise Deny("hedef çözümlenemiyor")
        if payload.get("target_type") not in manifest["target_types"]:
            raise Deny(f"hedef türü manifestte yok: {payload.get('target_type')!r}")
    elif manifest["external"]:
        raise Deny("dış etkili araçta hedef zorunlu")
    data_class = payload.get("data_class") or unknown_class            # sınıfı bilinmeyen veri RESTRICTED sayılır
    if data_class not in DATA_CLASSES:
        raise Deny(f"bilinmeyen veri sınıfı: {data_class!r}")
    # Ajanın beyanı yalnızca yükseltir: görevin okuduğu verinin sınıfı tabandır (O-48).
    data_class = DATA_CLASSES[max(DATA_CLASSES.index(data_class), DATA_CLASSES.index(floor_class))]
    if DATA_CLASSES.index(data_class) > DATA_CLASSES.index(manifest["max_data_class"]):
        raise Deny(f"veri sınıfı {data_class} aracın sınırını ({manifest['max_data_class']}) aşıyor")
    if manifest["effect_class"] == "READ" and any(k in payload for k in ("content", "body", "write_target", "amount_rappen")):
        raise Deny("salt-okunur araca yazma parametresi verilmiş")
    amount = payload.get("amount_rappen", 0)
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
        raise Deny("tutar çözümlenemiyor")
    if amount and manifest["effect_class"] != "FINANCIAL":
        raise Deny("finansal olmayan araca tutar verilmiş")
    if cost_rappen is None:
        raise Deny("aracın maliyeti çözümlenemiyor (PENDING)")
    recipients = payload.get("recipients")
    if recipients is not None and (not isinstance(recipients, list) or not recipients):
        raise Deny("alıcı listesi çözümlenemiyor")
    return {
        "external": manifest["external"], "target_ref": target, "irreversible": manifest["reversibility"] == "NON_REVERSIBLE",
        "money": manifest["effect_class"] == "FINANCIAL" or cost_rappen > 0 or amount > 0,
        "amount_rappen": amount + cost_rappen, "data_class": data_class, "first_time_target": first_time_target,
        "recipient_count": len(recipients) if recipients else 1,
        "control_plane": manifest["effect_class"] == "PERMISSION_CHANGE",
        # Aracın kendisi tüzel kişi adına bağlayıcıysa (hedef türü `legal_entity`) ajan bayrağı yazmasa da geçerlidir;
        # payload'daki bayrak yalnızca yükseltir.
        "entity_binding": payload.get("entity_binding") is True or "legal_entity" in manifest["target_types"],
    }


# ---- kabul edilmiş tablo (veritabanı) ----
def pin(conn: sqlite3.Connection, table: RuleTable, now_ms: int, accepted_by: str) -> None:
    conn.execute("UPDATE rule_tables SET active=0 WHERE active=1")
    conn.execute("INSERT INTO rule_tables (hash, version, content, accepted_ms, accepted_by, active) VALUES (?,?,?,?,?,1) "
                 "ON CONFLICT(hash) DO UPDATE SET active=1, accepted_ms=excluded.accepted_ms, accepted_by=excluded.accepted_by",
                 (table.hash, table.version, table.content, now_ms, accepted_by))


def profile(conn: sqlite3.Connection) -> str:
    r = conn.execute("SELECT value FROM meta WHERE key='approval_profile'").fetchone()
    return r["value"] if r else "STRICT"


def active(conn: sqlite3.Connection) -> RuleTable:
    r = conn.execute("SELECT content FROM rule_tables WHERE active=1").fetchone()
    if r is None:
        raise RuleTableError("kabul edilmiş kural tablosu yok")
    return RuleTable.parse(r["content"], profile(conn))


def file_differs(conn: sqlite3.Connection) -> bool:
    return RuleTable.from_file().hash != active(conn).hash
