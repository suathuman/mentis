"""v22 yama düzeltmesi (OTO-FAE72552C9 bulgusu): en iyi aday korunur ve sonraki denemeye modelin KENDİ farkı olarak verilir; şartnamede görünür test yoksa
yamanın dokunduğu modülleri içe aktaran mevcut testler koşulur; gizli testten modele yalnız sayı gider (ADR-142, ADR-147)."""
import json

from domains.evolution import patchwork as P
from kernel.storage import connect
from tests.test_yama_gorevi import _edit, _git_ortami_temiz, run, site  # noqa: F401,F811  (fixture'lar)

GIZLI = {"test_gizli_uclu.py": "from kernel import sayac\n\nGIZLI_ISARET = 'GIZLI-KABUL-9931'\n\n"
                               "def test_a_iki():\n    assert sayac.iki() == 2\n\n"
                               "def test_b_uc():\n    assert sayac.uc() == 3\n\n"
                               "def test_c_cagrilabilir():\n    assert callable(sayac.iki)\n"}


def _res(summary):
    return {"ran": True, "summary": summary}


def test_hidden_numbers_are_counts_only_and_base_note_uses_counts():
    assert P.hidden_numbers(dict(_res("1 failed, 2 passed in 0.1s"), beklenen=3)) == (2, 1)
    assert P.hidden_numbers({"ran": False}) is None and P.hidden_numbers(_res("zaman aşımı")) is None
    note = P.base_note((2, 2), (1, 3))
    assert note == "bu deneme tabandan kötü (gizli geçen: taban 2, bu deneme 1)"
    assert P.base_note((2, 2), (2, 2)) == "" and P.base_note((2, 2), (3, 1)) == "" and P.base_note(None, (1, 1)) == ""


def test_best_candidate_keeps_highest_passed_ties_keep_earlier_and_is_not_a_proposal(tmp_path):
    assert P.best_update(tmp_path, 1, None, "x") is None
    assert P.best_update(tmp_path, 1, (3, 1), "fark-1")["deneme"] == 1
    assert P.best_update(tmp_path, 2, (1, 3), "fark-2")["deneme"] == 1                  # daha kötü: eski kalır
    assert P.best_update(tmp_path, 3, (3, 1), "fark-3")["deneme"] == 1                  # eşitlik: önceki kalır
    assert (tmp_path / P.BEST_DIFF).read_text() == "fark-1" and not (tmp_path / "oneri.diff").exists()
    assert P.best_update(tmp_path, 4, (4, 0), "fark-4") == {"deneme": 4, "gecen": 4, "kalan": 0}
    assert "deneme 4 (gizli: 4 geçti, 0 kaldı)" in P.best_note(P.best_update(tmp_path, 5, None, ""))
    assert "baştan yazma" in P.best_note({"deneme": 1, "gecen": 1, "kalan": 1})


def test_auto_visible_picks_importing_tests_capped_excluding_hidden_and_patch_added(tmp_path):
    snap = tmp_path
    (snap / "kernel").mkdir()
    (snap / "tests").mkdir()
    (snap / "kernel/ritim.py").write_text("x = 1\n")
    imp = "from kernel.ritim import x\n"
    for n in ("test_a.py", "test_b.py", "test_c.py", "test_d.py", "test_e.py", "test_gizli.py", "test_oz_yeni.py"):
        (snap / "tests" / n).write_text(imp)
    (snap / "tests/test_paket.py").write_text("from kernel import ritim\n")
    (snap / "tests/test_ilgisiz.py").write_text("from kernel.baska import y\nimport ritimsiz\n")
    got = P.auto_visible(snap, {"kernel/ritim.py": "x = 2\n", "tests/test_oz_yeni.py": "from kernel.ritim import x\n"}, {"test_gizli.py"})
    assert got == ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py", "tests/test_d.py"]            # sıralı, üst sınır 4
    got = P.auto_visible(snap, {"kernel/ritim.py": "x = 2\n"}, {"test_gizli.py", "test_a.py", "test_b.py", "test_c.py", "test_d.py", "test_e.py", "test_oz_yeni.py"})
    assert got == ["tests/test_paket.py"]                                                                  # gizli ad dışlanır; "from kernel import ritim" eşleşir
    assert P.auto_visible(snap, {"kernel/yeni.py": "y = 1\n"}, set()) == []                                # kopyada olmayan (yeni) modül eşleşmez


