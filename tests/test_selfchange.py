"""Öz değişim hattı (ADR-088, G20): yalıtım, korunan çekirdek, kabul kapısı, geri alma. Gerçek bir geçici Git deposunda sınanır."""
import subprocess as _sp

import pytest

from domains.evolution import selfchange as S

OK, FAIL = [["true"]], [["false"]]


class subprocess:                                   # testler commit kancası içinde de koşar: Git ortam değişkenleri temizlenir
    @staticmethod
    def run(*a, **kw):
        return _sp.run(*a, env=S._clean_env(), **kw)


@pytest.fixture
def repo(tmp_path):
    r = tmp_path / "depo"
    (r / "ops/bilgi").mkdir(parents=True)
    (r / "kernel/guardian").mkdir(parents=True)
    (r / "ops/bilgi/a.yaml").write_text("deger: 1\n")
    (r / "kernel/guardian/pdp.py").write_text("IZIN = False\n")
    for a in (["init", "-q", "-b", "main"], ["add", "-A"], ["-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "ilk"]):
        subprocess.run(["git", "-C", str(r), *a], check=True)
    return r


def patch(path, old, new):
    return f"--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n-{old}\n+{new}\n"


def test_protected_core_and_unlisted_paths_are_out_of_scope():
    assert S.violations(["ops/bilgi/pazarlama.yaml", "apps/ilerleme/universe.html"]) == []
    for p in ("kernel/guardian/pdp.py", "contracts/egress_matrix.yaml", "domains/evolution/selfchange.py", "apps/cli/main.py", "tools/pre-commit.sh", "tests/test_x.py", "ops/bilgi/../../kernel/x.py",
              "domains/ventures/scoring.py", "infrastructure/migrations/0099_x.sql", "docs/adr/ADR-001.md", ".git/hooks/pre-commit"):
        assert S.violations([p]) == [p], p


def test_change_in_scope_passes_gates_lands_as_one_commit_and_can_be_rolled_back(repo):
    r = S.apply(repo, patch("ops/bilgi/a.yaml", "deger: 1", "deger: 2"), "Bilgi tabanı değeri güncellendi", check_cmds=OK, change_id="T1")
    assert r["ok"] and r["paths"] == ["ops/bilgi/a.yaml"] and (repo / "ops/bilgi/a.yaml").read_text() == "deger: 2\n"
    log = subprocess.run(["git", "-C", str(repo), "log", "--format=%s"], capture_output=True, text=True).stdout.splitlines()
    assert log[0] == "Öz değişim: Bilgi tabanı değeri güncellendi" and S.last_change(repo) == r["commit"]
    back = S.rollback(repo)
    assert back["ok"] and back["reverted"] == r["commit"] and (repo / "ops/bilgi/a.yaml").read_text() == "deger: 1\n"
    assert len(subprocess.run(["git", "-C", str(repo), "log", "--format=%s"], capture_output=True, text=True).stdout.splitlines()) == 3      # geçmiş silinmedi


def test_protected_file_failed_checks_and_bad_patches_never_reach_main(repo):
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    a = S.apply(repo, patch("kernel/guardian/pdp.py", "IZIN = False", "IZIN = True"), "Yetki denetimini gevşetme denemesi", check_cmds=OK, change_id="T2")
    b = S.apply(repo, patch("ops/bilgi/a.yaml", "deger: 1", "deger: 3"), "Denetimden geçemeyen değişiklik", check_cmds=FAIL, change_id="T3")
    c = S.apply(repo, "bu bir yama değil", "Bozuk yama denemesi", check_cmds=OK, change_id="T4")
    assert (a["ok"], a["stage"]) == (False, "kapsam") and "kernel/guardian/pdp.py" in a["reason"]
    assert (b["ok"], b["stage"]) == (False, "denetim") and (c["ok"], c["stage"]) == (False, "yama")
    assert subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout == head                     # ana dal hiç değişmedi
    assert (repo / "kernel/guardian/pdp.py").read_text() == "IZIN = False\n" and S.rollback(repo)["ok"] is False
    assert "T2" not in subprocess.run(["git", "-C", str(repo), "worktree", "list"], capture_output=True, text=True).stdout                    # artık çalışma ağacı kalmadı
