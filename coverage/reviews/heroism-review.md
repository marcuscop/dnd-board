# Heroism shared casting review

2026-12-22 · [Independent inventory](heroism-source.md) frozen at e7f4129 · [Decision 027](../../docs/decisions/027-shared-protection.md)

The shared payment requirement in core.json previously named Heroism and Call Lightning under direct repetitions. Heroism has one declaration with two automatic benefits and no indexed actions. The earlier Fear regression issued two independent rolls, granted points immediately and retained a synthetic marker. It now checks one casting, denial of the old path, delayed temporary HP and immediate immunity. Call Lightning and other sustained actions remain on the original partial row. Keep the spell catalog and Phase 2 unsigned.

| Source items | Ledger and gameplay evidence |
| --- | --- |
| 1–4 | The declaration, table confirmation and invalid-target rows cover shared costs and recipients. test_declaration checks denials and multi-target reload. test_invalid_and_suppression checks mixed and all-invalid payment. Class preparation validation remains on the existing partial row. |
| 5–8 | The immunity, grant, choice and overlap rows replace the two old buttons. test_choice, test_overlap, test_restart and the two-client browser test cover recipients, weaker grants and persistence. Fear movement enforcement remains part of the wider condition work. Simultaneous ordering is missing. |
| 9–11 | The duration, damage, interruption and deferred decision rows cover concentration. test_checkpoint, test_damage, test_interrupt, test_award_checkpoint and test_rest_checkpoint exercise live rollback, retry and reload. Outside initiative the clock needs table tracking. |
| 12–14 | Ready, Dispel Magic and four Metamagic exceptions remain missing. test_pact_quickened covers the existing Quickened and Pact paths. The prior payment inventory still owns slot pools and preservation, and the interruption inventory owns the responder rules. |

## Independent review · 2026-12-22

**hero_review** checked the pinned SRD, frozen list, ledger and gameplay. For the simultaneous ordering reference in item 6 use printed p. 187. The review found three regressions. Clearing an unrelated condition discarded protection, resolving an old Fear roll replaced the new concentration, and deleting a public NPC during its choice could stall the turn. Retain the independent concentration record, retire pending earlier concentration cards on a legal replacement declaration, and guard scene deletion until the recipient decides. Added edit-order rollback and clarified the verbal and somatic confirmation. The reviewer reran all 32 Heroism cases and the separate Fear regression after fixes and cleared the scoped work.

**hero_checkpoint** found a private offer exposed in both sheet endpoints. Limit the prompt to the recipient and DM. The public protection description remains visible. Added live checks for both endpoints, resumed rest and award failures, NPC decisions, DM HP edits and exhaustion. See the five affected Phase 1 reviews for decision 002.

Keep the timing assumptions provisional and the unsupported rows open. This review does not sign the entire spell or phase.

### Catalog follow-up · 2026-12-22

The first CI run at dabf62d showed two catalog assertions that assumed every spell used activated effects or interactions. Testing the exact Heroism rule exposed a missing typed JSON registration. Added TurnProtectionRule to the type registry and retained the full catalog round-trip comparison and the existing checks for other spells. **hero_review** reproduced the lost rule and cleared the fix after all 16 tests in tests/test_spells.py passed.
