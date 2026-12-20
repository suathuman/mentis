"""ADR-147 / MBS-012 §2: otonom mühendislik hattı. Kaynak kalem MENTIS'in kendi ritmiyle doğmuş olmalı; gizli kabul testleri yama yokken ayrı rolde
yazılır ve yama yazarına gitmez; görevleri ritim açar (köken kaydı); yama hiçbir ağaca uygulanmaz; korunan proje / durdurulmuş girişim seçilmez."""
import json
import stat
import subprocess

import pytest

from domains.core import autonomy
from domains.evolution import autoeng as A
from domains.evolution import patchwork as P
from kernel.guardian import audit

GIZLI = "GIZLI-KABUL-ISARET-7781"


@pytest.fixture(autouse=True)
def _git_ortami_temiz(monkeypatch):
    import os
    for k in [k for k in os.environ if k.startswith("GIT_")]:
        monkeypatch.delenv(k)


def _repo(tmp_path):
    r = tmp_path / "depo"
    (r / "kernel").mkdir(parents=True)
    (r / "tests").mkdir()
    for f, t in {"kernel/__init__.py": "", "kernel/sayac.py": "def iki():\n    return 1\n", "tests/__init__.py": "", "tests/test_var.py": "def test_x():\n    assert True\n"}.items():
        (r / f).write_text(t)
    g = ["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    subprocess.run(g + ["add", "-A"], check=True)
    subprocess.run(g + ["commit", "-qm", "ilk"], check=True)
    return r


def _origin(env, task_id, actor, focus_id):
    audit.append(env.conn, env.clock, actor=actor, kind="task.create", subject=task_id, decision="RECORDED", reason="test")
    env.conn.execute("INSERT INTO focus_log (focus_id, phase, top_json, drop_text, reason, metric, prior_outcome, task_id, created_ms) VALUES (?,?,?,?,?,?,?,?,?)",
                     (focus_id, "x", "[]", "", "", "", "", task_id, env.clock.now_ms()))


def _items(env, *items):
    cur = autonomy.work_items(env.conn)
    for wid, metin, fid in items:
        cur.append({"id": wid, "sinif": "B", "gerekce": "t", "metin": metin, "odaklar": [fid], "durum": "ACIK", "at_ms": env.clock.now_ms(), "sira": 0,
                    "kok_neden": "sayaç yanlış", "cozum": "düzelt", "kabul": "iki() 2 döner", "bagimlilik": None, "eksik": False})
    autonomy._save(env.conn, autonomy.WORK_KEY, cur)
    env.conn.commit()


TANIM = json.dumps({"kod_sorunu": True, "neden": "sayaç", "sorun": "kernel.sayac.iki() bir dönüyor; iki dönmesi gerekiyor ve çağıranlar yanlış sonuç alıyor.",
                    "olcut": "iki() çağrısı 2 döner", "dosyalar": ["kernel/sayac.py"]})
KABUL = json.dumps({"testler": [{"ad": "test_gizli_sayac.py", "icerik": f"from kernel.sayac import iki\n\nISARET = '{GIZLI}'\n\ndef test_iki():\n    assert iki() == 2\n"}]})


@pytest.fixture(autouse=True)
def _on_kontrol_atla(monkeypatch, request):
    """Zincir testleri gizli testlerin tabanda koşturulmasını (sandbox) sahteler; ön denetimin kendisi aşağıdaki ayrı testlerde sınanır."""
    if "precheck" not in request.node.name:
        monkeypatch.setattr(A, "precheck_hidden", lambda home, snap, files: None)


@pytest.fixture
def chain(env, tmp_path):
    repo = _repo(tmp_path)
    _origin(env, "TASK-OZ-RITIM", "rhythm:RTM-OZ-DEGERLENDIRME", "ODK-1")
    _origin(env, "TASK-OZ-ELLE", "user:cli", "ODK-2")
    _items(env, ("OTI-ELLE", "Kullanıcının elle başlattığı öz değerlendirmeden gelen kod kalemi", "ODK-2"),
           ("OTI-KORUNAN", "GLADSHEIM yayın hattı kodunu düzelt", "ODK-1"),
           ("OTI-KENDI", "Sayaç modülü yanlış değer döndürüyor; kodu düzelt", "ODK-1"))
    state, outputs = {}, {}

    def step():
        specs = A.advance(env.conn, env.clock, env.keys, env.home, repo, rhythm_id="RTM-OTO-MUHENDISLIK", period="P1",
                          task_state=lambda t: state.get(t), last_output=lambda t: outputs.get(t, ""))
        env.conn.commit()
        for s in specs:
            audit.append(env.conn, env.clock, actor="rhythm:RTM-OTO-MUHENDISLIK", kind="task.create", subject=s["task_id"], decision="RECORDED", reason="ritim")
            state[s["task_id"]] = "RUNNING"
        env.conn.commit()
        return specs
    return {"env": env, "repo": repo, "state": state, "outputs": outputs, "step": step}


def test_only_mentis_own_rhythm_item_is_chosen_not_user_or_protected(chain):
    specs = chain["step"]()
    assert len(specs) == 1 and specs[0]["task_id"].startswith("TASK-OTOMUH-T-")
    run = A.runs(chain["env"].conn)[0]
    assert run["is"] == "OTI-KENDI" and run["kaynak_gorevler"] == ["TASK-OZ-RITIM"] and run["baslatan"] == "rhythm:RTM-OTO-MUHENDISLIK"
    assert chain["step"]() == []                                         # etkin koşu sürerken ikincisi açılmaz


def test_full_chain_hidden_tests_written_before_patch_and_never_reach_patch_author(chain):
    env, st, out = chain["env"], chain["state"], chain["outputs"]
    t = chain["step"]()[0]["task_id"]
    st[t], out[t] = "COMPLETED", TANIM
    k = chain["step"]()
    assert k[0]["task_id"].startswith("TASK-OTOMUH-K-") and k[0]["plan"][-1]["instruction"] == A.KABUL_INSTRUCTION
    assert A.KABUL_INSTRUCTION != P.PATCH_INSTRUCTION                    # ayrı rol
    st[k[0]["task_id"]], out[k[0]["task_id"]] = "COMPLETED", KABUL
    y = chain["step"]()[0]
    run = A.runs(env.conn)[0]
    d = env.home / P.HIDDEN_ROOT / run["hidden_ref"]
    f = d / "test_gizli_sayac.py"
    assert f.exists() and not (f.stat().st_mode & stat.S_IWUSR)           # salt-okunur
    assert P.hidden_set(env.home, run["hidden_ref"], run["hidden_sha256"])  # özet görev kaydıyla tutar
    assert GIZLI not in json.dumps(y, ensure_ascii=False)                 # yama görevinin planında/girdisinde gizli test YOK
    assert y["plan"] == P.task_plan(3, provider_id=None) and y["patch"]["initiator"] == "rhythm:RTM-OTO-MUHENDISLIK"
    assert y["patch"]["problem"].startswith("kernel.sayac.iki()")         # sorunu MENTIS'in tanımı verir
    ha = env.conn.execute("SELECT seq FROM audit_log WHERE kind='autoeng.hidden'").fetchone()[0]
    assert ha > 0                                                         # gizli küme yama görevinden ÖNCE kayıtlı
    # yama hattının hükmü (işçi/daemon kayıtları): taban gizli düştü, yamalı geçti → anlamlı; depo değişmedi (uygulanmadı)
    yt = y["task_id"]
    audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.prepare", subject=yt, decision="RECORDED", reason="t", detail={"baseline_hidden_passed": False})
    audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.verify", subject=yt, decision="ALLOW", reason="geçti — öneri yazıldı, uygulanmadı")
    env.conn.commit()
    st[yt] = "COMPLETED"
    assert chain["step"]() == []
    r = A.runs(env.conn)[0]
    assert r["asama"] == "SONUC" and r["sonuc"]["gecti"] and r["sonuc"]["anlamli"]
    assert (chain["repo"] / "kernel/sayac.py").read_text() == "def iki():\n    return 1\n"
    assert subprocess.run(["git", "-C", str(chain["repo"]), "status", "--porcelain"], capture_output=True, text=True).stdout == ""
    item = next(w for w in autonomy.work_items(env.conn) if w["id"] == "OTI-KENDI")
    assert "uygulanmadı" in item["muhendislik"]


def test_provenance_separates_mentis_runs_from_user_or_claude_started_patch_tasks(chain):
    env = chain["env"]
    from apps.cli import yap
    rec = yap.task_record("TASK-YAMA-ELLE1", "elle", P.task_plan(3), ["model_call"])
    rec["goal_id"] = "GOAL-CORE-DEMO"
    rec["inputs"]["patch"] = {"problem": "x", "initiator": "rhythm:RTM-OTO-MUHENDISLIK"}           # sahte köken iddiası
    env.pulse.create_task(rec, agent_id="sample_agent", actor="user:cli")
    env.conn.commit()
    p = A.provenance(env.conn, "TASK-YAMA-ELLE1")
    assert p["baslatan"] == "user:cli" and p["mentis_baslatti"] is False


def test_provenance_recognises_rhythm_started_definition_and_acceptance_stages(chain):
    env, st, out = chain["env"], chain["state"], chain["outputs"]
    t = chain["step"]()[0]["task_id"]
    pt = A.provenance(env.conn, t)
    assert pt["mentis_baslatti"] is True and pt["asama"] == "TANIM" and pt["baslatan"] == "rhythm:RTM-OTO-MUHENDISLIK"
    st[t], out[t] = "COMPLETED", TANIM
    k = chain["step"]()[0]["task_id"]
    pk = A.provenance(env.conn, k)
    assert pk["mentis_baslatti"] is True and pk["asama"] == "KABUL" and pk["kosu"] == pt["kosu"]
    st[k], out[k] = "COMPLETED", KABUL
    ys = chain["step"]()[0]
    # ritmin yaptığı gibi: görev kaydı + inputs.patch (kernel/rhythm.gen_oto_muhendislik)
    from apps.cli import yap
    rec = yap.task_record(ys["task_id"], ys["objective"], ys["plan"], ["model_call"])
    rec["goal_id"], rec["inputs"]["patch"] = "GOAL-CORE-DEMO", ys["patch"]
    env.pulse.create_task(rec, agent_id="sample_agent", actor="rhythm:RTM-OTO-MUHENDISLIK")
    env.conn.commit()
    py = A.provenance(env.conn, ys["task_id"])
    assert py["asama"] == "YAMA" and py["kosu"] == pt["kosu"] and py["mentis_baslatti"] is True


def test_provenance_rejects_stage_task_whose_creator_is_not_the_runs_rhythm(chain):
    env = chain["env"]
    # aşama görevini ritim değil kullanıcı açmış olsun (ilk task.create kaydı başlatanı belirler; denetim kaydı yalnız eklenir)
    specs = A.advance(env.conn, env.clock, env.keys, env.home, chain["repo"], rhythm_id="RTM-OTO-MUHENDISLIK", period="P1",
                      task_state=lambda _t: None, last_output=lambda _t: "")
    t = specs[0]["task_id"]
    audit.append(env.conn, env.clock, actor="user:cli", kind="task.create", subject=t, decision="RECORDED", reason="elle")
    env.conn.commit()
    assert A.runs(env.conn)[0]["tanim_task"] == t
    p = A.provenance(env.conn, t)
    assert p["asama"] == "TANIM" and p["kosu"] is not None and p["mentis_baslatti"] is False


def test_rejected_patch_task_failure_is_recorded_as_verdict_not_infra_failure(chain):
    env, st, out = chain["env"], chain["state"], chain["outputs"]
    t = chain["step"]()[0]["task_id"]
    st[t], out[t] = "COMPLETED", TANIM
    k = chain["step"]()[0]["task_id"]
    st[k], out[k] = "COMPLETED", KABUL
    yt = chain["step"]()[0]["task_id"]
    audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.prepare", subject=yt, decision="RECORDED", reason="t", detail={"baseline_hidden_passed": False})
    audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.verify", subject=yt, decision="DENY",
                 reason="deneme 3 (değerlendirme): geçmedi — gizli: 1 geçti, 3 kaldı · görünür: - · model testleri: 2 passed", detail={"isolation_verified": True})
    env.conn.commit()
    audit.append(env.conn, env.clock, actor="worker:cekirdek-1", kind="task.transition", subject=yt, decision="ALLOW",
                 reason="yama bağımsız kabul testlerinden geçmedi (değerlendirme)")
    env.conn.commit()
    st[yt] = "FAILED"                                     # canlıdaki 19.11 21:08 biçimi: işçi kabul reddini görev hatası olarak kapatır
    assert chain["step"]() == []
    r = A.runs(env.conn)[0]
    assert r["asama"] == "SONUC" and r["sonuc"]["gecti"] is False and r["sonuc"]["anlamli"] is False and r["sonuc"]["red_turu"] == "kabul"
    assert env.conn.execute("SELECT decision FROM audit_log WHERE kind='autoeng.verdict'").fetchone()[0] == "DENY"


