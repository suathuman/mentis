"""İlerleme ekranı: durum dosyası güncellemeleri ve yerel sunucu."""
import json
import threading
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

from apps.ilerleme import durum, server


def _state():
    return {"phases": [{"id": "P", "steps": [{"id": "S1", "status": "next"}]}], "log": []}


def test_step_now_check_and_atomic_save(tmp_path):
    p = tmp_path / "durum.json"
    s = _state()
    durum.set_step(s, "S1", "active", "not")
    durum.set_now(s, "çalışıyor", "S1")
    durum.record_check(s, "testler", False, "1 failed")
    durum.save(s, p)
    back = durum.load(p)
    assert back["phases"][0]["steps"][0]["status"] == "active" and back["now"]["step_id"] == "S1"
    assert back["checks"]["testler"]["ok"] is False and back["log"][-1]["kind"] == "check_bad"   # başarısızlık gizlenmez
    assert not p.with_suffix(".json.tmp").exists()
    with pytest.raises(ValueError):
        durum.set_step(s, "S1", "bitti-gibi")
    with pytest.raises(KeyError):
        durum.set_step(s, "YOK", "done")


def test_log_is_bounded():
    s = _state()
    for i in range(durum.MAX_LOG + 50):
        durum.log(s, str(i))
    assert len(s["log"]) == durum.MAX_LOG and s["log"][-1]["text"] == str(durum.MAX_LOG + 49)


def test_repo_state_file_is_valid():
    s = durum.load()
    ids = [st["id"] for ph in s["phases"] for st in ph["steps"]]
    assert len(ids) == len(set(ids))
    for ph in s["phases"]:
        for st in ph["steps"]:
            assert st["status"] in durum.STATUSES and st["purpose"] and st["impact"] and st["verify"], st["id"]
    assert sum(st["status"] == "active" for ph in s["phases"] for st in ph["steps"]) <= 1


def test_server_serves_only_local_host_header(monkeypatch):
    monkeypatch.setattr(server, "live", lambda: {"commits": [], "install": {}})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    port = srv.server_address[1]
    try:
        data = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/api", timeout=5).read())
        assert "phases" in data and "live" in data
        assert b"MENTIS" in urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5).read()
        req = urllib.request.Request(f"http://127.0.0.1:{port}/api", headers={"Host": "evil.example"})
        with pytest.raises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(req, timeout=5)
        assert e.value.code == 403
    finally:
        srv.shutdown()


def test_graph_nodes_come_only_from_records(tmp_path):
    from apps.ilerleme import graph
    state = {"mission": "m", "targets": {"profit_day90_chf": 2000, "verified_profit_chf": 0},
             "phases": [{"id": "P", "steps": [{"id": "S1", "title": "Adım", "status": "active", "purpose": "a", "impact": "b", "verify": "c", "area": "VENTURES"}]}]}
    g = graph.build(home=tmp_path / "kurulum-yok", state=state)          # kurulum yok: yalnızca plan düğümleri, süs düğümü yok
    assert g["counts"] == {"core": 1, "area": 4, "target": 1, "step": 1, "station": 2, "knowledge": 1} and g["meta"]["install"] is False   # istasyonlar ve depodaki bilgi tabanı da kayıttır
    ids = {n["id"] for n in g["nodes"]}
    assert all(e["s"] in ids and e["t"] in ids for e in g["edges"])
    assert {"s": "area:VENTURES", "t": "step:S1", "kind": "link"} in g["edges"]


