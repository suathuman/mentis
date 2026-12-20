"""G21 aralıklı hatasının kök nedeni (14.11.2026): yenileme gecikince, görevi kimse almamışken bile lease kaybediliyordu."""
import pytest

from kernel.pulse import FencingRejected


def _running(env, ttl_ms=1500):
    env.pulse.lease_ttl_ms = ttl_ms
    tid, tok = env.running_task("w1")
    return tid, tok


def test_late_renewal_is_accepted_when_nobody_took_the_task(env):
    tid, tok = _running(env)
    env.clock.advance(1600)                                   # yenileme 1,6 sn gecikti (kilit, GC, yük); lease süresi doldu
    exp = env.pulse.renew_lease(tid, "w1", tok)
    assert exp > env.clock.now_ms()                           # sahibi ve token'ı değişmemiş: yenileme kabul
    env.pulse.checkpoint(tid, "w1", tok, {"op_index": 1})     # ardından olağan yazımlar sürer


def test_late_renewal_is_rejected_after_another_worker_took_the_task(env):
    tid, tok = _running(env)
    env.clock.advance(1600)
    tok2 = env.pulse.acquire_lease(tid, "w2")                 # süre doldu, başka işçi aldı: fencing token arttı
    assert tok2 == tok + 1
    with pytest.raises(FencingRejected):
        env.pulse.renew_lease(tid, "w1", tok)                 # eski işçinin geç yenilemesi reddedilir
    with pytest.raises(FencingRejected):
        env.pulse.checkpoint(tid, "w1", tok, {"op_index": 1})


def test_expired_lease_still_blocks_other_writes_until_renewed(env):
    tid, tok = _running(env)
    env.clock.advance(1600)
    with pytest.raises(FencingRejected):
        env.pulse.checkpoint(tid, "w1", tok, {"op_index": 1})  # yenilenmeden önce süresi dolmuş lease ile yazım yok (davranış değişmedi)


def test_concurrent_late_renewal_and_takeover_never_both_succeed(env):
    """Gerçek eşzamanlılık: iki ayrı bağlantı ve iş parçacığı. Lease dolduktan sonra w1 geç yenilemeye, w2 devralmaya aynı anda girer.
    Her turda TAM OLARAK biri kazanır; kazanan w2 ise w1'in sonraki yazımları reddedilir (aynı görev iki kez yürümez)."""
    import threading
    import time

    from kernel.clock import Clock
    from kernel.pulse import Pulse
    from kernel.storage import connect
    tid, tok = env.running_task("w1")
    env.conn.commit()
    outcomes = {"renew": 0, "takeover": 0}
    for _ in range(40):
        p1, p2 = Pulse(connect(env.db), Clock(), lease_ttl_ms=30), Pulse(connect(env.db), Clock(), lease_ttl_ms=30)
        owner, cur_tok = env.conn.execute("SELECT lease_owner, fencing_token FROM tasks WHERE task_id=?", (tid,)).fetchone()
        if owner != "w1":                                      # önceki tur w2 kazandıysa w1 yeniden alır (test kurgusu)
            p1.conn.execute("UPDATE tasks SET lease_expires_ms=0 WHERE task_id=?", (tid,))
            cur_tok = p1.acquire_lease(tid, "w1")
        else:
            p1.conn.execute("UPDATE tasks SET lease_expires_ms=? WHERE task_id=?", (int(time.time() * 1000) - 1, tid))   # süre doldu
        res, go = {}, threading.Event()
        def renew(p1=p1, cur_tok=cur_tok, res=res, go=go):
            go.wait()
            try:
                p1.renew_lease(tid, "w1", cur_tok)
                res["w1"] = True
            except Exception:  # noqa: BLE001
                res["w1"] = False
        def take(p2=p2, res=res, go=go):
            go.wait()
            res["w2"] = p2.acquire_lease(tid, "w2")
        ts = [threading.Thread(target=renew), threading.Thread(target=take)]
        for t in ts:
            t.start()
        go.set()
        for t in ts:
            t.join(10)
        w1_won, w2_won = res["w1"], res["w2"] is not None
        assert w1_won != w2_won, res                            # ikisi birden asla; hiçbiri de değil
        if w2_won:
            outcomes["takeover"] += 1
            with pytest.raises(FencingRejected):
                p1.checkpoint(tid, "w1", cur_tok, {"op_index": 9})          # devredilen görevde eski işçi yazamaz
            with pytest.raises(FencingRejected):
                p1.renew_lease(tid, "w1", cur_tok)
        else:
            outcomes["renew"] += 1
            assert p2.acquire_lease(tid, "w2") is None          # yenilenmiş lease devralınamaz
        p1.conn.close()
        p2.conn.close()
    assert sum(outcomes.values()) == 40
