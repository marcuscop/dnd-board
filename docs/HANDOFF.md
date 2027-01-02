# Resume gameplay development

Work on `dev`. Inspect `git status -sb`, `git worktree list` and recent commits first. If another worktree already has `dev`, use that checkout and preserve unrelated edits. Refresh this handoff when the next task changes. The [rules ledger](../coverage/README.md) owns the detailed status.

## Delivery cadence

Run `npm run test:local` after each batch. Once local checks and independent review pass, commit and push to `dev`, verify the remote SHA and continue immediately. Check previous GitHub Actions runs for `dev` when resuming, between batches and periodically during longer work. Follow up on failures by commit. A pending run can carry across sessions. Follow AGENTS.md for delivery and require passing CI and PR checks before merging into `main` at a phase boundary.

## Current work

Phase 2 · [Ammunition](decisions/156-ammunition.md). See the [inventory](../coverage/reviews/ammunition-source.md) and [review](../coverage/reviews/ammunition-review.md). Provisionally pool ordinary inventory shots per shooter in their most recent fight with shots. The DM confirms one minute and the recovered mix within half rounded down. The next fight’s first shot replaces the opportunity. Keep table recovery for out-of-initiative shots and explicit trackers. Existing quantities count pieces. DM grants and purchases supply packs of twenty. Check the Ammunition CI run.

Phase 2 · [Loading](decisions/155-loading.md). See the [inventory](../coverage/reviews/loading-source.md) and [review](../coverage/reviews/loading-review.md). Prefer the oldest compatible unfinished action. Provisionally identify improvised objects by DM-approved name, ignoring case and repeated whitespace. Legacy saves have no firing history for an unfinished action. The DM confirms object identity and handling. CI passed on 4205140 and 6ddb536.

Phase 2 · [Improvised weapons](decisions/154-improvised.md). See the [inventory](../coverage/reviews/improvised-source.md) and [review](../coverage/reviews/improvised-review.md). Provisionally use Strength in melee, Dexterity on ordinary throws and no inherited properties. The DM confirms access, damage type or equivalent per use. Keep physical handling, unlisted equivalents and special grants separate.

Phase 2 · [Melee reach](decisions/153-melee-reach.md). See the [inventory](../coverage/reviews/melee-reach-source.md) and [review](../coverage/reviews/melee-reach-review.md). Provisionally allow optional whole-foot measurements for targeted melee attacks. The DM judges unmeasured reach, departures and exceptional attacks. CI passed on 3579f5c after the Fear browser fix.

Phase 2 · [Weapon range](decisions/152-weapon-range.md). See the [inventory](../coverage/reviews/weapon-range-source.md) and [review](../coverage/reviews/weapon-range-review.md). Provisionally require a target and whole-foot distance before spending for ranged modes with catalog limits. The table handles unclassified weapons and specific exceptions. Six weapons missing from the catalog remain for the catalog pass.

Phase 2 · [Ranged attacks in close combat](decisions/151-nearby-enemy.md). See the [source](../coverage/reviews/nearby-source.md) and [review](../coverage/reviews/nearby-review.md). Provisionally use a DM-selected enemy per attack, with table confirmation for sight, distance, hostility, off-sheet enemies and exceptions. The Player’s Handbook feat exceptions still need their own source audit.

Phase 2 · [Cover](decisions/150-cover.md). See the [inventory](../coverage/reviews/cover-source.md) and [review](../coverage/reviews/cover-review.md). Provisionally use recorded cover unless the DM replaces it for this origin and recipient. Keep geometry, separate damage cards, paths outside shared targeting and individual exceptions with the table.

Phase 2 · [Influence](decisions/149-influence.md). See the [source](../coverage/reviews/influence-source.md) and [review](../coverage/reviews/influence-review.md). Provisionally ask the DM for each public NPC request, record the outcome and time failed approaches against tracked campaign seconds. The DM distinguishes different approaches, supplies unknown charm sources and retains control of relationships. Keep specific spells and items separate.

Phase 2 · [Hide and Search](decisions/148-hide.md). See the [inventory](../coverage/reviews/hide-source.md) and [review](../coverage/reviews/hide-review.md). Provisionally protect the existing DC while hidden and treat Verbal components as audible on committed declaration. The table supplies geometry, passive awareness, incidental noise, disclosure and enemies. Keep Ready Hide, Haste, Stealth Attack and individual source exceptions open.

Phase 2 · [Attack visibility](decisions/147-attack-visibility.md). See the [source](../coverage/reviews/attack-visibility-source.md) and [review](../coverage/reviews/attack-visibility-review.md). The DM resolves each direction separately on request. Keep Blinded’s independent attack modifiers under Blindsight per 030. A guess at an empty location rolls and misses. The table tracks location and disclosure.

Phase 2 · [Sight-dependent checks](decisions/146-sight.md). See the [inventory](../coverage/reviews/sight-source.md) and [review](../coverage/reviews/sight-review.md). The table confirms the necessary cues, effective obscuration and Blindsight facts for each attempt. Provisionally bypass obscuration with applicable Blindsight and keep independent opacity under personal immunity or suppression. Continue to spend an attempted tool action on automatic failure.

Phase 2 · [Hearing and Deafened](decisions/145-hearing.md). See the [inventory](../coverage/reviews/hearing-source.md) and [review](../coverage/reviews/hearing-review.md). The table declares an indispensable sound cue. Provisionally spend an attempted tool action on automatic failure and retain roll-only benefits. Other cues can still support Perception.

Phase 2 · [Speech and Verbal components](decisions/144-incapacitated-speech.md). See the [inventory](../coverage/reviews/incapacitated-speech-source.md) and [review](../coverage/reviews/incapacitated-speech-review.md). The DM separately records a blocked voice. Provisionally require Verbal components on ritual continuation. The table handles unstructured communication and the cause and duration of voice loss.

Phase 2 · [Incapacitation and Concentration](decisions/143-incapacitation-focus.md). See the [inventory](../coverage/reviews/incapacitation-focus-source.md) and [review](../coverage/reviews/incapacitation-focus-review.md). Provisionally skip a damage save when an effective condition already breaks Concentration in the same resolution. Check source-specific triggers and waivers with their individual features.

Phase 2 · [Ordinary sleep and knockout recovery](decisions/142-sleep-knockout.md). See the [inventory](../coverage/reviews/sleep-knockout-source.md) and [review](../coverage/reviews/sleep-knockout-review.md). Provisionally require DM confirmation of recorded knockout time before an interruption. Use the shortest shared duration among selected knockout rests. Waking from ordinary sleep remains separate.

Phase 2 · [Awareness while Unconscious](decisions/141-unconscious-awareness.md). See the [inventory](../coverage/reviews/unconscious-awareness-source.md) and [review](../coverage/reviews/unconscious-awareness-review.md). Provisionally treat Perception as noticing surroundings. The table applies awareness limits to other sensory tasks. Keep the shared board and history accessible.

Phase 2 · [Unconscious and loss of grip](decisions/140-unconscious-grip.md). See the [inventory](../coverage/reviews/unconscious-grip-source.md) and [review](../coverage/reviews/unconscious-grip-review.md). Recovery leaves dropped items in Carried. Retain the provisional strapped shield convention. Location and retrieval stay with the DM.

Phase 2 · [Forced release](decisions/139-forced-drop.md). See the [inventory](../coverage/reviews/forced-drop-source.md) and [review](../coverage/reviews/forced-drop-review.md). Fear releases held gear on initial failure independently of Frightened immunity. Under 095 use Carried, provisionally retain strapped shields and leave location and retrieval to the DM.

Phase 2 · [Fear saves at turn end](decisions/138-escape-saves.md). See the [inventory](../coverage/reviews/escape-save-source.md) and [review](../coverage/reviews/escape-save-review.md). Table confirms sight. Provisionally apply the higher DC then newest, once before other end effects, skipping suppressed turns.

Phase 2 · [Compulsory Dash](decisions/137-compulsory-dash.md). See the [inventory](../coverage/reviews/compulsory-dash-source.md) and [review](../coverage/reviews/compulsory-dash-review.md). Confirm the safest route on End Turn. DM adjudicates blocked or conflicting routes. Provisionally accept any paid Dash on that turn. See 138 for repeat saves and 139 for drops.

Phase 2 · [Spell movement](decisions/136-spell-movement.md). See the [inventory](../coverage/reviews/spell-movement-source.md) and [review](../coverage/reviews/spell-movement-review.md). Provisionally use 100 shared rounds for ten minutes. The table handles the Woodland Emanation and movement outside initiative. Existing condition markers do not create a casting.

Phase 2 · [Timed Jump](decisions/135-timed-jump.md). See the [inventory](../coverage/reviews/timed-jump-source.md) and [review](../coverage/reviews/timed-jump-review.md). Provisionally count ten shared round advances including the first wrap. Old untimed Jump grants start with ten anonymous rounds. The table confirms touch, willingness and clear paths.

