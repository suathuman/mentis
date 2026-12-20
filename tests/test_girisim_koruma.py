"""ADR-145 (kullanıcı kararı 19.11.2026): durdurulmuş girişimi model önerisi yeniden açamaz; korunan kullanıcı projesi MENTIS girişimi olamaz;
durdurmayı yalnız kullanıcı `ventures devam` ile geri alır."""
import pytest

from domains.core import autonomy
from domains.ventures import portfolio, protected
from kernel.guardian import approval
from tests.test_portfolio import ven


def _focus(env, fid, top):
    env.conn.execute("INSERT INTO focus_log (focus_id, phase, top_json, drop_text, reason, metric, prior_outcome, task_id, created_ms) VALUES (?,?,?,?,?,?,?,?,?)",
                     (fid, "test", top, "", "test", "", "", None, env.clock.now_ms()))


def _stage(env, vid):
    return env.conn.execute("SELECT stage FROM ventures WHERE venture_id=?", (vid,)).fetchone()[0]


@pytest.mark.parametrize("cls", ["kanit_yok", "kullanici_reddi"])
def test_model_proposal_cannot_revive_a_stopped_venture(env, cls):
    portfolio.upsert(env.conn, env.clock, ven("VEN-SUREKLI-TEST"), actor="agent:test")
    portfolio.stop(env.conn, env.clock, "VEN-SUREKLI-TEST", "kullanıcı kararıyla askı; kanıt yok", actor="user:cli", reason_class=cls)
    saved, bad = portfolio.store_proposals(env.conn, env.clock, [ven("VEN-SUREKLI-TEST", stage="DOGRULAMA")], task_id="TASK-GIRISIM-X", actor="rhythm:RTM-GIRISIM")
    assert saved == 0 and "durdurulmuş girişim yeniden açılamaz" in bad[0]
    assert _stage(env, "VEN-SUREKLI-TEST") == "DURDURULDU"
    assert env.conn.execute("SELECT COUNT(*) FROM audit_log WHERE kind='venture.proposal_rejected' AND subject='VEN-SUREKLI-TEST'").fetchone()[0] == 1


def test_alias_of_a_stopped_venture_cannot_revive_it(env):
    portfolio.upsert(env.conn, env.clock, ven("VEN-ANA"), actor="agent:test")
    portfolio.upsert(env.conn, env.clock, ven("VEN-TAKMA"), actor="agent:test")
    portfolio.link(env.conn, env.clock, "VEN-TAKMA", "VEN-ANA", "aynı iş", actor="user:cli")
    portfolio.stop(env.conn, env.clock, "VEN-ANA", "kanıt yok; askıya alındı", actor="user:cli", reason_class="kanit_yok")
    saved, bad = portfolio.store_proposals(env.conn, env.clock, [ven("VEN-TAKMA", stage="SATIS")], task_id="TASK-GIRISIM-X", actor="rhythm:RTM-GIRISIM")
    assert saved == 0 and bad[0].startswith("VEN-ANA:") and _stage(env, "VEN-ANA") == "DURDURULDU"


def test_new_ventures_are_still_stored(env):
    saved, bad = portfolio.store_proposals(env.conn, env.clock, [ven("VEN-YENI-IS")], task_id="TASK-GIRISIM-X", actor="rhythm:RTM-GIRISIM")
    assert saved == 1 and not bad


def test_only_the_user_reopens_a_suspension_and_history_is_kept(env):
    portfolio.upsert(env.conn, env.clock, ven("VEN-SUREKLI-TEST", stage="FIKIR"), actor="agent:test")
    portfolio.stop(env.conn, env.clock, "VEN-SUREKLI-TEST", "kullanıcı kararıyla askı; kanıt yok", actor="user:cli", reason_class="kanit_yok")
    with pytest.raises(portfolio.PortfolioError):
        portfolio.reopen(env.conn, env.clock, "VEN-SUREKLI-TEST", "model yeniden açmak istedi", actor="agent:sample_agent")
    assert portfolio.reopen(env.conn, env.clock, "VEN-SUREKLI-TEST", "kullanıcı yeni kanıtla yeniden açtı", actor="user:cli") == "FIKIR"
    assert _stage(env, "VEN-SUREKLI-TEST") == "FIKIR"
    assert env.conn.execute("SELECT reason_class FROM venture_rejections WHERE venture_id='VEN-SUREKLI-TEST'").fetchone()[0] == "kanit_yok"
    assert "VEN-SUREKLI-TEST" in autonomy._ventures(env.conn)          # yeniden açılan girişim kalıcı olarak engellenmez
    saved, _ = portfolio.store_proposals(env.conn, env.clock, [ven("VEN-SUREKLI-TEST", stage="FIKIR")], task_id="TASK-GIRISIM-Y", actor="rhythm:RTM-GIRISIM")
    assert saved == 1                                                  # açıldıktan sonra olağan öneri akışı sürer


