# Rules coverage

Run `npm run dashboard`. The local server builds a read-only snapshot from the Python catalogs, class modules and these JSON files. Restart after changes. Counts describe tracked records across editions. No global completeness percentage is inferred.

## Sources

Pin the book, edition, section and applicable errata for each batch. Start with [SRD 5.2.1](https://www.dndbeyond.com/srd) for shared mechanics. Use the 2024 Player’s Handbook for its full player options and the relevant publication for supplemental rules. Resolve conflicts against the chosen edition and document house rules separately. Use [Wikidot](https://dnd2024.wikidot.com/feat:all) for discovery. Its group headings do not establish publication or eligibility.

The 222 links in feat-index.json come from the local 2026-11-15 reference snapshot. Refresh deliberately by comparing added, removed and renamed entries. Review the count in tests/test_dashboard.py. Class scope is the twelve core classes. A class match means a base module exists. Other families currently show only registered definitions. Record an independent expected list before claiming a family is complete.

## Batch checklist

1. Freeze the expected IDs and source references. Compare both ways against the registry. Resolve aliases, duplicates and exclusions explicitly. Unmatched entries need investigation.
2. In manifest.json use the dashboard group and Python enum name as the key. Start with audited false. Split prerequisites, selections, costs, timing, effects, expiry and exceptions into separate requirements. See Feats.DURABLE.
3. Group work by shared mechanic. Set each mode to automated, assisted, manual or unsupported. For manual rules test that the player sees the constraint and the DM can adjudicate. Record blockers in the requirement notes.
4. Add a pytest node ID per requirement using the file::function form. Exercise success, rejection and relevant reload or interruption cases. Validate with `poetry run pytest tests/test_dashboard.py` and run all referenced tests. The validator checks names. CI runs the actual tests.
5. Re-read the original source independently of the implementation. Check omissions and interactions, record reviewer and date, then mark audited true only after passing tests. Reopen on rule or source changes. Audited means reviewed coverage, including intentional DM decisions. Unsupported requirements block sign-off.

Listed means only a registry or module match. In review means the checklist has begun. Test references alone never promote a record to audited.

## Phase and source filters

Each catalog category has one primary delivery phase in manifest.json. Only phases with tracked entries appear. A spell granted by a feat stays in the spell catalog. Link its behavior from the feat checklist without duplicating the spell.

Source scope is independent of progress. Core covers the core class list and records tagged PHB 2024 or SRD. Legacy follows the engine's 2014 and legacy tags. Other named books are supplemental. Unverified includes records with only a discovery link or no publication metadata. Check the exact edition before using these for core batches. Retain existing IDs for saved characters. For a confirmed conflict, document the discrepancy and block sign-off until corrected.

The default dashboard view reads all phases from the table in docs/ROADMAP.md. Use slash-separated deliverables, earlier phase numbers for dependencies, and Complete, In progress or Planned for status. The Rules ledger tab shows the catalog and individual checks. A phase link resets the ledger filters to the selected phase.

## Core mechanics

The independent lists in core.json cover abilities, skills, damage types and the standard conditions. Enum matches count as Listed only. Six review checklists map representative behavior to tests. Several restrictions still require table judgment, and the checklist is open until a separate source review. See [dying and recovery](../docs/decisions/003-dying.md).

The core rules use material from the [System Reference Document 5.2.1](https://www.dndbeyond.com/srd) by Wizards of the Coast LLC under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The ledger summarizes the rules and the implementation adapts them for a DM-led game.
