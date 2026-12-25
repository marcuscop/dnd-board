"""Build a read-only local snapshot of the rules registries and review evidence."""
import ast
from datetime import date
from hashlib import sha256
import json
import re
from functools import cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from dnd_board.character_sheet import AbilityType, ConditionType, DamageType, SkillType
from dnd_board.rules.backgrounds import BACKGROUND_DEFINITIONS
from dnd_board.rules.equipment import EQUIPMENT_DEFINITIONS
from dnd_board.rules.feats import GENERAL_FEATS, FIGHTING_STYLE_FEATS, fighting_style_source
from dnd_board.rules.sources import RuleSource, is_legacy_source, rule_source_label
from dnd_board.rules.species import SPECIES_DEFINITIONS
from dnd_board.rules.spells import spell_catalog, spell_metadata

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "coverage"


def normalize(name):
    return re.sub("[^a-z0-9]", "", name.lower())


@cache
def test_functions(path, revision):
    tree = ast.parse((ROOT / path).read_text())
    return {f.name for f in tree.body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}


OUTCOMES = {"Complete", "Partial", "Missing", "Manual", "Blocked", "Unverified"}


def fingerprint(review):
    # Pin the reviewed text and evidence, including the files the reviewer inspected.
    files = set(review["files"]) | {i["test"].split("::")[0] for i in review["requirements"]}
    payload = [review["reference"], review["requirements"], {
        name: sha256((ROOT / name).read_bytes()).hexdigest() for name in sorted(files)
    }]
    return sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


class StaleReview(ValueError):
    """The signed evidence no longer matches the working tree."""


def validate(review):
    requirements = review["requirements"]
    if not requirements or not review["reference"] or type(review["audited"]) is not bool:
        raise ValueError("Review needs a reference, audit flag and requirements")
    if review["audited"] and not (review.get("reviewer") and review.get("date")):
        raise ValueError("Record the reviewer and date before sign-off")
    for item in requirements:
        if not item["rule"] or item["mode"] not in {"manual", "automated", "assisted", "unsupported"}:
            raise ValueError(item)
        status = item.setdefault("status", "Unverified")
        if status not in OUTCOMES:
            raise ValueError(status)
        if "test" in item:
            path, name = item["test"].split("::")
            if not path.startswith("tests/") or ".." in Path(path).parts or not name.startswith("test_"):
                raise ValueError(item["test"])
            if name not in test_functions(path, (ROOT / path).stat().st_mtime_ns):
                raise ValueError(item["test"])
        if status == "Manual" and (item["mode"] != "manual" or not item.get("notes")):
            raise ValueError("Manual decisions need a rationale and a tested control")
        if status == "Complete" and item["mode"] == "manual":
            raise ValueError("Classify DM decisions as Manual")
        if status in ("Complete", "Manual"):
            if "test" not in item or item["mode"] == "unsupported":
                raise ValueError("Resolved requirements need test evidence")
        elif review["audited"]:
            raise ValueError("Outstanding requirements block audit")
    if review["audited"]:
        date.fromisoformat(review["date"])
        if not review.get("files") or review.get("digest") != fingerprint(review):
            raise StaleReview(f"Missing or stale review for {review['reference']}")


def audit_phase(number, ledger, scope):
    records = [row for row in ledger if int(row["phase"].split()[0]) == number
               and row["scope"] not in {"Legacy", "Supplemental"}
               and not row["id"].startswith("Index.")]
    problems = []
    expected = scope.get("expected", [])
    if scope.get("pending") or not all(scope.get(k) for k in ("source", "expected", "reviewer", "date")):
        problems.append(scope.get("pending") or "Source inventory awaits independent review.")
    else:
        date.fromisoformat(scope["date"])
    if expected:
        actual = {r["id"] for r in records}
        if len(set(expected)) != len(expected) or set(expected) != actual:
            problems.append("Source inventory and ledger IDs differ or contain duplicates.")
    audited = sum(r.get("audited", False) and r["status"] == "Audited" for r in records)
    if audited != len(records) or not records:
        problems.append(f"{audited} of {len(records)} tracked records audited.")
    counts = {}
    for row in records:
        for req in row.get("requirements") or [{}]:
            label = req.get("status", "Unverified")
            counts[label] = counts.get(label, 0) + 1
    return dict(problems=problems, counts=counts, source=scope.get("source", ""))


