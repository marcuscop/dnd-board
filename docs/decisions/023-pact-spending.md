# 023 · Pact Magic and weapon hits

Phase 2 · 2026-12-22 · [SRD 5.2.1 pp. 16–17, 25–26, 66, 70–74, 105, 125 and 187](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=71). See the [independent inventory](../../coverage/reviews/pact-source.md).

Use one Pact pool whose rank and capacity follow Warlock level. Keep the balance separate from ordinary slots of the same level. Both count toward the same spell spending allowance when casting. Comprehend Languages, Divine Smite and Counterspell offer explicit payment choices. Other level-only casting controls continue to select ordinary slots. A conversion earns points using the Pact rank and follows decision 022. Creating a slot always adds ordinary capacity.

For an authored campaign, use the sheet's invocations and pactWeaponId to represent an existing bond. The ID must match the wielded weapon instance and the attack. Require both invocations and Warlock 5 for Eldritch Smite. The table confirms that the bond still holds. The sheet does not yet create a bond or adjudicate attunement, separation or conjured inventory. Keep these requirements open. Typed creature size and condition immunities restrict the optional condition. For an unknown size the attacker must confirm the threshold with the table before choosing Prone.

After hit-changing responses, let the attacker spend the Pact slot or decline. Count the use against the current turn, including another participant's turn. Follow decision 009 outside initiative. Apply the extra Force dice and optional condition through the original attack. With both Smites available, allow deciding the spell first. Recompute the remaining options after payment, preservation or interruption. A spell can consume the last available slot. Follow decisions 017–019 for that spell alone.

A pending response defers persistence under decision 002. A failed final write restores the state at the start of the request, including the pending decision. Send outcome notifications after the checkpoint succeeds. See tests/test_eldritch_smite.py, tests/test_pact_magic.py and tests/test_table_spells.py.

A save choice or Inspiration answer may finish a generator that cannot run twice. If its checkpoint fails, the pending control remains live. The same responder must retry the same answer. Keep the completed outcome private in memory and discard it on restart. Board changes and new token allocations between attempts survive the retry.