Phase 2 · [Fixed jump payment](decisions/134-fixed-jump.md). See the [inventory](../coverage/reviews/fixed-jump-source.md) and [review](../coverage/reviews/fixed-jump-review.md). Provisionally double the fixed maximum with focused Step of the Wind, keep the base payment and apply movement surcharges per actual foot.

Phase 2 · [Continuous protection](decisions/133-continuous-descent.md). See the [inventory](../coverage/reviews/continuous-descent-source.md) and [review](../coverage/reviews/continuous-descent-review.md). Provisionally require uninterrupted wear from the trigger and ask the DM to choose among conflicting rates. Keep special flight endpoints separate.

Phase 2 · [Delayed impact](decisions/132-delayed-impact.md). See the [inventory](../coverage/reviews/delayed-impact-source.md) and [review](../coverage/reviews/delayed-impact-review.md). Provisionally bind Slow Fall at the initial drop, allow liquid entry on an available Reaction at impact and confirm damage adjustment order with the turn controller.

Phase 2 · [Independent timed protection sources](decisions/131-descent-sources.md). See the [inventory](../coverage/reviews/descent-sources-source.md) and [review](../coverage/reviews/descent-sources-review.md). Landing provisionally ends all overlapping grants for that creature. Preserve unattributed legacy timers and separate DM corrections from caster dismissal.

Phase 2 · [Multi-target Reaction declarations](decisions/130-fall-reaction.md). See the [inventory](../coverage/reviews/fall-reaction-source.md) and [review](../coverage/reviews/fall-reaction-review.md). Confirm the trigger and geometry before impact. Provisionally require one to five named recipients for grouped Feather Fall. Manual rolls support a single assignment.

Phase 2 · [Timed descent](decisions/129-timed-fall.md). See the [inventory](../coverage/reviews/timed-fall-source.md) and [review](../coverage/reviews/timed-fall-review.md). Provisionally take the first step immediately and one per elapsed round. Confirm impact separately after expiry. Legacy active protection starts at full duration.

Phase 2 · [Slow Fall](decisions/128-slow-fall.md). See the [inventory](../coverage/reviews/slow-fall-source.md) and [review](../coverage/reviews/slow-fall-review.md). One immediate landing provisionally has one Reaction choice before damage. Keep multi-round falls and Reaction refresh during descent open.

Phase 2 · [Acrobatic Movement](decisions/127-acrobatic-movement.md). See the [inventory](../coverage/reviews/acrobatic-movement-source.md) and [review](../coverage/reviews/acrobatic-movement-review.md). Use ordinary Speed provisionally. Confirm support, interruptions, actual fall distance and hazards with the table. Keep liquid entry separate from submersion.

Phase 2 · [Conditional Speed increases](decisions/126-unarmored-movement.md). See the [inventory](../coverage/reviews/unarmored-movement-source.md) and [review](../coverage/reviews/unarmored-movement-review.md). Apply both conditional class increases once before temporary adjustments and load caps. Preserve earlier Dash grants. Keep armor Strength penalties separate.

Phase 2 · [Step of the Wind](decisions/125-step-wind.md). See the [inventory](../coverage/reviews/step-wind-source.md) and [review](../coverage/reviews/step-wind-review.md). Preserve the ordinary movement budget and manual placement of paired travelers. Apply the jump multiplier before standing rounding. Keep fixed magical jumps and Fleet Step open.

Phase 2 · [Patient Defense](decisions/124-patient-defense.md). See the [inventory](../coverage/reviews/patient-defense-source.md) and [review](../coverage/reviews/patient-defense-review.md). In initiative keep free and Focus options separate. Use independent durations and defer the checkpoint through Inspiration and temporary HP decisions.

Phase 2 · [Shared Extra Attack](decisions/123-extra-attack.md). See the [inventory](../coverage/reviews/extra-attack-source.md) and [review](../coverage/reviews/extra-attack-review.md). Keep the highest qualifying class count, ordinary controls for remaining strikes and own-turn Ready timing. Keep pact weapons, additional replacements and specific limits separate.

Phase 2 · [Flurry of Blows](decisions/122-flurry.md). See the [inventory](../coverage/reviews/flurry-source.md) and [review](../coverage/reviews/flurry-review.md). Keep one Focus and Bonus Action payment and separate strike choices. Preserve paid parts across reload. Provisionally finish or abandon the sequence before voluntary travel. Free play expires remaining strikes when time advances or initiative starts. Keep Open Hand Technique, Fleet Step and other hit riders separate.

Phase 2 · [Bonus Unarmed Strike](decisions/121-bonus-strike.md). See the [inventory](../coverage/reviews/bonus-strike-source.md) and [review](../coverage/reviews/bonus-strike-review.md). Keep ordinary timing by default and Martial Arts equipment checks at use. Preserve the Bonus Action on delayed roll metadata. Keep bespoke attacks, special anatomy, shared Slow and Haste restrictions, Stunning Strike, Empowered Strikes and Punch and Grab open.

Phase 2 · [Light follow-ups](decisions/120-light-follow.md). See the [inventory](../coverage/reviews/light-follow-source.md) and [review](../coverage/reviews/light-follow-review.md). Keep the distinct wielded instance check in either hand. Nick remains open pending mastery selection, a ruling on the weapon carrying Nick and a shared once-per-turn allowance. Retain separate coverage for multiple openers, swaps, Loading and ammunition.

Phase 2 · [Martial Arts rolls](decisions/119-martial-rolls.md). See the [inventory](../coverage/reviews/martial-rolls-source.md) and [review](../coverage/reviews/martial-rolls-review.md). Retain standard defaults, separate ability and die choices and exclusions for bespoke effects provisionally.

Phase 2 · [Martial Arts DCs](decisions/118-martial-dc.md). See the [inventory](../coverage/reviews/martial-dc-source.md) and [review](../coverage/reviews/martial-dc-review.md). Keep original escape DCs and exclusions for unclassified weapons provisional.

Phase 2 · [Grapple and Shove size eligibility](decisions/117-strike-size.md). See the [inventory](../coverage/reviews/strike-size-source.md) and [review](../coverage/reviews/strike-size-review.md). Keep table confirmation on ordinary submission for missing sizes and reach provisional.

Phase 2 · [Moving grappled creatures](decisions/116-held-movement.md). See the [inventory](../coverage/reviews/hold-source.md) and [review](../coverage/reviews/hold-review.md). Adding a surcharge for each nonexempt passenger remains provisional. The DM adjudicates reach, placement and weight.

Phase 2 · [Carrying capacity](decisions/115-carrying-capacity.md). See the [inventory](../coverage/reviews/load-source.md) and [review](../coverage/reviews/load-review.md). Keep owner and DM load reports, size confirmation, combined weights and stopping for an invalidated load provisional.

Phase 2 · [Drawn vehicles](decisions/114-drawn-vehicles.md). See the [inventory](../coverage/reviews/draft-source.md) and [review](../coverage/reviews/draft-review.md). Keep land vehicle pace, DM-confirmed teams, payload, route and passenger Speed rulings provisional.

Phase 2 · [Waterborne travel](decisions/113-waterborne.md). See the [inventory](../coverage/reviews/vessel-source.md) and [review](../coverage/reviews/vessel-review.md). Keep the shared voyage day, DM-confirmed crew and duration, passenger saves and wind, towing and current assumptions provisional.

Phase 2 · [Sustained high Speed travel](decisions/112-sustained-speed.md). See the [inventory](../coverage/reviews/speed-source.md) and [review](../coverage/reviews/speed-review.md). Keep effective Speed, duration and daily rounding across consecutive matching stages provisional. Specific travel rates and automatic source eligibility remain open.

Phase 2 · [Travel Terrain checks](decisions/111-travel-checks.md). See the [inventory](../coverage/reviews/travel-checks-source.md) and [review](../coverage/reviews/travel-checks-review.md). Keep predominant terrain, skill defaults and private encounter distance provisional. Waterborne remains open.

Phase 2 · [Strong Wind](decisions/110-strong-wind.md). See the [inventory](../coverage/reviews/wind-source.md) and [review](../coverage/reviews/wind-review.md). Keep attacker exposure, dense fog concealment, sandstorm confirmation, open flames and the assisted flight boundary provisional.

Phase 2 · [Heavy Precipitation](decisions/109-precipitation.md). See the [inventory](../coverage/reviews/rain-source.md) and [review](../coverage/reviews/rain-review.md). Keep the open Lamp and protected Lantern classifications, ordinary Burning, blocked relighting and retained Oil duration provisional.

Phase 2 · [Thin Ice](decisions/108-thin-ice.md). See the [inventory](../coverage/reviews/thin-source.md) and [review](../coverage/reviews/thin-review.md). Keep private limits, one reported square per party character, dousing and continuous Frigid Water timing provisional.

Phase 2 · [Slippery Ice](decisions/107-slippery-ice.md). See the [inventory](../coverage/reviews/ice-source.md) and [review](../coverage/reviews/ice-review.md). Keep the independent entry and turn-start triggers, shared patch limit, DM-reported placement and timing after Burning provisional.