def test_crash_after_first_attempt_is_infra_failure_not_verdict(chain):
    env, st, out = chain["env"], chain["state"], chain["outputs"]
    t = chain["step"]()[0]["task_id"]
    st[t], out[t] = "COMPLETED", TANIM
    k = chain["step"]()[0]["task_id"]
    st[k], out[k] = "COMPLETED", KABUL
    yt = chain["step"]()[0]["task_id"]
    audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.verify", subject=yt, decision="DENY", reason="deneme 1: geçmedi")
    audit.append(env.conn, env.clock, actor="worker:cekirdek-1", kind="task.transition", subject=yt, decision="ALLOW", reason="işçi çöktü: model zaman aşımı")
    env.conn.commit()
    st[yt] = "FAILED"
    chain["step"]()
    assert A.runs(env.conn)[0]["asama"] == "BASARISIZ"


def test_patch_task_failure_without_verify_record_stays_infra_failure(chain):
    env, st, out = chain["env"], chain["state"], chain["outputs"]
    t = chain["step"]()[0]["task_id"]
    st[t], out[t] = "COMPLETED", TANIM
    k = chain["step"]()[0]["task_id"]
    st[k], out[k] = "COMPLETED", KABUL
    yt = chain["step"]()[0]["task_id"]
    st[yt] = "FAILED"
    chain["step"]()
    assert A.runs(env.conn)[0]["asama"] == "BASARISIZ"


