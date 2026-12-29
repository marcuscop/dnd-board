# Climbing and swimming · 2026-12-25

Compare the [source inventory](climb-source.md) frozen in 915b402 with [decision 052](../../docs/decisions/052-climb-swim.md), the [movement ledger](../core.json), [gameplay tests](../../tests/test_climb_swim.py) and [Chromium flow](../../tests/e2e/climb-swim.spec.ts).

- Check both modes with ordinary Speed and with an explicitly chosen matching speed. Include Difficult Terrain, dragging, walking first, Dash, changing speed, insufficient movement, mismatched or missing modes, Prone and zero Speed. Preserve older Move submissions using matching special speeds.
- Resolve DC 15 Strength (Athletics) when called for. Trained and untrained creatures may attempt the check. A roll alone spends no movement or action. Use the shared Help and Heroic Inspiration flow. Check stale approval, failed saves, retry and turn cleanup. Both the quick bar and sheet show the route cost separately from the optional check.
- Check Ranger 5 and 6 with and without Heavy armor, modified Speed and Dash. Check Thief eligibility, authored rates and reload. Keep authored rates intact in campaign files.
- Keep specific gear, magical grants, special checks, unusual traversal and hazards open. No general water breathing, falling, underwater combat or suffocation claim. No phase sign-off.

On 2026-12-25 flame_checkpoint cleared all five affected Phase 1 records after 31 signed tests, 26 movement tests and seven additional probes. They checked private movement and checks, proposal retries, Help consumption, restart during Inspiration, Lucky acceptance and decline, and removal of Heavy armor during travel followed by reload.

On 2026-12-25 flame_review cleared 67 movement tests and 17 dashboard checks. Independent probes covered an authored multiclass sheet, Exhaustion, targeted review, stale approval, failed checks and Lucky retry. The reviewer found that a disappearing special speed left the hidden selector on a stale choice. Use ordinary Speed for both the preview and submission when the selected mode disappears. The reviewer checked the fix and the browser test confirmed it after a Thief lost a level mid-turn.
