# 014 · Mid-round encounter edits

Accepted 2026-12-21. The [SRD, p. 13](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=13) establishes turn order. These additional rules govern DM edits in the app.

The DM confirms the final order after players resolve ties between their characters. Starting combat again during an active encounter is rejected. The DM can edit the order or explicitly end combat. Keeping the current actor preserves the active turn, including spent actions.

Removing the current actor requires resolving pending rolls first. Complete normal end-of-turn effects, including any prompted decisions, before applying the edit. The pending order follows the transient decision policy in decision 002. When the current actor leaves, select the next surviving actor in the previous order. Crossing the end of that order advances the round and expires round allowances. Apply the edited order with that actor active. If the roster is replaced entirely, start the first new actor in the current round. The DM can correct individual action balances. This policy does not guarantee one turn per actor when the DM deliberately changes order mid-round.

See tests/test_encounter_order.py and tests/e2e/encounter-order.spec.ts.