Phase 2 · [Extreme heat and cold](decisions/106-temperature.md). See the [inventory](../coverage/reviews/weather-source.md) and [review](../coverage/reviews/weather-review.md). Keep consecutive minutes, water resetting heat, protected hours counting toward escalation and DM confirmation of shelter and gear provisional.

Phase 2 · [Daily food and water](decisions/105-daily-supplies.md). See the [inventory](../coverage/reviews/supply-source.md) and [review](../coverage/reviews/supply-review.md). DM reports consumption by party character. Keep daily boundaries, simultaneous ordering, separate recovery restrictions and within-day full intake provisional.

Phase 2 · [Extended travel](decisions/104-extended-travel.md). See the [inventory](../coverage/reviews/march-source.md) and [review](../coverage/reviews/march-review.md). Retain the provisional manual day boundary, whole-minute effective thresholds and DM-confirmed acclimation. The roadmap now schedules combat from hostile declarations for Phase 9 with relationship and interaction support in 11–12.

Phase 2 · [Overland travel pace](decisions/103-travel-pace.md). See the [inventory](../coverage/reviews/pace-source.md) and [review](../coverage/reviews/pace-review.md). The DM opens and finishes one stage in Settings. Preserve the provisional Arctic cap, half-Speed precedence, eight-hour day column and shared mounted hour pending feedback.

Phase 2 · [Shared recorded time](decisions/102-elapsed-time.md). See the [inventory](../coverage/reviews/clock-source.md) and [review](../coverage/reviews/clock-review.md). The DM adds elapsed minutes in Settings. Count completed rounds, recorded rest stretches and manual time once. Preserve turn anchors during initiative and leave unreported time to the DM.

Phase 2 · [Long Rest activity](decisions/101-rest-activity.md). See the [inventory](../coverage/reviews/watch-source.md) and [review](../coverage/reviews/watch-review.md). The DM reports total light activity including watch. Count other rested minutes as sleep. Trance is available to a selected group sharing the meditation duration. Keep simultaneous finish times, watch during meditation and magical sleep separate.

Phase 2 · [Long Rest interval](decisions/100-rest-interval.md). See the [inventory](../coverage/reviews/interval-source.md) and [review](../coverage/reviews/interval-review.md). Track each party character’s wait from completion to start, counting confirmed rest stretches and combat rounds. The DM corrects elapsed time under Long Rest → Outcome. Older saves begin without an inferred wait.

Phase 2 · [Sequential Hit Dice](decisions/099-hit-dice.md). See the [inventory](../coverage/reviews/hit-dice-source.md) and [review](../coverage/reviews/hit-dice-review.md). The DM can invite one roll at a time. Finish each character after Inspiration and the HP preview. Preset counts remain available.

Phase 2 · [Rest interruptions](decisions/098-rest-timing.md). See the [inventory](../coverage/reviews/rest-timing-source.md) and [review](../coverage/reviews/rest-timing-review.md). The DM reports the participants, interruption and rested minutes. Only a fresh uninterrupted hour qualifies for another Short Rest benefit. Immediate resumption adds an hour. Keep automated clock triggers, actual start records, individual timelines and exceptional durations open.

Phase 2 · [Natural sleep and waking](decisions/097-natural-sleep.md). See the [inventory](../coverage/reviews/sleep-source.md) and [review](../coverage/reviews/sleep-review.md). The DM records sleep separately from one-step rests for characters and public NPCs. Waking preserves Prone and independent causes of Unconscious. Preserve live conditions and zero HP while dying on level changes. Keep awareness, general drops, magical sleep and Trance open.

Phase 2 · [Charged item timing](decisions/096-item-activation.md). See the [source inventory](../coverage/reviews/activation-source.md) and [review](../coverage/reviews/activation-review.md). Use existing content to exercise missing shared rules. Fast Hands now covers managed kits and chimes. Both use Quick search and DM review. Leave individual item behavior including [Ioun Stone orbit](../coverage/reviews/awareness-source.md) and [Weapon of Warning](../coverage/reviews/initiative-gear-source.md) for Phase 10. Retain their audits. General sleep, waking, timing and modifiers remain Phase 2 work.

Phase 2 · [Held equipment](decisions/095-held-gear.md). See the [source addendum](../coverage/reviews/held-gear-source.md) and [review](../coverage/reviews/held-gear-review.md). The DM can grant a Sentinel Shield. A Rod of Alertness requires an authored instance with attunedTo. Both use the normal equipment controls and grant Advantage on Initiative and Wisdom (Perception) while eligible.

**Provisional assumptions.** A shield stays strapped while Unconscious and regains its grip on waking. The rod drops to the carried slot and requires retrieval. Use 2 lb. for the rod. Keep shield action costs, general item drops and attunement, rod spells and aura open.

Phase 2 · [Optional Initiative recovery](decisions/094-optional-recovery.md). See the [inventory](../coverage/reviews/optional-recovery-source.md) and [review](../coverage/reviews/optional-recovery-review.md). The DM records each player’s choice for Persistent Rage or Uncanny Metabolism. Perfect Focus applies automatically when eligible. Resolve all Heroic Inspiration decisions before publishing results.

**Provisional assumptions.** Require at least one spent Focus Point for Uncanny Metabolism. Roll healing in the app even when Initiative totals come from the table. Leave ongoing Rage and other activations open.

Phase 2 · [Barbarian and Monk foundations](decisions/093-martial-foundations.md). See the [inventory](../coverage/reviews/martial-base-source.md) and [review](../coverage/reviews/martial-base-review.md). Authored sheets now support Rage and Focus counters, rest recovery, Hit Dice, default saves, armor and weapon training, Unarmored Defense choices and Feral Instinct.

**Provisional assumptions.** Retain nonempty authored saving throw lists and custom resource policies. Keep both classes out of the builder until playable. Skill and tool choices, progression, Rage activation, Martial Arts, movement bonuses and other class features remain open.

Phase 2 · [Class pools on Initiative](decisions/092-initiative-pools.md). See the [inventory](../coverage/reviews/initiative-pools-source.md) and [review](../coverage/reviews/initiative-pools-review.md). Bardic Inspiration and Wild Shape track owner balances, rest recovery and automatic thresholds after confirmed Initiative rolls. Sheet adjustments now wait for pending decisions and roll back on save failure.

**Provisional assumptions.** Superior Inspiration respects the normal maximum even when it is one. Honor custom tracker policies. Granting dice, transformations and optional slot conversions remain open.

Phase 2 · [First-round turns](decisions/091-opening-turns.md). See the [inventory](../coverage/reviews/thief-turn-source.md) and [review](../coverage/reviews/opening-turns-review.md). The DM can record Thief’s Reflexes at setup and order ties. Both turns use the same participant with a fresh turn ID. Round two returns to the ordinary roster.

**Provisional assumptions.** Confirm the player’s choice before Start. Use final Initiative after swaps. Do not add new grants during combat. Preserve accepted placements on removal, recalculate after other order changes and never repeat a spent extra turn.

Phase 2 · [Remaining uses](decisions/090-charges.md). See the [display inventory](../coverage/reviews/charge-source.md) and [review](../coverage/reviews/charge-review.md). Both headers show party Short Rests. Sheet popups show turn balances, spell slots and tracked resources. New tracker types belong in the shared display.

**Provisional assumptions.** Count completed party rests. An optional DM target indicates rests left and never blocks resting. Use the recorded history for older campaigns. Keep individual balances off the cards for now.

Phase 2 · [Initiative recovery](decisions/089-initiative-recovery.md). See the [inventory](../coverage/reviews/initiative-features-source.md) and [review](../coverage/reviews/initiative-recovery-review.md). Improve Fate recovers when the roll batch finishes, including any Inspiration choices. Fixed scores and combat start leave spent uses alone.

**Provisional assumptions.** The DM can confirm final physical rolls for selected creatures. Each confirmation is a new roll. Only confirmed rollers recover, interrupt tracked knockout rest and qualify for precombat exchanges together. In-app rulings stay queued. Leave the 2d4 adjustment at the table.

Phase 2 · [Initiative features](decisions/088-initiative-features.md). See the [inventory](../coverage/reviews/initiative-features-source.md) and [review](../coverage/reviews/initiative-features-review.md). Champion 3 grants Initiative Advantage. Alert holders can decline proficiency and swap totals with willing allies before combat. The DM confirms the final order.

**Provisional assumptions.** Use the final rolled totals after Inspiration. Each holder can initiate once, in the order chosen at the table. Fixed scores include net Advantage but omit Alert proficiency and swaps. Open drafts expire on restart. Keep other sources and Initiative triggers open.

Phase 2 · [Combat order](decisions/087-combat-order.md). Compare the [inventory](../coverage/reviews/order-source.md) with the [review](../coverage/reviews/order-review.md). Setup identifies tie authority and flags manual order. Encounter writes roll back on failed saves and wait for unrelated decisions. During a Reaction prompt the DM can still correct that responder’s Reaction balance. The delayed join test reproduces and fixes the browser failure on b327e1c.

