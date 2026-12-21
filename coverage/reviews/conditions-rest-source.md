# Conditions, rests and time · 2026-12-21

These are independent first passes by conditions_inventory and rest_inventory. Each read only the assigned scope and [SRD 5.2.1](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf). References use printed page numbers.

## Conditions

Incoming means attacks against the subject. Outgoing means attacks made by the subject.

- Blinded (177) removes sight, automatically fails sight checks, grants incoming Advantage and imposes outgoing Disadvantage. Blindsight works within range except through Total Cover.
- Charmed (178) protects the charmer against the subject's attacks, damaging abilities and magical targeting. The charmer has Advantage on social checks with the subject.
- Deafened (181) removes hearing and automatically fails checks that require it.
- Exhaustion (181) accumulates levels. Each subtracts 2 from D20 Tests and 5 feet from Speed. Six kills. Long Rest removes one, zero ends the condition.
- Frightened (182) imposes Disadvantage on checks and attacks while the source is visible. Voluntary approach is barred even without sight.
- Grappled (182, 190) locks Speed at zero and penalizes attacks against anyone except the grappler. Carrying and dragging cost one extra foot per foot except for Tiny targets or those at least two sizes smaller. Each grip binds one creature. Standard grappling needs a free hand, 5 feet of reach and a target at most one size larger. Strength or Dexterity saves against 8 plus Strength modifier and proficiency bonus. Escape takes an action with Athletics or Acrobatics against that DC. Free release, excess separation or grappler incapacitation end the hold.
- Incapacitated (184) bars actions, Bonus Actions, Reactions and speech, breaks Concentration and imposes Initiative Disadvantage.
- Invisible (184) grants Initiative Advantage, conceals gear, prevents sight-required targeting, and gives outgoing Advantage and incoming Disadvantage. Seeing the Invisible creature bypasses the relevant benefits. Check Blindsight and Truesight ranges (177, 190). Hide (183) requires DC 15 Stealth and qualifying concealment outside enemy sight. Use the check for discovery. Loud noise, discovery, an attack roll or verbal spell ends hiding. Other sources have distinct endings.
- Paralyzed (186) includes Incapacitated, zero Speed, automatic Strength and Dexterity save failure, incoming Advantage and automatic criticals on hits within 5 feet.
- Petrified (186) transforms the subject and nonmagical gear into inert solid matter. Weight increases tenfold, aging stops. Apply Incapacitated, zero Speed, incoming Advantage, automatic Strength and Dexterity save failures, resistance to all damage and immunity to Poisoned.
- Poisoned (186) imposes Disadvantage on attacks and checks.
- Prone (179, 186) permits crawling or standing for half Speed rounded down unless Speed is zero. Crawling costs an extra foot per foot, two extra in Difficult Terrain. Outgoing Disadvantage, incoming Advantage within 5 feet and Disadvantage farther away.
- Restrained (187) locks Speed at zero, grants incoming Advantage and imposes outgoing and Dexterity save Disadvantage.
- Stunned (189) includes Incapacitated, automatic Strength and Dexterity save failures and incoming Advantage. No inherent Speed lock or automatic critical.
- Unconscious (191) includes Paralyzed's listed effects plus Prone, dropping held items and loss of awareness. Prone remains on waking. Actual HP recovery wakes dying creatures. Stable creatures regain 1 HP after 1d4 hours without healing. Knockout by melee attack leaves 1 HP and starts a Short Rest. Rest completion, healing or DC 10 Medicine first aid can wake the target (17–18, 184).

Conditions use source-specific durations and repeat saves. Identical conditions do not compound except Exhaustion (179). Same-spell overlap uses the strongest instance and latest on a tie (106). Immunity prevents effects without a universal cure (17, 183). Check suppression during Calm Emotions and Antimagic Field, and the specific removal lists of Lesser and Greater Restoration (109, 114, 137, 144). Concentration (179) ends freely, on replacement, incapacitation, death or failed Constitution save per damage event with DC half damage rounded down, bounded by 10 and 30. End the maintained effect. Special speeds follow Speed changes. Dodge ends on incapacitation or zero Speed. A flying creature falls on incapacitation, Prone or zero Fly Speed unless hovering. Fall damage causes Prone on landing (181–182, 188).

## Rests and time

- Short Rest (187) requires 1 HP at the start, one hour at most lightly active, including watch. Initiative, casting above cantrip level or taking damage removes all benefits. Choose each Hit Die separately after seeing prior results. Heal at least 1 per die after Constitution, up to maximum HP. Apply specific resource recovery.
- Long Rest (185) starts at 1 or more HP and at least 16 hours after the last completed Long Rest. Any creature can rest. Require at least eight hours including six asleep and at most two lightly active. The same interruptions apply, plus an hour of walking or exertion. After at least an hour, interruption gives Short Rest benefits. Immediate resumption adds an hour per interruption. Restore reduced maximum HP and ability scores, missing HP and spent Hit Dice. Remove one eligible Exhaustion level and apply feature recovery.
- HP and dice (17–18, 22–23, 25, 183) give one class die per level, pooling like sizes and retaining distinct sizes. Monsters can have dice. Temporary HP expire when depleted or on Long Rest completion. They cannot meet the starting HP requirement. Stable recovery is separate.
- Sleep (85, 184–185, 191) applies Unconscious and its consequences above. Elf Trance allows four hours of conscious meditation, removes the need for sleep and protects against magical sleep. The 16-hour interval remains.
- Exhaustion (59, 180–181, 185, 189, 192, 194) normally decreases by one on return from death. Ranger Tireless permits Short Rest relief. Below half water adds a level at day end. Some food below half requires DC 10 Constitution or a level. No food adds one daily from day five. Each deprivation blocks removal of its levels until full needs are met. Suffocation adds a level per turn end, cleared on breathing. Sewer Plague with Exhaustion halves Hit Die healing and blocks Long Rest HP and Exhaustion recovery. Dawn saves remain separate.
- Time (12–13, 106, 192) counts about six seconds per round across all turns. Track round, minute and hour durations and minute/hour/day travel. Mounts can double pace for one hour then require a rest before repeating. Each completed travel hour past eight prompts a Constitution save per traveler against 10 plus extra hours or a level of Exhaustion.
- Cross-references include separate identification and attunement rests, contact, interruption and cursed item limits (102–103), spell slots, Pact Magic and Paladin Channel Divinity (104, 71, 54), monster daily and recharge rules (257) and separate dawn charges (242). No general missed-sleep penalty, daily Short Rest limit or explicit overlapping interruption algorithm was found.

## Independent implementation review · 2026-12-21

inventory_review checked the source inventories and implementation. The review identified missing Hide and grapple separation checks, ambiguity about the interval between Long Rests and exertion, and poison penalties that remained disabled when Petrified was itself suppressed. Added the checks, clarified the prompts and fixed suppression. The reviewer confirmed the corrections and ran 37 passing condition and dashboard cases. Eligibility for a separate transfer of excess Inspiration to a dead party member remains an open question under decision 005.

This review covers the changes above. Neither inventory has final sign-off.
