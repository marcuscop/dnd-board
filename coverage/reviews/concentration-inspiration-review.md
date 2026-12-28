# Heroic Inspiration on Concentration saves · 2026-12-28

Compare the [source inventory](concentration-inspiration-source.md) frozen in 489b41f with [062](../../docs/decisions/062-concentration-inspiration.md), [D20 tests](../d20.json), [Combat and damage](../core.json), [API cases](../../tests/test_concentration_inspiration.py), [chained spell saves](../../tests/test_inspiration_saves.py) and [Chromium](../../tests/e2e/concentration-inspiration.spec.ts).

- The Burning review found that the shared damage path rolled Concentration after updating HP. Stage the roll before applying the hit. Preserve voluntary failure without dice. Check no damage, temporary HP, death or incapacity, protected marks, damage after mitigation, DC limits and natural 20 below DC.
- Show the provisional total and DC to the owner and DM. Keep the outcome or replace one eligible die. Verify both d20 choices with Advantage and Disadvantage, the sign of Bless, Bane and Synaptic Static dice, Exhaustion, War Caster, Mage Slayer, save proficiency and a circumstance used only once. Check that losing self-cast Bless removes its own benefit.
- A prior save can consume the resource. Keeping it allows a later choice. Check restart, failed persistence and retry, separate Magic Missile hits, concentration loss before later hits, turn advancement after Burning, private choices and reconnecting before the decision.
- Keep general any-die coverage Partial. Reconcile other replacement features, condition-removal rolls after damage, combined damage and healing, special sources and simultaneous ordering separately.

On 2026-12-28 flame_review cleared the scoped choice after 38 cases and independent probes. The reviewer verified DC 30 with temporary HP absorbing 60 damage, self-Bless loss after reload, keeping then spending Inspiration on consecutive hits and the Ranger level 13 exception.

On 2026-12-28 flame_checkpoint cleared all five affected Phase 1 records after 31 signed cases, 20 Concentration cases, 15 existing Inspiration cases and six independent probes. Verified private decisions, rollback and retry, shared turns, restart during a volley, nested saves, readied attacks and unrelated roll cards. The expanded local run passed 60 cases including six additional damage and DC boundaries.
