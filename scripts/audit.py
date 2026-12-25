"""Check declared completion, optionally requiring a specific phase to be ready."""
import argparse

import pytest

from scripts.dashboard import roadmap, rows


class Evidence:
    def __init__(self):
        self.passed = set()
        self.rejected = set()

    def pytest_runtest_logreport(self, report):
        name = report.nodeid.split("[", 1)[0]
        if not report.passed or hasattr(report, "wasxfail"):
            self.rejected.add(name)
        elif report.when == "call":
            self.passed.add(name)


def verify(nodes):
    if not nodes:
        return
    evidence = Evidence()
    code = pytest.main(["-q", *sorted(nodes)], plugins=[evidence])
    missing = nodes - evidence.passed
    if code or missing or evidence.rejected:
        raise SystemExit(f"Evidence failed or skipped {sorted(missing | evidence.rejected)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", type=int)
    args = parser.parse_args()
    ledger = rows()
    phases = roadmap(ledger)
    if args.phase is not None and not 0 < args.phase < len(phases):
        parser.error("Choose a gameplay phase in the roadmap")
    for phase in phases[1:]:
        problems = phase["audit"]["problems"]
        if args.phase == phase["number"] and problems:
            raise SystemExit(" ".join(problems))
    verify({item["test"] for row in ledger if row.get("audited") for item in row["requirements"]})
    print("Declared completion and audited evidence verified.")


if __name__ == "__main__":
    main()
