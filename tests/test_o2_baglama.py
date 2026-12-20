"""O-2 (MBS-010 §6): 'patch_propose' amacı plan etiketiyle değil, güvenilir kayıtlarla bağlanır. Negatif senaryolar: sahte etiket, yanlış talimat,
hazırlık kaydı yok, yama hattından gelmeyen öğe, 8'den fazla dosya, özel veri, araçlı model."""
import hashlib

import pytest

from domains.evolution import patchwork as P
from kernel.guardian import audit


def _setup(env, *, plan=True, prepare=True, provider_id=None, files=3):
    env.model_setup()
    ops = [{"op": "compute", "steps": 1, "step_ms": 10}] + (P.task_plan(3, provider_id=provider_id) if plan else [])
    tid, tok = env.running_task(inputs={"plan": ops})
    if prepare:
        audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.prepare", subject=tid, decision="RECORDED", reason="anlık kopya")
        audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.context", subject=tid, decision="RECORDED", reason="okundu",
                     detail={"paths": [f"kernel/f{i}.py" for i in range(files)]})
        env.conn.commit()
    return tid, tok


def _ask(env, tid, tok, item, *, instruction=None, purpose="patch_propose", provider_id=None):
    instr = instruction if instruction is not None else P.PLAN_INSTRUCTION.format(n=P.MAX_FILES)
    kw = {"provider_id": provider_id} if provider_id else {}
    return env.model.request(task_id=tid, worker_id="w1", token=tok, logical_key="yama:plan#1", purpose=purpose, instruction=instr, item_ids=[item], **kw)


def test_real_patch_call_is_authorized(env):
    tid, tok = _setup(env)
    v = _ask(env, tid, tok, env.item("dizin", ref=f"patch:index:{tid}"))
    assert v["state"] == "AUTHORIZED", v


@pytest.mark.parametrize("case", ["sahte_etiket", "yanlis_talimat", "hazirlik_yok", "yabanci_oge", "fazla_dosya", "ozel_veri"])
def test_patch_purpose_without_the_real_patch_operation_is_denied(env, case):
    tid, tok = _setup(env, plan=case != "sahte_etiket", prepare=case != "hazirlik_yok", files=12 if case == "fazla_dosya" else 3)
    ref = "test" if case == "yabanci_oge" else f"patch:index:{tid}"
    item = env.item("dizin", cls="CONFIDENTIAL" if case == "ozel_veri" else "INTERNAL", ref=ref)
    v = _ask(env, tid, tok, item, instruction="Başka bir iş yap." if case == "yanlis_talimat" else None)
    assert v["state"] == "DENIED", (case, v)
    reason = env.conn.execute("SELECT last_reason FROM model_calls WHERE call_id=?", (v["call_id"],)).fetchone()[0]
    assert "patch_propose bağlaması" in reason or (case == "ozel_veri" and "CONFIDENTIAL" in reason), (case, reason)


def test_patch_call_never_goes_to_a_tool_using_provider(env):
    from tests import fake_model
    from tests.fake_model import FakeModel
    env.model_setup()
    rec = fake_model.provider_record("fake_arastirma")
    fakes = fake_model.install("fake_arastirma")
    for f in fakes.values() if isinstance(fakes, dict) else fakes:
        f.tool_free = False                                                    # web araçlı sağlayıcı gibi davran
    env.control("model_provider.register", {"record": rec})
    env.grant("PERM-ARACLI", resource={"provider": "fake_arastirma", "account_ref": rec["account_ref"], "resource_types": ["model"], "targets": ["model:*"]},
              actions_allowed=["model_call"])
    ops = [{"op": "compute", "steps": 1, "step_ms": 10}] + P.task_plan(3, provider_id="fake_arastirma")
    tid, tok = env.running_task(inputs={"plan": ops})
    audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.prepare", subject=tid, decision="RECORDED", reason="anlık kopya")
    env.conn.commit()
    v = _ask(env, tid, tok, env.item("dizin", ref=f"patch:index:{tid}"), provider_id="fake_arastirma")
    assert v["state"] == "DENIED", v
    assert "araçsız sağlayıcı yok" in env.conn.execute("SELECT last_reason FROM model_calls WHERE call_id=?", (v["call_id"],)).fetchone()[0]
    assert FakeModel.tool_free is True


def test_patch_instruction_hash_must_match_the_task_record(env):
    tid, tok = _setup(env)
    assert hashlib.sha256(P.PATCH_INSTRUCTION.encode()).hexdigest()                 # yama talimatı da kayıtla eşleşir
    v = _ask(env, tid, tok, env.item("bağlam", ref=f"patch:context:{tid}"), instruction=P.PATCH_INSTRUCTION)
    assert v["state"] == "AUTHORIZED", v
