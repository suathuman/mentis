"""Test yardımcıları: sözleşmeye uygun örnek kayıt üreticileri."""
from kernel import contracts as C
from kernel.ids import new_id

DEMO_GOALS = {"CORE": "GOAL-CORE-DEMO", "VENTURES": "GOAL-VENTURES-KESIF", "EVOLUTION": "GOAL-EVOLUTION-DEMO", "SYSTEM": "GOAL-SYSTEM-DEMO"}


def demo_goal(goal_id: str, domain: str) -> dict:
    g = C.load_yaml(C.ROOT / "demo/goal.yaml") | {"goal_id": goal_id, "domain": domain}
    C.validate("goal", g)
    return g


def task_record(task_id=None, **over):
    rec = C.load_yaml(C.CONTRACTS / "examples/task.yaml")
    rec.update(task_id=task_id or new_id("TASK"), goal_id="GOAL-CORE-DEMO", project_id="PRJ-DEMO",
               owner_domain="CORE", objective="Deterministik örnek iş", requested_effects=[],
               evidence_required=["result_artifact"], required_capabilities=["sample_steps"],
               inputs={"steps": 3}, resource_policy_ref="CORE-DEMO", retry_policy="SAFE_IDEMPOTENT")
    rec.update(over)
    if "goal_id" not in over:                                  # her alanın kendi gösterim hedefi vardır (görev alanı = hedef alanı)
        rec["goal_id"] = DEMO_GOALS[rec["owner_domain"]]
    return rec


def ready_task(pulse, **over):
    rec = pulse.create_task(task_record(**over), agent_id=over.pop("agent_id", "sample_agent") if "agent_id" in over else "sample_agent", actor="user")
    pulse.transition(rec["task_id"], "PLANNED", actor="orchestrator", system=True)
    pulse.transition(rec["task_id"], "READY", actor="orchestrator", system=True)
    return rec["task_id"]
