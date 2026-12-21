import json

import pytest

from scripts.dashboard import DATA, normalize, rows, validate


def test_inventory_and_evidence():
    ledger = rows()
    index = json.loads((DATA / "feat-index.json").read_text())
    assert len(index) == len({normalize(name) for name in index}) == 222
    assert {row.get("url") for row in ledger if row["group"] in {"Feats", "Styles"} and row.get("url")} == set(index.values())
    assert len([row for row in ledger if row["group"] == "Classes"]) == 12
    assert any(row.get("requirements") for row in ledger)


@pytest.mark.parametrize("extra", [{}, {"test": "tests/test_dashboard.py::test_missing"}])
def test_incomplete_evidence_blocks_audit(extra):
    with pytest.raises(ValueError):
        validate(dict(reference="Example", audited=True, reviewer="Example", date="2026-12-20",
                      requirements=[dict(rule="Check range", mode="manual", **extra)]))


def test_phase_and_source_are_independent():
    ledger = rows()
    assert all(row["phase"] and row["scope"] for row in ledger)
    durable = next(row for row in ledger if row["name"] == "Durable")
    assert durable["phase"] == "4 · Feats" and durable["scope"] == "Core"
    assert any(r["scope"] == "Legacy" and r["phase"] == durable["phase"] for r in ledger)
    assert all(r["scope"] == "Unverified" for r in ledger if r["source"] == "Wikidot link")


def test_roadmap_includes_phases_without_catalog_entries():
    from scripts.dashboard import dashboard_page, roadmap

    phases = roadmap()
    assert [p["number"] for p in phases] == list(range(16))
    assert all(p["tasks"] and p["goal"] for p in phases)
    assert all(int(row["phase"].split()[0]) in range(len(phases)) for row in rows())
    assert b"__DATA__" not in dashboard_page()


def test_core_ledger_distinguishes_enum_entries_from_behavior_reviews():
    from collections import Counter

    core = [row for row in rows() if row["phase"].startswith("2 · ")]
    assert Counter(r["group"] for r in core) == {
        "Abilities": 6, "Skills": 18, "Damage types": 13, "Conditions": 15, "Core rules": 6,
    }
    assert all(row["status"] != "Unmatched" for row in core)
    assert all(r.get("requirements") for r in core if r["group"] == "Core rules")


def test_campaign_report_missing_broken_and_failed(tmp_path, monkeypatch):
    from scripts import dashboard
    import json

    path = tmp_path / "report.json"
    monkeypatch.setattr(dashboard, "REPORT", path)
    assert dashboard.campaign_report() is None
    path.write_text("{")
    assert dashboard.campaign_report() is None
    report = {"status": "Failed", "cases": {"5": {"status": "failed", "error": "</script>boom"}}}
    path.write_text(json.dumps(report))
    assert dashboard.campaign_report() == report
    page = dashboard.dashboard_page()
    assert b"campaigns" in page and b"Failed" in page
    assert b"</script>boom" not in page


def test_core_feat_inventory_has_selection_evidence_and_separate_effect_status():
    records = [row for row in rows() if row["group"] in ("Feats", "Styles") and row["scope"] == "Core"]
    assert len(records) == 75
    assert all(row["requirements"][0].get("test") for row in records)
    assert all(row["status"] == "In review" for row in records if not row["audited"])