def test_baseline_passing_hidden_tests_are_not_counted_as_meaningful(chain):
    env, st, out = chain["env"], chain["state"], chain["outputs"]
    t = chain["step"]()[0]["task_id"]
    st[t], out[t] = "COMPLETED", TANIM
    k = chain["step"]()[0]["task_id"]
    st[k], out[k] = "COMPLETED", KABUL
    yt = chain["step"]()[0]["task_id"]
    audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.prepare", subject=yt, decision="RECORDED", reason="t", detail={"baseline_hidden_passed": True})
    audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.verify", subject=yt, decision="ALLOW", reason="geçti")
    env.conn.commit()
    st[yt] = "COMPLETED"
    chain["step"]()
    assert A.runs(env.conn)[0]["sonuc"]["anlamli"] is False


@pytest.mark.parametrize("bad", [
    [{"ad": "test_gizli_a.py", "icerik": "import socket\n\ndef test_a():\n    assert socket\n"}],
    [{"ad": "test_var.py", "icerik": "def test_a():\n    assert 1\n" * 2}],
    [{"ad": "test_gizli_b.py", "icerik": "def yardim():\n    return 1\n\nx = yardim()\n"}],
    [{"ad": "test_gizli_c.py", "icerik": "def test_c(:\n    pass\n"}],
])
def test_hidden_tests_are_checked_by_code(bad, tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_var.py").write_text("")
    files, why = A.check_tests(bad, tmp_path)
    assert files == {} and why


def test_failed_stage_task_ends_run_without_new_tasks(chain):
    t = chain["step"]()[0]["task_id"]
    chain["state"][t] = "FAILED"
    assert chain["step"]() == []
    assert A.runs(chain["env"].conn)[0]["asama"] == "BASARISIZ"


def test_prepared_rhythm_record_is_valid_unregistered_and_hash_pinned():
    import hashlib
    from pathlib import Path

    from kernel import contracts as C
    from kernel import rhythm
    root = Path(__file__).resolve().parents[1]
    f = root / "ops/ritim/RTM-OTO-MUHENDISLIK.yaml"
    rec = C.load_yaml(f)
    rhythm.validate(rec)
    assert rec["generator"] == "oto_muhendislik" and rec["domain"] == "CORE" and rec["max_cost_rappen_per_run"] <= 60
    assert hashlib.sha256(f.read_bytes()).hexdigest() == (root / "ops/ritim/RTM-OTO-MUHENDISLIK.yaml.sha256").read_text().strip()


@pytest.mark.parametrize("reason,detail,expected", [
    # MBS-013 inceleme #3: yalıtım doğrulanamadı → kod hiç çalışmadı: altyapı arızası, hüküm değil
    ("deneme 3 (değerlendirme): geçmedi — yalıtım doğrulanamadı: kod çalıştırılmadı", {"isolation_verified": False}, ("BASARISIZ", None)),
    # gizli testler zaman aşımı/toplama hatası: sonuç yok → altyapı arızası
    ("deneme 3 (değerlendirme): geçmedi — gizli: sonuç yok (zaman aşımı ya da toplama hatası) · görünür: -", {"isolation_verified": True}, ("BASARISIZ", None)),
    # son yanıt sınanabilir yama değil: reddedilmiş yama (hükümden ayrı tür)
    ("deneme 3 (biçim): geçmedi — yanıt biçimi geçersiz: diff yok", {}, ("SONUC", "gecersiz")),
    ("deneme 3 (kapsam): geçmedi — izinsiz dosya: kernel/guardian/policy.py", {}, ("SONUC", "gecersiz")),
])
def test_verdict_crash_and_invalid_patch_are_separate_states(chain, reason, detail, expected):
    env, st, out = chain["env"], chain["state"], chain["outputs"]
    t = chain["step"]()[0]["task_id"]
    st[t], out[t] = "COMPLETED", TANIM
    k = chain["step"]()[0]["task_id"]
    st[k], out[k] = "COMPLETED", KABUL
    yt = chain["step"]()[0]["task_id"]
    audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.verify", subject=yt, decision="DENY", reason=reason, detail=detail)
    audit.append(env.conn, env.clock, actor="worker:cekirdek-1", kind="task.transition", subject=yt, decision="ALLOW",
                 reason="yama bağımsız kabul testlerinden geçmedi (x)")
    env.conn.commit()
    st[yt] = "FAILED"
    chain["step"]()
    r = A.runs(env.conn)[0]
    assert (r["asama"], (r.get("sonuc") or {}).get("red_turu")) == expected


def test_stage_task_opened_outside_the_rhythm_cannot_advance_the_run(chain):
    """MBS-013 inceleme #4: aynı kimlikle ritim dışında (önceden, elle) açılmış aşama görevinin çıktısı koşuyu ilerletemez ve MENTIS sonucu sayılmaz."""
    env, st, out = chain["env"], chain["state"], chain["outputs"]
    specs = A.advance(env.conn, env.clock, env.keys, env.home, chain["repo"], rhythm_id="RTM-OTO-MUHENDISLIK", period="P1",
                      task_state=lambda t: st.get(t), last_output=lambda t: out.get(t, ""))
    t = specs[0]["task_id"]
    audit.append(env.conn, env.clock, actor="user:cli", kind="task.create", subject=t, decision="RECORDED", reason="elle, ritimden önce")
    env.conn.commit()
    st[t], out[t] = "COMPLETED", TANIM
    assert chain["step"]() == []
    r = A.runs(env.conn)[0]
    assert r["asama"] == "BASARISIZ" and "ritmi dışında" in r["neden"]
    assert A.summary(env.conn)["sonuc"] == 0


@pytest.mark.parametrize("hidden_summary,expected", [("1 failed, 3 passed in 0.5s", ("SONUC", "kabul")), ("zaman aşımı (120 s)", ("BASARISIZ", None))])
def test_verdict_reads_the_exact_reason_the_real_verify_path_writes(chain, hidden_summary, expected):
    """Biçim kayması koruması: neden metni el yazısı değil, gerçek yolun kullandığı işlevlerle (patchwork.verify_reason/evaluation_summary) üretilir."""
    from domains.evolution import patchwork as P
    env, st, out = chain["env"], chain["state"], chain["outputs"]
    t = chain["step"]()[0]["task_id"]
    st[t], out[t] = "COMPLETED", TANIM
    k = chain["step"]()[0]["task_id"]
    st[k], out[k] = "COMPLETED", KABUL
    yt = chain["step"]()[0]["task_id"]
    parts = {"hidden": {"ran": True, "passed": False, "summary": hidden_summary, "beklenen": 4}, "visible": {"ran": False}, "model_tests": {"ran": True, "summary": "2 passed"}}
    res = {"passed": False, "isolation_verified": True, "stage": "değerlendirme", **parts, "summary": P.evaluation_summary(parts)}
    audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.verify", subject=yt, decision="DENY", reason=P.verify_reason(3, res),
                 detail={"isolation_verified": True})
    audit.append(env.conn, env.clock, actor="worker:cekirdek-1", kind="task.transition", subject=yt, decision="ALLOW",
                 reason=f"{A.REJECT_REASON} ({res['stage']})")
    env.conn.commit()
    st[yt] = "FAILED"
    chain["step"]()
    r = A.runs(env.conn)[0]
    assert (r["asama"], (r.get("sonuc") or {}).get("red_turu")) == expected


