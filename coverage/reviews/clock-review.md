# Shared recorded time · 2026-12-30

Compared [clock_source](clock-source.md), [102](../../docs/decisions/102-elapsed-time.md) and the [core ledger](../core.json) against actual transitions. Round-based lighting and temporary scrap already counted wraps. Long Rest eligibility already counted reported stretches and rounds. The mark timer instead deducted one hour per Short Rest benefit and missed elapsed time for nonparticipants. Use elapsed seconds for marks, including across transfer, with the prior whole-hour upper bound available to older clients.

- The implementer ran 58 mark, combat order and rest cases, 58 lighting, protection and scrap cases, and nine final [elapsed time](../../tests/test_elapsed.py), opening-turn and Prayer of Healing cases. TypeScript, 17 dashboard tests and three Chromium flows passed, including the [DM time control and mark reload](../../tests/e2e/marks.spec.ts).
- clock_review cleared 75 focused cases and three independent probes including roster changes, expiry for absent casters, Oil cleanup, revisions and corrections. UI review by inspection.
- clock_checkpoint cleared all five Phase 1 records with 33 signed cases, seven elapsed-time cases and five independent probes of migration, privacy, pending decisions, repeated write failures, retries and expiry.

Retain separate caster-turn anchors, the existing partial-round convention and manual corrections. Keep arbitrary spell durations, Prayer of Healing casting and recipient constraints, simultaneous timelines, hazards, daily events and travel outside this review. No phase sign-off.
