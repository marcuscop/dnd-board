# Dodge review

2026-12-22 · [Frozen inventory](dodge-source.md) at 3524b02 · [Decision 030](../../docs/decisions/030-dodge.md)

The action checklist omitted payment and variants. The condition checklist and the bolt save gap refer to the same two loss events. The full rule adds the sight qualification absent from the action summary. The following evidence is in tests/test_dodge.py.

| Source | Ledger and evidence |
| --- | --- |
| 1–2, 12 | test_payment covers controller, turn, retry, surge, reload and duration. test_checkpoint covers payment, advance, removal and end. |
| 3–5, 8 | test_attacks covers visible and unseen, Invisible, Blinded, cancellation and a new ruling for a preserved card. test_nested_spell covers same-pair attacks. test_fire_bolt checks the lower die and DM authority. test_blindsight checks the independent Blinded benefit. tests/e2e/dodge.spec.ts exercises declaration, reload, DM sight and expiry. The attack row remains partial for a different pair or changes between nested rolls. The table handles sight and opportunity triggers. |
| 6–8 | test_saves, test_grapple and test_lightning distinguish saves from checks, other abilities, damage areas and choice of saving throw ability. test_grapple_reroll checks the second die and retry. See also lightning-source.md 7 and test_unarmed_actions.py::test_save_authority_and_persistent_hold for voluntary failure. |
| 9–10 | test_loss, test_zero and test_checkpoint cover conditions, actual Speed, HP, exhaustion, Grapple response and durable loss. Reconcile the duplicate condition row here. |
| 11–18 | The extra action from Action Surge is covered above. Separate rows remain open for Ready, Haste and Slow, class exceptions, mounts, compulsion and both command models. The comparison with related class abilities is unaudited. Independent mounts use ordinary initiative. |

## Findings on 2026-12-22

- dodge_checkpoint reproduced a failed HP correction that released another character from Grappled. The rollback now restores all affected condition overrides and holds. The hp_holding case checks a failed correction, retry and reload. The reviewer cleared all five changed Phase 1 records after rerunning the 31 signed cases.
- dodge_review found that Blindsight was canceling the independent attack benefit of Blinded. Only Invisible has the sight exception. The regression verifies both modifiers and one die (pp. 177, 184).
- Fire Bolt exposed a second application of direct attack target modifiers after the Inspiration window. The resolution now carries the already modified roll through to the result. The regression checks a single Dodge entry and a miss on the lower die.

On 2026-12-22 dodge_review cleared the implemented scope after rerunning all 29 Dodge cases and checking related conditions, voluntary failure and Inspiration. dodge_checkpoint reconfirmed rollback and the five signed records. The implementer ran the browser suite and repeated the sight and distance flows. Phase 2 remains open.
