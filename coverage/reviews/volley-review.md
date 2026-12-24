# Direct Magic Missile allocation · 2026-12-23

[Source inventory](volley-source.md) frozen at f17233f. [Decision 038](../../docs/decisions/038-direct-darts.md) covers the whole-cast control. Previously the ledger tracked individual paid parts, readied allocations and Shield separately. The direct Shield row now covers the automatic response window. Added checks distinguish complete castings from manual cards. See [backend cases](../../tests/test_volley.py) and [browser flows](../../tests/e2e/volley.spec.ts).

## Reconciliation

- Items 1–5. Reuse the selected preparation, activation and spell payment. Check test_denied_before_payment, test_free_grant and test_quickened_pact. The normal casting action and one slot cover the whole volley. Quickening and Pact payment retain their own costs and preservation rules. test_part_continuation and test_ordinary_cards cover compatibility with 025. Class preparation, Spell Mastery, remaining class restrictions and other Metamagic exceptions stay open.
- Item 6. Ready still pays on declaration under 034. Readied darts and direct casts share assignment resolution, with separate timing and authorization. See tests/test_projectiles.py.
- Items 7–10. test_ordered_split, test_highest_slot, test_denied_before_payment and test_checkpoint cover repeats, self targeting, an upcast, invalid counts, dead targets and ineffective assignments. Range, sight including special senses, clear path, charmer identity and components remain table confirmations. Twinned eligibility remains open.
- Items 11–14. test_counterspell, test_two_defenders and test_reload_during_shield check the casting window, one decision per eligible recipient, simultaneous targeting and restart before a decision. test_review covers deferred payment, rejection of retargeting and retry after a failed approval checkpoint. Sanctuary reassignment needs separate adjudication.
- Items 15–19. test_force_defense and test_ordered_split check Force adjustments and no ordinary attack or save despite high AC. See test_checkpoint for active Shield. Existing projectile gaps include Brooch, Globe and reflection. Added explicit coverage gaps for absorption, Wish and antimagic.
- Items 20–26. Resolve individual rolls in the predetermined order. test_concentration and test_zero_hp use 036’s provisional per-dart interpretation. test_checkpoint covers optional Inspiration. Wizard and Sorcerer damage modifiers remain separate inventory work.

## Discoverability and review

The quick bar and expanded sheet share assignment controls. The browser tests exercise an upcast split with DM review and a partially ineffective direct casting. Changing payment clears the allocation. Changing targets clears confirmation. Both surfaces retain a manual card route. An already-paid cast exposes only its remaining parts.

On 2026-12-23 volley_review independently compared the printed SRD, inventory, ledger and gameplay and passed all 26 direct cases. The reviewer identified three cross-references beyond the frozen inventory. Check Magic Initiate (p. 87) in test_free_grant, Boon of Spell Recall (p. 88) in test_quickened_pact and Heroic Inspiration (pp. 8, 183) in test_checkpoint. Decision 038 now specifies the DM card path for private creatures. The implementer ran the browser scenarios.

On 2026-12-23 volley_checkpoint cleared the five affected campaign reviews after running the 31 signed cases and all 26 direct cases. The reviewer checked failed writes before and after approval and interruptions, retries after Shield, Inspiration and Concentration, private prompts, reload during a decision and retention of individual cards. Phase 2 remains open.
