"""Hızlı komut `mentis yap` (docs/17, docs/13): emir → doğrulanmış plan → yürütme. Plan dili yalnızca okuma ve üretme içerir."""
import json
import subprocess
import sys

import pytest

from apps.cli import yap
from kernel import contracts as C
from tests.fake_model import provider_record

OK = {"anlayis": "özet istiyor", "adimlar": [{"tur": "arsiv_ara", "sorgular": ["doucee", "kâr paneli"]}, {"tur": "strateji_demeti"},
                                              {"tur": "uret", "talimat": "Kanıtlara dayanarak kısa bir durum özeti yaz; uydurma."}], "yapilamaz": None}


def _setup(env):
    env.control("goal.register", {"record": C.load_yaml(C.ROOT / "ops/hedefler/GOAL-CORE.yaml")})       # emirler gerçek CORE hedefine bağlanır
    env.control("model_provider.register", {"record": provider_record("core_llm")})
    env.grant("PERM-MODEL", subject={"domain": "CORE", "roles": ["sample_agent"], "goal_ids": [yap.GOAL_ID]},
              resource={"provider": "core_llm", "account_ref": "llm-acct", "resource_types": ["model"], "targets": ["model:*"]}, actions_allowed=["model_call"])


def test_valid_plan_maps_to_read_and_generate_ops_only():
    plan = yap.validate_plan("Plan şöyle:\n" + json.dumps(OK, ensure_ascii=False))
    ops, effects = yap.to_task_plan(plan, "Doucée durumunu özetle")
    assert [o["op"] for o in ops] == ["compute", "knowledge_bundle", "knowledge_bundle", "archive_excerpts", "strategy_bundle", "model"] and effects == ["archive_excerpt", "model_call"]
    assert [(o["topic"], o["query"]) for o in ops[1:3]] == [("ilkeler", "Doucée durumunu özetle"), ("yontemler", "Doucée durumunu özetle")]      # öğrenilenler emre göre seçilip verilir (ADR-096)
    assert ops[5]["items"] == ["$ilke", "$yontem", "$k0", "$k1"] and "Kullanıcının emri: Doucée durumunu özetle" in ops[5]["instruction"]
    assert {o["op"] for o in ops} <= {"compute", "archive_excerpts", "strategy_bundle", "knowledge_bundle", "model"}       # dışa etkili adım üretilemez
    yap.task_record("TASK-YAP-T-ISLEM", "x", ops, effects)                                            # sözleşmeye uygun


@pytest.mark.parametrize("bad", [
    {"anlayis": "x", "adimlar": [{"tur": "action", "tool": "email.send", "payload": {}}], "yapilamaz": None},      # plan dilinde olmayan adım
    {"anlayis": "x", "adimlar": [{"tur": "fetch", "url": "https://evil.example"}, {"tur": "uret", "talimat": "y" * 30}], "yapilamaz": None},
    {"anlayis": "x", "adimlar": [{"tur": "uret", "talimat": "y" * 30, "provider_id": "shadow"}], "yapilamaz": None},  # fazladan alan
    {"anlayis": "x", "adimlar": [{"tur": "arsiv_ara", "sorgular": ["a"] * 13}, {"tur": "uret", "talimat": "y" * 30}], "yapilamaz": None},
    {"anlayis": "x", "adimlar": [{"tur": "strateji_demeti"}], "yapilamaz": None},                                   # üretimle bitmiyor
    {"anlayis": "x", "adimlar": [{"tur": "uret", "talimat": "y" * 30}] * 6, "yapilamaz": None},                     # çok adım
    {"anlayis": "x", "adimlar": [{"tur": "uret", "talimat": "y" * 30}], "yapilamaz": None, "izinler": ["hepsi"]},   # fazladan üst alan
    {"anlayis": "x", "adimlar": [], "yapilamaz": None}])
def test_plans_outside_the_whitelist_are_rejected(bad):
    with pytest.raises(yap.PlanError):
        yap.validate_plan(json.dumps(bad))


def test_refusal_and_garbage():
    r = yap.validate_plan(json.dumps({"anlayis": "mesaj atmak istiyor", "adimlar": [], "yapilamaz": "mesaj göndermek dış eylemdir"}))
    assert r["adimlar"] == [] and "dış eylem" in r["yapilamaz"]
    for junk in ("düz metin", "{bozuk json", "[]"):
        with pytest.raises(yap.PlanError):
            yap.validate_plan(junk)


def test_end_to_end_command_runs_plan_and_writes_document(renv, tmp_path):
    env = renv
    _setup(env)
    script, docs = tmp_path / "script.json", tmp_path / "belgeler"
    script.write_text(json.dumps([json.dumps({"anlayis": "kısa plan istiyor", "adimlar": [{"tur": "uret", "talimat": "Üç maddelik bir haftalık plan yaz; uydurma yapma."}], "yapilamaz": None}),
                                  "## Haftalık plan\n- Pazartesi: KARTAL işi\n- Salı: test\n- Çarşamba: teslim"]))
    penv = {**env.proc_env(), "MENTIS_TEST_MODE": "1", "MENTIS_FAKE_MODELS": "core_llm", "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_NO_UI": "1", "MENTIS_DOCS_DIR": str(docs)}
    env.conn.commit()
    p = subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(env.home), "yap", "Bu", "hafta", "için", "plan", "yap", "--yes", "--provider", "core_llm",
                        "--planner-model", "fake-1"], capture_output=True, text=True, env=penv, timeout=120)
    assert p.returncode == 0, p.stderr[-800:] + p.stdout[-400:]
    assert "Anladığım: kısa plan istiyor" in p.stdout and "KARTAL" in p.stdout
    files = list(docs.glob("*.md"))
    assert len(files) == 1 and "KARTAL" in files[0].read_text() and "> Emir: Bu hafta için plan yap" in files[0].read_text()
    states = dict(env.conn.execute("SELECT task_id, state FROM tasks WHERE task_id LIKE 'TASK-YAP-%'").fetchall())
    assert sorted(states.values()) == ["COMPLETED", "COMPLETED"] and env.conn.execute("SELECT COUNT(*) FROM actions").fetchone()[0] == 0