def test_reopen_restores_the_stage_before_the_stop(env):
    portfolio.upsert(env.conn, env.clock, ven("VEN-KAR-RAPORU", stage="DOGRULAMA"), actor="agent:test")
    portfolio.stop(env.conn, env.clock, "VEN-KAR-RAPORU", "kanıt yok; askıya alındı", actor="user:cli", reason_class="kanit_yok")
    assert portfolio.reopen(env.conn, env.clock, "VEN-KAR-RAPORU", "kullanıcı yeniden açtı, yeni kanıt var", actor="user:cli") == "DOGRULAMA"


@pytest.mark.parametrize("cls", ["olumsuz_kanit", "mukerrer"])
def test_counter_evidence_or_duplicate_stops_are_not_reopened(env, cls):
    portfolio.upsert(env.conn, env.clock, ven("VEN-KAR-RAPORU"), actor="agent:test")
    portfolio.stop(env.conn, env.clock, "VEN-KAR-RAPORU", "aleyhte kanıt var; durduruldu", actor="user:cli", reason_class=cls)
    with pytest.raises(portfolio.PortfolioError):
        portfolio.reopen(env.conn, env.clock, "VEN-KAR-RAPORU", "kullanıcı yeniden açmak istedi", actor="user:cli")


def test_protected_user_project_is_never_a_mentis_venture(env):
    recs = [ven("VEN-GLADSHEIM-SMM2", name="Gladsheim Studio sosyal medya"), ven("VEN-BASKA", summary="Gladsheim için içerik üretimi ve yayın hattı otomasyonu")]
    saved, bad = portfolio.store_proposals(env.conn, env.clock, recs, task_id="TASK-GIRISIM-X", actor="rhythm:RTM-GIRISIM")
    assert saved == 0 and all("korunan kullanıcı projesi (GLADSHEIM)" in b for b in bad)
    assert not env.conn.execute("SELECT 1 FROM ventures WHERE venture_id IN ('VEN-GLADSHEIM-SMM2','VEN-BASKA')").fetchone()


def test_protected_project_gets_no_commercial_work_and_cannot_be_reopened(env):
    portfolio.upsert(env.conn, env.clock, ven("VEN-GLADSHEIM-SMM", name="Gladsheim Studio"), actor="agent:test")   # koruma öncesi kalmış kayıt
    assert autonomy._ventures(env.conn)["VEN-GLADSHEIM-SMM"]["stage"] == "KORUNAN"
    assert autonomy.plan_ticari(env.conn, env.clock, {"hedef": "VEN-GLADSHEIM-SMM", "is": "arastirma"}) is None
    assert autonomy.classify("VEN-GLADSHEIM-SMM için rakip fiyatlarını doğrula", autonomy._ventures(env.conn))[0] != "A"
    portfolio.stop(env.conn, env.clock, "VEN-GLADSHEIM-SMM", "kullanıcının kendi projesi; kalıcı karar", actor="user:cli", reason_class="kullanici_reddi")
    with pytest.raises(portfolio.PortfolioError, match="korunan"):
        portfolio.reopen(env.conn, env.clock, "VEN-GLADSHEIM-SMM", "yeniden açma denemesi yapıldı", actor="user:cli")


def test_protected_list_changes_only_through_a_signed_control_change(env):
    from kernel.guardian import control
    ch = control.request(env.conn, env.clock, "ventures.protected.set", {"items": []}, requested_by="agent:sample_agent")
    with pytest.raises(approval.ApprovalRejected):                     # imzasız uygulama yok
        control.apply(env.conn, env.clock, ch["change_id"], {"device_id": "yok"})
    assert {p["ad"] for p in protected.items(env.conn)} == {"GLADSHEIM"}
    assert not hasattr(protected, "change")                            # düz yazma yolu yok
    env.control("ventures.protected.set", {"items": protected.proposed(env.conn, add="RUKI", reason="kullanıcının projesi")})
    assert {p["ad"] for p in protected.items(env.conn)} == {"GLADSHEIM", "RUKI"}
    instr = next(o["instruction"] for o in portfolio.task_plan(conn=env.conn) if o.get("key") == "g")
    assert "KENDİ özgün girişimlerini" in instr and "GLADSHEIM, RUKI" in instr
    assert "GLADSHEIM" in next(o["instruction"] for o in portfolio.task_plan() if o.get("key") == "g")


def test_explorer_card_or_focus_text_about_a_protected_project_never_becomes_ticari_work(env):
    portfolio.upsert(env.conn, env.clock, ven("VEN-GLADSHEIM-SMM", name="Gladsheim Studio"), actor="agent:test")
    _focus(env, "FOK-1", '["VEN-GLADSHEIM-SMM için rakip fiyatlarını ve ödeme kanıtını doğrula", "Gladsheim için 26.11 karar eşiğini kullanıcıya sor", "Gladsheim çekirdek kodunu onar"]')
    autonomy.route_focus(env.conn, env.clock)
    assert autonomy.work_items(env.conn) == []                         # A, B ve C hiçbiri açılmaz


