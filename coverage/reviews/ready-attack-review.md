# Readied Attack · 2026-12-23

[Independent inventory](ready-attack-source.md) frozen at d026bda. [Decision 039](../../docs/decisions/039-readied-attack.md) extends 033 and 035. The existing Ready inventory grouped Attack with other actions. The ledger now separates ordinary Attack from unsupported responses and feature exceptions. See [backend evidence](../../tests/test_ready_attack.py) and [two-browser tests](../../tests/e2e/ready-attack.spec.ts).

## Reconciliation

- Items 1–5. Declare the action privately on the actor’s turn. Use the same Reaction budget as an Opportunity Attack. Check test_review, test_trigger_and_expiry, test_competing_reaction and test_denials. Disengage does not preclude a response after the trigger. A readied attack imposes no spell hold. See test_off_turn and the earlier Ready spell inventories.
- Items 6–11. Choose a current public participant and a currently eligible attack at response time. Test weapon changes, thrown options, reach, ranged attacks, a known charmer, current Dodge sight and close critical rulings. Use test_weapon_chosen_on_trigger, test_reach_and_ranged, test_known_charmer and test_dm_ruling. The table handles geometry, situational modifiers and untracked charm. Keep objects, locations, inventory handling, ammunition, Loading, improvised attacks and special properties open.
- Item 12. Check attack rolls and unarmed damage in test_off_turn. Check saves, size and hand requirements with test_unarmed_save, test_forced_save, test_denials and the existing unarmed suite. Grappler’s special combination remains open.
- Items 13–14. Check Fighter levels 1, 5, 11 and 20 on turn, off-turn limits and preservation of an unfinished Attack after Action Surge. See test_own_turn, test_surge and test_own_turn_control. Haste, pact weapon restrictions and additional class combinations need separate evidence.
- Items 15–19. Do not infer support for Light, Nick, Cleave, Sneak Attack, Multiattack, replacements or feature payments from an ordinary weapon hit. Keep these rows open.
- Cross-checks. Use test_inspiration (SRD pp. 8, 183), test_shield (pp. 161–162), test_private_concentration (pp. 18, 179) and test_followup_checkpoint. Recovery covers normal attacks, control saves, remaining strike expiry and resolution of a dragged card.

## Controls and review

Quick action has separate searches for Ready Attack and Use readied Attack. Both surfaces use the same declaration and target form. Full review defers the declaration until approval. Immediate responses choose their targets inline. The browser cases exercise a private trigger across reload, ignoring one occurrence, the DM’s Dodge ruling and the absence of a second proposal.

On 2026-12-23 ra_review compared the official SRD, frozen inventory, ledger, gameplay and client, ran all 32 cases across focused runs and cleared the ordinary Attack scope. The implementer ran the browser flows. Phase 2 remains open.

On 2026-12-23 ra_checkpoint found that the attacker could receive a private Concentration decision in the HTTP result. Nested choices now use the existing filtered channels. Failed writes could also consume an unused strike or apply damage twice on a retried card. The gameplay checkpoint now protects remaining ordinary attacks and attack card resolution. The reviewer repeated the probes, passed all 31 signed cases and 32 readied Attack cases, and renewed the five affected Phase 1 reviews.

The full suite exposed a stale Interception regression. A participant change now cancels the execution and prompt and releases any target selection. A failed write restores the pending decision without sending a notice. On 2026-12-23 ra_checkpoint verified both inline and card targeting, retry and reload, reran the 31 signed cases and retained clearance for all five records.
