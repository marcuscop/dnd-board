# Acid · 2026-12-28

Compare the [source inventory](acid-source.md) frozen in 034a398 with [064](../../docs/decisions/064-acid.md), [Actions and timing](../core.json), [inventory](../../tests/test_inventory.py), [Acid cases](../../tests/test_acid.py), [Alchemist’s Fire cases](../../tests/test_alchemists_fire.py) and [Chromium](../../tests/e2e/acid.spec.ts).

- The equipment identifier lacked stock and a usable attack replacement. Verify 25 GP, 1 lb, a carried vial, a free hand, a remaining attack, quantity and stack weight. Reject a mismatched definition even with both items present.
- Confirm access, sight, direction of cover, path and range at the table. Check the 20-foot boundary, a denied target change, cover on approval, loss of stock while waiting, and an immediate readied response against a participant. Use the same provisional repeat ruling as 063.
- Check equality at DC, no damage on success, automatic failure with no d20, voluntary failure, Lucky and Heroic Inspiration. Automatic failures used to build a roll even when the result was predetermined. Skip the roll and label the failure for both throws.
- Replace either damage die, apply defenses once to the sum, keep prior Burning unchanged, apply normal Acid damage underwater and resolve Concentration with the defender. Check rejected answers, interrupted restart, failed persistence and retry.
- Keep the record Partial for objects, situational exceptions and the other interactions listed in 064. Haste, Rage, special senses and spell interruption rules need their own coverage.

On 2026-12-28 flame_review ran 62 linked tests and identified two omissions from the frozen inventory. Petrified also forces Dexterity failure and grants resistance (SRD p. 186). Heroic Inspiration can replace one damage die (pp. 8, 183). Independent probes confirmed that a Petrified target spent neither Inspiration nor a one-use save ruling, took reduced damage and prompted only the damage dice. Self-targeting with both Resistance and Vulnerability survived reload.

On 2026-12-28 flame_checkpoint ran 31 signed cases, 50 throw cases and 16 independent probes covering item identity through approval and rerolls, stale stock, cross-owner privacy, automatic failure, restart and failed-write retries.

The sheet browser check prompted a review of card placement. A logged save alone does not create a result on the defender’s card. After clearing the continuation, publish the final save with a separate source for each item. Close the sheet before checking the cards. Both Acid browser paths verified the defender’s failure and the sheet path also verified the thrower’s damage.

Both reviewers cleared the card change and flame_checkpoint renewed all five affected records after three additional probes. Restart clears cards and retains outcomes. The generic DM resolve endpoint accepts a save card but cannot repeat damage or ignition. The UI prevents targeting with a save card.