@pytest.mark.parametrize("hidden_summary,expected", [("1 error in 0.2s", ("SONUC", "kabul")), ("4711 passed in 0.1s", ("SONUC", "kabul")),
                                                     ("", ("BASARISIZ", None))])
def test_hidden_suite_that_ran_and_failed_is_a_verdict_even_when_numbers_are_withheld(chain, hidden_summary, expected):
    """B1 düzeltmesinin yan etkisi kapatıldı: sayı modelden saklanır (beklenen sayıya uymadı) ama gizli takım koştu ve geçmedi → hüküm.
    Örn. yama gizli testin içe aktarmasını bozdu ('1 error'). Boş çıktı (öldürülen süreç) hüküm değil, altyapı arızası."""
    from domains.evolution import patchwork as P
    env, st, out = chain["env"], chain["state"], chain["outputs"]
    t = chain["step"]()[0]["task_id"]
    st[t], out[t] = "COMPLETED", TANIM
    k = chain["step"]()[0]["task_id"]
    st[k], out[k] = "COMPLETED", KABUL
    yt = chain["step"]()[0]["task_id"]
    parts = {"hidden": {"ran": True, "passed": False, "summary": hidden_summary, "beklenen": 4}, "visible": {"ran": False}, "model_tests": {"ran": True, "summary": "2 passed"}}
    res = {"passed": False, "isolation_verified": True, "stage": "değerlendirme", **parts, "summary": P.evaluation_summary(parts)}
    assert "4711" not in res["summary"]
    audit.append(env.conn, env.clock, actor="agent:sample_agent", kind="patch.verify", subject=yt, decision="DENY", reason=P.verify_reason(3, res),
                 detail={"isolation_verified": True})
    audit.append(env.conn, env.clock, actor="worker:cekirdek-1", kind="task.transition", subject=yt, decision="ALLOW", reason=f"{A.REJECT_REASON} ({res['stage']})")
    env.conn.commit()
    st[yt] = "FAILED"
    chain["step"]()
    r = A.runs(env.conn)[0]
    assert (r["asama"], (r.get("sonuc") or {}).get("red_turu")) == expected


