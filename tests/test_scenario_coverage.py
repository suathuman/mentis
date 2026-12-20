"""Faz 1 ve Faz 2 senaryolarının her biri tests/ altında aynı kimlikle kodlanmış olmalı."""
import re

import pytest

from tests.conftest import ROOT


@pytest.mark.parametrize("doc,minimum", [("faz-1-senaryolari.md", 78), ("faz-2-senaryolari.md", 81)])
def test_every_scenario_has_a_test_with_its_id(doc, minimum):
    ids = re.findall(r"(?m)^\| (G\d\d-S\d+) \|", (ROOT / "docs" / doc).read_text())
    assert len(ids) == len(set(ids)) >= minimum
    code = "\n".join(p.read_text() for p in (ROOT / "tests").glob("test_*.py"))
    names = set(re.findall(r"def (test_\w+)", code))
    missing = [i for i in ids if not any(n.startswith(f"test_{i.replace('-', '_')}_") for n in names)]
    assert not missing, f"testi olmayan senaryolar: {missing}"
