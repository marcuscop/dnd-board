# Phase 2 batch 150 — Cover source inventory

Reviewed 2027-01-01 against the pinned SRD 5.2.1 text in `/tmp/bonus121.txt` only. References use the PDF page markers. This inventory describes the rules independently of implementation status.

## Shared requirements

- **C1 — Direction and timing** (Making an Attack and Cover, pp. 14–15). After choosing a target, the GM determines cover before the roll, separately from Advantage and Disadvantage. Check each attack or effect from its origin toward the target. An obstacle protects only when the origin is on the opposite side. This applies to melee, ranged and spell attacks. A change in origin can change protection against the same target.
- **C2 — Sources and degrees** (Cover table, p. 15). Another intervening creature can grant Half Cover without an allegiance restriction. For an object, at least half of the target covered qualifies for Half, at least three quarters for Three-Quarters, and complete coverage for Total. Walls and trees are examples. The table gives no grid sampling algorithm, creature size cutoff or automatic increase for multiple creatures.
- **C3 — Combination** (pp. 15, 179). Use the strongest applicable degree once. Two Half sources still give Half. A creature and a Three-Quarters tree trunk give Three-Quarters. Total supersedes both.
- **C4 — Numeric benefits** (pp. 15, 179). Half adds 2 to target AC and Dexterity saving throws. Three-Quarters adds 5 to each. Leave other saves, ability checks, attack rolls and save DCs unchanged by these bonuses. Dexterity saves can benefit even without an attack roll.
- **C5 — Direct targets** (pp. 15, 106, 179). Total prevents direct targeting. A spell requires a clear path to its target, including when no attack roll is involved. Visibility alone does not establish a clear path. Keep this eligibility check distinct from the Invalid Targets rule for a spell already cast on something it cannot affect (p. 106).
- **C6 — Areas** (pp. 106, 177). For an unseen point behind an obstruction, place the origin on the near side of that obstruction. Then evaluate each location from the area's actual origin. Exclude a location if Total Cover blocks every straight line from that origin. A remaining open line allows propagation. Partial cover alone cannot exclude a location but can improve a Dexterity save. A barrier between caster and creature need not protect against an area originating on the creature's side.

## Specific rules and interactions

Specific exceptions override the general rule within their stated scope (p. 5).

- **Bypasses.** Sacred Flame ignores Half and Three-Quarters for its Dexterity save (p. 159). Oathbow ignores both for ranged attacks with that weapon against its sworn enemy (p. 233). A held Wand of the War Mage ignores only Half for spell attack rolls (p. 251). All three preserve Total.
- **Granted cover.** Nature’s Sanctuary grants Half to the druid and allies in the movable Cube (p. 46). Smite of Protection grants Half to the paladin and allies in the aura after casting Divine Smite until the start of the paladin's next turn (p. 57). Arcane Hand’s Interposing Hand grants the caster Half against effects and attacks originating in or passing through its space (p. 110). Blade Barrier provides Three-Quarters (p. 113).
- **Perception and hiding.** Blindsight cannot see through Total (p. 177). Hide accepts Three-Quarters or Total as alternatives to Heavy Obscurement, still requiring being out of every enemy's line of sight and a DC 15 Dexterity (Stealth) check (p. 183). Supreme Sneak’s Stealth Attack can preserve Hide invisibility if the rogue ends the turn behind Three-Quarters or Total (p. 64).
- **Effect-specific eligibility.** Ranged Deflect Attacks redirection requires a visible creature within 60 feet without Total Cover (p. 51). The lightning sphere checks Total from the sphere when approaching a creature (p. 239). Extradimensional item mishaps also exclude creatures behind Total (pp. 224, 230, 235).
- **Containment.** A behir's swallowed creature has Total against outside attacks and effects while still taking internal acid damage (p. 263). Gelatinous Cube occupants have Total, with a specific extraction action available from within 5 feet (p. 287). These explicit grants differ from ordinary intervening creatures.
