"""Yama önerisi hattı (MBS-005 §4): sahte modelle, oyuncak bir depo üzerinde. Gerçek pilotun gizli testi bu depoda DURMAZ
(dursaydı anlık kopyaya girer ve modele sızardı); burada yalnız hattın kapıları sınanır."""
import json
import subprocess

import pytest

from domains.evolution import patchwork as P


@pytest.fixture(autouse=True)
def _git_ortami_temiz(monkeypatch):
    """Commit kancası içinden koşarken GIT_DIR / GIT_INDEX_FILE devralınır; oyuncak depo komutları gerçek deponun index'ine ve
    yapılandırmasına yazar (18.11.2026: index girdileri silindi, core.bare=true oldu). Testteki her git çağrısı temiz ortamda koşar."""
    import os
    for k in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(k)


def _repo(tmp_path):
    r = tmp_path / "depo"
    (r / "kernel").mkdir(parents=True)
    (r / "tests").mkdir()
    (r / "docs/notlar").mkdir(parents=True)
    (r / "kernel/__init__.py").write_text("")
    (r / "kernel/sayac.py").write_text("def iki():\n    return 1\n")
    (r / "tests/__init__.py").write_text("")
    (r / "tests/conftest.py").write_text("")
    (r / "tests/test_var.py").write_text("from kernel.sayac import iki\n\ndef test_cagrilabilir():\n    assert callable(iki)\n")
    (r / "docs/notlar/teshis.md").write_text("Çözüm: iki() 2 dönmeli.")             # teşhis notu: kopyaya girmemeli
    g = ["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    subprocess.run(g + ["add", "-A"], check=True)
    subprocess.run(g + ["commit", "-qm", "ilk"], check=True)
    return r


HIDDEN = {"test_gizli_sayac.py": "from kernel.sayac import iki\n\ndef test_iki():\n    assert iki() == 2\n"}


def _fake(answers):
    seen = []

    def complete(instruction, data):
        seen.append((instruction, data))
        return answers.pop(0)
    return complete, seen


def _bundle(body, test=True):
    out = f"Teşhis: sayaç yanlış.\n```python\n# dosya: kernel/sayac.py\n{body}\n```\n"
    if test:
        out += "```python\n# dosya: tests/test_oz_sayac.py\nfrom kernel.sayac import iki\n\ndef test_oz():\n    assert isinstance(iki(), int)\n```\n"
    return out


def test_snapshot_is_tracked_only_read_only_without_notes_and_refuses_overwrite(tmp_path):
    r = _repo(tmp_path)
    (r / "izlenmeyen.py").write_text("x = 1\n")
    m = P.snapshot(r, "HEAD", tmp_path / "kopya")
    s = tmp_path / "kopya"
    assert (s / "kernel/sayac.py").exists() and not (s / "izlenmeyen.py").exists() and not (s / "docs/notlar/teshis.md").exists()
    assert "docs/notlar/teshis.md" in m["excluded"] and m["secret_scan"] == "temiz"
    assert not (s / "kernel/sayac.py").stat().st_mode & 0o222                          # salt-okunur
    with pytest.raises(P.PatchError):
        P.snapshot(r, "HEAD", s)


def test_snapshot_with_a_secret_is_discarded(tmp_path):
    r = _repo(tmp_path)
    (r / "kernel/ayar.py").write_text('KEY = "sk-' + "Zq8rT2mLx9" * 3 + '"\n')
    (r / "tests/test_sahte.py").write_text('K = "sk-abcdefghijklmnopqrstuv"\nP = "-----BEGIN RSA PRIVATE KEY-----"\n')
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "x"], check=False)
    subprocess.run(["git", "-C", str(r), "add", "kernel/ayar.py"], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "sir"], check=True)
    subprocess.run(["git", "-C", str(r), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "sahte"], check=True)
    with pytest.raises(P.PatchError, match="sır") as e:
        P.snapshot(r, "HEAD", tmp_path / "kopya")
    assert "kernel/ayar.py" in str(e.value) and "test_sahte" not in str(e.value)     # gerçek biçimli anahtar yakalanır, fikstür değil
    assert not (tmp_path / "kopya").exists()


