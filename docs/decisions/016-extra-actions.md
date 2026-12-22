# 016 · Paying for extra actions

Accepted 2026-12-21. [SRD 5.2.1, p. 48](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=48) excludes Magic from the action granted by Action Surge. The following choices govern how the board accounts for these actions.

A feature that grants an action once on the user's turn needs an active encounter. Outside initiative there is no budget to credit or turn boundary to clear the use. Decline the activation before charging the player. Also decline if a condition prevents taking the granted action. Having spent the ordinary action still permits the grant.

Finish the parts of an already paid action first. For a new action, spend a compatible allowance expiring this turn first, favoring the one with the fewest eligible categories. Break equal ties in grant order. Use the ordinary action before allowances lasting beyond this turn. This leaves an ordinary action available for a spell when the Fighter attacks after activating Action Surge.

Track the activation separately from the unused allowance. Spending the allowance, correcting action balances and reloading the campaign do not grant another activation this turn. See tests/test_action_surge.py and tests/test_encounter.py.
