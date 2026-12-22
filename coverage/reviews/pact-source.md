# Eldritch Smite source audit

First pass · 2026-12-22 · source only, before project review

I read the [official English SRD 5.2.1](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf) linked from [D&D Beyond](https://www.dndbeyond.com/srd). References use printed page numbers. The interaction findings below distinguish direct requirements from consequences of combining rules.

## Learning and bonding

- **PACT-01** (pp. 70–71, Eldritch Invocations and Warlock Features, pp. 72–74, invocation entries). Pact of the Blade is available with the first invocation. Eldritch Smite requires that invocation and at least five Warlock levels. Both must be selected, neither repeats. Invocation counts at Warlock levels 1/2/5/7/9/12/15/18 are 1/3/5/6/7/8/9/10 respectively. Each Warlock level allows one qualified replacement, except that a prerequisite for a retained invocation cannot be replaced.
- **PACT-02** (p. 74, Pact of the Blade). A Bonus Action conjures and bonds a Simple or Martial Melee weapon in hand, or bonds a touched magic weapon. Only the conjured option specifies Melee. Another person's attunement or another Warlock's bond blocks the magic weapon option. The bond grants proficiency and focus use. On each attack, Charisma can replace Strength or Dexterity for attack and damage. Independently the weapon can retain its damage type or deal Necrotic, Psychic or Radiant.
- **PACT-03** (p. 74, same entry). Using that Bonus Action again, dying, or remaining over 5 feet apart for at least a minute ends the bond. Only a conjuration disappears. Brief separation or changing equipped weapons alone does not end it.

## Slots

- **PACT-04** (pp. 70–72, Pact Magic, Warlock Features, Magical Cunning, Eldritch Master, Mystic Arcanum). Warlock level sets a single slot level for the whole Pact pool.

| Warlock level | Pact slots | Slot level | Smite dice |
| --- | --- | --- | --- |
| 1 | 1 | 1 | unavailable |
| 2 | 2 | 1 | unavailable |
| 3–4 | 2 | 2 | unavailable |
| 5–6 | 2 | 3 | 4d8 |
| 7–8 | 2 | 4 | 5d8 |
| 9–10 | 2 | 5 | 6d8 |
| 11–16 | 3 | 5 | 6d8 |
| 17–20 | 4 | 5 | 6d8 |

A completed Short or Long Rest restores all spent Pact slots. From Warlock 2, Magical Cunning restores spent Pact slots after a minute, capped at half capacity rounded up, once between Long Rests. Warlock 20 removes that recovery cap. Mystic Arcanum grants separate slotless casts. Warlock preparation uses the Warlock slot level ceiling even with higher slots elsewhere.

- **PACT-05** (pp. 25–26, Multiclassing, Spellcasting and Pact Magic). Warlock levels contribute nothing to the pooled Spellcasting table. With both features, an adequate Pact slot can cast a prepared Spellcasting class spell and an adequate Spellcasting slot can cast a prepared Warlock spell. The slot spent keeps its source and actual level. Consequently casting a Warlock spell with a regular slot neither spends a Pact slot nor makes regular slots eligible for Smite.
- **PACT-06** (p. 66, Font of Magic, read with pp. 71–73). Sorcerer 2 permits spending a spell slot without an action for its level in Sorcery Points, subject to the Sorcerer table maximum. This includes Pact slots because no source restriction appears. The text specifies the cap without prescribing how to handle overflow. Creating one slot costs a Bonus Action. For levels 1–5 respectively the costs are 2/3/5/6/7 points and minimum Sorcerer levels are 2/3/5/7/9. Created slots vanish on completing a Long Rest. Creation grants no Pact designation, even if points came from a Pact slot. It cannot refill Pact capacity or fund Eldritch Smite.

## Trigger and consequences

- **PACT-07** (pp. 72–73, Eldritch Smite, pp. 161–162, Shield). On a hit against a creature with the attacker's bonded pact weapon, the attacker may spend one available Pact slot. A miss, object, unarmed hit, different weapon or spell merely using the weapon as focus fails this trigger. Neither a melee attack nor the Attack action is required. A thrown pact weapon or bonded ranged magic weapon can qualify. Shield affects even its triggering attack, so a hit overturned by AC cannot leave a committed Smite. Declining leaves both slot and opportunity available.
- **PACT-08** (pp. 15, 72–74, 186, Opportunity Attacks, invocations and Reaction). One use per turn applies across targets and attacks. Another creature's turn provides a fresh opportunity, including a qualifying Opportunity Attack. Smite itself specifies no action, Bonus Action or Reaction. Thirsting Blade grants two pact weapon attacks on one's own Attack action from Warlock 5. Extra Attack does not stack with it (p. 25). Devouring Blade at Warlock 12 requires Thirsting Blade and raises that total to three. These give further chances after a miss or decline.
- **PACT-09** (pp. 16–17, Critical Hits and Immunity, pp. 72–74, invocations). The extra Force component rolls one d8 plus one d8 per slot level. As extra attack dice these roll twice on a critical hit, with static modifiers applied normally. The weapon's damage choice does not change Smite's Force type. Resolve Force resistance, vulnerability or immunity separately from other types.
- **PACT-10** (pp. 72–73, 17, 186, 188, Eldritch Smite, Immunity, Prone, Size). After choosing Smite the attacker can also impose Prone through Huge size without a save. Gargantuan size or Prone immunity prevents only that condition. No positive damage threshold appears. Force immunity alone leaves Prone possible. Subsequent attacks against a prone target have Advantage within 5 feet and Disadvantage farther away. Its own attacks have Disadvantage. It may crawl or rise for half Speed rounded down, and cannot rise at Speed zero.
- **PACT-11** (pp. 73, 105, 125, 187, Lifedrinker, One Spell with a Spell Slot per Turn, Divine Smite, Simultaneous Effects). Spending a slot on an invocation or conversion is outside the limit on spending slots to cast spells. Divine Smite can accompany the same qualifying Melee weapon hit if its separate immediate Bonus Action, casting and resource requirements are met. Bonding earlier that turn generally used that Bonus Action. Lifedrinker at Warlock 9 with Pact of the Blade has an independent once-per-turn hit benefit. Where effects truly coincide, the person controlling the current turn chooses their order.