def _hres(summary, beklenen, tail=""):
    return {"isolation_verified": True, "hidden": {"ran": True, "passed": False, "summary": summary, "beklenen": beklenen, "tail": tail}}


@pytest.mark.parametrize("summary,tail,expect", [
    ("3 errors in 0.4s", "E   FileNotFoundError: kontrol veritabanı yok", "kurulum/içe aktarma hatası (FileNotFoundError)"),   # canlı run 2 biçimi
    ("3 passed in 0.4s", "", "zaten geçiyor"),
    ("zaman aşımı (300 s)", "", "sonuç vermedi"),
    ("2 failed, 1 passed in 0.4s", "", None),                                                                            # geçerli: assert ile düşüyor
])
def test_precheck_rejects_hidden_tests_that_error_already_pass_or_give_no_result(monkeypatch, tmp_path, summary, tail, expect):
    from domains.evolution import patchwork as P
    files = {"test_gizli_x.py": "def test_a():\n    assert 1\n\ndef test_b():\n    assert 1\n\ndef test_c():\n    assert 1\n"}
    monkeypatch.setattr(P, "evaluate", lambda home, snap, f, hidden, visible, **kw: _hres(summary, 3, tail))
    why = A.precheck_hidden(tmp_path, tmp_path, files)
    assert (why is None) if expect is None else (expect in why)
    if why:
        assert "kontrol veritabanı yok" not in why                                    # test içeriği değil yalnız hata türü