def test_end_to_end_refuses_external_action_and_malicious_plan(renv, tmp_path):
    env = renv
    _setup(env)
    script = tmp_path / "script.json"
    penv = {**env.proc_env(), "MENTIS_TEST_MODE": "1", "MENTIS_FAKE_MODELS": "core_llm", "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_NO_UI": "1", "MENTIS_DOCS_DIR": str(tmp_path / "b")}
    env.conn.commit()

    def run(*words):
        return subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(env.home), "yap", *words, "--yes", "--provider", "core_llm", "--planner-model", "fake-1"],
                              capture_output=True, text=True, env=penv, timeout=120)
    script.write_text(json.dumps([json.dumps({"anlayis": "müşteriye e-posta atmak istiyor", "adimlar": [], "yapilamaz": "e-posta göndermek dış eylemdir"})]))
    p = run("Müşteriye", "e-posta", "gönder")
    assert p.returncode == 0 and "Bunu yapamam" in p.stdout
    script.write_text(json.dumps([json.dumps({"anlayis": "x", "adimlar": [{"tur": "action", "tool": "fake.send", "target": "contact:alice"}], "yapilamaz": None})]))
    p = run("Bir", "şey", "yap", "lütfen")
    assert p.returncode != 0 and "Plan reddedildi" in p.stderr
    assert env.conn.execute("SELECT COUNT(*) FROM tasks WHERE task_id LIKE '%-ISLEM'").fetchone()[0] == 0     # reddedilen plan yürütülmez
    assert env.conn.execute("SELECT COUNT(*) FROM actions").fetchone()[0] == 0


def test_resume_finishes_an_interrupted_command_without_replanning(renv, tmp_path):
    """Süreç yarıda ölürse (kapanma) görev kaydı durur; `--devam` yeni plan yapmadan aynı görevi bitirir ve belgeyi yazar."""
    env = renv
    _setup(env)
    plan = yap.validate_plan(json.dumps({"anlayis": "x", "adimlar": [{"tur": "uret", "talimat": "Kısa bir durum özeti yaz; uydurma yapma."}], "yapilamaz": None}))
    ops, effects = yap.to_task_plan(plan, "Durumu özetle")
    env.pulse.create_task(yap.task_record("TASK-YAP-KESIK00001-ISLEM", "Emir: Durumu özetle", ops, effects), agent_id="sample_agent", actor="user:cli")
    script, docs = tmp_path / "script.json", tmp_path / "belgeler"
    script.write_text(json.dumps(["## Durum\n- LEYLEK işi sürüyor"]))                       # yalnızca üretim yanıtı: planlayıcı çağrılmaz
    penv = {**env.proc_env(), "MENTIS_TEST_MODE": "1", "MENTIS_FAKE_MODELS": "core_llm", "MENTIS_FAKE_MODEL_SCRIPT": str(script), "MENTIS_NO_UI": "1", "MENTIS_DOCS_DIR": str(docs)}
    env.conn.commit()

    def devam():
        return subprocess.run([sys.executable, "-m", "apps.cli.main", "--home", str(env.home), "yap", "--devam"], capture_output=True, text=True, env=penv, timeout=120)
    p = devam()
    assert p.returncode == 0, p.stderr[-800:] + p.stdout[-400:]
    assert "Sürdürülüyor: «Durumu özetle»" in p.stdout and "LEYLEK" in p.stdout
    files = list(docs.glob("*.md"))
    assert len(files) == 1 and "> Emir: Durumu özetle" in files[0].read_text()
    assert env.conn.execute("SELECT COUNT(*) FROM tasks WHERE task_id LIKE 'TASK-YAP-%'").fetchone()[0] == 1          # yeni görev açılmadı
    assert "Yarıda kalmış emir yok" in devam().stdout and len(list(docs.glob("*.md"))) == 1


def test_ops_tasks_and_permissions_point_to_recorded_goals_in_the_same_domain():
    """Depodaki her gerçek görev şablonu ve izin, ops/hedefler altında (ya da sözleşme örneğinde) kayıtlı, aynı alandaki bir hedefi gösterir.
    Taşınmamış şablon kalmadı; kayıtsız hedef gösteren şablon hatadır."""
    goals = {g["goal_id"]: g["domain"] for g in map(C.load_yaml, [*(C.ROOT / "ops/hedefler").glob("GOAL-*.yaml"), C.CONTRACTS / "examples/goal.yaml"])}
    pending = set()
    for f in sorted((C.ROOT / "ops").rglob("*.yaml")):
        r = C.load_yaml(f)
        if f.name.startswith("task-"):
            if r["goal_id"] not in goals:
                pending.add(f.parent.name)
                continue
            assert goals[r["goal_id"]] == r["owner_domain"], f
        elif f.name.startswith("PERM-"):
            assert all(goals.get(g) == r["subject"]["domain"] for g in r["subject"]["goal_ids"]), f
    assert not pending, pending
