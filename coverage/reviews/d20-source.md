# D20 source inventory · 2026-12-20

Independent first pass by the source_checks agent with no repository context. Based on [SRD 5.2.1, printed pages 5–9 and cross-references](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=5). PB means proficiency bonus.

1. **General precedence** (pp. 5–6). Explicit exceptions prevail. Round fractional products and quotients down unless directed otherwise. For the six abilities, modifier = floor((score − 10)/2) for scores 1–30. Adventurers normally cap at 20. The effect reducing a score to 0 defines the consequences.
2. **Resolution** (p. 6). Resolve uncertain outcomes as checks, saves or attacks. Add the relevant ability modifier, applicable PB and situational adjustments to the selected d20. Equality succeeds. Checks and saves compare against DC, attacks against AC.
3. **Checks** (pp. 6, 8–9). Require meaningful uncertainty for ordinary nonattack tasks. The GM determines relevant ability, skill or tool and final DC. Typical DCs run from 5 through 30 in steps of 5. Allow untrained skill attempts without skill PB. Any qualifying listed proficiency suffices.
4. **Default skills** (pp. 6, 9). Strength uses Athletics. Dexterity uses Acrobatics, Sleight of Hand and Stealth. Intelligence uses Arcana, History, Investigation, Nature and Religion. Wisdom uses Animal Handling, Insight, Medicine, Perception and Survival. Charisma uses Deception, Intimidation, Performance and Persuasion. Constitution has no default skill. Permit other pairings when called for.
5. **Saves** (pp. 7, 9). The threat or GM supplies DC and the effect defines outcomes. Apply PB for proficiency in the specified save ability. A creature can choose failure without rolling. Death saves have special die-face rules (pp. 17–18, 181).
6. **Attacks** (pp. 7–9, 89–90, 190). Default to Strength for melee weapons and damaging unarmed strikes, Dexterity for ranged weapons and the casting feature’s ability for spells. Respect Finesse, Thrown and feature overrides. Weapon attacks require proficiency for PB, while spells and damaging unarmed strikes include PB automatically. Spell save DCs also use PB.
7. **Unarmed alternatives** (p. 190). Grapple and shove instead require the target’s choice of Strength or Dexterity save against 8 + attacker Strength modifier + PB. Default reach is 5 feet and targets can be at most one size larger. Grappling requires a free hand and uses the same DC for escape.
8. **AC and natural rolls** (p. 7). Default AC is 10 + Dexterity modifier. Select one base calculation before adjustments. A selected natural 20 on an attack critically hits and a natural 1 misses regardless of totals. Ordinary checks and saves follow the total.
9. **Advantage and Disadvantage** (pp. 7–8). Rules or GM circumstances may supply either. Same-direction sources never accumulate. Any opposing sources cancel completely regardless of counts. Roll one die when neutral, otherwise keep the higher or lower of two respectively. A reroll or replacement affects one die of the roller’s choice.
10. **Heroic Inspiration** (pp. 8, 183). GM or rules can grant one stored use. A duplicate can pass to another group PC lacking it or is lost. Spend immediately after rolling any die and accept its replacement.
11. **PB progression** (p. 8). Use character level or monster CR. Through 4 grant +2, then increase by 1 at 5, 9, 13, 17, 21, 25 and 29, reaching +9 at 29–30.
12. **PB limits and Expertise** (pp. 8, 182). Apply PB once per result, allowing at most one multiplication and one division. Expertise selects an already proficient skill and doubles PB on corresponding checks. Prevent duplicate Expertise or further doubling.
13. **Tools** (pp. 9, 93). Tool proficiency grants PB on checks using it. Concurrent applicable skill and tool proficiency grants Advantage and a single PB. Use the tool’s ability and listed DC for one chosen Utilize task per action. Track variants and artisan tools separately. Monsters have proficiency with tools in their stat blocks.
14. **Help** (pp. 182–183). Choose a helper-proficient skill or tool and an ally close enough to assist, subject to GM judgment. Grant Advantage on that ally’s next matching check. Alternatively distract an enemy within 5 feet for the next allied attack against it. Both expire at the helper’s next turn start.
15. **Derived scores** (pp. 184, 186). Passive Perception uses 10 + full Wisdom (Perception) bonus. Optional fixed Initiative uses 10 + Dexterity modifier. Apply +5 or −5 for relevant Advantage or Disadvantage respectively.

