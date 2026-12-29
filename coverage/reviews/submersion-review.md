# Submersion and melee weapons · 2026-12-27

Compare [the independent source inventory](underwater-source.md) frozen in 7130e03 with [057](../../docs/decisions/057-submersion.md), [the ledger](../core.json), [API cases](../../tests/test_underwater.py) and [Chromium](../../tests/e2e/underwater.spec.ts).

- Check DM authority, private assets, persistence, retry, action interruption and live sheet updates. Use the recipient at resolution. Keep environmental resistance separate from editable defenses. Test non-Fire damage, reduction, Vulnerability, Immunity, resistance bypass, duplicate grants, save outcomes and surfacing.
- Use attacker submersion for catalog melee weapons. Test Swim Speed without spending movement, Piercing, Unarmed Strike, Opportunity Attack and cancellation against a Prone target. Ranged weapons and thrown modes need a separate range decision.
- Keep both ledger rows Partial. Review the specific environmental bypass on Dragon Turtle and Steam Mephit attacks when those definitions exist. Keep targets without sheets, improvised attacks and unclassified weapons open. Track Burning, Water Susceptibility, breathing and suffocation separately.

Review exposed a level correction silently clearing submersion and the older damage path applying successful save reduction after defenses. Preserve location through level changes. Apply the save divisor first in both scalar and component resolution. Six Fire damage against a submerged Vulnerable recipient after a successful save now resolves as 3, then 1, then 2.

GitHub run 51977494631 on 7130e03 found a strict locator ambiguity while the riding dialog closed. Wait for closure before checking the controlled badge. Replayed both riding flows locally.

On 2026-12-27 flame_checkpoint cleared all five affected Phase 1 records after 31 signed cases, 18 underwater tests and seven independent probes. Checked legacy and manual reload, level changes, rest, encounters, private asset deletion and broadcasts, failed writes and retry, surfacing with a pending damage roll, and near and far Prone interactions.

On 2026-12-27 flame_review cleared 057 after 67 tests and 108 checks of 54 catalog choices with and without Swim Speed. Only the 24 qualifying non-Piercing melee choices without Swim Speed took Disadvantage. Independent probes confirmed mixed Fire and Cold damage, Burning Hands, save ordering and persistence. The implementer ran Chromium and 120 focused cases.
