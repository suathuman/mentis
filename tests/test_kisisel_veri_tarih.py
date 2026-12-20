"""MBS-009: tarih içeren bağlantı/metin kişisel veri sayılmaz; gerçek kişisel veri (telefon, e-posta, IBAN) aynen yakalanır."""
import pytest

from domains.core import autonomy
from domains.ventures import research
from kernel.gateways import fetch

DATES = ["https://edana.ch/en/2023/03/14/digital-marketing-agency-pricing/", "rapor 2026-11-18 tarihli", "https://x.ch/blog/2024/05/", "Stand: 2025.01.31"]
PERSONAL = ["+41 79 123 45 67", "079 123 45 67", "https://x.ch/?tel=0791234567", "ali.veli@example.ch", "IBAN CH93 0076 2011 6238 5295 7",
            "Tel. 044 668 18 00", "https://x.ch/2023/03/14/0791234567", "+49 (30) 1234-5678"]


@pytest.mark.parametrize("t", DATES)
def test_dates_are_not_personal(t):
    assert not research.personal(t) and not fetch.PERSONAL.search(fetch.DATE_TOKEN.sub(" ", t))


@pytest.mark.parametrize("t", PERSONAL)
def test_real_personal_data_is_still_caught(t):
    assert research.personal(t) and fetch.PERSONAL.search(fetch.DATE_TOKEN.sub(" ", t))


def test_invalid_month_or_day_is_not_masked():
    assert research.personal("2023/13/45 6789 12")                      # geçersiz tarih: maskelenmez, rakam dizisi yakalanır


def test_verification_prompt_with_dated_url_passes_egress(env):
    assert autonomy.guardian_egress(env.conn, autonomy.VERIFY_PROMPT.format(rows='{"id": "IDD-A", "kaynak": "https://edana.ch/en/2023/03/14/x"}')) is None
    assert autonomy.guardian_egress(env.conn, "aranacak: ali.veli@example.ch") is not None


def test_strict_purpose_permission_covers_only_patch_propose_and_cannot_be_a_fallback():
    """O-2 (MBS-009): PERM-CORE-MODEL-CODEX-YAMA yalnız patch_propose amacıyla gelen çağrıyı kapsar; CORE'un başka işi Codex'e yedek olarak düşemez."""
    from pathlib import Path

    from kernel import contracts as C
    from kernel.clock import parse_iso
    from kernel.guardian import pdp
    perm = C.load_yaml(Path(__file__).resolve().parents[1] / "ops/izin/PERM-CORE-MODEL-CODEX-YAMA.yaml")
    if perm is None:
        pytest.skip("O-2 dosyası bu makinede yok")
    C.validate("permission", perm)
    man = {"provider": "openai_codex_cli", "permission_action": "model_call", "external": True, "target_types": ["model"]}
    task = {"owner_domain": "CORE", "goal_id": "GOAL-CORE"}
    now = parse_iso("2026-11-25T00:00:00Z")
    m = lambda purpose, cls="INTERNAL": pdp._mismatch(perm, manifest=man, task=task, agent_id="sample_agent", data_class=cls, now_ms=now,  # noqa: E731
                                                     operation={"external_account_ref": "chatgpt_codex_local", "target_ref": "model:codex-default", "purpose": purpose})
    assert m("patch_propose") is None
    assert "amaç" in m("core") and "amaç" in m(None)
    assert m("patch_propose", cls="CONFIDENTIAL")
    from domains.evolution import patchwork
    assert patchwork.task_plan()[0]["purpose"] == "patch_propose"


def test_learning_ab_arm_is_stable_and_only_b_gets_the_stop_criterion():
    arms = {research.ab_arm(f"TASK-OGRENME-S-{i:08X}") for i in range(40)}
    assert arms == {"A", "B"} and research.ab_arm("TASK-X") == research.ab_arm("TASK-X")
    a, b = research.learning_plan("soru metni yeterince uzun olsun", arm="A")[-1], research.learning_plan("soru metni yeterince uzun olsun", arm="B")[-1]
    assert research.AB_B not in a["instruction"] and research.AB_B in b["instruction"] and a["key"] == "ogrenme-abA" and b["key"] == "ogrenme-abB"
    assert "En az dört sayfayı" in b["instruction"]                                   # kalite şartları B'de de aynen