## Reconciliation · 2026-12-20

The implementer compared sections 1–6 and 8–13 with d20.json. Added open checks for precedence, score caps, Expertise eligibility, attack exceptions, spell DCs, unarmed proficiency and monster tools. App input limits and house rules remain labeled separately. The source inventory also identified cross-references for the other core.json batches.

- Section 5 links to Dying and recovery for death saves.
- Section 7 adds grapple and shove requirements to Combat and damage.
- Sections 13–15 add Utilize tasks, Help and fixed initiative to Actions and timing. Passive Perception stays in d20.json.

The independent review agent rechecked tool training, single PB, Expertise, cancellation and the abilities and DCs of 58 task entries across 37 tools against pp. 9 and 93–94. The reviewer ran 17 D20 cases and checked the Phase 1 server and history changes. A subsequent regression test exercises the 58 entries through the API. Skill and tool selection on ordinary improvised checks represents a DM ruling. Listed Utilize actions use their catalog ability and DC. Availability, task prerequisites, follow-up effects and monster tool training remain open. The D20 batch awaits further review.

### Heroic Inspiration · 2026-12-20

Independent review checked SRD 5.2.1 pp. 8 and 183 for timing, mandatory replacement and choice of either d20. The implementation now offers a choice after rolling, including successful rolls. Review identified a defensive Lucky ownership error. Follow-up regression tests check that the attacker alone can spend their use, that only newly eligible dice are offered after targeting changes, and that replacement dice retain applicable modifiers and minimums. These fixes still need independent sign-off. Other feature-specific dice, overflow awards and Human recovery remain open.

### Award review · 2026-12-20

The grant_source reviewer independently inventoried DM discretion, the single-use cap, optional transfer of excess to an eligible PC and Human Resourceful on Long Rest completion. See SRD 5.2.1 pp. 8, 86, 183. The independent review_grants reviewer reproduced a stale hearing check during an open rest. The server now serializes changes during rest decisions. The reviewer verified the fix and ran 22 tests covering grants, eligibility, checkpoints and history.

Musician is outside the SRD. Its existing rest workflow now supports excess awards and identifies the table's performance and hearing checks. Full PHB review belongs with the feat. The Champion's optional Heroic Warrior grant at level 10 (p. 49) belongs with class features and is tracked separately.

The Champion follow-up implements that optional grant before other turn-start triggers. The review_grants reviewer rechecked SRD p. 49 and verified authorization and resumption with three award tests and twelve encounter tests. This covers Heroic Warrior only. Full Champion progression still needs class review.

### Saving throw choices · 2026-12-21

The independent save_source inventory identified the choice to accept failure before rolling, concentration on damage and the special death save procedure (SRD 5.2.1 pp. 7, 17–18, 179, 187). Decision 006 records the table's interpretation of death saves.

The voluntary_review reviewer checked authority, privacy and checkpoints. The initial response exposed hidden source data. Review confirmed that both choices now filter private results. The reviewer also identified concentration remaining active on incapacitation without damage. The implementation now checks incapacitation before the damage threshold, with regression cases for zero and positive damage. Final batch review remains open.

### Circumstances · 2026-12-21

The independent circ_review source inventory covered SRD 5.2.1 pp. 7–8, initiative, conditions and death saves. Decision 007 records the scope and lifetime of a DM ruling. The review_ruling reviewer found that separate projections could apply a ruling to both a spell and its follow-up concentration save, contests skipped opposing conditions and interrupted initiative batches saved partial history. Follow-up review verified the fixes, including nested Indomitable and Heroic Inspiration, and ran 61 tests.

Follow-up review also found that a reroll could reverse an automatic Dexterity save failure during paralysis. The engine now blocks die changes for an automatic failure while retaining outcome overrides. Regression coverage includes both dice choices and paralysis. The batch remains open for independent review of other feature-specific replacements, Guidance skill selection, and further checklist gaps.

### Scores, proficiency and AC · 2026-12-21

Independent first pass by limits_source using the [English SRD 5.2.1](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf), without code or ledger context.