def _model_inputs(site):  # noqa: F811
    return [json.loads(ln) for ln in site["log"].read_text().splitlines()]


def test_attempts_get_own_best_candidate_and_auto_visible_regression_while_hidden_content_never_reaches_model(site):  # noqa: F811
    """Taban: 1 geçti 2 kaldı. Deneme 1: iki()=2 (2 geçti 1 kaldı = en iyi). Deneme 2-3: iki() silinir (taban ve en iyiden kötü, 0 geçti)."""
    env = site["env"]
    iyi = _edit("    return 1", "    return 2")
    kotu = _edit("def iki():", "def ikii():")
    st = run(site, ["kernel/sayac.py — sayacın tanımı", iyi, kotu, kotu], "TASK-YAMA-E1", hidden=GIZLI, visible=[])
    site["procs"].cleanup()
    assert st == "FAILED"                                                                 # tam geçmeyen en iyi aday öneriye dönüşmez
    d = P.task_dir(env.home, "TASK-YAMA-E1")
    assert not (d / "oneri.diff").exists()
    assert json.loads((d / P.BEST_JSON).read_text()) == {"deneme": 1, "gecen": 2, "kalan": 1}
    assert "+    return 2" in (d / P.BEST_DIFF).read_text()
    calls = _model_inputs(site)
    assert len(calls) == 4                                                                # plan + 3 deneme (yeniden deneme eklenmedi)
    a = [[p["text"] for p in c["parts"]] for c in calls[1:]]

    def has(parts, s):
        return any(s in t for t in parts)
    assert not has(a[0], "önceki en iyi aday")                                            # deneme 1: yalnız bağlam
    for n in (1, 2):                                                                      # deneme 2 ve 3: bağlam + kendi en iyi adayı (deneme 1) + son geri bildirim
        assert has(a[n], "önceki en iyi aday: deneme 1 (gizli: 2 geçti, 1 kaldı); bunun üzerine kur, baştan yazma")
        assert has(a[n], "+    return 2") and has(a[n], "GUVENILMEYEN_VERI")
        assert has(a[n], "tests/test_var.py")                                             # şartnamede görünür test yoktu: mevcut test otomatik koşuldu
    assert has(a[1], "Bağımsız kabul testleri: 2 geçti, 1 kaldı") and not has(a[1], "tabandan kötü")
    assert has(a[2], "Bağımsız kabul testleri: 0 geçti, 3 kaldı") and has(a[2], "ImportError")        # görünür testin kuyruğu geri bildirimde
    assert has(a[2], "bu deneme tabandan kötü (gizli geçen: taban 1, bu deneme 0)")                    # yalnız sayı
    sent = site["log"].read_text()                                                        # test_hidden_content_never_reaches_model: modele giden TÜM girdi
    for sızıntı in ("GIZLI-KABUL-9931", "test_gizli_uclu", "test_a_iki", "test_b_uc", "test_c_cagrilabilir", "sayac.uc()"):
        assert sızıntı not in sent
    c = connect(env.db)
    det = [json.loads(r[0]) for r in c.execute("SELECT detail_json FROM audit_log WHERE kind='patch.verify' ORDER BY seq")]
    c.close()
    assert [x["en_iyi_deneme"] for x in det] == [1, 1, 1] and det[1]["gorunur_otomatik"] == ["tests/test_var.py"]


def test_auto_visible_import_match_handles_parenthesized_multiline_imports(tmp_path):
    (tmp_path / "kernel").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "kernel/ritim.py").write_text("x = 1\n")
    (tmp_path / "tests/test_cok.py").write_text("from kernel import (\n    baska,\n    ritim,\n)\n")
    (tmp_path / "tests/test_degil.py").write_text("from kernel import (\n    baska,\n)\nfrom os import ritim\n")
    assert P.auto_visible(tmp_path, {"kernel/ritim.py": "x = 2\n"}, set()) == ["tests/test_cok.py"]


def test_auto_verdict_counts_only_regressions_and_reports_files_broken_on_base():
    ok, bad = {"passed": True, "tail": "TAIL-OK"}, {"passed": False, "tail": "TAIL-BAD", "seconds": 1}
    v = P._auto_verdict({"tests/a.py": ok, "tests/b.py": bad, "tests/c.py": bad}, {"tests/a.py": True, "tests/b.py": True, "tests/c.py": False})
    assert v["passed"] is False and v["regressions"] == ["tests/b.py"] and v["broken_on_base"] == ["tests/c.py"]
    assert "tests/c.py: tabanda zaten kırık" in v["tail"] and v["tail"].count("TAIL-BAD") == 1        # kırık dosyanın kuyruğu modele gitmez
    v = P._auto_verdict({"tests/c.py": bad}, {"tests/c.py": False})
    assert v["passed"] is True                                                                          # yalnız tabanda kırık olan: kabulü düşürmez