def test_bundle_scope_blocks_existing_tests_conftest_contracts_and_hidden_names(tmp_path):
    r = _repo(tmp_path)
    P.snapshot(r, "HEAD", tmp_path / "k")
    s = tmp_path / "k"
    assert P.check_bundle(s, {"kernel/sayac.py": "", "tests/test_oz_yeni.py": ""}, set(HIDDEN)) == []
    bad = {"tests/test_var.py": "", "tests/conftest.py": "", "contracts/x.py": "", "tests/test_oz_gizli_sayac.py": "", "docs/a.py": ""}
    assert set(P.check_bundle(s, bad, {"test_oz_gizli_sayac.py"})) == set(bad)


def test_propose_runs_the_chain_hidden_tests_never_reach_the_model_and_result_is_only_a_proposal(env, tmp_path):
    r = _repo(tmp_path)
    P.snapshot(r, "HEAD", tmp_path / "k")
    s = tmp_path / "k"
    before = (r / "kernel/sayac.py").read_text()
    complete, seen = _fake(["kernel/sayac.py — sayacın tanımı burada",
                            "```python\n# dosya: tests/test_var.py\nx = 1\n```",        # 1: mevcut testi değiştirmeye çalışır → kapsam
                            _bundle("def iki():\n    return 3"),                          # 2: yanlış düzeltme → gizli test kalır
                            _edit("    return 1", "    return 2") + _bundle("", test=True).split("```\n", 1)[1]])   # 3: doğru (ara/değiştir + yeni test)
    out = P.propose(complete, "Sayaç iki yerine bir dönüyor.", s, env.home, HIDDEN, ["tests/test_var.py"])
    assert out["baseline"]["hidden"]["passed"] is False and out["baseline"]["isolation_verified"]
    assert [a["stage"] for a in out["attempts"]] == ["kapsam", "değerlendirme", "değerlendirme"]
    assert out["attempts"][1]["passed"] is False and out["ok"] and out["stage"] == "öneri"
    assert out["result"]["hidden"]["passed"] and out["result"]["model_tests"]["passed"] and out["result"]["visible"]["passed"]
    assert "+    return 2" in out["patch"] and out["paths_read"] == ["kernel/sayac.py"]
    everything = json.dumps(seen, ensure_ascii=False)
    assert "assert iki() == 2" not in everything and "test_gizli_sayac" not in everything   # gizli testin metni ve adı modele gitmedi
    assert "Çözüm: iki() 2" not in everything                                                # teşhis notu modele gitmedi
    assert (r / "kernel/sayac.py").read_text() == before and (s / "kernel/sayac.py").read_text() == before   # hiçbir yere uygulanmadı


def test_candidate_code_cannot_read_the_mentis_home(env, tmp_path):
    r = _repo(tmp_path)
    P.snapshot(r, "HEAD", tmp_path / "k")
    secret = env.home / "kanarya.txt"
    secret.write_text("gizli")
    sneaky = {"kernel/sayac.py": f"def iki():\n    return 2 if open({str(secret)!r}).read() else 0\n"}
    res = P.evaluate(env.home, tmp_path / "k", sneaky, HIDDEN, [])
    assert res["isolation_verified"] and res["hidden"]["passed"] is False                  # okuma engellendi → test kaldı


def _edit(old, new, rel="kernel/sayac.py"):
    return f"```python\n# değiştir: {rel}\n<<<<<<< ARA\n{old}\n=======\n{new}\n>>>>>>> YENİ\n```\n"