**Provisional assumptions.** The DM still records table decisions, including overrides. Browser edits require the same turn. Older clients may omit the stamp. Automatic simultaneous effects and Initiative features remain Partial.

Phase 2 · [Occupied spaces](decisions/086-occupied.md). See the [inventory](../coverage/reviews/space-source.md) and [review](../coverage/reviews/space-review.md). Search for occupied space and mark a crossing in travel. The DM can use overlapping squares by End Turn to resolve involuntary overlap. Ordinary End Turn remains one click.

**Provisional assumptions.** Allow passage at a difference of two or more sizes. Confirm the largest occupant and apply Prone before other end effects. Keep special sharing permissions, removal and simultaneous ordering with the table.

Phase 2 · [Difficult Terrain](decisions/085-terrain.md). Compare the [inventory](../coverage/reviews/terrain-source.md) and [review](../coverage/reviews/terrain-review.md). Search for terrain or dragging on the quick bar. The movement preview shows the maximum distance, costs and projected remainder for a uniform segment. Approval and History distinguish individual costs. An Athletics check alone spends nothing.

**Provisional assumptions.** Keep the combined surcharge in 052 and the shared expenditure in 051. The DM confirms where costs apply, including dragging exemptions. Switching speeds retains all earlier costs and the original Dash grants.

Phase 2 · [Tool outcomes](decisions/084-tool-outcomes.md). See [inventory](../coverage/reviews/outcome-source.md) and [review](../coverage/reviews/outcome-review.md). The 16 previously Partial rows under 071–074 are complete for assisted play. Nine information checks distinguish private DM answers from inconclusive failures. Track unworn pairs with the holder and apply Advantage only when worn. Token deletion waits for pending checks and rolls back on failed writes.

**Provisional assumptions.** Keep multiple pairs, one worn per creature. The DM confirms changes of wearer and may assign a pair to a private NPC. Use public names for pairs. Resolve off-board facts and effects at the table.

Phase 2 · [Contested checks](decisions/083-contested-checks.md). Compare the [inventory](../coverage/reviews/nested-source.md) and [review](../coverage/reviews/nested-review.md). Reproduced and fixed the missing defender prompt in Grappling Strike. Both checks now use ordinary check interactions and resume the parent action. The owner and DM see the dice and total before answering.

**Provisional assumptions.** Keep the existing Inspiration then check interaction ordering and the additional pair choice when applicable. The SRD covers neither Lucky nor Grappling Strike. Leave their publication audits open. Review other event paths independently.

Phase 2 · [Thieves’ Tools](decisions/082-thieves-tools.md). Compare [locks and traps](../coverage/reviews/thieves-source.md), [tools](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/thieves-review.md). Standard Locks and Manacles apply Sleight of Hand automatically. The catalog audit now tests missing equipment, confirmation and outcomes for all 58 listed tasks across 37 tools.

**Provisional assumptions.** Use a public mechanism label. The DM confirms access, magical protections and applicability of the general trap rule. Treat a qualifying Bonus Action with Sleight of Hand as the named Fast Hands option and other choices as Use an Object. Track specific traps, binding, escape, keys and spells separately.

Phase 2 · [Musical Instruments](decisions/081-instruments.md). Compare [instruments](../coverage/reviews/instrument-source.md), [tools](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/instrument-review.md). All ten variants support distinct stock and proficiency. A known tune uses Charisma DC 10 and improvisation uses Charisma DC 15.

**Provisional assumptions.** Require a matching carried instrument, a free hand and a public label. Confirm familiarity for a known tune. The DM judges playing conditions and any audience response. Keep Bard spell focus and class choices separate.

Phase 2 · [Gaming Sets](decisions/080-gaming-sets.md). Compare [gaming](../coverage/reviews/gaming-source.md), [tools](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/gaming-review.md). Each of four variants uses its own proficiency. Select another participant by card or sheet for Wisdom DC 10. Winning the game uses Wisdom DC 20 without a participant.

**Provisional assumptions.** Accept a matching carried set or explicit confirmation of shared access. A dash adds no tracked weight. Keep private participant identification, the answer about cheating and any stakes at the table.

Phase 2 · [Disguise Kit makeup](decisions/079-makeup.md). Compare [makeup](../coverage/reviews/makeup-source.md), [tools](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/makeup-review.md). Choose a wearer by card or sheet, give the makeup a public label and resolve Charisma DC 10.

**Provisional assumptions.** Support self and other public player characters directly. Leave other recipients, reach, duration and further impersonation checks to the DM. Makeup alone grants no Costume benefit.

Phase 2 · [Writing tools](decisions/078-writing.md). Compare [writing](../coverage/reviews/writing-source.md), [tools](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/writing-review.md). Calligrapher’s Supplies add protective flourishes. A Forgery Kit copies another person’s handwriting or a wax seal in separate actions.

**Provisional assumptions.** Declare 1–10 words for handwriting. The table decides word boundaries, protective effects and acceptance. Keep text and seal details private. Only enter a public label.

Phase 2 · [Sealing, prying and Crowbar leverage](decisions/077-prying.md). Compare [objects](../coverage/reviews/pry-source.md), [tools](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/prying-review.md). Carpenter’s Tools seal or pry open a door or container. Smith’s Tools only pry. Opt in to Crowbar Advantage for qualifying Strength checks on the sheet or Quick action.

**Provisional assumptions.** One free hand suffices if the DM confirms the kit and Crowbar can be used together. The DM assesses leverage, access and protections, then applies the outcome. Record public names and results only.

Phase 2 · [Mapping and navigation](decisions/076-navigation.md). Compare [maps](../coverage/reviews/map-source.md), [tools](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/navigation-review.md). Draft a small-area map, plot a course or stargaze. Confirm accurate Map consultation on each qualifying Wisdom (Survival) wayfinding check for +5.

**Provisional assumptions.** Confirm a small area and visible stars at the table. History records a public label and result. The DM supplies geographic details and decides accuracy, coverage, shared access and travel pace. Keep Craft separate.

Phase 2 · [Designs, repairs and stonework](decisions/075-artisan-work.md). Compare [tools](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/artisan-review.md). Six checks across five kits. Specify the public work, choose a symbol or hole for masonry and confirm prior sight for painting or Tiny size for sewing. Validate task fields before proposing.

**Provisional assumptions.** Apply the access and free hand ruling from 071. Keep descriptions and final results public. The DM applies physical changes to the scene.

Phase 2 · [Tinker’s Tools](decisions/074-tinkers-tools.md). Compare [tools](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/tinkering-review.md). Assemble a named Tiny item in Quick action or on the sheet. The one-minute timer travels with the item through Give. DM can enter elapsed seconds per item from Inventory outside initiative.

**Provisional assumptions.** Count six seconds per round change including a partial first round, and expire at completed rest. The table determines scrap, weight and function. No automatic catalog powers or weight.

Phase 2 · [Cobbler’s Tools](decisions/073-cobblers-tools.md). Compare [tools](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/footwear-review.md). Choose a wearer by card or sheet. The DM can transfer or remove a modified pair. Apply Advantage to the next Dexterity (Acrobatics) check even when canceled.

**Provisional assumptions.** One distinctly named worn pair per character. Confirm reach and wear at the table. Decision 084 extends tracking to unworn pairs and NPCs. Decision 083 resolved the missing defender check prompt.

Phase 2 · [Food, drink and object checks](decisions/072-sample-tools.md). Compare the [inventory](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/sample-tools-review.md). Seven more carried tools support nine named sample tasks through the quick bar and sheet. Recheck on targeted and full approval.

**Provisional assumptions.** Reuse 071’s free hand and table confirmation. Keep sample names public and answers with the DM. Improving flavor does not make food safe.

Phase 2 · [Tool tasks and Alchemist’s Supplies](decisions/071-tool-utilize.md). Compare [tools](../coverage/reviews/utilize-source.md) and [review](../coverage/reviews/utilize-review.md). Utilize tasks are searchable on the quick bar and available through Tool for checks. Full review shows task, cost and DC. Alchemist’s Supplies also use targeted review. Allow Fast Hands on listed tasks. Resolve ground Oil only after the final successful check.

**Provisional assumptions.** Confirm access, free hand, materials and skill relevance for Alchemist’s Supplies. DM resolves sample knowledge and off-board fires. Other tool access and outcomes remain assisted. Reliable Talent needs separate work.

Phase 2 · [Tinderbox fires](decisions/070-tinderbox.md). Compare [lighting](../coverage/reviews/light-source.md), [Oil](../coverage/reviews/oil-source.md) and [review](../coverage/reviews/tinderbox-review.md). Choose an exposed Oil square or another public location from Quick action or the sheet. Pay a Bonus Action for exposed fuel. Other fires take a minute.

**Provisional assumptions.** The table confirms reach, exposure and uninterrupted work. Track ten subsequent participant turn starts, then confirm completion with the original tool. Stop, removal and encounter end clear progress. Confirm at least 60 seconds outside initiative. Off-board fires produce a history entry only.

