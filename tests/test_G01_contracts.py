"""G01 — Sözleşmeler."""
import json
import shutil
import subprocess
import sys

import pytest

from kernel import contracts as C

EXAMPLES = sorted((C.CONTRACTS / "examples").glob("*.yaml"))
INVALID = sorted((C.CONTRACTS / "fixtures/invalid").glob("*.yaml"))


def test_G01_S1_examples_pass():
    assert {p.stem for p in EXAMPLES} == set(C.contract_names())
    for p in EXAMPLES:
        C.validate(p.stem, C.load_yaml(p))


def test_G01_S2_invalid_fixtures_rejected():
    assert len(INVALID) >= 19
    for p in INVALID:
        name = p.name.split("__")[0]
        with pytest.raises(C.ContractError):
            C.validate(name, C.load_yaml(p))


@pytest.mark.parametrize("p", EXAMPLES, ids=lambda p: p.stem)
def test_G01_S3_roundtrip_identical(p):
    # Faz 1'de kullanılan tek dil Python'dur (ADR-045). YAML → nesne → kanonik JSON → nesne.
    obj = C.load_yaml(p)
    raw = C.canonical_bytes(obj)
    back = json.loads(raw)
    assert back == obj
    assert C.canonical_bytes(back) == raw          # kanonik biçim kararlı
    assert C.payload_hash(back) == C.payload_hash(obj)


def test_G01_S3_rfc8785_vector():
    # RFC 8785 §3.2.3 örneği: anahtar sırası ve sayı biçimi
    obj = {"numbers": [333333333.33333329, 1e30, 4.50, 2e-3, 1e-27], "string": "€$\u000f\nA'B\"\\\\\"/",
           "literals": [None, True, False]}
    exp = (b'{"literals":[null,true,false],"numbers":[333333333.3333333,1e+30,4.5,0.002,1e-27],'
           b'"string":"\xe2\x82\xac$\\u000f\\nA\'B\\"\\\\\\\\\\"/"}')
    assert C.canonical_bytes(obj) == exp


@pytest.mark.parametrize("bad", [99, 0, "1", None, True, 1.0])
def test_G01_S4_unknown_schema_version_is_loud(bad):
    rec = C.load_yaml(C.CONTRACTS / "examples/task.yaml")
    rec["schema_version"] = bad
    with pytest.raises(C.UnknownSchemaVersion):
        C.validate("task", rec)
    with pytest.raises(C.UnknownSchemaVersion):
        C.read_record("task", rec)


def test_G01_S4_missing_schema_version():
    rec = C.load_yaml(C.CONTRACTS / "examples/task.yaml")
    del rec["schema_version"]
    with pytest.raises(C.UnknownSchemaVersion):
        C.read_record("task", rec)


def test_G01_S5_field_added_without_example_fails_check_spec(tmp_path):
    for d in ("contracts", "docs", "tools"):
        shutil.copytree(C.ROOT / d, tmp_path / d)
    for f in C.ROOT.glob("*.md"):
        shutil.copy(f, tmp_path / f.name)
    run = lambda: subprocess.run([sys.executable, "tools/check_spec.py"], cwd=tmp_path, capture_output=True, text=True)  # noqa: E731
    assert run().returncode == 0
    rf = tmp_path / "contracts/required_fields.yaml"
    rf.write_text(rf.read_text().replace("[schema_version, task_id,", "[schema_version, yeni_alan, task_id,"))
    r = run()
    assert r.returncode != 0 and "yeni_alan" in r.stdout + r.stderr
