"""Girişim tekilleştirme ve ret sınıfı (ADR-121): kayıt silinmez; mükerrer kimlik kanonik kayda çözülür; 'kanıt yok' ile 'olumsuz kanıt' ayrıdır."""
import json

import pytest

from domains.ventures import portfolio as P
from tests.test_portfolio import ven


def _venture(env, vid, name="Örnek iş"):
    P.upsert(env.conn, env.clock, ven(vid), actor="test")


def test_classification_separates_missing_from_negative_evidence():
    assert P.classify_reason("eleştirmen: müşterinin neden bizden alacağı cevapsız") == "kanit_yok"
    assert P.classify_reason("aleyhte kanıt: rakipler bedava veriyor ve talep yok") == "olumsuz_kanit"
    assert P.classify_reason("VEN-A ile aynı iş; yinelenen kayıt birleştirildi") == "mukerrer"
    assert P.classify_reason("hazır uygulamalar aynı işi yapıyor; kullanıcı çıtası") == "kullanici_citasi"


def test_duplicates_link_to_canonical_and_proposals_land_on_it(env):
    if not env.conn.execute("SELECT 1 FROM goals WHERE goal_id=?", (P.GOAL,)).fetchone():
        pytest.skip("VENTURES hedefi test ortamında yok")
    _venture(env, "VEN-ANA-IS")
    _venture(env, "VEN-KOPYA-IS")
    P.stop(env.conn, env.clock, "VEN-KOPYA-IS", "VEN-ANA-IS ile aynı iş; yinelenen kayıt birleştirildi", actor="test")
    r = P.backfill(env.conn, env.clock, actor="test")
    assert r["linked"] == 1 and P.canonical(env.conn, "VEN-KOPYA-IS") == "VEN-ANA-IS"
    assert P.backfill(env.conn, env.clock, actor="test") == {"classified": 0, "linked": 0}           # iki kez koşmak zararsız
    assert P.rejection_summary(env.conn) == {"mukerrer": 1}
    rec = json.loads(env.conn.execute("SELECT record_json FROM ventures WHERE venture_id='VEN-ANA-IS'").fetchone()[0])
    saved, bad = P.store_proposals(env.conn, env.clock, [dict(rec, venture_id="VEN-KOPYA-IS")], task_id="TASK-GIRISIM-1", actor="test")
    assert saved == 1 and not bad
    assert env.conn.execute("SELECT version FROM ventures WHERE venture_id='VEN-ANA-IS'").fetchone()[0] == 2     # öneri kanonik kayda yazıldı
    assert env.conn.execute("SELECT COUNT(*) FROM ventures").fetchone()[0] == 2                                 # hiçbir kayıt silinmedi
    with pytest.raises(P.PortfolioError):
        P.link(env.conn, env.clock, "VEN-ANA-IS", "VEN-KOPYA-IS", "döngü", actor="test")
    with pytest.raises(P.PortfolioError):
        P.stop(env.conn, env.clock, "VEN-ANA-IS", "uydurma sınıfla durdurma denemesi", actor="test", reason_class="uydurma")
