# Rules coverage

Run `npm run dashboard`. The local server builds a read-only snapshot from the Python catalogs, class modules and these JSON files. Restart after changes. Counts describe tracked records across editions. No global completeness percentage is inferred.

## Sources

Pin the book, edition, section and applicable errata for each batch. Start with [SRD 5.2.1](https://www.dndbeyond.com/srd) for shared mechanics. Use the 2024 Player’s Handbook for its full player options and the relevant publication for supplemental rules. Resolve conflicts against the chosen edition and document house rules separately. Use [Wikidot](https://dnd2024.wikidot.com/feat:all) for discovery. Its group headings do not establish publication or eligibility.

The 222 links in feat-index.json come from the local 2026-11-15 reference snapshot. Refresh deliberately by comparing added, removed and renamed entries. Review the count in tests/test_dashboard.py. Class scope is the twelve core classes. A class match means a base module exists. Other families currently show only registered definitions. Record an independent expected list before claiming a family is complete.

### Finding references

Use [the feat index](feat-index.json) and [spell catalog](../dnd_board/rules/spells.py) for existing links. [Discovery links](discovery.json) retain the remaining leads from revision `a0f5222`. This file is outside dashboard counts. Use it to locate candidates, then verify each rule and its edition against the publication above. Give independent source auditors only the scope and pinned publications.

- The 2024 and legacy groups describe the original link collections. A setting or site label alone cannot establish eligibility. Keep Unearthed Arcana separate. The old fighting style labels PHB, TCE and UA refer to the 2014 Player’s Handbook, Tasha’s Cauldron of Everything and playtest material, respectively.
- Three historical feat URLs differ in apostrophe spelling. Use the existing feat index for Boon of Fortune’s Favor, Order’s Resilience and Vampire’s Plaything. Count each feat once.
- Recheck the edition before using older Battle Master and maneuver notes. Verify ability generation, cover, conditions, creature types, tools, equipment resale and magic item crafting against the relevant source during each batch. For feats, check prerequisites, repeatability and granted spells separately. Leave unsupported grants open.

## Completion policy

Use scope.json to record the source sections and independent expected record IDs for each gameplay phase. Include design contracts where the game defines behavior. Name the reviewer and date after matching the source to the checklist in both directions. Remove pending only when the scope review is finished. Discovery-only index links, supplemental books and legacy entries remain visible outside core scope. Resolve any core alias or missing definition before signing. Unclassified local definitions remain in scope.

Each requirement has a status independent of how it runs. Complete means the behavior is implemented and tested. Partial needs further work. Missing lacks implementation. Blocked names the dependency in notes. Manual requires an intentional DM decision, a rationale and a test for the surfaced constraint and control. Unverified marks older claims and records awaiting decomposition. Only Complete and Manual qualify for sign-off. A row remains provisional until independent review. Counts refer to listed checks, with one Unverified placeholder per record lacking a checklist.

Use `npm run audit -- --phase 2` to check readiness for Phase 2. CI runs `npm run audit` to enforce declared completion, reviewed inventories, dependency order and passing audited pytest nodes, including every parameter case. A skip or expected failure blocks the audit. No automated check can detect a rule the reviewer omitted from the inventory. Compare directly with the source on every review.

## Independent review

Use three separate people or agent contexts for each batch, including work already in the ledger.

1. The source auditor reads only the pinned sources and scope. Before viewing existing checklists, code or tests, save a dated list of requirements with source locations, exceptions and cross-references. Keep this first pass in the repository or PR so the reviewer can compare it later.
2. The implementer reconciles that list with the ledger in both directions, records discrepancies and implements and tests the reconciled requirements. Keep original rules visible alongside any house rules.
3. A separate reviewer rereads the source, checks both lists against the actual gameplay paths and runs the linked tests. Record the reviewer, date, findings and resolutions. Reopen any disputed requirement and repeat review after fixes. An inaccessible source leaves the affected work blocked.

## Batch checklist

1. Freeze the expected IDs and source references. Compare both ways against the registry. Resolve aliases, duplicates and exclusions explicitly. Unmatched entries need investigation.
2. In manifest.json use the dashboard group and Python enum name as the key. Start with audited false. Split prerequisites, selections, costs, timing, effects, expiry and exceptions into separate requirements. See Feats.DURABLE.
3. Group work by shared mechanic. Set each mode to automated, assisted, manual or unsupported. For manual rules test that the player sees the constraint and the DM can adjudicate. Record blockers in the requirement notes.
4. Add a pytest node ID per requirement using the file::function form. Exercise success, rejection and relevant reload or interruption cases. Validate with `poetry run pytest tests/test_dashboard.py` and run all referenced tests. The dashboard validates names. The audit command executes signed evidence.
5. Re-read the original source independently of the implementation. Check omissions and interactions, record reviewer and date, then mark audited true only after passing tests. List relevant implementation files and local decisions in files. Store the result of `scripts.dashboard.fingerprint(review)` in digest. It covers the reference, requirements, declared files and linked test files. When a file changes, inspect the diff, repeat affected reviews and rerun the evidence before renewing the digest. If work remains, reopen the record and dependent phases. Never refresh hashes just to pass CI. Audited means reviewed coverage, including intentional DM decisions. Unsupported requirements block sign-off.

Listed means only a registry or module match. In review means the checklist has begun. Test references alone never promote a record to audited.

## Failed checkpoint tests

For each distinct path that changes saved gameplay state, test a failed write using a disposable campaign. The [Font of Magic rollback test](../tests/test_font.py) demonstrates the pattern. Include resumed actions when their commit path differs.

1. Snapshot the live balances, action economy, effects, pending choices, history and saved file before the request, as applicable.
2. Make the checkpoint writer raise `OSError`. Expect a controlled error. Verify the live state **before reloading**, the saved file and any client notifications. A rejected action must leave no spent resources, new effects or success events.
3. Restore writes and retry in the same room. Verify the action applies exactly once, then reload and compare the persisted outcome.
4. Have the independent reviewer run the regression and check for other paths that commit separately. Distinguish an intentionally deferred checkpoint under [decision 002](../docs/decisions/002-campaign-state.md) from a failed write.

## Phase and source filters

Each catalog category has one primary delivery phase in manifest.json. Only phases with tracked entries appear. A spell granted by a feat stays in the spell catalog. Link its behavior from the feat checklist without duplicating the spell.

Source scope is independent of progress. Core covers the core class list and records tagged PHB 2024 or SRD. Legacy follows the engine's 2014 and legacy tags. Other named books are supplemental. Unverified includes records with only a discovery link or no publication metadata. Check the exact edition before using these for core batches. Retain existing IDs for saved characters. For a confirmed conflict, document the discrepancy and block sign-off until corrected.

The default dashboard view reads all phases from the table in docs/ROADMAP.md. Use slash-separated deliverables, earlier phase numbers for dependencies, and Complete, In progress or Planned for status. The Rules ledger tab shows the catalog and individual checks. A phase link resets the ledger filters to the selected phase.

## Core mechanics

The independent lists in core.json cover abilities, skills, damage types and the standard conditions. Enum matches count as Listed only. D20 tests and proficiency live in d20.json. Individual condition checks live in conditions.json. Shared condition rules, rest and time checks, and other core batches live in core.json. See the independent inventories for [conditions and rests](reviews/conditions-rest-source.md) and [actions and combat](reviews/actions-combat-source.md). Phase 1 design contracts live in phase1.json. Several restrictions still require table judgment, and the checklist is open until a separate source review. See [dying and recovery](../docs/decisions/003-dying.md).

The core rules use material from the [System Reference Document 5.2.1](https://www.dndbeyond.com/srd) by Wizards of the Coast LLC under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The ledger summarizes the rules and the implementation adapts them for a DM-led game.

## Campaign tests

Run `npm run test:campaign` in the checkout serving `npm run dashboard`. Refresh [Campaign tests](http://127.0.0.1:4178/#campaigns) to see the latest local run, its start or finish time and revision. A run replaces the previous local report. CI retains a separate `hollow-keep` JSON artifact for each run. Ordinary pytest runs exercise the scenarios without replacing the dashboard report.

The Hollow Keep uses disposable rooms and fixed dice. History shows the game's DM event summaries, including fixture corrections. The test log records assertions and pytest failures. A reload discards the cached room and reads the disk save in the same process. The two fighters are presets. The continuous test covers only the implemented chapters.

For each phase, add a representative interaction for each new type of behavior, including an independent starting state. Carry its consequences into the continuous run where appropriate. Test conflicting choices, denied actions and irreversible outcomes in separate branches. Keep exhaustive coverage in focused rule tests and the ledger. Register new cases in scripts/run_campaign.py and update the chapter list in coverage/index.html. Verify the report before merging.

## Core feat evidence

The expected set for the 2024 Player’s Handbook, chapter 5, is split across general-feats.json and feat-categories.json. The 43 general entries specify score choices and gates in addition to level four. The second file names 10 Origin feats, 10 Fighting Styles and 12 Epic Boons. Compare with the [feat index](https://dnd2024.wikidot.com/feat:all) and individual entries. Check the [2024 Free Rules](https://www.dndbeyond.com/sources/dnd/br-2024/feats) where available. The public rules contain a subset. A publication tag is not evidence of a full rules audit.

The dashboard combines these expected selections with individual effect evidence from manifest.json. Record selectionStatuses in generated check order after checking each gate. Missing effect lists leave an explicit Unverified placeholder. The category check only establishes membership for Origin and Fighting Style entries. The Epic Boon check also covers level, eligible abilities and the 30 cap. Keep benefits in review until they have been independently checked. The general feat entries reprinted from earlier books retain their existing IDs. Their updated grants can prompt a saved character to choose a missing increase.
