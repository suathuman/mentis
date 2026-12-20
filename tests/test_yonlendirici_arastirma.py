"""ADR-146: yönlendirici araştırma ve öğrenmeye genişler — aynı soru son 14 günde yanıtlandıysa model çağrısı yapılmaz; kaynak ve yaş gösterilir;
eski ya da farklı soru, tamamlanmamış görev yeniden kullanılmaz."""
import types

from domains.core import router
from kernel import rhythm
from tests.helpers import task_record


def _done(env, tid, objective, *, age_days=0):
    env.pulse.create_task(task_record(tid, objective=objective), agent_id="sample_agent", actor="user")
    env.conn.execute("UPDATE tasks SET state='COMPLETED', updated_ms=? WHERE task_id=?", (env.clock.now_ms() - int(age_days * 86_400_000), tid))
    env.conn.commit()


Q = "Küçük muhasebe büroları belge sınıflandırma hizmetine ayda ne öder?"


def test_same_question_within_14_days_is_reused_with_provenance(env):
    _done(env, "TASK-ARASTIRMA-AAA1", f"Pazar araştırması: {Q}", age_days=3)
    p = router.prior_answer(env.conn, "küçük muhasebe büroları, belge sınıflandırma hizmetine ayda ne öder", env.clock.now_ms())
    assert p and p["task_id"] == "TASK-ARASTIRMA-AAA1" and p["yas_gun"] == 3.0


def test_old_different_or_unfinished_answers_are_not_reused(env):
    _done(env, "TASK-ARASTIRMA-ESKI", f"Pazar araştırması: {Q}", age_days=20)
    _done(env, "TASK-ARASTIRMA-FARK", "Pazar araştırması: Küçük muhasebe büroları yazılıma ayda ne öder?", age_days=1)
    env.pulse.create_task(task_record("TASK-ARASTIRMA-YARIM", objective=f"Pazar araştırması: {Q}"), agent_id="sample_agent", actor="user")
    assert router.prior_answer(env.conn, Q, env.clock.now_ms()) is None


def test_learning_question_answered_recently_opens_no_task_and_is_audited_once(env):
    _done(env, "TASK-OGRENME-S-OLD1", f"Öğrenme LRN-S-OLD1 [para]: {Q}", age_days=2)
    core = types.SimpleNamespace(conn=env.conn, clock=env.clock)
    it = {"id": "LRN-S-NEW2", "question": Q}
    assert rhythm._reused(core, it) and rhythm._reused(core, it)
    n = env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='router.reuse'").fetchone()[0]
    assert n == 1                                                       # her çalışmada değil, bir kez kaydedilir
    assert not rhythm._reused(core, {"id": "LRN-S-NEW3", "question": "Bambaşka bir soru: e-ticaret iade oranları nasıl ölçülür?"})