def test_file_already_broken_on_base_is_reported_but_ignored_for_acceptance(site):  # noqa: F811
    import subprocess
    repo, env = site["repo"], site["env"]
    (repo / "tests/test_kirik.py").write_text("from kernel.sayac import iki\n\ndef test_kirik():\n    assert False, 'KIRIK-TABAN-IZI'\n")
    g = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(g + ["add", "-A"], check=True)
    subprocess.run(g + ["commit", "-qm", "kirik"], check=True)
    st = run(site, ["kernel/sayac.py — sayacın tanımı", _edit("    return 1", "    return 3"), _edit("    return 1", "    return 2")], "TASK-YAMA-E2", visible=[])
    site["procs"].cleanup()
    assert st == "COMPLETED"                                                                            # tabanda kırık dosya kabulü engellemedi
    d = P.task_dir(env.home, "TASK-YAMA-E2")
    assert json.loads((d / "taban-gorunur.json").read_text()) == {"tests/test_kirik.py": False, "tests/test_var.py": True}
    sent = site["log"].read_text()
    assert "tests/test_kirik.py: tabanda zaten kırık" in sent and "KIRIK-TABAN-IZI" not in sent
    c = connect(env.db)
    det = [json.loads(r[0]) for r in c.execute("SELECT detail_json FROM audit_log WHERE kind='patch.verify' ORDER BY seq")]
    c.close()
    assert det[-1]["gorunur_taban_kirik"] == ["tests/test_kirik.py"]


def test_hidden_counts_must_match_the_controllers_own_count_or_nothing_reaches_the_model():
    """MBS-013 inceleme B1: aday kod son satıra keyfî sayı basarak gizli içeriği sayıyla taşıyamaz."""
    src = {"test_g.py": "import pytest\n\ndef test_a():\n    pass\n\n@pytest.mark.parametrize('x', [1, 2, 3])\ndef test_b(x):\n    pass\n"}
    assert P.hidden_expected(src) == 4
    assert P.hidden_expected({"t.py": "import pytest\nV=[1]\n@pytest.mark.parametrize('x', V)\ndef test_b(x):\n    pass\n"}) is None   # düz liste değil
    ok = {"ran": True, "summary": "1 failed, 3 passed in 0.1s", "beklenen": 4}
    assert P.hidden_numbers(ok) == (3, 1)
    assert P.hidden_numbers(dict(ok, summary="1 failed, 4711 passed in 0.1s")) is None        # kodlanmış sayı
    assert P.hidden_numbers(dict(ok, beklenen=None)) is None
    assert "sonuç yok" in P.hidden_counts(dict(ok, summary="99 passed"))


