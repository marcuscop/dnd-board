# Shield · 2026-12-23

[Source inventory](shield-source.md) frozen at 20401a1. [Decision 037](../../docs/decisions/037-shield.md) extends decisions 017, 035 and 036. The former partial projectile requirement combined attack timing, targeting and duration. The Actions and timing ledger now tracks them separately. This review covers the encounter mechanic and its table controls. Spell preparation and class feature inventories remain open.

## Reconciliation

Evidence below is in [test_shield.py](../../tests/test_shield.py).

- Items 1–3. Check access from the sheet, conditions, Reaction and payment, then allow the defender or DM to respond before Smite. Check test_ineligible, test_private_skip, test_before_smite, test_standalone_attack, test_hit_boundary and test_no_trigger. Preserve natural results, ties and the original dice. The prompt asks for speech and gestures. Attacker visibility is irrelevant to Shield. See test_private_attacker for live and refreshed prompts. Casting ends ordinary Invisibility under SRD p. 143, covered by test_ends_invisibility.
- Items 4–5. See test_split_volley, test_two_defenders, test_direct_darts and test_blocked_dart_card. A readied volley freezes the split and pauses before the first dart. Apply active protection to each assigned dart. Direct cards have individual targeting and prevention. Coordinating an entire direct casting before damage remains Partial. Keep specialized defenses in the existing open projectile row.
- Items 6–8. Check test_grant_and_pact, test_ineligible, test_hit_boundary and test_counterspell. Reuse payment and interruption under 017. The table confirms Counterspell geometry and components. A failed Constitution save loses the Reaction and preserves the slot. Spell Mastery confers no Shield payment. General preparation legality and validation of authored grants remain separate work.
- Item 9. Check test_manual_checkpoint, test_external_trigger_self_only, test_overlapping_defenses and the turn changes in test_split_volley. Separate encounter timing from permanent condition corrections. Dismissal preserves payment. Removal or encounter end clears the timed benefit. Outside initiative the DM applies the card to the caster and tracks duration.

## Controls and review

The [two-browser scenario](../../tests/e2e/shield.spec.ts) chooses the defender inside Quick action. A pending reaction closes that defender’s dialog. The defender selects a slot and can dismiss from the sheet. No target picker is needed on a self-only response. Manual declarations retain the ordinary review policy. Triggered reactions do not require an additional proposal.

On 2026-12-23 shield_review compared the official SRD, frozen inventory and ledger with gameplay and ran 32 cases across focused runs. The reviewers found that the defense prompt could expose private attacker data. The client now receives only roll identifiers and a generic trigger description. Both reviewers rechecked the fix. The two-defender regression exercises a decline followed by a cast before any damage.

On 2026-12-23 shield_checkpoint reviewed all five affected Phase 1 dependencies and reran the 31 signed cases. Forced failures exposed missing rollback for a dragged self-only spell and a dragged dart against manual protection. Both now use the gameplay checkpoint. The reviewer passed all 33 Shield cases across runs, including live recovery, retry and reload for these paths. Extra probes covered a declined counter to a manual cast and a critical hit continuing to Smite. Phase 2 remains open.
