# 024 · Weapon bonds

Phase 2 · 2026-12-22 · [SRD 5.2.1 p. 74](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=74) · [Source inventory](../../coverage/reviews/blade-source.md)

This extends the authored bond in [023](023-pact-spending.md). A character with Pact of the Blade can spend a Bonus Action on a new bond. Check eligibility before ending the old bond. A hand holding the previous conjuration counts as free for replacement. A single free hand can hold a Two-Handed weapon. Require both hands to attack with it while on foot.

For an existing weapon the actor confirms touch under [001](001-geography.md). Use a unique party equipment ID and quantity one. The campaign author declares whether the individual item qualifies as a magic weapon and records the attuned creature, if any. Reject ambiguous IDs, other creatures’ attunements and other Warlocks’ bonds. Leave possession, equipment slot and attunement unchanged. A bond alone cannot equip the item, grant its attunement benefits or authorize an attack with another character’s weapon.

For each direct attack, validate the selected ability and damage against that weapon’s current options. Charisma may replace Strength or Dexterity for the attack and damage together. Keep independent damage choices available with other attack abilities. Heavy still uses the weapon category’s physical threshold. Eldritch Smite retains its own Force damage.

The DM confirms separation only after a continuous minute beyond 5 feet. Returning to 5 feet or closer resets the interval. The board lacks a reliable weapon position and clock. Dropping, changing grip, resting and falling Unconscious do not end the bond by themselves. On replacement, death or confirmed separation remove the grant. Remove a conjuration along with its equipment override and dependent effects. Persist the outcome and publish it together under [002](002-campaign-state.md).

See tests/test_weapon_bonds.py and tests/e2e/blade.spec.ts. Component enforcement, general attunement, invocation replacement and combining multiple weapon transformations remain open.