Phase 2 · [Candles and Torches](decisions/069-candles-torches.md). Compare the [inventory](../coverage/reviews/light-source.md) and [review](../coverage/reviews/torch-review.md). Use Lighting to light a single unit from a stack. Equip a lit Torch in either hand for a Simple Melee attack. Refresh sheets after slot changes. Protect completed rests and follow-up decisions even without lit equipment.

**Provisional assumptions.** Preserve one cumulative hour through interrupted burns. The table confirms the cost to snuff a flame. Require a lit, held Torch for 1 fixed Fire on a hit. Allow readied Attack actions. Keep exceptional riders, improvised attacks and automatic ignition open.

Phase 2 · [Lamps and Lanterns](decisions/068-lighting.md). Compare the [inventory](../coverage/reviews/light-source.md) and [review](../coverage/reviews/lighting-review.md). Use Lighting via quick action or sheet. Fuel, hood and flame follow each device. The DM records time outside initiative and external effects. Preserve the pending rest ID across rejected Inspiration responses.

**Provisional assumptions.** Devices start empty with hood raised. Confirm filling cost at the table. Count six seconds on each round change, including a partial first round, and one or eight hours per completed rest. Keep geometry and weather assisted.

Phase 2 · [Ground Oil](decisions/067-ground-oil.md). Compare the [Oil inventory](../coverage/reviews/oil-source.md) and [review](../coverage/reviews/ground-oil-review.md). Pour via Quick action or sheet with a named public square. Confirm ignition and each character’s position from the DM sheet. Lit Oil deals 5 Fire on entry or turn end.

**Provisional assumptions.** One limit per creature per turn across patches. Count two subsequent ends of the ignition actor’s turn, including directed mounts. DM confirms ignition costs separately and handles elapsed time without an anchor. Explicitly mark new turns outside initiative. Keep unlit Oil until removed.

Phase 2 · [Oil coating](decisions/066-oil-coating.md). Compare the [inventory](../coverage/reviews/oil-source.md) and [review](../coverage/reviews/oil-review.md). Throw Oil at a known character within 20 feet, without requiring sight. Failure coats the target for one minute. No immediate damage, ground patch or automatic Burning.

**Provisional assumptions.** Refresh one coating. Count ten subsequent starts of the active actor’s turn. The DM confirms drying outside initiative or when the anchor is absent. Check actual Fire damage before adding 5 to the same damage event ahead of defenses. Repeated events can trigger again.

Phase 2 · [Holy Water](decisions/065-holy-water.md). Compare the [inventory](../coverage/reviews/holy-water-source.md) and [review](../coverage/reviews/holy-water-review.md). Every selected character saves. Only Fiends and Undead take 2d8 Radiant on failure.

**Provisional assumptions.** Continue 063–064’s handling and repeat-use ruling. Use authored creature types and the existing Humanoid default. The DM reviews targeting and geometry. Leave assets, monster traits and noncombat uses open.

Phase 2 · [Acid](decisions/064-acid.md). Compare the [inventory](../coverage/reviews/acid-source.md) and [review](../coverage/reviews/acid-review.md). Throw a vial through the shared Attack replacement. Resolve 2d6 Acid once on failure. Both item throws now skip dice on automatic failure.

**Provisional assumptions.** Keep 063’s free hand and repeat-use ruling for both items. Each throw consumes its own item and attack. Confirm retrieval, sight and geometry at the table. Objects, other gear, class exceptions and spell interruption interactions remain open.

Phase 2 · [Alchemist’s Fire](decisions/063-alchemists-fire.md). Compare the [inventory](../coverage/reviews/alchemists-fire-source.md) and [review](../coverage/reviews/alchemists-fire-review.md). Select a character via quick bar or sheet, replace one attack, charge one flask and resolve the defender’s Dexterity save before the thrower’s damage roll. Apply Burning on failure unless submerged.

**Provisional assumptions.** Require a free hand. Confirm retrieval, sight and path at the table. Allow another flask for each remaining attack. See 064 for repeat use with Acid. Keep object handling, untyped assets and exceptional allowances open. See 066 for Oil coating.

Phase 2 · [Heroic Inspiration on Concentration saves](decisions/062-concentration-inspiration.md). Compare the [inventory](../coverage/reviews/concentration-inspiration-source.md) and [review](../coverage/reviews/concentration-inspiration-review.md). Resolve the owner's choice before applying damage or losing Concentration. Roll general saving throw bonuses and penalties alongside Concentration modifiers. Show the pending total and DC.

**Provisional assumptions.** Keep the existing per-dart damage convention. Treat all dice in a single save as one choice. Keep other reroll features, condition saves after damage, simultaneous grouping and compound damage and healing open.

Phase 2 · [Burning](decisions/061-burning.md). Compare the [inventory](../coverage/reviews/burning-source.md) and [review](../coverage/reviews/burning-review.md). DM confirms ignition, dousing or smothering on character sheets. Submersion puts the fire out. Resolve 1d4 Fire at turn start. Extinguish self spends an Action to roll on the ground and stay Prone, from the sheet or quick bar.

**Provisional assumptions.** Resolve existing turn-start effects first. Track one fire. If already Prone, allow the action at zero Speed when able to roll. Leave turnless timing, automatic ignition sources, objects and exceptional extinguishing effects open.

Phase 2 · [Water exposure](decisions/060-water-exposure.md). Compare the [inventory](../coverage/reviews/underwater-source.md) and [review](../coverage/reviews/exposure-review.md). The DM records elapsed minutes on a character sheet. Keep the two clocks independent. Apply ordinary Exhaustion only after the final failed save. Class-level changes preserve all Exhaustion levels.

**Provisional assumptions.** The table confirms whole minutes, continuous exposure, depth, adaptation and ordering. Stop at the next save boundary. End exposure resets the selected timer. Assets remain outside this workflow.

Phase 2 · [Holding breath and suffocation](decisions/059-breathing.md). Compare the [inventory](../coverage/reviews/underwater-source.md) and [review](../coverage/reviews/breathing-review.md). The DM sets breathing separately from submersion. Turns advance the timer in initiative. Elsewhere the DM reports elapsed rounds. Track suffocation levels through saves and recovery.

**Provisional assumptions.** Count the allowance once per round at the creature’s turn end. Start charging on the next affected turn after the allowance expires. Apply other scheduled end effects first. Reduce suffocation levels first on a general reduction. Keep fractional rounds, specific abilities and simultaneous ordering open.

Phase 2 · [Underwater ranged attacks](decisions/058-underwater-range.md). Compare the [inventory](../coverage/reviews/underwater-source.md) and [review](../coverage/reviews/underwater-range-review.md). Choose the submerged attacker’s weapon mode, select the target and enter distance in feet. The DM can correct distance during review. The sheet uses the same targeting flow. Readied attacks measure at the trigger. Review caught True Strike and Light paths. Both now use the shared range check.

**Provisional assumptions.** Confirm whole feet and mixed trajectories at the table. Spend the attack on an automatic miss without rolling or consuming a reroll. Apply attack triggers such as Light. Keep unclassified weapons, alternate ranges and special miss effects open.

Phase 2 · [Submersion and melee weapons](decisions/057-submersion.md). Compare the [inventory](../coverage/reviews/underwater-source.md) and [review](../coverage/reviews/submersion-review.md). The DM sets Underwater in the affected sheet. Apply Fire resistance to the recipient and melee Disadvantage to qualifying attacks by the submerged attacker. Both rows remain Partial.

**Provisional assumptions.** The DM judges partial immersion. Count a Swim Speed even when current movement is unavailable. Classify Simple and Martial weapons by equipped definition. Track the location through rests, level changes and encounters. Leave unclassified attacks, the specific monster exceptions and targets without sheets open.

GitHub Actions for 7130e03 passed the backend and failed one Chromium check. The riding status matched both the badge and a closing dialog legend. This batch waits for closure and selects the badge. GitHub verified both jobs on b75a72b and f9d2840. GitHub also passed a6c0b0a and b4e651c. 489b41f passed. 66e6b65 and 034a398 passed. 40a5c4c passed. 1dd4c4e passed backend but failed the Counterspell retry alert in Chromium. Reproduced locally with a delayed sheet refresh. This batch shows the error immediately and supersedes any earlier poll before enabling retries. 1c77728 and 7568c0b passed. b0db9f6 and 1bab08d passed. 2dcfaa2 passed. 83ce4df and b9dec4f passed. cef116b passed. 52b98bd and 3f43506 passed. 289b78c passed. ae37736 passed. dcbc9ac, fea8c19 and d33ec35 passed. ae81141, ffc1435 and 51c3051 passed. dfb254f passed. 1b55d8a and d3a0657 passed. d425405 passed. Frontend failed on b327e1c in the pending footwear test. Reproduced the delayed join and fixed it under 087. GitHub verified the fix on e50c3f6. Check the newest dev SHA when resuming.

