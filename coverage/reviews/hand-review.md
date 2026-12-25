# Arcane Hand · 2026-12-25

Compare the [independent inventory](hand-source.md) frozen in 01082d0 with [decision 049](../../docs/decisions/049-arcane-hand.md), [API cases](../../tests/test_arcane_hand.py), [catalog](../../tests/test_spells.py) and [browser flow](../../tests/e2e/arcane-hand.spec.ts).

- Casting and movement. Use the existing Bigby’s Hand ID and the Arcane Hand search alias. Confirm the components, placement and movement before choosing a public target. Check missing confirmation, Counterspell before effect, independent object HP, stale adjustments, one payment, Bonus Action timing and ten-turn expiry. Time outside initiative and the hand’s path remain table decisions.
- Attack and knockout. Compare [spell knockout §14](spell-knockout-source.md). Check first and later Clenched Fist damage, higher slots, critical hits, misses, optional knockout, persistence after destruction and lethal crush without a knockout offer. Use the shared recovery rules in 043.
- Forceful and Grasping Hand. Check size restrictions, voluntary failure and normal saves, push distance, escape DC, speed, attack penalties, casting-turn crush, both escape skills, free release, manual clearing, loss of visibility, Concentration and destruction. Check the original choice and DM substitution. The table moves victims, applies dragging costs and releases separated creatures.
- Interposing Hand. Check AC and Dexterity bonuses under Half and Three-Quarters Cover, expiry and unauthorized edits. Adjudicate each path and Difficult Terrain at the table. Keep attacks on objects, guessed locations, geometry, object defenses, reactive casting and special defenses open. Twelve complete rows and one partial. Phase 2 remains open.

On 2026-12-25 flame_checkpoint cleared the five affected Phase 1 records after checking all 31 signed cases, Arcane Hand regressions and ten independent probes. These included private targets, old saves, restart during a save, zero HP, Inspiration, failed checkpoints, Counterspell and stale approvals. Redundant HP and cover edits now preserve the revision and history.

On 2026-12-25 flame_review found that a hand could target a second creature during a grasp and the Conditions panel could add a redundant manual grapple. Restrict targeting on the card and at declaration, approval and execution. Show Grappled as active while any hand holds the creature. Check failed writes during saving throw and Inspiration choices and on retry.

After both corrections, flame_review cleared the documented scope with 73 linked cases, ten focused regression cases and 17 dashboard checks. A separate failed-write probe verified that retrying a saving throw decision followed by Inspiration spent one slot and created one hold.
