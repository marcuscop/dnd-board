# Vampiric Touch and Spiritual Weapon · 2026-12-25

[Independent SRD inventory](repeat-touch-source.md) frozen at 083c647. See [047](../../docs/decisions/047-repeated-attacks.md), [API cases](../../tests/test_repeated_attacks.py) and the [Chromium flow](../../tests/e2e/repeated-attacks.spec.ts).

- §§1–3. The casting, targeting, repeat, knockout and healing cases build on [spell knockout §12](spell-knockout-source.md). Each attack selects a creature, including for a Self spell. Heal from the resolved damage. Reject standalone attack and healing requests.
- §§4–5. The placement, review and movement cases cover skipping the opening attack, changing targets, and a later Bonus Action after reload. Separate the force’s reach from the caster’s proximity. Provisionally allow moving without attacking. See [spell knockout §17](spell-knockout-source.md).
- §§6–7. The payment, Quickened Spell, Pact Magic and interruption cases distinguish the original casting from each subsequent activation. Older empty cost lists now charge the original resource or a spell slot. A Quickened casting can leave a Magic action available.
- §8. Expiry, failed saves, incapacitation, replacement, dismissal and loss of preparation exercise the active record. The pending opening test resolves a previously unassigned card once after repeating or recasting, without changing the current casting.
- §§9–11. Reuse the melee attack, damage and knockout paths. Check the new recipient and reach confirmation before DM review and validate replacement targets on approval. Keep movement, cover, lines of sight, incoming Prone distance and other exceptional modifiers open in the partial row. Position, components and timing outside initiative remain table decisions.

The checkpoint review found missing payment on legacy grants and an error on unsupported standalone healing. The gameplay review found that an outstanding initial attack could disappear when another attack used the same roll key. Opening attacks now have a casting-specific key and survive Concentration replacement. The public creature filter also covers initial inline targeting. Placement proposals identify Pact Magic and resource-only preparations suppress invalid slot options.

On 2026-12-25 flame_checkpoint cleared all five affected Phase 1 records on the final code. All 31 signed cases and ten focused checks passed, including two opening cards resolved in reverse order, a failed write and retry, private target rejection, Pact Magic placement and mandatory resource use.

On 2026-12-25 flame_review checked the source against the ledger and cleared the revised gameplay paths. All 61 repeated attack and spell knockout cases and 17 dashboard cases passed. See [test_pending_opening_survives_new_attack](../../tests/test_repeated_attacks.py) for the roll retention regression. Eleven requirements are complete and one remains partial. Phase 2 stays open.
