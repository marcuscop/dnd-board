# Long Rest activity review · 2026-12-29

Reconciled [watch_source](watch-source.md) against [101](../../docs/decisions/101-rest-activity.md) and [Rests and time](../core.json). The prior panel reminded the DM of the requirements. Track cumulative individual activity, classify the remainder as sleep and keep Trance distinct from ordinary sleep. Split magical sleep from the ledger’s combined Trance entry. Retain the natural sleep controls under 097.

- The implementer ran 29 timing, interval and dice cases, 40 sleep, activity and Inspiration cases, TypeScript and four Chromium flows. The [browser test](../../tests/e2e/rest-watch.spec.ts) covers Trance eligibility, overlong watch, reload, validation against previous activity and completion.
- watch_review cleared 56 focused cases and independently verified repeated interruptions with two Elves, legacy requests and abandonment. The UI review was by inspection.
- watch_checkpoint cleared all five Phase 1 records with 33 signed cases, five [activity cases](../../tests/test_rest_watch.py) and five probes of migration, privacy, deferred recovery, rollback, retry, timers, Trance grants, restart and abandonment.

Mixed finish times, watch during meditation, magical sleep immunity and specific wake triggers remain open. No phase sign-off.