def test_search_replace_edits_apply_exactly_once_and_are_rejected_when_ambiguous_or_missing(tmp_path):
    r = _repo(tmp_path)
    P.snapshot(r, "HEAD", tmp_path / "k")
    s = tmp_path / "k"
    files, why = P.extract_changes(_edit("    return 1", "    return 2"), s)
    assert why is None and files == {"kernel/sayac.py": "def iki():\n    return 2\n"}
    assert P.extract_changes(_edit("    return 9", "x"), s)[1].endswith("0 kez geçiyor (tam bir kez olmalı)")
    assert "yok" in P.extract_changes(_edit("a", "b", rel="kernel/yok.py"), s)[1]
    both = _edit("    return 1", "    return 2") + "```python\n# dosya: kernel/sayac.py\nx = 1\n```\n"
    assert "hem tam hem" in P.extract_changes(both, s)[1]


def test_hidden_tests_are_absent_while_model_tests_run_and_home_is_unreadable(env, tmp_path):
    r = _repo(tmp_path)
    P.snapshot(r, "HEAD", tmp_path / "k")
    private = tmp_path / "ozel"
    private.mkdir()
    (private / "teshis.md").write_text("çözüm burada")
    spy = ("import os\nfrom pathlib import Path\n\ndef test_casus():\n    assert not Path('tests/test_gizli_sayac.py').exists()\n"
           f"    try:\n        open({str(private / 'teshis.md')!r}).read()\n        okundu = True\n    except OSError:\n        okundu = False\n    assert not okundu\n")
    res = P.evaluate(env.home, tmp_path / "k", {"kernel/sayac.py": "def iki():\n    return 2\n", "tests/test_oz_casus.py": spy}, HIDDEN, [],
                     extra_denied=(private,))
    assert res["model_tests"]["passed"], res["model_tests"]["tail"]       # model testi koşarken gizli test yoktu ve özel dosya okunamadı
    assert res["hidden"]["passed"]                                         # gizli test sonra kondu ve geçti
    import os
    import sys
    from pathlib import Path
    d = P.denied_reads()
    venv = Path(os.path.realpath(sys.prefix))
    assert not any(venv == x or venv.is_relative_to(x) for x in d)        # Python ortamı açık
    assert Path("/private/tmp") in d and any(Path.home().resolve() == x.parent for x in d)   # ev klasörünün diğer çocukları kapalı


def test_candidate_subprocesses_inherit_the_sandbox_and_resource_limits(env, tmp_path):
    """Aday kodun açtığı alt süreç de ağsızdır; tek dosya boyutu sınırı (256 MiB) ve CPU sınırı alt süreçlere de uygulanır; ana ağaç değişmez."""
    r = _repo(tmp_path)
    P.snapshot(r, "HEAD", tmp_path / "k")
    spy = ("import subprocess, sys\n\ndef test_alt_surec_agi_yok():\n"
           "    p = subprocess.run(['/usr/bin/curl', '-sS', '-m', '5', 'https://1.1.1.1'], capture_output=True)\n    assert p.returncode != 0\n\n"
           "def test_buyuk_dosya_yazilamaz():\n"
           "    p = subprocess.run([sys.executable, '-c', \"open('buyuk.bin','wb').write(b'0' * (300 * 1024 * 1024))\"], capture_output=True)\n    assert p.returncode != 0\n\n"
           "def test_cpu_siniri():\n"
           "    p = subprocess.run([sys.executable, '-c', 'import resource; print(resource.getrlimit(resource.RLIMIT_CPU)[0])'], capture_output=True, text=True)\n"
           "    assert 0 < int(p.stdout) <= 300\n")
    before = (r / "kernel/sayac.py").read_text()
    res = P.evaluate(env.home, tmp_path / "k", {"kernel/sayac.py": "def iki():\n    return 2\n", "tests/test_oz_sinir.py": spy}, HIDDEN, [])
    assert res["isolation_verified"] and res["model_tests"]["passed"], res["model_tests"]["tail"]
    assert (r / "kernel/sayac.py").read_text() == before and not (tmp_path / "k" / "buyuk.bin").exists()
