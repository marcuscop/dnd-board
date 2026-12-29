# Remaining uses · 2026-12-29

Compare the [inventory](charge-source.md), [decision 090](../../docs/decisions/090-charges.md) and [shared rest counter](../core.json). This is a display review. Other recovery, eligibility and interruption requirements retain their existing status.

- [Rest counter](../../tests/test_rest_counter.py) checks authority, optional target, continued rests after zero, reset, rejected decisions, older saves, failed writes, retries and reload. [Hit Dice](../../tests/test_inspiration_rest.py) verifies that both owners finish before the rest is counted.
- [Chromium](../../tests/e2e/charges.spec.ts) checks two views, DM configuration, live changes, reload, spent actions and exhausted Second Wind. [Combined slots](../../tests/e2e/slot-capacity.spec.ts) spends two third-level slots, shows zero and keeps the Pact Magic balance separate. The summary uses actual tracker maxima. A positive balance alone does not grant permission to act.
- flame_checkpoint found that a pending Lucky check allowed a rest that could not be saved. Added a guard to both rest types. The reviewer cleared five signed records after 76 checks including failed saves, interrupted rests, visibility and migration. flame_review ran 43 initial cases, checked all four counter cases after the guard and independently verified a zero target across reload. The implementer ran Chromium.

flame_review verified the Prayer of Healing case separately. A Cleric spends a slot, the recipient recovers Second Wind and the shared counter stays unchanged across reload. The reviewer also checked the compact mug display and the final HTTP, WebSocket and reload paths. Pending choices disable the DM rest controls. Remaining uses are informational and keep existing correction controls intact.

After the request for a dot grid, flame_review cleared all five counter tests and inspected both views. flame_checkpoint cleared the target validation and snapshot migration after 61 checks. The grid renders at most eight dots. Tests cover rejection of 100, a full eight, empty dots after both uses and a refill after a Long Rest.

## Quick search

The same UI batch replaces the launch button with a slash keycap in the inactive search field on both cards and sheets. [Chromium](../../tests/e2e/quick-bar.spec.ts) checks click-through, direct typing, keyboard search, targeting, query retention and Escape. The expanded sheet anchors results to the top field and uses the existing composer after selection. Opening the sheet focuses its close button. flame_review inspected both paths. No changes to action rules or approval.