- Pages 5–6, 21, 30, 52 and 87–88. Adventurer scores normally range from 1 to 20. Background increases and ordinary Ability Score Improvement stop at 20. Specific features can exceed this, including level 20 Barbarian and Monk increases to 25 and Epic Boons up to 30. A score of zero depends on the reducing effect.
- Pages 8, 25, 32 and 256. Determine proficiency from total levels or CR, including fractional ratings. Published stat block totals already include applicable proficiency. Add the bonus once, multiplying and dividing at most once each. Expertise doubles it. Jack of All Trades halves it for eligible untrained skill checks without other proficiency, rounding down.
- Pages 7, 25, 29, 50, 69, 92, 145 and 177. Choose one eligible base AC. Unarmored Defense has different shield restrictions for Barbarian and Monk. Draconic Sorcery uses Charisma alongside Dexterity. Mage Armor ends on donning armor. Light armor uses full Dexterity, medium caps the bonus at two and heavy ignores Dexterity. Only one suit and one trained shield count. Check armor training penalties, Strength requirements and monster stat block AC separately.

The core selection tests use Mage Armor and standard AC. Feature-specific formulas and expiry, monster stat blocks, and individual armor penalties require their own coverage. No class or monster catalog sign-off follows from these tests.

Independent limits_review found a failed write could leave an unsaved AC preference active and a second shield could occupy the other hand. The reviewer verified both fixes and ran all ten cases in tests/test_armor_choice.py. The D20 inventory remains open.

### Weapon attacks · 2026-12-21

The independent attack_source2 inventory used [SRD 5.2.1 pp. 6–8, 50, 89–91 and 190](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=89). Melee weapons use Strength and ranged weapons use Dexterity by default. Proficiency contributes once when trained. Untrained attacks are legal. Monsters have proficiency with listed weapons. Finesse offers either physical ability for both attack and damage. A thrown melee weapon retains its melee ability choices. Damaging Unarmed Strikes use Strength and proficiency to hit and 1 plus Strength for damage. Grappling and shoving use a save instead. The Monk's Martial Arts feature can substitute Dexterity under its own conditions.

The direct attack matrix checks the 16 currently registered weapons for Fighter, Wizard and Rogue through authored equipment and inventory. It detects a new weapon lacking an expected row. The review excludes a claim of full equipment or class coverage. Full unarmed alternatives, class exceptions, source-specific spell attacks and creature training remain separate.

The independent attack_review2 reviewer found that resolution reused the default melee attack on a throw and that display names affected custom proficiency. After the fixes the reviewer verified both paths and ran all 36 catalog tests. Pending rolls retain their mode for the session under decision 002. The continuous campaign also tests using a gifted dagger after a reload.

### Casting sources and Unarmed Strike damage · 2026-12-21

The independent casting_source audit used the [SRD 5.2.1](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf). Printed pages 25 and 106 tie the spellcasting modifier to the preparation. Add proficiency from total levels once, and add 8 for save DCs. The target's save ability is independent. Class defaults on pp. 32, 37, 42, 54, 58, 65, 72 and 78 group Bard, Paladin, Sorcerer and Warlock under Charisma, Cleric, Druid and Ranger under Wisdom, and Wizard under Intelligence. Feature grants can substitute a different ability. Check Blessed Warrior, species traits and Magic Initiate independently (pp. 54, 85–87).

Pages 16, 49–50, 128, 179 and 190 distinguish a fixed Unarmed Strike from feature dice. A damaging strike uses Strength plus proficiency to hit. The ordinary result is 1 plus Strength modifier, with zero as the floor. A critical doubles extra attack damage dice. A flat base contributes no extra die. Martial Arts, Grapple and Shove still require separate coverage.

The cast_review reviewer reproduced ability leakage from another preparation, an invalid saved spell causing a server error, and unpaid or repeatedly charged casts. Decision 009 records the resulting source and payment policy. The unarmed_review reviewer identified a missing critical die from Enlarge. Follow-up tests exercise the extra die, its replacement and the damage floor. This review covers the shared calculations and selected grants. No sign-off for all classes, species, spells or unarmed alternatives is implied.

Follow-up independent verification passed all 22 spell-source cases and 9 unarmed damage cases. The casting reviewer also interleaved two different Magic Missile grants with Fire Bolt and restarted after each roll. The unarmed reviewer verified a maximum enlarged critical of 12 at Strength 16 and recalculation after Heroic Inspiration.

## Unarmed options · 2026-12-21

Independent first pass by grapple_source, given only the scope and [SRD 5.2.1](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=190).

