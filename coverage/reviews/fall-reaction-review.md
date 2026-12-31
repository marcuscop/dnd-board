# Multi-target Reaction declarations · 2026-12-31

Compared the [source inventory](fall-reaction-source.md), [decision 130](../../docs/decisions/130-fall-reaction.md), [ledger](../core.json), [backend cases](../../tests/test_fall_reaction.py) and [browser flow](../../tests/e2e/fall-reaction.spec.ts).

- reaction130_source distinguished trigger visibility from eligibility for the effect. Split the missing group declaration into twelve checks. Keep post-cast invalid targets, independent overlapping sources, dismissal, dispelling and earlier Slow Fall choices open. Use decision 129 for individual landings and expiry.
- The implementer ran 195 focused cases and five Chromium flows. A reload mismatch exposed a missing type registration for the targeting rule. Added the registration and verified the spell survives checkpoint and reload. A different recipient limit was exercised with a test definition. The browser flow confirms a distinct trigger, card targeting, renewed confirmation after edits and a DM removing one recipient.
- reaction130_checkpoint cleared 49 Phase 1 requirements across 30 linked nodes, including 33 parameter cases. Passed 81 surrounding tests, all 20 group declaration cases and 14 independent probes. Covered deferred saves, Inspiration, nested interruptions, edited recipients, failed writes, same-room retries and restart. Renewed all five affected signatures.
- reaction130_review cleared all twelve scoped checks with 67 cases and six independent probes. Verified prior slot expenditure, loss of eligibility before approval, unavailable Reactions, missing triggers and nested response rollback. Clarified the review settings and focus-hand guidance. Removed a redundant reservation after confirming the existing casting path already protects the Reaction. All 54 spell and fall cases passed after the final wording change.

Keep trigger timing, components, sight and geometry with the table. Phase 2 remains in progress.
