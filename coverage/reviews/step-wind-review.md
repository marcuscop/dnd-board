# Step of the Wind · 2026-12-31

Compared the [inventory](step-wind-source.md) to [125](../../docs/decisions/125-step-wind.md), [core ledger](../core.json), [activation and movement](../../tests/test_step_wind.py) and [browser flow](../../tests/e2e/step-wind.spec.ts).

- wind125_source independently identified both Dash options and the optional Heightened Focus passenger. Split the old combined entry. Preserve separate work on Fleet Step, Unarmored Movement, Acrobatic Movement and the fixed magical jumps. Existing Dash, Disengage, Focus recovery, ordinary jump, passenger displacement and movement cost reviews remain applicable.
- The implementer ran 122 focused cases, 17 dashboard cases and three Chromium flows. Checked odd standing distances, approach cost, overhead reach, zero Speed and passenger movement. In targeted review the player picked a card and confirmed the facts. The DM approved the named pair. After reload the actor jumped 24 feet with a fresh approach and spent 34 feet.
- wind125_checkpoint cleared all five affected Phase 1 records after 33 signed cases, 20 feature tests and 25 additional probes after the approval fix. Confirmed older saves, interrupted landings, approval and visibility, turn and roster changes, failed writes and same-room retries. Confirmed that rejected rulings preserve the proposal and a valid approval at either 0 or 5 feet survives retry.
- wind125_review ran 149 related cases and found that an explicit DM ruling outside 5 feet still allowed a passenger. The approval path now rejects negative distances, distances over 5 feet and a negative proximity ruling. All 20 linked cases and 22 independent probes passed on recheck, including Thief jumps, concurrent Bonus Action options and landing with Inspiration.

Use the displaced departure check for shared travel. Keep physical placement, willingness and unknown sizes at the table. No automatic movement for off-roster travelers or special jump caps. Phase 2 remains open.