- Page 190 gives the three melee options within 5 feet. Grapple and Shove replace the damage attack roll. A target up to one size larger chooses a Strength or Dexterity save against 8 plus the attacker's Strength modifier and proficiency bonus. Grapple requires a free hand. A failed shove knocks the target Prone or pushes it 5 feet away.
- Page 182 assigns one hold per gripping body part. Grappled sets speed to zero and imposes attack disadvantage except against the grappler. Dragging or carrying costs an extra foot per foot unless the target is Tiny or at least two sizes smaller. Escape takes an action and tests Strength (Athletics) or Dexterity (Acrobatics) against the original DC. Incapacitation of the grappler, excess separation or voluntary release at any time ends the hold.
- Page 50 permits Dexterity for the DC under Martial Arts. This remains open.

Reconciled with section 7 and Combat and damage in core.json. Decision 010 describes the two-hand and public-sheet scope. The independent hold_review reviewer identified automatic failure prompts, loss of an existing manual condition and incomplete reroll history. Regression tests cover all three. Size enforcement and class exceptions remain open.

On re-review on 2026-12-21 hold_review ran the 14 focused cases and flagged attacker Action ownership on a defender's roll and missing DC evidence in the linked equipment test. Both tests passed independent recheck after assigning the spend to the initiator and checking DC after reload. The Hollow Keep exercises a failed Dexterity save, saved hold and successful Athletics escape at the gate independently and during the journey.

## Critical hit inventory · 2026-12-21

Independent first pass by crit_source with only the [SRD 5.2.1](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf) and scope.

- Pages 7–8, 16 and 179 use the final retained attack d20, including for spells. A 1 misses, a 20 hits regardless of AC and scores a critical. Double all attack damage dice including additional dice. Apply flat modifiers once. Independent save damage has no critical rule.
- Page 49 expands Champion weapon and Unarmed Strike criticals to 19–20 at Fighter 3 and 18–20 at Fighter 15. The AC bypass is explicit for 20. The interaction below AC needs a recorded interpretation.
- Pages 186 and 191 grant advantage against Paralyzed and Unconscious targets. Hits within five feet become critical, including ranged attacks. Misses remain misses.
- Pages 17 and 209 distinguish immunity to damage or conditions from Adamantine Armor converting a critical to a normal hit.
- Pages 18, 49, 175 and 343–344 connect critical damage at zero HP to two failed death saves, Champion movement, Wish rerolls and the Undead Fortitude exception.

Reconciled the inventory with d20.json and decision 011. The independent crit_review reviewer reproduced missing distance conversion and a single death save failure for nested critical damage, then found that distinct hits were grouped and that a follow-up attack missed the transition to Unconscious. The fixes retain the DM's answer for the same attacker and target, attach damage to its attack, and check current HP before the next attack. The reviewer reran all 22 critical-range cases successfully, including both distances and a reload. The wider batch stays open for the separate exceptions and damage timing checks in the ledger.

## Ordered HP changes · 2026-12-21

Independent first pass by timing_source, given only the scope and [SRD 5.2.1](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=17).

- Pages 16–18 distinguish successive damage events from a shared roll across targets. Resolve in order. Page 187 gives the controller of the current turn the ordering choice for simultaneous effects.
- Pages 17–18 cover unconsciousness, excess damage at least equal to maximum HP, ordinary monster death, and damage while already at zero. Damage breaks stability. Three failed saves kill. Regaining HP clears progress and wakes a character unconscious from zero HP.
- Pages 17–18 and 180 cap healing at maximum HP and exclude revival by ordinary healing. Temporary HP absorb damage first, never stack and do not heal or wake a character. Applying the damage-at-zero rule even when temporary HP absorb the whole hit is an interpretation.

Reconciled with Dying and recovery in core.json and the follow-up item in d20.json. Decision 012 records the interpretation of temporary HP. The independent timing_review reviewer reproduced a lost independent Unconscious condition on healing and premature waking when that condition was removed at zero HP. The fixes preserve each cause through a save and reload. The reviewer reran the original reproductions and all 12 tests in test_ordered_hp.py successfully. Simultaneous order, maximum HP reductions and temporary HP replacement choices remain open.

The full suite exposed two legacy damage regressions on a DM-authored Dead character with positive HP. The reviewer verified all 13 ordered HP tests and the two existing server cases after moving the death guard past HP consumption. Damage consumes both pools while ordinary healing and new death saves remain blocked.
