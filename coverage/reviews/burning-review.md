# Burning · 2026-12-28

Compare the [independent inventory](burning-source.md) frozen in b4e651c with [061](../../docs/decisions/061-burning.md), [Rests and time](../core.json), [API cases](../../tests/test_burning.py) and [Chromium](../../tests/e2e/burning.spec.ts).

- The ledger omitted the hazard. Separate start damage, rolling on the ground and external extinguishing. DM confirms ignition independently of ordinary Fire damage. Apply Fire defenses to the affected participant. Cover a mid-turn fire, later turns, controlled mounts, 0 HP, temporary HP and interrupted concentration.
- Confirm ground access and spend one Action on the fixed recipient. Exercise both postures, zero Speed, conditions, immunity, lack of payment, stale approval and changed fire. Chromium uses the DM sheet, the player quick bar and full review. The active badge disappears while the prior damage remains visible.
- Submersion ends the current fire. Surfacing keeps it out. Hold breathing state separately. Keep all three requirements Partial pending special sources and effects, object support and simultaneous ordering.

On 2026-12-28 flame_review found that players could submit an unavailable Action for approval. Share the quick bar and sheet availability gate. Validate the Action and blocking conditions before proposal and again at payment. The reviewer cleared the fix with 26 cases including off-turn, spent and incapacitated declarations. Chromium also checks the spent Action.

flame_checkpoint renewed the five affected Phase 1 records on the corrected code after 64 checks. These included restart, approval after incapacitation, private assets, stale revisions, shared turns, interrupted concentration and failed writes before retry. The reviewer identified an existing limitation under [005](../../docs/decisions/005-heroic-inspiration.md). The [D20 ledger](../d20.json) keeps the post-roll choice for damage-triggered Concentration saves open.
