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
    assert all(r.get("requirements") for r in core if r["group"] in {"Core rules", "Conditions"})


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


def test_phase_inventory_must_match_in_both_directions():
    from scripts.dashboard import audit_phase

    scope = dict(expected=["Test.A"], source="Example", reviewer="Reviewer", date="2026-12-20")
    entry = dict(id="Test.A", phase="1 · Test", scope="Core", audited=True, status="Audited")
    assert not audit_phase(1, [entry], scope)["problems"]
    assert audit_phase(1, [entry], {})["problems"]
    assert audit_phase(1, [entry], dict(scope, pending="Review"))["problems"]
    assert audit_phase(1, [dict(entry, audited=False)], scope)["problems"]
    assert audit_phase(1, [entry, dict(entry, id="Test.B")], scope)["problems"]
    assert audit_phase(1, [entry], dict(scope, expected=["Test.A", "Test.B"]))["problems"]


@pytest.mark.parametrize("status", ["Partial", "Missing", "Blocked", "Unverified", "Manual"])
def test_unresolved_or_unexplained_manual_work_cannot_be_audited(status):
    from scripts.dashboard import fingerprint

    item = dict(rule="Example", status=status, mode="manual" if status == "Manual" else "automated",
                test="tests/test_dashboard.py::test_inventory_and_evidence")
    review = dict(reference="Example", audited=True, reviewer="Reviewer", date="2026-12-20",
                  requirements=[item], files=["docs/decisions/001-geography.md"])
    review["digest"] = fingerprint(review)
    with pytest.raises(ValueError):
        validate(review)
    item.update(status="Manual", mode="manual", notes="DM selects targets")
    review["digest"] = fingerprint(review)
    validate(review)
    item.update(rule="Changed rule")
    with pytest.raises(ValueError, match="stale"):
        validate(review)


def test_scenario_cannot_certify_an_unreviewed_phase(tmp_path, monkeypatch):
    from scripts import dashboard

    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/ROADMAP.md").write_text(
        "| 0 | Tools | Complete | - | Build | Ready |\n"
        "| 1 | Campaign | Complete | 0 | Save | Restart |\n"
    )
    monkeypatch.setattr(dashboard, "ROOT", tmp_path)
    monkeypatch.setattr(dashboard, "campaign_report", lambda: {"status": "Passed"})
    with pytest.raises(ValueError, match="Phase 1 cannot close"):
        dashboard.roadmap([])


def test_audit_fails_on_skipped_or_unexecuted_evidence(monkeypatch):
    from scripts import audit
    from types import SimpleNamespace

    def run(args, plugins):
        for suffix, passed in (("[one]", True), ("[two]", False)):
            plugins[0].pytest_runtest_logreport(SimpleNamespace(nodeid="node" + suffix, when="call", passed=passed))
        return 0

    monkeypatch.setattr(audit.pytest, "main", run)
    with pytest.raises(SystemExit, match="node"):
        audit.verify({"node", "missing"})


def test_preview_keeps_changed_reviews_open_without_weakening_audit(monkeypatch):
    from scripts import dashboard

    monkeypatch.setattr(dashboard, "fingerprint", lambda review: "unreviewed edits")
    with pytest.raises(dashboard.StaleReview):
        rows()
    changed = [row for row in rows(preview=True) if row.get("stale")]
    assert changed and all(not row["audited"] and row["status"] == "In review" for row in changed)
    assert b'"stale": true' in dashboard.dashboard_page()
    with pytest.raises(dashboard.StaleReview):
        rows()

    def malformed(review):
        raise ValueError("invalid checklist")

    monkeypatch.setattr(dashboard, "validate", malformed)
    with pytest.raises(ValueError, match="invalid checklist"):
        dashboard.dashboard_page()