def test_precheck_rejects_uncountable_tests_without_running_them(monkeypatch, tmp_path):
    from domains.evolution import patchwork as P
    monkeypatch.setattr(P, "evaluate", lambda *a, **k: (_ for _ in ()).throw(AssertionError("koşturulmamalı")))
    files = {"test_gizli_x.py": "import pytest\nV = [1, 2]\n\n@pytest.mark.parametrize('x', V)\ndef test_a(x):\n    assert x\n"}
    assert "sayılamıyor" in A.precheck_hidden(tmp_path, tmp_path, files)


def test_precheck_failure_stops_the_run_before_any_patch_task(chain, monkeypatch):
    env, st, out = chain["env"], chain["state"], chain["outputs"]
    monkeypatch.setattr(A, "precheck_hidden", lambda home, snap, files: "bugünkü kodda 3 kurulum/içe aktarma hatası (FileNotFoundError)")
    t = chain["step"]()[0]["task_id"]
    st[t], out[t] = "COMPLETED", TANIM
    k = chain["step"]()[0]["task_id"]
    st[k], out[k] = "COMPLETED", KABUL
    assert chain["step"]() == []                                                      # YAMA görevi açılmaz (Codex çağrısı boşa gitmez)
    r = A.runs(env.conn)[0]
    assert r["asama"] == "BASARISIZ" and r.get("kabul_gecersiz") is True and "FileNotFoundError" in r["neden"]


def test_kabul_data_block_lists_repo_fixtures(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "conftest.py").write_text('import pytest\n\n@pytest.fixture\ndef env(tmp_path, clock):\n    """Tam ortam."""\n    return 1\n\ndef yardimci():\n    pass\n')
    lines = A.fixture_lines(tmp_path)
    assert "- env(tmp_path, clock): Tam ortam." in lines and "yardimci" not in lines
