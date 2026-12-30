# Daily food and water · 2026-12-30

Compared the [independent inventory](supply-source.md), [105](../../docs/decisions/105-daily-supplies.md) and the [core ledger](../core.json) against daily reporting, save decisions, condition adjustments and rest. Preserve one restriction count per shortage within total Exhaustion and retain the existing suffocation count. The DM confirms actual intake. A full amount releases that source for future recovery.

- The implementer ran 90 focused supply, breathing, exposure, travel, rest and Exhaustion cases. TypeScript and three Chromium flows passed, including the [owner and DM supply flow](../../tests/e2e/supplies.spec.ts).
- clock_review reproduced excess protected levels after manually removing Dead at six and intake changes during pending action review. Restrict new levels to remaining capacity and finish reviews first. Both independent reproductions, the [two new regressions](../../tests/test_supplies.py) and a mixed-shortage probe passed. The implementer reran all 19 supply cases and the supply browser test.
- clock_checkpoint cleared all five Phase 1 records, 33 signed cases, 19 supply cases and five additional probes covering migration, backup, private decisions, stale replies, nested choices, retry, partial release and rest rollback.

Keep the DM-declared day, streak reset and simultaneous ordering provisional. Separate creature assets, inventory and spell substitutions, other recovery features and environmental temperature hazards. No phase sign-off.
