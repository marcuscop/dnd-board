# Help with an attack · 2026-12-23

[Source inventory](help-source.md) frozen at ddf4e83 before either assistance branch. [Decision 041](../../docs/decisions/041-attack-help.md) covers public participants in initiative. See [API cases](../../tests/test_attack_help.py) and the [browser flow](../../tests/e2e/attack-help.spec.ts).

- §§1 and 5. Split the prior distraction row into payment and proximity, review, group membership and duration. Confirm enemy and 5 feet at declaration. No proficiency, attack, or increased reach applies. Test denials, both review policies and corrections. Leave private participants and exploration Partial.
- §§6–7. Use the first qualifying attack against that enemy across eligible allies. Verify direct, dragged, triggered, spell, readied and Opportunity Attacks. A miss consumes Help. Save-only shoves, non-allies, older cards and other targets leave it pending. Apply once across multiple attacks. Test expiry, roster changes, reload and failed writes. Resolve untargeted cards in order under 041.
- §8. Test stacking, cancellation, Inspiration and retries. The first implementation could offer a poisoned attacker two dice before Help canceled Disadvantage. The game now waits for the target before offering Inspiration when a distraction could apply, including after a DM correction.
- §§2–4 remain under [check assistance](check-help-review.md). §§9–12 remain separate, including first aid, Ready, class and item exceptions. Neither Help batch establishes coverage of those rules.

On 2026-12-23 attack_help_review and attack_help_checkpoint independently reproduced the Inspiration issue. After the fix both reviewers passed all 29 attack Help cases and confirmed that correcting allies before a poisoned attacker’s drop preserves the chosen die. The checkpoint reviewer also passed all 31 signed cases and verified Shield privacy, roster changes, failed writes, retry and reload. All five affected Phase 1 reviews retain clearance. Phase 2 remains open.
