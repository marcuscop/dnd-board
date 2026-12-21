import json

import pytest

from scripts.dashboard import DATA, normalize, rows, validate


def test_inventory_and_evidence():
    ledger = rows()
    index = json.loads((DATA / "feat-index.json").read_text())
    assert len(index) == len({normalize(name) for name in index}) == 222
    assert {row.get("url") for row in ledger if row.get("url")} == set(index.values())
    assert len([row for row in ledger if row["group"] == "Classes"]) == 12
    assert any(row.get("requirements") for row in ledger)


@pytest.mark.parametrize("extra", [{}, {"test": "tests/test_dashboard.py::test_missing"}])
def test_incomplete_evidence_blocks_audit(extra):
    with pytest.raises(ValueError):
        validate(dict(reference="Example", audited=True, reviewer="Example", date="2026-12-20",
                      requirements=[dict(rule="Check range", mode="manual", **extra)]))