def roadmap(ledger=None, *, preview=False):
    if ledger is None:
        ledger = rows()
    scopes = json.loads((DATA / "scope.json").read_text())
    phases = []
    for line in (ROOT / "docs/ROADMAP.md").read_text().splitlines():
        if not re.match(r"^\| \d+ \|", line):
            continue
        number, name, status, previous, tasks, goal = line.strip("| ").split(" | ")
        parents = [] if previous == "-" else [int(n) for n in previous.split(", ")]
        if int(number) != len(phases) or any(n not in range(len(phases)) for n in parents):
            raise ValueError(f"Invalid phase sequence or dependency at {number}")
        if status not in {"Complete", "In progress", "Planned"}:
            raise ValueError(status)
        audit = audit_phase(int(number), ledger, scopes.get(number, {})) if number != "0" else {}
        if any(phases[n]["status"] != "Complete" for n in parents):
            audit["problems"].append("Earlier dependencies remain open.")
        if preview and status == "Complete" and any(
            row.get("stale") and row["phase"].split()[0] == number for row in ledger
        ):
            status = "In progress"
        if status == "Complete" and audit.get("problems"):
            raise ValueError(f"Phase {number} cannot close. " + " ".join(audit["problems"]))
        phases.append(dict(audit=audit, number=int(number), name=name, status=status, parents=parents,
                           tasks=tasks.split(" / "), goal=goal))
    return phases


def feat_reviews():
    general = json.loads((DATA / "general-feats.json").read_text())
    categories = json.loads((DATA / "feat-categories.json").read_text())
    for category, keys in {"General": general, **categories}.items():
        group = "Styles" if category == "Fighting Style" else "Feats"
        for key in keys:
            rules = []
            if category == "General":
                entry = general[key]
                gates = ["Level 4+"]
                if "minimum13" in entry:
                    gates.append(" or ".join(a.title() for a in entry["minimum13"]) + " 13+")
                if "requires" in entry:
                    gates.append({"SPELLCASTING": "Spellcasting or Pact Magic", "SHIELD": "Shield training"}.get(
                        entry["requires"], entry["requires"].title() + " armor training"))
                options = ", ".join(a.title() for a in entry["increase"])
                points = 2 if key == "ABILITY_SCORE_IMPROVEMENT" else 1
                text = " · ".join(gates) + f" · +{points} across eligible scores ({options}), maximum 20"
                test = "test_general_feat_selection"
                if "minimum13" in entry:
                    rules.append(dict(rule="Check each qualifying ability at 12 and 13", mode="automated",
                                      test="tests/test_general_feats.py::test_any_qualifying_ability_satisfies_threshold"))
            else:
                text = "Check category and publication against the core list"
                if category == "Epic Boon":
                    text += " · Level 19+, eligible +1 choice, maximum 30"
                test = "test_other_core_categories"
            rules.insert(0, dict(rule=text, mode="automated", test="tests/test_general_feats.py::" + test))
            yield f"{group}.{key}", dict(reference=f"2024 Player’s Handbook · Chapter 5 · {category}",
                                        audited=False, requirements=rules)


