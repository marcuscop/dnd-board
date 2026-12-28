# Alchemist’s Fire · 2026-12-28

Compare the [source inventory](alchemists-fire-source.md) frozen in 66e6b65 with [063](../../docs/decisions/063-alchemists-fire.md), [Actions and timing](../core.json), [inventory](../../tests/test_inventory.py), [throw cases](../../tests/test_alchemists_fire.py), [Burning](../../tests/test_burning.py) and [Chromium](../../tests/e2e/alchemists-fire.spec.ts).

- The existing equipment identifier lacked purchasable stock and an attack replacement. Verify catalog cost, free hand, one carried flask, stack weight, a second attack, stale quantity, stale turn, ownership and transfer before approval.
- Check direct card selection, distance boundary, confirmation, cover, blindness, known charm, private token rejection, targeted review, fixed recipient and revalidation. Keep the readied trigger private and bypass a second proposal. Reset the form when the readied Attack changes so remaining attacks stay available.
- Check save DC, equality, Advantage and Disadvantage, forced and voluntary failures, Lucky, Inspiration, separate rolls and a return to the defender for Concentration. Check mitigation, ignition even at zero damage, no stacking, underwater extinguishing and the next turn.
- A rejected response restored the party while the callback still held a detached inventory. Look up the current sheet at payment. Test an unauthorized answer, authorized retry, failed persistence, retry and reload for direct, approved and readied throws.
- Leave the record Partial for object rules, gear handling, exceptional abilities, Oil, other replacement options and special senses. Compare the repeat-use assumption with the [Acid inventory](acid-source.md) before extending it.
- A denial could also leave a one-use saving throw ruling unspent when a suspended callback resumed. Preserve the identity of immutable rulings when copying mutable checkpoint state. Verify the initial save and the later Concentration decision separately.

On 2026-12-28 flame_review cleared the documented Partial scope across 43 targeted cases. Independent probes verified the remaining own-turn attack and consumption of one-use Advantage after denied save and damage responses.

On 2026-12-28 flame_checkpoint cleared all five affected Phase 1 records after verification of the inventory and shared ruling fixes. The final review passed 31 signed cases, six independent probes and 28 related checks. It covered denial, rollback, retry, restart, cross-owner privacy and pending choices.

The first full browser run timed out after a target click while the form could still be disabled. Unregister targeting while waiting or submitting. Verify the target field is enabled and the card reports selection. flame_review checked the fix and the complete Chromium rerun passed all 97 cases.