def test_open_c_item_of_a_stopped_venture_does_not_block_an_independent_venture(env):
    portfolio.upsert(env.conn, env.clock, ven("VEN-SUREKLI-TEST", name="Sürekli test"), actor="agent:test")
    portfolio.upsert(env.conn, env.clock, ven("VEN-BAGIMSIZ-IS", name="Bağımsız iş", summary="Küçük muhasebe büroları için belge sınıflandırma hizmeti, aylık paket."), actor="agent:test")
    portfolio.stop(env.conn, env.clock, "VEN-SUREKLI-TEST", "kullanıcı kararıyla askı; kanıt yok", actor="user:cli", reason_class="kanit_yok")
    cur = autonomy.work_items(env.conn) + [{"id": "OTI-C-ESKI", "sinif": "C", "gerekce": "3 daraltılmış araştırma turu ölçütü karşılamadı",
                                              "metin": "VEN-SUREKLI-TEST: 3 turda kanıt yetersiz", "odaklar": ["FOK-0"], "durum": "ACIK", "at_ms": env.clock.now_ms()}]
    autonomy._save(env.conn, autonomy.WORK_KEY, cur)
    _focus(env, "FOK-2", '["VEN-BAGIMSIZ-IS için rakip fiyatlarını doğrula"]')
    autonomy.route_focus(env.conn, env.clock)
    picked = autonomy.pick_ticari(env.conn)
    assert picked and picked["hedef"] == "VEN-BAGIMSIZ-IS"
    assert _stage(env, "VEN-SUREKLI-TEST") == "DURDURULDU"


def test_in_flight_item_of_a_stopped_venture_does_not_lock_the_commercial_queue(env):
    portfolio.upsert(env.conn, env.clock, ven("VEN-SUREKLI-TEST"), actor="agent:test")
    portfolio.upsert(env.conn, env.clock, ven("VEN-BAGIMSIZ-IS", name="Bağımsız iş", summary="Küçük muhasebe büroları için belge sınıflandırma hizmeti, aylık paket."), actor="agent:test")
    portfolio.stop(env.conn, env.clock, "VEN-SUREKLI-TEST", "kullanıcı kararıyla askı; kanıt yok", actor="user:cli", reason_class="kanit_yok")
    now = env.clock.now_ms()
    autonomy._save(env.conn, autonomy.WORK_KEY, [
        {"id": "OTI-ESKI", "sinif": "A", "tur": autonomy.TICARI, "hedef": "VEN-SUREKLI-TEST", "durum": "GOREVDE", "odaklar": ["F"], "at_ms": now, "metin": "x"},
        {"id": "OTI-YENI", "sinif": "A", "tur": autonomy.TICARI, "hedef": "VEN-BAGIMSIZ-IS", "durum": "ACIK", "odaklar": ["F"], "at_ms": now, "metin": "y"}])
    assert autonomy.pick_ticari(env.conn)["id"] == "OTI-YENI"


def test_human_agency_keys_block_label_and_name_but_not_generic_human(env):
    # ~/Mentis/imza-paketi-3/human-agency-koru.sh'in imzalayacağı iki kaydın gerçek uygulama yolu (apply_signed) ve gerçek eşleşme
    cur = protected.items(env.conn)
    cur = protected.proposed(env.conn, add="HUMAN AGENCY", reason="kullanıcının kendi projesi")
    protected.apply_signed(env.conn, {"items": cur, "neden": "test"})
    cur = protected.proposed(env.conn, add="HUMAN:", reason="Human Agency girişim etiketi")
    protected.apply_signed(env.conn, {"items": cur, "neden": "test"})
    names = [p["ad"] for p in protected.items(env.conn)]
    assert "HUMAN AGENCY" in names and "HUMAN:" in names and "GLADSHEIM" in names
    recs = [ven("VEN-HUMAN-YENI", name="HUMAN: Meta hesap kurtarma rehberliği"), ven("VEN-HA", summary="Human Agency için müşteri hattı"),
            ven("VEN-BORDRO", name="İnsan kaynakları bordro aracı", summary="Human resources payroll for SMBs"),
            ven("VEN-HITL", name="Etiketleme hizmeti", summary="human-in-the-loop review for AI outputs")]
    saved, bad = portfolio.store_proposals(env.conn, env.clock, recs, task_id="TASK-GIRISIM-Y", actor="rhythm:RTM-GIRISIM")
    assert saved == 2, bad
    blocked = {r[0] for r in env.conn.execute("SELECT venture_id FROM ventures").fetchall()}
    assert {"VEN-BORDRO", "VEN-HITL"} <= blocked and not ({"VEN-HUMAN-YENI", "VEN-HA"} & blocked)
