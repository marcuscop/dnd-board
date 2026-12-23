# Call Lightning review

2026-12-22 · [Frozen source inventory](lightning-source.md) at 6cde39a · [Decision 028](../../docs/decisions/028-sustained-areas.md)

The shared payment row grouped sustained actions with indexed repetitions and Heroism. The catalog had an upcastable damage roll and prose instructions for further bolts and storm damage. It lacked a durable casting and could charge for every strike. Retain the existing damage definition and split the sustained area requirements in core.json. Other sustained spells and nested controls remain open.

| Inventory | Ledger and evidence |
| --- | --- |
| 1–4, 12–14 | Declaration, placement and storm scaling. test_denials, test_sustained and the browser test check the controls, mapless placement, explicit weather and reload. The DM determines geometry under decision 001. No outdoor requirement for a new cloud. |
| 5–7 | Shared damage, separate saves, defenses, cover, Evasion and Inspiration. test_shared_roll includes the caster and another creature. test_voluntary_save and test_inspiration cover deferred writes. test_defenses, test_cover_and_order and test_evasion test adjustments. Dodge remains open. |
| 8–9 | Ongoing action costs, interruption and preparation. test_stale_repeat, test_quickened_pact and test_counterspell separate continued use from casting. Existing Action Surge restrictions apply to Magic. Wild Shape remains open. |
| 10–11 | test_checkpoint covers termination, rest, expiry, replacement, damage, payment and rollback. Existing encounter and manual clocks govern duration. Dispel Magic remains open. |

## Review findings · 2026-12-22

**area_checkpoint** cleared the five affected decision 002 records after running all 31 signed cases and six additional disposable failure probes. Those covered HP and exhaustion corrections, a voluntary save, target Inspiration, and Counterspell resumed through a save or Inspiration. A stale-request test initially retained a mutable reference. It now captures the original count before another action.

**area_review** caught two interactions with earlier rules. Replacing Concentration used to cancel an already released bolt under decision 027. Exempt these cards and prevent their resolution from restoring a terminated spell. Repeating an area action also used to end Invisibility before damage. Apply casting endings only to the initial cast and check actual damage before applying damage endings (SRD p. 143). A further live test found an orphaned Invisibility concentration. Remove the ended condition from its caster’s list, leaving other recipients intact. Check test_finish_strike_after_replacement, test_invisible_repeat and test_invisibility_source. test_action_surge and test_other_spell_and_cover exercise the category restriction and a second damage spell.

After the fixes, **area_review** cleared the scoped implementation and reran the Invisibility cases including rollback, retry and reload. Keep the spell and phase unsigned.
