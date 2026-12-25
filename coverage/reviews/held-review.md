# Holding a readied spell · 2026-12-22

[Independent source inventory](held-source.md) frozen at b83b0dd with the Cure Wounds addendum at ef2b93b. See [decision 034](../../docs/decisions/034-held-spells.md). The first pass used the English SRD 5.2.1, including the spell entries on printed pp. 120–121 and 140. Evidence is in tests/test_held.py and tests/e2e/held.spec.ts.

## Reconciliation

- Ready-source 7 and the earlier actions-combat inventory group casting time and payment. Held-source 1–5 adds a separate Action Surge ruling and spell-specific component checks. Use test_casting_time, test_restrictions, test_pact and test_surge. Confirm perception, speech and gestures at the table. Require an action that permits Magic, provisionally. Keep consumed materials, modified components, cantrips, special access and preparation validation open.
- Ready-source 8–9 split into held-source 6–10. Counterspell acts at declaration and spares the interrupted slot. A Concentration spell ends prior Concentration at casting. An instantaneous spell starts its hold only upon successful casting. Loss, expiration and voluntary abandonment do not refund a paid slot. See test_interrupt, test_damage, test_checkpoint, test_inspiration_checkpoint and test_competing_reaction. Rage remains a separate class restriction.
- Held-source 11–12 extend the ordinary trigger window in decision 033. The owner or DM confirms a fresh occurrence, touch and target eligibility at release. Ignoring an occurrence keeps the hold. Count invalid targets without exposing private creatures. See test_decline, test_restrictions and the browser flow. The original casting window stays closed.
- Held-source 13 closes heroism-source 12 for ordinary Heroism. Check test_protection and the existing grant, expiry and overlap tests in tests/test_heroism.py. Held-source 15 uses test_healing and test_original_preparation for instantaneous healing, a different recipient and source changes. The slot level is fixed at declaration. The original healing preparation must still be available.
- Held-source 14 remains open. Fire Bolt, Magic Missile, attack and multi-part releases have different targeting and payment contracts. No generic release bypass exists. Keep the general response and spell payment rows Partial until the other spell families are reconciled.

## Review findings

The checkpoint review found an expired hold identifier in a public healing roll. Release now uses an unrelated identifier. The gameplay review found a unique preparation could change sources without changing its display key. Release now checks the saved source, casting ability, resource and reset against the original spell. A second preparation can coexist with it.

On 2026-12-22 oa_review cleared the source reconciliation and gameplay paths after 30 held-spell tests and three related Heroism checks. oa_checkpoint identified a further legacy case. The casting ability inferred from classes must match the one at declaration. See test_legacy_ability. Both reviewers verified changed and ambiguous class combinations after reload. oa_checkpoint verified restoring the original class permits release with the unspent Reaction, ran all 30 cases, including resumed failed writes, and reran all 31 signed checks before clearing five Phase 1 records for renewal. The implementer verified the browser flow. Phase 2 remains open.
