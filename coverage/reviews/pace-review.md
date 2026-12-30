# Overland travel pace · 2026-12-30

Compared the [independent inventory](pace-source.md), [103](../../docs/decisions/103-travel-pace.md) and [ledger](../core.json) with the shared clock, rest completion and check paths. The clock previously accepted elapsed minutes without a route, group or pace. The DM now chooses a stage in Settings. Selected travelers inherit pace effects until finish or cancellation. The [existing Passive Perception rule](../../docs/decisions/095-held-gear.md) applies the same sources to the score, including cancellation against gear.

- The implementer ran 69 travel, navigation, elapsed time and rest cases, then 29 [travel](../../tests/test_journey.py) and held-gear cases with Passive Perception. TypeScript and three Chromium flows passed. The [travel flow](../../tests/e2e/journey.spec.ts) covers a denied pace, good road, player updates, mounted distance, elapsed time and mount recovery.
- clock_review independently cleared the 29 travel and gear tests and two probes covering mounted time across reloads and opposing modifiers.
- clock_checkpoint cleared the five Phase 1 records with 33 signed cases, 13 travel cases and six probes covering migration, privacy, pending decisions, rollback, retries, timers, mount recovery and Passive Perception.

Keep route declarations, Arctic fallback, half-Speed precedence, day length and a single mount group provisional. Extended travel, acclimation, supplies, other travel speeds, separate mounts, terrain encounters and task DCs remain open. No phase sign-off.

## Regression found during the local run

Chromium timed out submitting a Healer’s Kit action. Delaying the encounter socket reproduced the issue. The form rejected early card clicks while advertising the patient as eligible. The [shared picker](../../src/sheet/Targets.tsx) now waits for the input to be enabled. The [Thief flow](../../tests/e2e/magic-item.spec.ts) holds the socket, checks that targeting is unavailable, then verifies the patient stays selected after release. clock_review cleared the change by inspection. Four focused flows passed, followed by a fresh build and all 143 Chromium cases. The backend job continued unchanged.
