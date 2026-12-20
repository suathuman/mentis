"""Soru takası: kota doluyken bekleyen düşük değerli sistem sorusu ertelenir, yerine yenisi girer; bekleyen yük artmaz, sınır yükselmez, hiçbir soru silinmez."""
from domains.ventures import research


def _q(i):
    return {"track": "para", "question": f"Örnek düşük değerli sistem sorusu numara {i} bugün ne durumda?", "why": "eski girişim için sorulmuştu"}


def test_swap_is_one_for_one_and_reversible(env):
    research.add_items(env.conn, env.clock, [_q(i) for i in range(3)], origin="SYSTEM", actor="t")
    old = [it["id"] for it in research.all_items(env.conn) if it["origin"] == "SYSTEM"]
    pend_before = sum(1 for it in research.all_items(env.conn) if research.learn_tid(env.conn, it))
    new = [{"track": "piyasa", "question": "Almanya'da hukuk büroları dosya taşıma hizmetine dışarıdan ödeme yapıyor mu ve yayımlanmış fiyat var mı?", "why": "ülke başına ayrı kanıt"}]
    a, bad = research.swap(env.conn, env.clock, new + new, old[:1], reason="durdurulmuş girişime ait", actor="t")
    assert a == 1                                                                      # yalnız ertelenen sayısı kadar eklenir
    assert sum(1 for it in research.all_items(env.conn) if research.learn_tid(env.conn, it)) == pend_before   # bekleyen yük aynı
    assert old[0] in research.deferred(env.conn) and env.conn.execute("SELECT 1 FROM learning_items WHERE item_id=?", (old[0],)).fetchone()  # silinmedi
    assert research.swap(env.conn, env.clock, new, ["YOK"], reason="x", actor="t")[0] == 0
    leak = [{"track": "para", "question": "Bu soruyu sorana user@example.com adresinden ve +41 79 123 45 67 numarasından ulaşılır mı?", "why": "deneme amaçlı sızıntı"}]
    assert research.leaks(leak[0]["question"], env.conn)                               # ön koşul: süzgeç bu soruyu tanıyor
    a2, b2 = research.swap(env.conn, env.clock, leak, old[1:2], reason="x", actor="t")
    assert a2 == 0 and b2 and "kişisel" in b2[0]                                        # takas, sızıntı denetimini atlamaz


def test_validation_questions_come_right_after_user_questions():
    from kernel import rhythm
    assert rhythm.VALIDATION.search("ülke başına ayrı kanıt: PRB-1") and rhythm.VALIDATION.search("alt segment PRB-2: dar hizmet")
    assert not rhythm.VALIDATION.search("genel öğrenme sorusu")
