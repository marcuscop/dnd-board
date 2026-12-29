# Underwater ranged attacks · 2026-12-27

Compare [the independent inventory](underwater-source.md) frozen in 7130e03 with [058](../../docs/decisions/058-underwater-range.md), [the ledger](../core.json), [API cases](../../tests/test_underwater_range.py) and [Chromium](../../tests/e2e/underwater-range.spec.ts).

- Check the attacker's submersion, equipped weapon and selected mode. Verify that thrown Piercing weapons and swimmers use ranged rules. Compare the normal and maximum boundaries and the first foot beyond each. Deny unresolved distance, stale approvals and invalid targets before payment.
- Keep ordinary attacks, attack options, casting and readied Reactions on their own cost paths. Apply Disadvantage through normal dice and target modifiers. Verify Prone cancellation, interrupted rolls, Inspiration and a committed automatic miss with no damage dice. Chromium exercises direct card selection, DM correction, a readied attack and a weapon attack through True Strike.
- The table confirms distance and mixed trajectories. Keep the ledger Partial for unclassified and improvised weapons, range modifications and bespoke miss effects. Leave nearby hostile creatures and other ranged exceptions separate. Correct the older Flame Blade note to reference 057.

On 2026-12-27 flame_review found a distance bypass for True Strike and Light property attacks. Initial automatic misses also skipped the Light grant. Route bound weapons through range validation and run the miss branch through shared resolution. A countered spell never displays the unrealized attack result. The reviewer cleared the fixes after 13 linked cases and probes of all ten catalog range pairs, both Counterspell outcomes, Light follow-up eligibility and payment, Help and circumstances.

On 2026-12-27 flame_checkpoint cleared all five affected Phase 1 records after 31 signed cases, 13 ranged tests and nine independent probes. Covered private asset audiences, current turn checks, changed targets, approval rollback, Inspiration followed by Lucky, restart before settlement, stale Light approvals, Counterspell acceptance and decline, failed writes, retry and replay rejection.

The initial full run found an outdated synthetic attack fixture and a missed submersion update during page entry. Supply the automatic miss field in the fixture and test AC 0. Have the joining client request a private sheet snapshot and ignore overlapping HTTP responses superseded by a socket snapshot. The [join regression](../../tests/e2e/underwater.spec.ts) holds the HTTP response, changes submersion before joining and releases the older response only after the badge appears.

Both reviewers cleared the join and fixture fixes on 2026-12-27. Flame_review checked three targeted cases and named joins. Flame_checkpoint repeated 53 checks and ran 18 additional core and socket cases, including seven probes of ordering and visibility. The implementer ran the delayed join test and four related Chromium flows.

The new join snapshot also exposed a Flame Blade test that simulated an edited preparation only over HTTP. Mirror that edit for the socket snapshot and restore both transports before the strike. Flame_review cleared the test change. All 91 Chromium cases passed on rerun.
