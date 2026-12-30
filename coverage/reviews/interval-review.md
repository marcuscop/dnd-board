# Long Rest interval review · 2026-12-29

Reconciled [interval_source](interval-source.md) against [100](../../docs/decisions/100-rest-interval.md), [098](../../docs/decisions/098-rest-timing.md) and the [core ledger](../core.json). The DM reminder lacked a per-character check. Start the wait at completion, validate before the next attempt and allow immediate resumption. Account for confirmed rest stretches and elapsed rounds. Leave unrecorded time to DM correction.

- The implementer ran 29 combat order, lighting and interval cases, then 37 [interval](../../tests/test_rest_interval.py), timing and Inspiration cases after the fix. TypeScript and five Chromium flows passed, including [selection, correction, eligibility, reload and HP](../../tests/e2e/rest-interval.spec.ts).
- flame_review found that a legacy one-step request advanced time when nobody could rest. Reject those requests before applying recovery, time or counters. The reviewer cleared 19 final cases and verified ten-round timing, stale requests and abandonment when all characters became ineligible.
- flame_checkpoint approved renewal of all five campaign records. All 33 signed cases and six interval tests passed on final code. A broader run passed 94 tests. Six additional probes covered rollback and retry, expiry, stale corrections, old saves, privacy, pending choices and abandonment.

No phase sign-off. Keep individual watch totals, exceptional durations, automatic interruption detection, parallel timelines and nonparty eligibility open.
