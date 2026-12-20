"""Avantaj envanteri (ADR-127): kodla, üç sınıflı; sistem ölçümü olmayan hiçbir şey 'doğrulanmış' sayılmaz."""
from domains.core import advantages


def test_inventory_classes_and_unverified_authority_is_an_assumption(env):
    inv = advantages.inventory(env.conn, env.keys)
    assert set(inv["siniflar"]) == set(advantages.CLASSES)
    assert any("the operating company" in x["kalem"] for x in inv["siniflar"]["VARSAYIM"])                # bağımsız doğrulanmamış yetki varsayımdır
    assert not any("the operating company" in x["kalem"] for x in inv["siniflar"]["DOGRULANMIS"])
    assert inv["sorular"] and "Doğrulanmış" in advantages.markdown(inv)
    assert env.conn.execute("SELECT COUNT(*) FROM model_calls").fetchone()[0] == 0             # model çağrılmadı


def test_internal_infrastructure_is_never_counted_as_customer_advantage(env):
    inv = advantages.inventory(env.conn, env.keys)
    assert all(x.get("tur") in ("musteri", "altyapi", "varlik") for v in inv["siniflar"].values() for x in v)
    assert inv["musteri_avantaji_kanitli"] == sum(1 for x in inv["siniflar"]["DOGRULANMIS"] if x["tur"] == "musteri")
    assert "İç altyapı müşteri avantajı değildir" in advantages.markdown(inv)