def rows(*, preview=False):
    def checked(review):
        try:
            validate(review)
        except StaleReview:
            if not preview:
                raise
            return {**review, "audited": False, "stale": True}
        return review

    manifest = json.loads((DATA / "manifest.json").read_text())
    index = json.loads((DATA / "feat-index.json").read_text())
    links = {normalize(name): (name, url) for name, url in index.items()}
    phases = {}
    for phase, groups in manifest["phases"].items():
        for group in groups:
            if group in phases:
                raise ValueError(f"Multiple primary phases for {group}")
            phases[group] = phase
    result = {}
    for group, catalog in [
        ("Feats", GENERAL_FEATS), ("Styles", FIGHTING_STYLE_FEATS), ("Spells", spell_catalog()),
        ("Equipment", EQUIPMENT_DEFINITIONS), ("Species", SPECIES_DEFINITIONS),
        ("Backgrounds", BACKGROUND_DEFINITIONS),
    ]:
        for key, entry in catalog.items():
            label = key.value if isinstance(key.value, str) else key.name.replace("_", " ").title()
            url = ""
            source = "Local catalog"
            scope = "Unverified"
            if group == "Spells":
                metadata = spell_metadata(key)
                if metadata and metadata.url.startswith(("https://dnd2024.wikidot.com/", "http://dnd2024.wikidot.com/")):
                    url = metadata.url.replace("http://", "https://", 1)
                    source = "Wikidot link"
            if group in ("Feats", "Styles"):
                label, url = links.pop(normalize(label), (label, ""))
                book = entry.source if group == "Feats" else fighting_style_source(key)
                source = rule_source_label(book)
                if is_legacy_source(book):
                    scope = "Legacy"
                elif book in (RuleSource.PLAYERS_HANDBOOK_2024, RuleSource.SYSTEM_REFERENCE_DOCUMENT):
                    scope = "Core"
                else:
                    scope = "Supplemental"
            result[f"{group}.{key.name}"] = dict(group=group, name=label, source=source, url=url, scope=scope, status="Listed")
    for key, (name, url) in links.items():
        result[f"Index.{key}"] = dict(group="Feats", name=name, source="Index only", url=url, status="Unmatched")
    for name in manifest["classes"]:
        exists = (ROOT / "dnd_board/rules/classes" / name.lower() / "base.py").is_file()
        result[f"Classes.{name.upper()}"] = dict(group="Classes", name=name, source="2024 core",
                                               status="Listed" if exists else "Unmatched")
    core = json.loads((DATA / "core.json").read_text())
    enums = {"Abilities": AbilityType, "Skills": SkillType, "Damage types": DamageType, "Conditions": ConditionType}
    for group, names in core["expected"].items():
        for name in names:
            identifier = name.upper().replace(" ", "_")
            status = "Listed" if identifier in enums[group].__members__ else "Unmatched"
            result[f"{group}.{identifier}"] = dict(group=group, name=name, scope="Core", status=status,
                                                    source="SRD 5.2.1", url="https://www.dndbeyond.com/srd")
    campaign = json.loads((DATA / "phase1.json").read_text())
    for name, review in campaign.items():
        review = checked(review)
        result[f"Campaign.{name}"] = dict(group="Campaign", name=name.replace("_", " ").title(),
                                         source="Design decisions", scope="Core",
                                         status="Audited" if review["audited"] else "In review", **review)
    core["batches"]["D20 tests and proficiency"] = json.loads((DATA / "d20.json").read_text())
    for name, review in core["batches"].items():
        review = checked(review)
        result[f"Core rules.{name}"] = dict(group="Core rules", name=name, source="SRD 5.2.1", scope="Core",
                                            status="Audited" if review["audited"] else "In review",
                                            url="https://www.dndbeyond.com/srd", **review)
    for key, row in result.items():
        row["id"] = key
        row["phase"] = phases[row["group"]]
        row.setdefault("scope", "Core" if row["group"] == "Classes" else "Unverified")
    conditions = json.loads((DATA / "conditions.json").read_text())
    expected = {name.upper().replace(" ", "_") for name in core["expected"]["Conditions"]}
    if set(conditions) != expected or len(expected) != len(core["expected"]["Conditions"]):
        raise ValueError("Condition inventory differs from the pinned SRD list")
    reviews = dict(manifest["reviews"])
    for identifier, review in conditions.items():
        key = f"Conditions.{identifier}"
        if key in reviews:
            raise ValueError(f"Duplicate review for {key}")
        reviews[key] = review
    for key, selection in feat_reviews():
        details = reviews.get(key, {})
        review = {**selection, **details}
        rules = selection["requirements"]
        if "selectionStatuses" in details:
            for rule, status in zip(rules, details["selectionStatuses"], strict=True):
                rule["status"] = status
        effects = details.get("requirements", [])
        if not effects:
            effects = [dict(rule="Identify and verify individual benefits and exceptions", mode="unsupported")]
        review["requirements"] = rules + effects
        if not review["audited"]:
            review["reference"] += " · Individual benefits and exceptions still need review"
        reviews[key] = review
    for key, review in reviews.items():
        review = checked(review)
        if result[key]["status"] == "Unmatched":
            raise ValueError(key)
        if key.startswith("Equipment."):
            result[key].update(source="2024 Free Rules", scope="Core",
                               url="https://www.dndbeyond.com/sources/dnd/br-2024/equipment")
        result[key].update(review, status="Audited" if review["audited"] else "In review")
    return sorted(result.values(), key=lambda row: (row["status"] != "In review", row["name"]))


REPORT = ROOT / ".campaign-results/hollow-keep.json"


def campaign_report():
    try:
        report = json.loads(REPORT.read_text())
        if isinstance(report, dict) and isinstance(report.get("cases"), dict):
            return report
    except (OSError, ValueError):
        pass
    return None


def dashboard_page():
    template = (DATA / "index.html").read_text()
    ledger = rows(preview=True)
    data = json.dumps({"rows": ledger, "phases": roadmap(ledger, preview=True), "campaign": campaign_report()}).replace("<", r"\u003c")
    return template.replace("__DATA__", data).encode()


if __name__ == "__main__":

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/":
                return self.send_error(404)
            page = dashboard_page()
            self.send_response(200)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)

    print("Rules dashboard at http://127.0.0.1:4178/", flush=True)
    ThreadingHTTPServer(("127.0.0.1", 4178), Handler).serve_forever()
