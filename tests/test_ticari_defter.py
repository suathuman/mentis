"""ADR-146: girişim başına kalıcı ticari defter. Kapanmış kalemler son 40'a kırpılınca tükenmiş girişim sıfır sayaçla yeniden araştırmaya girmez;
sayaç asla geri gitmez; kilidi yalnız kullanıcı açar (`ventures ticari-ac`)."""
from domains.core import autonomy
from domains.ventures import portfolio
from tests.test_girisim_koruma import _focus
from tests.test_portfolio import ven

V = "VEN-BAGIMSIZ-IS"


def _venture(env):
    portfolio.upsert(env.conn, env.clock, ven(V, name="Bağımsız iş", summary="Küçük muhasebe büroları için belge sınıflandırma hizmeti, aylık paket."), actor="agent:test")


def _exhaust(env):
    """Üç tur tükenmiş girişim: kök kalem + 2 dar tur TAMAM, C 'tukendi' kalemi. Defter apply_ticari'deki gibi yazılır."""
    now = env.clock.now_ms()
    rows = [{"id": f"OTI-TUR{i}", "sinif": "A", "tur": autonomy.TICARI, "hedef": V, "durum": "TAMAM", "tur_no": i, "adim_no": i, "odaklar": ["F"], "at_ms": now, "metin": "x"}
            for i in (1, 2, 3)]
    c = {"id": autonomy._iid("C", "tukendi", V), "sinif": "C", "metin": f"{V}: 3 turda kanıt yetersiz", "odaklar": ["F"], "durum": "ACIK", "at_ms": now}
    autonomy._save(env.conn, autonomy.WORK_KEY, rows + [c])
    autonomy._ledger_note(env.conn, V, tur=3, adim=3, son_hukum="YENI_ARASTIRMA", kilit={"tur": "tukendi", "kalem": c["id"], "at_ms": now})
    return c


def _trim_with_40_closed_others(env):
    """Kullanıcı C kalemini kapatır; sonra 41 başka kalem kapanır → girişimin bütün eski kalemleri kırpılır (eski hata koşulu)."""
    cur = [w for w in autonomy.work_items(env.conn)]
    for w in cur:
        w["durum"] = "KAPANDI" if w["sinif"] == "C" else w["durum"]
    cur += [{"id": f"OTI-DIGER{i}", "sinif": "B", "metin": f"başka iş {i}", "odaklar": [], "durum": "TAMAM", "at_ms": env.clock.now_ms() + i} for i in range(41)]
    autonomy._save(env.conn, autonomy.WORK_KEY, cur)
    assert not any(w.get("hedef") == V or V in (w.get("metin") or "") for w in autonomy.work_items(env.conn))   # eski kalemler gerçekten düştü


def test_exhausted_venture_does_not_reenter_after_closed_items_are_trimmed(env):
    _venture(env)
    _exhaust(env)
    _trim_with_40_closed_others(env)
    _focus(env, "FOK-9", f'["{V} için rakip fiyatlarını doğrula"]')
    added = autonomy.route_focus(env.conn, env.clock)
    assert added["A"] == 0                                              # eski davranış: tur 1 ile yeni kök kalem açılırdı
    assert autonomy.pick_ticari(env.conn) is None
    assert autonomy.ticari_locked(env.conn, V)["tur"] == "tukendi"


def test_counters_continue_from_ledger_not_from_zero(env):
    _venture(env)
    autonomy._ledger_note(env.conn, V, tur=2, adim=4)                   # kilit yok, ama iki tur kullanılmış; kalemleri kırpılmış
    _focus(env, "FOK-1", f'["{V} için rakip fiyatlarını doğrula"]')
    autonomy.route_focus(env.conn, env.clock)
    w = autonomy.pick_ticari(env.conn)
    assert w and w["tur_no"] == 2 and w["adim_no"] == 5
    autonomy._ledger_note(env.conn, V, tur=1, adim=1)                   # sayaç asla geri gitmez
    assert autonomy.ticari_ledger(env.conn)[V]["tur"] == 2


def test_only_the_user_releases_the_lock_and_history_is_kept(env):
    _venture(env)
    _exhaust(env)
    assert not autonomy.release_ticari(env.conn, env.clock, V, "strateji değişti, yeni kanal", actor="agent:sample_agent")
    assert not autonomy.release_ticari(env.conn, env.clock, V, "kısa", actor="user:cli")
    env.clock.advance(1000)
    assert autonomy.release_ticari(env.conn, env.clock, V, "strateji değişti, yeni kanal", actor="user:cli")
    e = autonomy.ticari_ledger(env.conn)[V]
    assert e["kilit"] is None and e["gecmis"][-1]["tur"] == 3            # eski tur sayısı geçmişte
    env.clock.advance(1000)
    _focus(env, "FOK-2", f'["{V} için rakip fiyatlarını doğrula"]')
    assert autonomy.route_focus(env.conn, env.clock)["A"] == 1          # yeni kök kalem (eski kimlikle çakışmaz)
    assert autonomy.pick_ticari(env.conn)["hedef"] == V
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='autonomy.ticari_release'").fetchone()[0] == 1


def test_open_c_item_alone_locks_even_without_ledger_record(env):
    """Bugünkü canlı durum: defter yok, ama açık 'tukendi' C kalemi var (OTI-F44938CE17 gibi) → kilit türetilir."""
    _venture(env)
    autonomy._save(env.conn, autonomy.WORK_KEY, [{"id": autonomy._iid("C", "tukendi", V), "sinif": "C", "metin": f"{V}: 3 turda kanıt yetersiz",
                                                    "odaklar": ["F"], "durum": "ACIK", "at_ms": env.clock.now_ms()}])
    _focus(env, "FOK-3", f'["{V} için rakip fiyatlarını doğrula"]')
    assert autonomy.route_focus(env.conn, env.clock)["A"] == 0
    assert autonomy._iid("C", "tukendi", "VEN-GLADSHEIM-SMM") == "OTI-F44938CE17"   # canlı kalemle aynı kimlik biçimi
