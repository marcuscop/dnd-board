# Moving grappled creatures · 2026-12-30

Compared the [independent source inventory](hold-source.md), [116](../../docs/decisions/116-held-movement.md), [core](../core.json) and [Grappled](../conditions.json). Split ordinary transport from separation and creature traits. The existing terrain checkbox handled a single manual charge. Selected holds now use actual or confirmed sizes, each with its own exemption and charge. Keep target eligibility at initiation separate from movement. Carrying capacity, other Grappler benefits, release and escape retain their own evidence.

- The implementer ran 187 related tests, a [resumed landing regression](../../tests/test_held_movement.py), 17 dashboard tests, TypeScript and five browser flows including [Quick Search and reload](../../tests/e2e/held-movement.spec.ts). Renamed the disposable browser campaign after a fixture name collision.
- clock_checkpoint cleared 33 signed cases and ten movement cases plus eight probes. These covered public visibility, ownership, approval retry, release before approval, ice saves, landing, checks without travel and resumed write failures with Lucky and Heroic Inspiration. Cleared all five affected records for renewal.
- clock_review reread the SRD, inventory, both ledgers, decision and gameplay paths. Cleared 50 linked and related cases, the resumed landing regression and three additional checks for load limits, stale size declarations and overlapping terrain on ice.

Keep combined cost provisional and special transport exceptions open. Phase 2 remains in progress.