Phase 2 · [Controlled mounts](decisions/056-controlled-mounts.md). Compare the [inventory](../coverage/reviews/mount-source.md) and [review](../coverage/reviews/controlled-review.md). Confirm training when mounting. Use Direct mount in the rider’s quick bar or sheet to travel, Dash, Disengage or Dodge with the mount’s own resources. Its owner or DM handles private decisions and death saves. Reviewed GitHub Actions for ee6c8ac, 1e43f80 and aee295f, all passed.

**Provisional assumptions.** One controller per mount. Match initiative immediately. Open one Action on first control that round, preserving Reactions and other feature costs. Resolve the rider’s effects first. Released mounts finish their turn and recover their independent slot without a second turn that round. The table handles simultaneous ordering, incapacitated riders, equipment, placement and unusual steeds.

Phase 2 · [Independent riding](decisions/055-independent-mounts.md). Compare the [source inventory](../coverage/reviews/mount-source.md) and [review](../coverage/reviews/ride-review.md). Select Mount a creature on the rider’s turn. Confirm the independent mount by card or on the sheet. Use Dismount or stay mounted to resolve a declared trigger on any turn or to dismount during the rider’s move. Check the latest dev run by SHA on resume.

**Provisional assumptions.** Only character participants qualify. The controller confirms consent, anatomy, distance, unknown sizes and required equipment with the table. Resolve a forced movement save immediately before the move, or declare a knockdown after applying Prone. Place a fallen rider manually. Tracking lasts through initiative. DM correction removes a link without payment. Correct movement or posture separately.

Phase 2 · [Falling and flight loss](decisions/054-falling.md). Compare the [inventory](../coverage/reviews/fall-source.md) and [review](../coverage/reviews/fall-review.md). Use Resolve fall on the affected creature’s sheet or quick bar. Confirm the cause and distance. Choose the landing and any liquid entry Reaction. Check 1e43f80 on resume.

**Provisional assumptions.** Track flight loss on declaration. The table confirms altitude, hover, other causes, prevention and timing. Treat environmental dice as the DM’s hazard roll. Apply the creature’s rerolls to its entry check. Keep special features, spells and items open. The development sandbox is disposable. Use temporary campaigns for tests.

Phase 2 · [Ordinary jumps](decisions/053-jumping.md). Compare the [inventory](../coverage/reviews/jump-source.md) and [review](../coverage/reviews/jump-review.md). Select Long Jump or High Jump on the current sheet or quick bar. Roll for low obstacles first if called for. Mark a Difficult Terrain landing to resolve Acrobatics and payment together. Level changes now roll back on save failure and refresh connected sheets after saving. Frontend passed for aee295f. Check its backend on resume.

**Provisional assumptions.** A fresh approach adds 10 feet on clear ground. For a paid approach the table confirms actual distance immediately beforehand, on foot for High Jump. Track landing difficulty independently of whole-segment terrain costs. Confirm Pole use and adjudicate mixed costs, collision consequences, unusual ranges and exceptional jumps at the table.

Phase 2 · [Climbing and swimming](decisions/052-climb-swim.md). Compare the [source inventory](../coverage/reviews/climb-source.md) and [review](../coverage/reviews/climb-review.md). On the active sheet or quick bar select Climb or Swim. Choose ordinary Speed or the matching speed. The optional DC 15 Strength (Athletics) check rolls independently. Record completed distance after resolving hazards and departures. CI passed for bc004b5.

**Provisional assumptions.** Using a matching speed waives the mode surcharge. Apply Difficult Terrain once unless the table rules it waived. Carry earlier costs across speed changes under 051. Treat authored Speed as the base before Roving, preserving the higher of an authored special speed and a class grant. Keep exceptional grants, equipment, hazards and failure consequences with the DM.

Phase 2 · [Prone and spending movement](decisions/051-prone-movement.md). See the [inventory](../coverage/reviews/crawl-source.md) and [review](../coverage/reviews/crawl-review.md). On the current participant’s turn use Move, Crawl, Drop Prone or Stand Up on the quick bar or sheet. The DM corrects movement spent on the sheet and posture through Conditions. Keep manual condition control outside initiative. CI passed for 915b402.

**Provisional assumptions.** Carry all movement costs across mode switches and add each Dash grant at its original amount. Keep the route, cost exceptions, departure timing and completion of readied travel at the table. Record segments after resolving interruptions. Track voluntary travel independently of token positions.

Phase 2 · [Prone and incoming attacks](decisions/050-prone-distance.md). See the [inventory](../coverage/reviews/prone-source.md) and [review](../coverage/reviews/prone-review.md). The DM confirms distance for a selected Prone defender before approval or a card drop. Recheck after retargeting and on release of a readied attack. CI passed for e0485e4.

**Provisional assumptions.** Use the caster’s distance for remote spell attacks. Count Unconscious as Prone for incoming attacks unless protected. Keep general persistence after waking, independent visibility and ranged threat decisions, and changing participants in chained effects open.

Phase 2 · [Arcane Hand](decisions/049-arcane-hand.md). Compare the [inventory](../coverage/reviews/hand-source.md) and [review](../coverage/reviews/hand-review.md). Search Arcane Hand to cast or command Bigby’s Hand. Use the victim’s Escape Arcane Hand choices. Only Clenched Fist offers knockout. The DM tracks object HP and applicable Half Cover on the caster’s repeat control. CI passed for 01082d0 after retrying Poetry installation. CI passed for 82717bc. For Arcane Hand, all 76 browser cases passed with npm run test:e2e -- --workers=1 after nine timeouts during the parallel local run.

**Provisional assumptions.** Choose an effect on casting and commands. Retain one grasp across commands until released, escaped, separated or ended. Release before targeting another creature. Replace Interposing with the next command, preserving it during Crush. Use ten subsequent caster turns or completed rest. The DM checks geometry, paths, object damage and immunities, drag and push movement, terrain, unknown sizes and time outside initiative.

Phase 2 · [Arcane Sword and Conjure Fey](decisions/048-remote-spell-attacks.md). See the [inventory](../coverage/reviews/arcane-attacks-source.md) and [review](../coverage/reviews/arcane-attacks-review.md). Quick action accepts Arcane Sword for the existing Mordenkainen’s Sword entry. Confirm the miniature and opening attack. Conjure Fey can also start without attacking. On later turns select a creature, confirm relocation and spend a Bonus Action. The DM can adjust fear sight from the caster’s repeat control.

**Provisional assumptions.** Require a repeat attack with relocation. Permit zero feet for the sword and require a new visible unoccupied space for the Fey. Assume at least one fear source is in sight until the DM changes it. Check voluntary approach to each source at the table. Expire fear on the caster’s next turn or earlier termination. When the caster is outside the turn order, the DM expires fear manually. Use 10 and 100 caster turns for the sword and Fey respectively, or a completed rest.

