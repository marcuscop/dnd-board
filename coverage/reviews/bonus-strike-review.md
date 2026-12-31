# Bonus Unarmed Strike · 2026-12-31

Compared the [source inventory](bonus-strike-source.md) with [121](../../docs/decisions/121-bonus-strike.md), [core ledger](../core.json), equipment checks, action payment, delayed damage, control saves, sheet and Quick Search.

- bonus121_source recorded 12 requirements for SRD 5.2.1. Apply §§1–3 to the independent Bonus Action and §§5–9 to the ordinary strike flows. Keep §4 spell exceptions and §10 class riders separate. Apply §11 to Bonus Action competition. Leave Nick in §12 under 120.
- The implementer ran 101 focused cases, TypeScript and four browser flows. [Bonus strike tests](../../tests/test_bonus_strike.py) cover payment before and after other actions, Extra Attack, Light, access, saves and delayed resolution. Use explicit timing on the roll to prevent Action-only triggers.
- bonus121_checkpoint passed all 33 signed and 13 initial strike cases and eight additional probes. Checked attacker and defender Inspiration, automatic saves, delayed damage, private prompts, approval, stale equipment, failed writes, same-room retry and reload. Cleared all five stale Phase 1 records.
- bonus121_review passed 84 related cases and nine independent probes, including occupied hands, minimum damage, scaling, Light competition and Divine Smite exclusion. Corrected the search default for explicit bonus Grapple and Shove requests and checked the normal default separately. See [bonus search](../../tests/e2e/bonus-strike.spec.ts) and [ordinary search](../../tests/e2e/martial-dc.spec.ts).

Phase 2 remains in progress. Special anatomy, bespoke strikes, Slow and Haste action limits, Punch and Grab, Stunning Strike, Empowered Strikes, Nick and Flurry remain open.
