# Acrobatic Movement · 2026-12-31

Compared the [source inventory](acrobatic-movement-source.md), [decision 127](../../docs/decisions/127-acrobatic-movement.md), [core ledger](../core.json), [backend cases](../../tests/test_acrobatic_movement.py) and [Chromium flow](../../tests/e2e/acrobatic-movement.spec.ts).

- acro127_source identified the own-turn and equipment limits, protection during movement, ordinary movement restrictions and separate landing rules. The source leaves pauses, support and the cost of surface travel to interpretation.
- The implementer ran 227 focused cases and four browser flows. Verified sheet and Quick Search declarations, DM approval and ordinary movement spending. A 15-foot wall segment followed by a 10-foot drop spends 15 feet. The fall uses the existing damage, Reaction and Prone rules.
- acro127_checkpoint cleared 30 signed cases, 18 related cases and 16 independent probes covering approval, private choices, delayed rolls, failed writes, retries in the same room and reload before and after settlement. Renewed five Phase 1 fingerprints for the server change. All 17 dashboard tests passed.
- acro127_review cleared nine requirements with 161 focused cases and four independent probes. Covered reload between attacks, Incapacitated movement and Reaction limits, stale spending with Exhaustion and continuing after a short fall. Clarified the feature description after review to distinguish wielding a Shield from carrying one. Reran 45 movement cases and checked all fingerprints after the wording change.

Ordinary Speed pricing and table adjudication of interruptions remain provisional. Slow Fall is still open for both standalone and combined landings. Phase 2 remains in progress.