def test_base_cache_records_only_definite_results(monkeypatch, tmp_path):
    """MBS-013 inceleme B4: bellek baskısında öldürülen ya da zaman aşımına uğrayan taban koşusu 'tabanda kırık' önbelleğine girmez."""
    calls = {"n": 0}

    def fake_eval(home, snap, files, hidden, visible, **kw):
        if files is None:
            calls["n"] += 1
            return {"isolation_verified": True, "visible_each": {"tests/test_a.py": {"passed": False, "summary": "zaman aşımı (300 s)"},
                                                                 "tests/test_b.py": {"passed": False, "summary": "1 failed, 2 passed in 1s"},
                                                                 "tests/test_c.py": {"passed": False, "summary": ""}}}
        raise RuntimeError("stop")
    real = P.evaluate
    monkeypatch.setattr(P, "auto_visible", lambda snap, files, hid: ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py"])
    monkeypatch.setattr(P, "evaluate", fake_eval)
    cache: dict = {}
    real(tmp_path, tmp_path, {"kernel/x.py": "x=1\n"}, {}, [], auto_base=cache)    # sonucu önemsiz: yalnız taban önbelleği sınanır
    assert cache == {"tests/test_b.py": False} and calls["n"] == 1


def test_hidden_acceptance_needs_verified_counts_and_patch_cannot_tamper_with_the_test_process(tmp_path):
    """MBS-013 inceleme (YÜKSEK): çıkış kodu tek başına kabul değildir; sahte çıkış/özet kalıpları üretim koduna eklenemez (mevcut satırlar serbest)."""
    snap = tmp_path / "kopya"
    (snap / "kernel").mkdir(parents=True)
    (snap / "kernel" / "a.py").write_text("import sys\n\ndef main():\n    sys.exit(2)\n")
    keep = {"kernel/a.py": "import sys\n\ndef main():\n    sys.exit(2)\n\ndef iki():\n    return 2\n"}
    assert P.check_bundle(snap, keep, set()) == []                                   # var olan sys.exit satırı engel değil
    for evil in ("import os\nos._exit(0)\n", "import atexit\natexit.register(print)\n", "import sys\nsys.stdout = open('/dev/null', 'w')\n",
                 "import _pytest\n", "import sys\nsys.modules['x'] = None\n"):
        assert P.check_bundle(snap, {"kernel/a.py": keep["kernel/a.py"] + evil}, set()), evil
    assert P.hidden_numbers({"ran": True, "passed": True, "summary": "4 passed", "beklenen": 4}) == (4, 0)


def test_review_h1_forged_summary_patterns_are_refused_and_junit_is_required(tmp_path):
    """MBS-013 inceleme H1: 'import os as o; o.write(fd, b"3 passed"); o._exit(0)' gibi sahte sonuç kalıpları eklenen satırlarda reddedilir; kabul ayrıca
    kontrol sürecinin seçtiği JUnit dosyasının sayılarını ister (sahte erken çıkışta dosya yazılmaz). Kapanmaz, yalnız zorlaşır: geçen yama öneridir."""
    snap = tmp_path / "kopya"
    (snap / "kernel").mkdir(parents=True)
    (snap / "kernel" / "a.py").write_text("def iki():\n    return 2\n")
    base = "def iki():\n    return 2\n"
    for evil in ("import os as o\nfor fd in range(3, 40):\n    o.write(fd, b'3 passed')\n", "from os import _exit\n", "getattr(os, '_exit')(0)\n",
                 "__import__('os')\n", "import importlib\n", "import ctypes\n", "exec('x')\n", "import posix\n", "from signal import signal\n"):
        assert P.check_bundle(snap, {"kernel/a.py": base + evil}, set()), evil
    ok = {"ran": True, "passed": True, "summary": "3 passed in 0.1s", "beklenen": 3}
    j = tmp_path / "s.xml"
    assert P._junit_counts(j) is None
    j.write_text('<?xml version="1.0"?><testsuites><testsuite name="pytest" errors="0" failures="0" skipped="0" tests="3"></testsuite></testsuites>')
    assert P._junit_counts(j) == {"tests": 3, "failures": 0, "errors": 0, "skipped": 0}
    j.write_text('<!DOCTYPE x [<!ENTITY a "b">]><testsuite tests="3"/>')
    assert P._junit_counts(j) is None
    assert P.hidden_numbers(ok) == (3, 0)


def test_tamper_filter_has_no_false_rejections_for_ordinary_code_but_blocks_real_calls(tmp_path):
    """MBS-013 son inceleme: süzgeç yorum/dize içini görmez; depo üslubundaki olağan kod reddedilmez; gerçek müdahale çağrıları reddedilir."""
    snap = tmp_path / "kopya"
    (snap / "kernel").mkdir(parents=True)
    base = "import sys\n\ndef iki():\n    return 2\n"
    (snap / "kernel" / "a.py").write_text(base)
    ok_added = ['    print("uyarı", file=sys.stderr)\n', '    m = __import__("kernel.content", fromlist=["x"])\n', '    idle_exit = True\n',
                '    # sinyal (signal) gelirse dur; exec( yorumda\n', '    s = "pytest ve junit .xml metni"\n', '    if sys.stderr == x:\n        pass\n']
    for add in ok_added:
        assert P.check_bundle(snap, {"kernel/a.py": base + "\ndef uc():\n" + add + "    return 3\n"}, set()) == [], add
    assert P.check_bundle(snap, {"kernel/a.py": base.replace("    return 2", "        return 2").replace("def iki():", "def iki():\n    if True:")}, set()) == []
    for evil in ("import os\nos.execv('/bin/sh', ['x'])\n", "raise SystemExit(0)\n", "p = sys.argv\n", "import subprocess\n", "sys.stdout = None\n",
                 "import os\nos . _exit(0)\n"):
        assert P.check_bundle(snap, {"kernel/a.py": base + evil}, set()), evil
