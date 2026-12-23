# Dash and Disengage review

2026-12-22 · [Source inventory](dash-source.md) at 068e802 · [Decision 031](../../docs/decisions/031-movement.md)

The three existing action checks omitted payment, expiry and alternate permissions. Movement and condition rows both address special speed adjustments. The Opportunity Attack trigger rows concern an ordinary departure. Reaction eligibility and payment remain separate. Evidence is in tests/test_movement_actions.py and tests/e2e/movement.spec.ts.

| Source | Reconciliation |
| --- | --- |
| 1–3, 9 | test_ordinary, test_restrictions and test_checkpoint cover controller, cost, denials, Speed 0, reload, retries, order changes and termination. test_single_participant exercises round wrap. |
| 3–6, 31 | test_surge and test_speed_changes cover independent choices, temporary changes and unchanged base Speed. Authored special speeds receive modeled adjustments. Dynamic sources and mixed-mode expenditure remain open. |
| 4, 6–8 | Existing movement, terrain, creature space, Prone, mounting and mode-switch checks remain open. The table tracks distance and route. |
| 10–11, 20 | test_surge, test_cunning_action and test_feature_specific_permission cover Action Surge, Rogue 2 and a limited grant. Hide, Orc, Thief, Extra Attack, monster features and recharge require their own evidence. |
| 12–19, 32, 34 | Separate gaps for Monk combinations, spells, Ready, compelled movement and magic items. The mount row remains open. Haste and Slow adjust speeds. Their action economy remains incomplete. |
| 21–26, 33 | test_departure and test_ordinary check sight, departure, mover costs, teleport, displacement and Disengage. Browser evidence includes a changed sight ruling and expiry. Resolve payment, simultaneous triggers, special reaches, weapon attacks and unarmed responses at the table. |
| 25, 27–30 | Creature Reaction exceptions, protections and move-specific restrictions remain open. Ordinary Disengage confers no blanket restriction on other Reactions. |

## Independent review · 2026-12-22

movement_checkpoint cleared all five affected Phase 1 records after all 31 signed cases passed before digest renewal. The reviewer also ran the 15 movement cases including six failed writes and checked hidden creature privacy across reload.

movement_review identified an evidence mismatch. The Slow and Haste action restrictions and spell endings are Missing. Speed tests cover the modifiers separately. The reviewer checked the correction and deduplicated Bonus Action permissions, ran all 15 movement and 16 dashboard cases and cleared the implemented scope. The implementer ran the browser suite and repeated movement after consolidating permission checks. Phase 2 remains open.