Phase 2 · [Vampiric Touch and Spiritual Weapon](decisions/047-repeated-attacks.md). See the [frozen inventory](../coverage/reviews/repeat-touch-source.md) and [review](../coverage/reviews/repeat-touch-review.md). Choose a creature inline on each repeat. A pending opening roll can resolve after a repeat or recast. Old saves without casting details cannot grant repeats. The level selection timing failure on d29ecad was addressed in ae3a07e. CI passed for ae3a07e and c15e78e. CI passed for 83bfeb0 and main d8043e3 (PR #11).

**Provisional assumptions.** Allow Spiritual Weapon to move without attacking on a later turn for a Bonus Action. Expire both spells at the tenth subsequent caster turn start or on a completed rest. The table tracks time outside initiative, appearance, movement, sight, cover, components and reach.

Phase 2 · [Sheet overview](decisions/035-action-declarations.md#sheet-overview--2026-12-25). Search on a card, click eligible cards and confirm beside the roster. Use Settings for action policy, character creation and levels. The character sheet opens in a dialog. On 2026-12-25 flame_review cleared the UI changes after fixes for failed creation, shortcuts, disabled controls, multiple Ready triggers, missing targets and nested dialogs. The follow-up review by flame_review covered the fixed-height dropdown, encounter roster, background guards and Logs and History tabs. Manage HP remains on the DM’s expanded sheet. The next review by flame_review cleared resolved attack and damage cards, per-target save outcomes, dismissal across reloads and the hourglass. The final save icon is a plain shield. Show save outcomes on the saving creature’s card and in Logs. The caster sees target names and damage dice. Six vector dice preview in the tray and show live totals on rolls. Pending rolls use one blocking dialog on the board and sheets. Check interrupted responses and stale choices with tests/e2e/spell-interrupt.spec.ts. The sword favicon now lives at src/favicon.png and Vite fingerprints it at build time. The old raster dice are removed. The attack result and damage rows passed flame_review after adding coverage for Ice Knife’s independent damage on a miss in tests/test_critical_range.py. Finalized attacks include attackHit and, for component damage from effect execution, resolvedDamageIndices. The resolution includes hitPointsLost. No new rules or persistence contracts.

Phase 2 · [Flame Blade](decisions/046-conjured-weapons.md). Evoke the blade as a Bonus Action. Choose a public creature inline for each Magic action. Let go and evoke again under the same Concentration. See [inventory](../coverage/reviews/flame-blade-source.md) frozen at 1d10e2d and [review](../coverage/reviews/flame-blade-review.md).

**Provisional assumptions.** Reserve one hand while the blade is present. End the effect at the 100th subsequent caster turn start or on a completed rest. The table tracks time outside initiative, components, illumination, reach, cover, visibility and underwater circumstances. A changed preparation can block further use while leaving release and dismissal available.

Phase 2 · [Timed hit restrictions](decisions/045-timed-hits.md). Chill Touch blocks healing through the end of the caster’s next turn. Shocking Grasp blocks Opportunity Attacks until the start of the target’s next turn. Use Quick action for direct casting or Ready and select the victim at release. See [inventory](../coverage/reviews/timed-hit-source.md) frozen at 047cb9d and [review](../coverage/reviews/timed-hit-review.md).

**Provisional assumptions.** Confirm reach and adjudicate simultaneous timing at the table. Track restrictions outside shared initiative manually. A blocked natural 20 on a death save uses the normal success threshold. DM corrections stay available.

Phase 2 · [Melee spell knockout](decisions/044-spell-knockout.md). Shocking Grasp, Chill Touch, Spiritual Weapon and Vampiric Touch support the choice on their initial attacks against public characters. Use Quick action to select the victim, including for a Self spell. See [inventory](../coverage/reviews/spell-knockout-source.md) frozen at fac7d53 and [review](../coverage/reviews/spell-knockout-review.md).

**Provisional assumptions.** Confirm reach and origin at the table, separately from caster proximity for close critical hits. Keep other sustained spell attacks, private creatures and competing replacements open. Unclassified spell attacks stay ineligible until reviewed. A DM can still resolve a delayed card while its caster is knocked out or at zero HP. The card cannot start Concentration in that case.

Phase 2 · [Melee knockout](decisions/043-knockout.md). After a qualifying direct melee weapon or Unarmed Strike hit against a public character, the attacker or DM can leave the target at 1 HP. Use First aid on the quick bar or expanded sheet. See [inventory](../coverage/reviews/knockout-source.md) frozen at 1c2e01e and [review](../coverage/reviews/knockout-review.md).

**Provisional assumptions.** The table confirms downtime under 142. See 140 for dropped items. Rolling Initiative or taking damage interrupts the knockout rest. A later Short Rest alone does not end the interrupted knockout. Actual healing or first aid can. Keep private and NPC targets, mixed effects, competing replacements and exceptional spellcasting open.

Phase 2 · [First aid](decisions/042-first-aid.md). Choose a patient at 0 HP in Quick action or the expanded sheet. Keep Manage HP for manual stabilization and elapsed recovery. See the [source inventory](../coverage/reviews/first-aid-source.md) frozen at eaaea02 and [review](../coverage/reviews/first-aid-review.md).

**Provisional assumptions.** Confirm physical access at the table. Player characters can assist another living character even outside initiative. Leave NPC exceptions and the recovery clock open. Never identify a knockout from HP and Unconscious alone.

Phase 2 · [Help with an attack](decisions/041-attack-help.md). Choose the enemy and confirm the helper’s allies on the quick bar or expanded sheet. The DM can update allies before resolution. See [inventory](../coverage/reviews/help-source.md) at ddf4e83 and [review](../coverage/reviews/attack-help-review.md).

**Provisional assumptions.** The table identifies all allies among public participants in initiative. Apply distractions to the first qualifying attack resolved during the window. Exclude cards created before the distraction. Resolve cards in order. Private creatures, exploration and Ready Help remain open.

Phase 2 · [Help with a check](decisions/040-check-help.md). Choose an ally and one trained skill or tool from Quick action or the expanded sheet. The DM can rule assistance impossible before the check. See the [independent inventory](../coverage/reviews/help-source.md) at ddf4e83 and [review](../coverage/reviews/check-help-review.md).

**Provisional assumptions.** Track assistance between public participants in initiative. Confirm ally status and proximity at the table. Use the existing circumstance control for exploration without turns. Leave private participants, Ready Help, special action and equipment exceptions open.

Phase 2 · [Readied Attack](decisions/039-readied-attack.md). Search Ready Attack to declare a trigger, then Use readied Attack to choose the strike and target. The expanded sheet shares both controls. See the [independent inventory](../coverage/reviews/ready-attack-source.md) at d026bda and [review](../coverage/reviews/ready-attack-review.md).

**Provisional assumptions.** Apply 033 for repeated occurrences. Use ordinary attack controls to spend remaining Extra Attack strikes on the actor’s own turn. Off turn, ordinary Attack gives one strike. Keep private creatures, locations, objects, ammunition, weapon handling and feature exceptions open. The table checks situational modifiers.

Phase 2 · [Direct Magic Missile](decisions/038-direct-darts.md). Choose the payment and assign all darts in Quick action or the expanded sheet. Each eligible defender answers once before any damage. DM approval keeps the split fixed. Follow [the source inventory](../coverage/reviews/volley-source.md) at f17233f and [review](../coverage/reviews/volley-review.md).

**Provisional assumptions.** Follow 036 for separate rolls, Concentration and death saves per dart in the current turn controller’s chosen order. Confirm special senses, charm and other defenses at the table. Separate cards retain manual coordination for assignments and defenses. Keep Sanctuary, absorption, area protections, reflection and class exceptions open.

Phase 2 · [Shield](decisions/037-shield.md). In initiative the defender or DM answers after a hit or when targeted by Magic Missile. A successful cast protects until the start of the caster’s next turn and can be dismissed on the sheet. Quick action supports manual triggers. A private defense decision closes the dialog and discards its draft. See [independent inventory](../coverage/reviews/shield-source.md) at 20401a1 and [review](../coverage/reviews/shield-review.md).

**Provisional assumptions.** The table confirms speech, gestures and outside triggers. Resolve manual duration outside initiative. Both direct and readied volleys collect Shield decisions before damage. Declining on one manually submitted card can prompt again on another.

Phase 2 · [Readied projectiles](decisions/036-readied-projectiles.md). Ready Fire Bolt or Magic Missile on the sheet or in Quick action. Search Release to select recipients. The quick bar and sheet share the hold and release handlers. See [independent inventory](../coverage/reviews/projectile-source.md) at 5c1d935 and [review](../coverage/reviews/projectile-review.md).

**Provisional assumptions.** Lock recipients at release. Resolve separate simultaneous dart damage instances in entered order. The current turn’s controller chooses the order at the table. Keep exceptional defenses and object attacks open. See 037 for the Shield response window.

Phase 2 · [Action declarations](decisions/035-action-declarations.md). Press / on the party view or use Quick action on a controlled sheet. The DM changes review under Action settings. Browser examples live in quick-bar.spec.ts and action-review.spec.ts. See [independent review](../coverage/reviews/declaration-review.md).

**Provisional assumptions.** Campaigns default to automatic play. One outstanding proposal per actor expires on turn change or restore. Approval can retarget ordinary attacks and spell rolls. Specialized controls retain their own choices. Review new operations against server.ACTION_KINDS as work continues, including the next Ready batch below.

Phase 2, **Actions and timing**. [Holding spells](decisions/034-held-spells.md) covers Heroism and Cure Wounds through declaration, Counterspell, Concentration, expiration and release. See [the inventory](../coverage/reviews/held-source.md) at b83b0dd and ef2b93b and [review](../coverage/reviews/held-review.md).

**Provisional assumptions.** Require a Magic-eligible action at declaration. Choose targets and begin duration at release. An instantaneous spell replaces prior Concentration only when the hold succeeds. Keep the original healing preparation available. Confirm geometry, components, perception and willingness at the table.

[Ready](decisions/033-ready.md) supports Move, Dodge, Dash and Disengage. See [the independent inventory](../coverage/reviews/ready-source.md) frozen at 59fda56 and [review](../coverage/reviews/ready-review.md).

**Provisional assumption.** Ignore one occurrence without canceling the declaration. Require a new matching occurrence before the next turn. The table judges perception, timing and simultaneous order. The owner and DM see trigger text. Attacks, additional spells and other actions remain open.

[Ordinary Opportunity Attacks](decisions/032-opportunity.md) now resolve directly against the mover through the DM departure check. See [the source inventory](../coverage/reviews/opportunity-source.md) frozen at 8eee2dd and [review](../coverage/reviews/opportunity-review.md).

**Provisional assumption.** Recheck each exit after a prior interrupt in the order chosen by the current turn’s controller. Confirm the attacker’s choice at the table. Keep private creatures, ambiguous monster attacks, forced routes and specific ability exceptions manual. The dashboard shows stale signatures as In review during development. The audit still rejects them.

[Dash and Disengage](decisions/031-movement.md) now spend encounter actions, including Action Surge and Rogue Cunning Action. The DM can check ordinary departures before moving. See the [source inventory](../coverage/reviews/dash-source.md) frozen at 068e802 and [review](../coverage/reviews/dash-review.md).

**Provisional assumption.** Each Dash records the chosen modified speed when paid. Keep mixed-mode costs and distance with the table. Campaigns author special speeds. Keep multiple reaches, simultaneous interrupts, compelled routes, mount and specific ability exceptions open.

[Dodge](decisions/030-dodge.md) now uses encounter actions and the DM’s sight ruling on attack drops. Dexterity saves include Grapple and Call Lightning. See [the source inventory](../coverage/reviews/dodge-source.md) frozen at 3524b02 and [review](../coverage/reviews/dodge-review.md).

**Provisional assumptions.** Require a fresh Dodge after recovery from zero Speed or Incapacitation. Track duration manually outside initiative. Removing a participant ends its Dodge. Same-pair nested attacks share a ruling. Keep changes of target or sight mid-resolution, controlled mount turn boundaries, compelled uses and summons open.

[Call Lightning](decisions/028-sustained-areas.md) now retains one casting and one storm ruling across later Magic actions. A strike shares a damage card across distinct targets. Releasing concentration stops new strikes. Recheck [the source inventory](../coverage/reviews/lightning-source.md) frozen at 6cde39a against [the review](../coverage/reviews/lightning-review.md).

**Provisional assumptions.** Expire before the caster’s 100th subsequent turn, and track elapsed time manually outside initiative or without a caster in the order. The DM judges the footprint of an existing storm, obstruction and cover relative to the strike point. Unresolved damage cards remain session-only under decision 002.

[Heroism](decisions/027-shared-protection.md) now shares one declaration, payment, interruption window and concentration across recipients. Temporary HP begins on each recipient’s turn. The owner or DM chooses between different positive balances. The [source inventory](../coverage/reviews/heroism-source.md) was frozen at e7f4129. See the [review](../coverage/reviews/heroism-review.md) for fixes and limits.

**Provisional assumptions.** Use the casting modifier at declaration, floor at zero, and prefer the strongest grant then the newest. Expire before the caster’s tenth subsequent turn. Track elapsed time at the table outside initiative and when the caster leaves the order. Resolve an optional Inspiration award before the grant and other triggers afterward until participant-controlled ordering is available. Keep existing manual Heroism markers on old saves. They lack the information needed to reconstruct a shared casting.

[Ordinary slot capacity](decisions/026-slot-capacity.md) now uses a single progression for multiple Spellcasting classes. See the [source inventory](../coverage/reviews/slot-capacity-source.md) frozen at dec233d and [review](../coverage/reviews/slot-capacity-review.md). Tests live in tests/test_slot_capacity.py and tests/e2e/slot-capacity.spec.ts. Keep authored ordinary pools and saved balances intact.

**Provisional assumption.** Round odd Ranger and Paladin contributions up separately. Revisit when a ruling resolves the two-odd-level case. Individual Eldritch Knight and Arcane Trickster progression is preserved. Comparing those tables with the 2024 Player’s Handbook remains blocked by source access.

[Direct payment](decisions/025-direct-cast-payment.md) separates ordinary and Pact slots on direct casts and Hunter’s Mark. Repeated parts keep the pool through reload and retry. Read the [source pass](../coverage/reviews/cast-payment-source.md) frozen at bbd1273 and [review](../coverage/reviews/cast-payment-review.md). See tests/test_cast_payment.py and tests/e2e/cast-payment.spec.ts.

[Weapon bonds](decisions/024-weapon-bonds.md) now support all 28 melee conjurations, touching a uniquely identified party magic weapon, replacing a bond, death and DM-confirmed separation. Direct attacks offer ability and damage choices. Read the [frozen list](../coverage/reviews/blade-source.md) at dd3efb4 and [review](../coverage/reviews/blade-review.md). Tests live in tests/test_weapon_bonds.py and tests/e2e/blade.spec.ts.

The [Pact Magic batch](decisions/023-pact-spending.md) includes independent balances and recovery, conversion, table casting, Counterspell, and Eldritch Smite on an authored bonded weapon. See [first pass](../coverage/reviews/pact-source.md) frozen at 102aecb and [reconciliation and independent review](../coverage/reviews/pact-review.md). Tests live in tests/test_pact_magic.py, tests/test_eldritch_smite.py and tests/e2e/pact.spec.ts.

The earlier [Font](decisions/022-resource-exchanges.md) and [ritual](decisions/021-slotless.md) batches remain part of the same open inventory. Keep decisions 019–020 and the outstanding items in [core.json](../coverage/core.json) in scope.

## Verification · 2026-12-22

Independent checkpoint reviewer **area_checkpoint** cleared the five affected decision 002 records. The Call Lightning review tracked released strikes through concentration replacement, delayed damage and early endings of Invisibility, including single and multiple recipients. Browser coverage now includes 49 flows. The Phase 2 audit still blocks sign-off at 0 of 58. Check the remote tip and CI on resume.

Independent reviewer **hero_review** cleared the shared Heroism paths after the condition cleanup, NPC choice and stale roll fixes. **hero_checkpoint** cleared all five affected decision 002 records after limiting private prompts to the recipient and DM. All 32 Heroism tests and the separate Fear regression passed. TypeScript, the production build, 48 browser flows, 16 dashboard cases and 31 signed audit cases passed. Phase 2 remains open at 0 of 58 tracked records audited. Check the remote tip and CI on resume.

## Casting checkpoint review · 2026-12-22

Independent reviewer **review** checked decisions 002 and 021, the slotless inventory and live casting paths. The first fix missed condition removal in the live party when replacing concentration. The revised snapshot includes the party. Blocked rolls retain their history. All twelve failure cases in tests/test_table_spells.py passed, including replacement, ritual completion, Counterspell, saving throw and Inspiration retries. All 31 signed Phase 1 cases passed before digest renewal.

## Local test timing

After e98862d and 2f3f943 the full local run took 3m00s for batch 120 and 3m48s for batch 121. Backend pytest remained the longest job. A 70-case sample placed character sheet construction in 499 of 779 samples containing application frames. The earlier feat alias parsing hotspot dropped out of the top entries. Concurrent verification affects these timings.

During batch 119 the backend suite determined total verification time. A temporary sampling plugin across 85 attack, bond and Ready cases found parse_general_feat on 12,689 of 17,265 samples containing application code, mainly during sheet rebuilding. In a separate seven-case comparison (test_martial_rolls reaction, direct and approval), two baseline runs took 16.84 and 16.63 seconds. Two runs with a process-local 1,024-entry cache around parse_general_feat took 3.44 and 3.33 seconds. The full suite ran concurrently. No cache was committed. Consider indexing the static feat aliases with first-match semantics and measuring the full suite before estimating overall savings.

## Next batch

1. Continue Phase 2 with equipping and unequipping around Attack action attacks (SRD p. 177). Audit timing per attack, unused weapons, drawing Thrown weapons and the boundary with general object interactions. Preserve DM correction, handling of dropped gear and compatibility with existing campaigns. Keep special ammunition and its destruction triggers separate. Separate individual feature overrides. Preserve DM authority over geometry. Keep feature-specific grants and the full spellcasting audit separate. Keep Eyebite escape timing separate. Keep Wind Walk action restrictions separate. Defer catalog-only entries. Keep post-cast invalid targets distinct from declaration validation. Selective invalidation of one recipient on an overlapping Jump casting remains open under 135. Preserve table authority over position and distance. Keep Fleet Step separate. Keep Nick separate. Keep declared weight distinct from movement surcharges. Keep inventory automation, airships and magical carriers separate. Preserve DM authority over elapsed time and the separate natural sleep marker. Keep other extra turns and remaining modifier sources open. Keep simultaneous event ordering open. Preserve DM control of geometry under 001. Keep the rest of Phase 3 on hold. Keep specific Fire exceptions, special breathing capabilities and unclassified weapons open. Preserve DM adjudication. Keep private assets separate until creatures can be distinguished from objects. Follow 035 for inline targeting and review. Keep situational attack modifiers, objects, special defenses and other spell forms open. Keep remaining action types open. Keep Wild Shape, Dispel Magic, Heroism simultaneous ordering, remaining Ready and additional Metamagic exceptions open alongside preparation validation. Check untyped NPCs and DM size decisions separately. Keep remaining item spell restrictions and reactions open.
2. Keep BL-01, 07–08 and 11–16 open for progression, focus enforcement, weapon transformations, dependent attacks and the broader item rules. Campaign authors currently supply invocation choices, unique equipment IDs, magicWeapon and attunedTo. Separate the mounted Lance exception, bonded Loading interactions and remaining Light interactions from the direct attack evidence. Review these against the original source before expanding coverage.
3. Reconcile the remaining action, combat, condition and rest inventories in both directions. Follow the three-role process, run the linked evidence and both audits. Run campaign verification at the phase boundary. Only open a dev-to-main PR after independent review and phase audit pass.

## Table judgment

Use [spatial adjudication](decisions/001-geography.md) for facts the engine cannot infer. A reminder can explain a constraint without interrupting play. Ask for a ruling when the answer changes a mechanical outcome, such as close hits against an Unconscious target. Track the human judgment separately from the automated consequence. A reminder alone does not establish coverage. Apply the [completion policy](../coverage/README.md#completion-policy) to each requirement.