def test_universe_page_and_vendor_whitelist(monkeypatch):
    monkeypatch.setattr(server, "live", lambda: {"commits": [], "install": {}})
    srv = ThreadingHTTPServer(("127.0.0.1", 0), server.H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_address[1]}"
    try:
        page = urllib.request.urlopen(base + "/universe", timeout=5).read()
        assert b'id="stations"' in page and b'data-st="kazanc"' in page and b'data-st="gelisim"' in page and "TAHMİN".encode() in page
        assert "iş raporları".encode() in urllib.request.urlopen(base + "/rapor", timeout=5).read() and b'href="/rapor"' in page
        st = json.loads(urllib.request.urlopen(base + "/api/stations", timeout=20).read())
        assert set(st) >= {"kazanc", "gelisim"} and "phases" in st["gelisim"] and st["gelisim"]["knowledge"][0]["principles"] >= 45
        assert b"Three.js Authors" in urllib.request.urlopen(base + "/vendor/three.module.min.js", timeout=10).read()[:400]
        for bad in ("/vendor/../server.py", "/vendor/durum.py", "/apps/ilerleme/server.py"):
            with pytest.raises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(base + bad, timeout=5)
            assert e.value.code == 404
    finally:
        srv.shutdown()


def test_report_entries_are_kept_and_capped():
    from apps.ilerleme import durum
    s = {}
    for i in range(45):
        durum.report(s, f"Rapor {i}", "## Yapılan\n- madde")
    assert len(s["reports"]) == 40 and s["reports"][-1]["title"] == "Rapor 44" and s["reports"][0]["title"] == "Rapor 5"


def test_stations_show_mentis_software_and_ticari_loop_from_records_only(env):
    """MBS-007 §13: Otomasyon bölmesi patchwork kayıtlarından; geliştiricinin başlattığı yama otonom sayılmaz; uygulanmış gösterilmez."""
    import json as _json

    from apps.ilerleme import stations
    d = env.home / "patchwork" / "is" / "TASK-YAMA-DENEME"
    d.mkdir(parents=True)
    (d / "deneme-1.json").write_text(_json.dumps({"passed": False, "summary": "gizli: 0 geçti"}))
    (d / "deneme-2.json").write_text(_json.dumps({"passed": True, "summary": "gizli: 2 geçti, 0 kaldı", "diff": {"files": ["kernel/x.py"]}}))
    (d / "oneri.diff").write_text("--- a/x\n+++ b/x\n")
    env.conn.commit()
    out = stations.build(env.home, {"phases": [], "checks": {}})
    o = out["gelisim"]["otomasyon"]
    assert len(o) == 1 and o[0]["deneme"] == 2 and o[0]["gecti"] and o[0]["dosyalar"] == ["kernel/x.py"] and o[0]["uygulandi"] is None
    assert o[0]["otonom_baslatma"] is False                                   # görev kaydı yok: otonom sayılmaz
    t = out["kazanc"]["ticari"]
    assert t["dongu"] == [] and "gerceklesmis_satin_alma" in t["kanit"]["eksik_duzeyler"]


def test_stations_show_tool_states_from_live_catalog_only(env, monkeypatch):
    """K12: araç durumları kayıtlardan (katalog × eylem/çekim kaydı); katalog okunamazsa panel çökmez, nedeni gösterir."""
    from apps.ilerleme import stations
    from domains.core import tool_choice
    monkeypatch.setattr(tool_choice, "catalog", lambda conn, now_ms: [
        {"id": "api.read_query:ted:/v3/notices/search", "tur": "action", "tool": "api.read_query", "target": "ted:/v3/notices/search", "_permission_id": "PERM-X"},
        {"id": "fetch:SRC-HN", "tur": "fetch", "source_id": "SRC-HN"}])
    env.conn.commit()
    a = {x["id"]: x for x in stations.build(env.home, {"phases": [], "checks": {}})["gelisim"]["araclar"]}
    assert a["api.read_query:ted:/v3/notices/search"]["durum"].startswith("hiç kullanılmadı") and a["api.read_query:ted:/v3/notices/search"]["izin"] == "PERM-X"
    assert a["fetch:SRC-HN"]["basarili"] == 0
    monkeypatch.setattr(tool_choice, "catalog", lambda conn, now_ms: (_ for _ in ()).throw(RuntimeError("bozuk")))
    out = stations.build(env.home, {"phases": [], "checks": {}})["gelisim"]["araclar"]
    assert out[0]["durum"] == "okunamadı" and "bozuk" in out[0]["neden"]
