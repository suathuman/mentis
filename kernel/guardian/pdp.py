"""Policy Decision Point (G04). Saf işlev: girdiler → ALLOW / DENY / APPROVAL_REQUIRED + gerekçe.

Varsayılan red. Karar bir LLM beyanı değildir; yalnızca Guardian'ın kanonik kayıtlarından hesaplanır.
"""
from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatchcase

from kernel.clock import parse_iso
from kernel.guardian.risk import DATA_CLASSES, Assessment, RuleTable, rank


@dataclass(frozen=True)
class Decision:
    outcome: str                      # ALLOW | DENY | APPROVAL_REQUIRED
    reason: str
    permission_id: str | None = None
    permission_version: int | None = None
    auth_methods: tuple[str, ...] = ()
    user_presence: bool = False


def _is_pending(v) -> bool:
    return isinstance(v, str) and v.startswith("PENDING_")


STRICT_PURPOSE = "yalniz:"           # izin amacı bu önekle başlıyorsa yalnız aynı amaçla istenen çağrıyı kapsar (amaç: işlem türü)


def _mismatch(perm: dict, *, manifest: dict, task: dict, agent_id: str, operation: dict, data_class: str,
              now_ms: int) -> str | None:
    """İzin bu çağrıyı kapsamıyorsa nedenini, kapsıyorsa None döner."""
    res, subj, data, val = perm["resource"], perm["subject"], perm["data"], perm["validity"]
    action = manifest["permission_action"]
    if res["provider"] != manifest["provider"]:
        return "sağlayıcı farklı"
    if action in perm["actions_denied"] or action not in perm["actions_allowed"]:
        return f"eylem izinli değil: {action}"
    if subj["domain"] != task["owner_domain"]:
        return "alan (domain) kapsam dışında"
    if subj.get("goal_ids") is not None and task["goal_id"] not in subj["goal_ids"]:
        return "hedef (goal) kapsam dışında"
    if agent_id not in subj["roles"]:
        return "ajan rolü kapsam dışında"
    if manifest["external"] and operation.get("external_account_ref") != res["account_ref"]:
        return "hedef hesap kapsam dışında"
    if not set(manifest["target_types"]) & set(res["resource_types"]):
        return "kaynak türü kapsam dışında"
    target = operation.get("target_ref")
    if target is not None and not any(fnmatchcase(target, pat) for pat in res["targets"]):
        return "hedef kapsam dışında"
    if str(data.get("purpose", "")).startswith(STRICT_PURPOSE) and operation.get("purpose") != data["purpose"][len(STRICT_PURPOSE):]:
        return f"amaç kapsam dışında: izin yalnız '{data['purpose'][len(STRICT_PURPOSE):]}' amacını kapsar"   # O-2 (MBS-009): dar izin başka işe yedek olamaz
    if DATA_CLASSES.index(data_class) > DATA_CLASSES.index(data["maximum_sensitivity"]):
        return "veri sınıfı iznin sınırını aşıyor"
    if manifest["external"] and not data["external_transfer"]:
        return "izin dışa aktarımı kapsamıyor"
    if now_ms < parse_iso(val["from"]):
        return "izin henüz geçerli değil"
    if now_ms >= parse_iso(val["until"]):
        return "izin süresi dolmuş"
    return None


def decide(*, action: dict, manifest: dict, assessment: Assessment, task: dict, task_effects: set[str] | None,
           permissions: list[dict], usage: dict[str, dict], data_class: str, cost_rappen: int, now_ms: int,
           table: RuleTable, is_retry_of_unconfirmed: bool = False) -> Decision:
    op, agent = action["operation"], action["requested_by"]["agent_id"]
    if task_effects is None or manifest["permission_action"] not in task_effects:
        return Decision("DENY", f"görevin Guardian kaydında bu etki yok: {manifest['permission_action']}")
    reasons, chosen = [], None
    for perm in permissions:
        why = _mismatch(perm, manifest=manifest, task=task, agent_id=agent, operation=op, data_class=data_class, now_ms=now_ms)
        if why is None:
            chosen = perm
            break
        reasons.append(f"{perm['permission_id']}: {why}")
    if chosen is None:
        return Decision("DENY", "izin yok (varsayılan red)" + (": " + "; ".join(reasons[:4]) if reasons else ""))
    pid, pver = chosen["permission_id"], chosen["version"]
    lim, use = chosen["limits"], usage.get(chosen["permission_id"], {"calls_today": 0, "cost_rappen": 0, "in_flight": 0})
    for name in ("calls_per_day", "total_cost_chf", "concurrency"):
        if _is_pending(lim[name]):                             # tanımsız limit = red (O-43)
            return Decision("DENY", f"izin limiti tanımsız ({name}: {lim[name]}); fail closed", pid, pver)
    if use["calls_today"] + 1 > lim["calls_per_day"]:
        return Decision("DENY", "günlük çağrı limiti doldu", pid, pver)
    if use["in_flight"] + 1 > lim["concurrency"]:
        return Decision("DENY", "eşzamanlılık limiti doldu", pid, pver)
    if use["cost_rappen"] + cost_rappen > round(lim["total_cost_chf"] * 100):
        return Decision("DENY", "iznin toplam maliyet limiti aşılıyor", pid, pver)
    ap = table.approval
    cls = ap["classes"][assessment.level]
    ceiling = min(rank(lim["auto_risk_ceiling"]), rank(ap["max_preauthorized"]))
    if "auto_ceiling" in ap:                                   # özerk kip: izin kapsamındaki eylem bu sınıfa kadar onaysız (ADR-058)
        ceiling = max(ceiling, rank(ap["auto_ceiling"]))
    rr = ap["retry_requires_fresh_approval"]
    retry_rule = (is_retry_of_unconfirmed and manifest["reversibility"] == rr["reversibility"]
                  and manifest["idempotency_support"] == rr["idempotency_support"])
    need = (cls["approval"] == "ALWAYS" or rank(assessment.level) > ceiling or assessment.force_approval or retry_rule)
    if need:
        why = ("sınıf her zaman onay ister" if cls["approval"] == "ALWAYS" else
               "eşik tanımsız: işlem onayı zorunlu" if assessment.force_approval else
               "sonucu doğrulanamamış geri alınamaz eylemin yeniden denemesi taze onay ister" if retry_rule else
               f"risk {assessment.level} iznin otomatik tavanının üstünde")
        return Decision("APPROVAL_REQUIRED", why, pid, pver, tuple(cls["auth_methods"]), bool(cls["user_presence"]))
    return Decision("ALLOW", f"izin kapsamında, risk {assessment.level}", pid, pver)
