# 044 · Melee spell attacks and knockout

Phase 2 · 2026-12-24 · [SRD inventory](../../coverage/reviews/spell-knockout-source.md) · [Knockout](043-knockout.md)

How can a caster decide to knock a creature out when one spell can contain several different attacks? Record the melee or ranged classification on each spell attack. A spell’s targeting range describes placement or delivery. It cannot establish attack classification. Use the damage’s owning attack, even inside another effect. A separate saving throw, miss branch or independent damage event does not inherit that attack. Unclassified spells remain ineligible pending source review.

Follow [035](035-action-declarations.md) for inline targets, DM review and card drops. The caster or DM answers after damage adjustments, including Uncanny Dodge, and before zero-HP triggers. The same hit can include several damage components. A new attack rolls separately and may prompt again. Resolve later damage, interruption and recovery against the state left by the previous hit under [012](012-ordered-hp.md). Preserve the last checkpoint through all decisions.

Track geometry at the table under [001](001-geography.md). Shocking Grasp and Chill Touch use touch, and Vampiric Touch originates at the caster but attacks a creature within reach. For Spiritual Weapon, confirm placement within 60 feet and a target within 5 feet of the force. The caster’s own distance still controls [close critical hits](011-critical-hits.md). For Vampiric Touch use half the adjusted Necrotic damage rounded down, including excess damage. The replacement leaves 1 HP without healing the patient.

The [API evidence](../../tests/test_spell_knockout.py) and [quick bar](../../tests/e2e/spell-knockout.spec.ts) cover the four initial attacks against public characters. See [045](045-timed-hits.md) for the cantrips’ hit restrictions. See [047](047-repeated-attacks.md) for later Vampiric Touch and Spiritual Weapon attacks. Revisit with sustained activations, creature and object classification, competing replacements and delivery through another creature. See [046](046-conjured-weapons.md) for Flame Blade attacks after evocation.

A caster can target themself if eligible. Losing consciousness ends Concentration even if the same hit immediately heals the caster. Provisionally, when the DM resolves a previously issued card while its caster is knocked out or at zero HP, resolve the hit and healing but do not start Concentration. This leaves adjudication of delayed attacks with the DM under 043.
