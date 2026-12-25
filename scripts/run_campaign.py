"""Run the same pytest scenarios as the backend suite and publish local evidence."""
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / ".campaign-results/hollow-keep.json"
CASES = {
    "test_campaign_check_damage_turn_recovery_and_rest": "Journey",
    "test_training": "1b",
    "test_merchant": "2",
    "test_escape_at_the_gate": "5a",
    "test_sentries": "5",
    "test_fallen_companion": "6",
    "test_camp": "7",
    "test_fatal_outcome": "6b",
}


def git(*args):
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return result.stdout.strip() if not result.returncode else None


class Evidence:
    def __init__(self):
        self.cases = {}

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(self, item, call):
        result = (yield).get_result()
        if item.name not in CASES:
            return
        case = self.cases.setdefault(CASES[item.name], {"test": item.nodeid, "status": "Incomplete"})
        case.update(item.funcargs.get("trace", {}))
        if result.failed or result.skipped:
            case.update(status=result.outcome, error=result.when + "\n" + result.longreprtext[-2000:])
        elif result.when == "call":
            case["status"] = result.outcome


def publish(data):
    REPORT.parent.mkdir(exist_ok=True)
    temp = REPORT.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n")
    temp.replace(REPORT)


if __name__ == "__main__":
    evidence = Evidence()
    data = dict(commit=git("rev-parse", "HEAD"), dirty=bool(git("status", "--porcelain")),
                started=datetime.now(timezone.utc).isoformat(), status="Incomplete", cases=evidence.cases)
    publish(data)
    code = pytest.main(["-q", *(f"tests/test_core_mechanics.py::{name}" for name in CASES)], plugins=[evidence])
    passed = {key for key, case in evidence.cases.items() if case["status"] == "passed"}
    ok = not code and passed == set(CASES.values())
    data.update(status="Passed" if ok else "Failed", finished=datetime.now(timezone.utc).isoformat())
    publish(data)
    raise SystemExit(code or int(not ok))
