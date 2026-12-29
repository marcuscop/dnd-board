# Tinderbox fires · 2026-12-28

Compare the [lighting inventory](light-source.md) frozen in 7568c0b and [Oil inventory](oil-source.md) frozen in 1dd4c4e with [070](../../docs/decisions/070-tinderbox.md), [Actions and timing](../core.json), [Tinderbox cases](../../tests/test_tinderbox.py) and [Chromium](../../tests/e2e/tinderbox.spec.ts).

- Verify direct use, targeted and full review, a carried tool and free hand, confirmed exposure and a Bonus Action. Reject stale Oil, changed occupancy, transferred equipment and substituted targets. Share ignition and expiry with DM-confirmed external fires.
- Verify a minute outside initiative and ten subsequent participant turns in combat. Check cancellation, roster edits, saved turn progress, completion and repeat submissions. Leave geometry, interruptions and off-board consequences assisted.

On 2026-12-28 flame_review cleared Partial coverage after 28 initial cases, six additional cases and a focused rerun. A second Tinderbox could be selected through the API but the UI would choose the first on completion. Keep the original binding on the server and reject substitution. Verified reloading, timing, cancellation and stale approval.

On 2026-12-28 flame_checkpoint cleared five Phase 1 records after 52 signed, focused and independent checks. Confirmed interrupted transitions with saves and Inspiration, shared turns, roster changes, proposal privacy, restart, failed writes and exact retry. An additional probe removed the original tool while keeping a second one. Completion remained blocked after reload until the original was restored.
