# 009 · Spell sources and payment

Accepted 2026-12-21. [SRD 5.2.1 pp. 25, 87 and 106](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=25) associates casting abilities with the class or feature that supplies a spell. The same character can prepare the same spell more than once.

Each spell row selects a specific preparation. A unique spell keeps its existing identifier. The server distinguishes multiple grants by their source, casting ability and resource, and rejects ambiguous requests. An explicit ability takes priority. A known class source supplies its own default. Older untagged spells can infer an ability only when it is unambiguous. Choosing the first class would depend on class order and could spend another grant's resources.

A Magic Initiate background allows Intelligence, Wisdom or Charisma. Old creation requests without a selection keep the previous background default. The level 1 spell can spend the free use or an eligible spell slot. The player chooses the payment. A spent free use never silently spends a slot.

A direct spell with repeated damage controls pays on the first part. The remaining part numbers belong to that character, preparation, effect, payment and choice. The encounter tracks them during its turn. Outside combat they survive a reload until spent, a rest or starting an encounter. A saved entitlement to the remaining parts contains no unresolved roll cards. Decision 002 still applies to rolls. Earlier catalog class spells with empty costs for direct repetitions now charge a slot.

Tests in tests/test_spell_sources.py and tests/e2e/spell-sources.spec.ts cover source selection, persistence and payment. Revisit the key when supporting multiple identical grants with independent pools, and review spells with separate activated effects before automating their shared costs.

## Casting during a turn · 2026-12-21

[SRD 5.2.1, p. 105](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=105) limits each caster to spending one slot to cast a spell per turn. Use the encounter's current turn ID even for a Reaction during another actor's turn. Outside initiative the board has no turn boundary and the table tracks timing. Restoring an action or a resource balance does not erase an expenditure.

Record the expenditure only when payment succeeds. A different slot level or preparation uses the same limit. A failed payment, a noncasting use of a slot or an already paid part of a cast does not add an expenditure. The player can still select an eligible free use. A turn change renews this allowance independently of Reaction recovery.

Direct spell controls use this check when the definition charges a slot. See [017](017-spell-interruptions.md) for paid Counterspell. Other prompted spells and legacy spells without payment definitions require separate review. See tests/test_spell_sources.py.

## Preserving a slot · 2026-12-21

[SRD 5.2.1 pp. 8, 88, 105 and 120](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=88). Boon of Spell Recall uses the actual slot level. A matching d4 leaves both the slot and turn allowance available. Require an available slot and an unused allowance before rolling. This prevents attempting an otherwise illegal cast in hopes of a match.

The text leaves timing against Counterspell implicit. Our table rolls at declaration, including for paid responses, and lets the caster decide Heroic Inspiration immediately. Only the final die matters. A match releases the reservation in [017](017-spell-interruptions.md), so the caster may defend the spell if otherwise eligible. A later interruption cannot add another slot. Keep the activation, non-slot costs, scaling and remaining parts independent of the slot charge.

An eligible older sheet carrying the exact previous catalog entry uses the current benefit when projected. Preserve saved data and custom definitions. Accept Spellcasting from qualifying classes and explicit grants by feature ID or exact name. Known spells, descriptive mentions and Pact Magic alone do not grant Spellcasting.
