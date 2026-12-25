# 026 · Ordinary spell slot capacity

Phase 2 · 2026-12-22 · [SRD 5.2.1 pp. 25–26](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=25) · [Basic Rules 2024, Multiclassing](https://www.dndbeyond.com/sources/dnd/br-2024/creating-a-character) · [Source inventory](../../coverage/reviews/slot-capacity-source.md)

## Which table applies?

Count classes that grant Spellcasting. One uses its own progression even alongside a Warlock or a noncaster. With multiple sources, derive one effective level and use the Multiclass Spellcaster table. Its slot counts match the existing Wizard rows. Keep class preparation and the ability used for each spell independent under [009](009-spell-sources.md). Separate Pact capacity and payments follow [023](023-pact-spending.md) and [025](025-direct-cast-payment.md).

Bard, Cleric, Druid, Sorcerer and Wizard contribute their full levels. Paladin and Ranger contribute half rounded up. The Basic Rules include Eldritch Knight and Arcane Trickster, contributing one third of the respective Fighter or Rogue class levels rounded down once the qualifying subclass is taken at level 3. For a sole Spellcasting subclass, use its individual progression. Use the same capacity for every class ordering.

**Provisional rounding.** Combine repeated rows of the same class first. Round each class contribution independently, consistent with the earlier [payment inventory](../../coverage/reviews/cast-payment-source.md). Neither pinned source illustrates both half casters at odd levels. This gives Paladin 1/Ranger 1 effective level 2 and three level 1 slots. Rounding the sum would give effective level 1 and two slots. Revisit on clarification or a table ruling.

## Existing campaigns

An explicitly authored ordinary slot list defines the whole ordinary pool. Other authored resources, including free casts, can coexist with generated capacity. Keep saved balances as absolute counts for ranks with overrides. A newly available rank starts full. Apply temporary capacity once before clamping balances and remove it on Long Rest under [022](022-resource-exchanges.md). Projection leaves campaign files untouched.

Use one tracker per ordinary rank for generated slots. Older multiclass saves could contain a second tracker from Arcane Trickster. Read the standard balance first, falling back to that subclass balance when unambiguous. Never add the two. Preserve the subclass IDs on a sole Arcane Trickster. Reserve authored tracker IDs when generating slots to prevent an unrelated balance from being spent through the same key. Tests in tests/test_slot_capacity.py and tests/e2e/slot-capacity.spec.ts exercise reload, exchange, spending and retry.
