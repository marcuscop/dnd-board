# Independent timed protection sources · 2026-12-31

Compared the [source inventory](descent-sources-source.md), [decision 131](../../docs/decisions/131-descent-sources.md), [ledger](../core.json), [backend cases](../../tests/test_descent_sources.py) and [browser flows](../../tests/e2e/descent-sources.spec.ts).

- overlap131_source identified separate clocks, equal potency, caster dismissal and individual landing. Split the shared rule into nine checks. Applying the landing endpoint to all overlapping copies on that creature remains provisional.
- The implementer verified all 15 source cases, 154 neighboring cases, TypeScript and four Chromium flows. Tested dismissal from the sheet and Quick Search after reload, preservation of distance and older timers, hidden recipients, manual assignment, expiry and failed writes.
- Both reviewers found that recasting outside initiative overwrote a paid, unassigned roll. Use casting identity for timed rolls on both server and client and publish pending options immediately. [Recast regression](../../tests/test_descent_sources.py) covers test_unassigned_survives_recast with a second manual roll or a targeted group. overlap131_review also found that clearing cards could bypass dismissal while Stunned. Preserve paid timed rolls during display cleanup, verified by test_clear_preserves_unassigned.
- overlap131_checkpoint cleared 49 Phase 1 requirements across 30 nodes and 33 parameter cases, 15 source cases, two NPC clear cases and 21 independent probes. Verified either assignment order, rollback and retry, restart, hidden targets and saves without source identity. Renewed five affected signatures. All 17 dashboard cases passed after renewal.
- overlap131_review cleared all nine checks after fixes, with 15 source cases, 38 related cases and ten independent probes. Verified delayed assignment, remaining liquid descent and dismissal after losing preparation.

Keep unequal potency, continuous equipment, targeted dispelling, post-cast invalid targets and delayed impact choices open. Geometry and impact after loss of protection remain with the table.
