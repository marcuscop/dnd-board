# Opportunity Attack review

2026-12-22 · [Frozen source inventory](opportunity-source.md) at 8eee2dd · [Decision 032](../../docs/decisions/032-opportunity.md)

The prior movement check stopped at the trigger. The single payment row omitted weapon eligibility, Unarmed Strike alternatives, separate Reaction costs and interrupted departures. Additional evidence lives in tests/test_opportunity.py. The broader Reaction timing and monster rows remain open.

| Inventory | Gameplay and ledger |
| --- | --- |
| 1–3, 10 | test_denials and test_reach extend dash-source.md 21–22 and 26. test_dodge_and_sight separates sight in each direction. tests/e2e/opportunity.spec.ts checks passing, spending and reload. |
| 3–6 | test_strike, test_existing_card and test_finesse cover hits, misses, critical and fixed damage, Reaction recovery, no extra attack, wielding and no throws. test_opportunity_modifier exercises an existing tagged modifier without auditing the feat. See dash-source.md 23, 25. |
| 7–9 | test_control, test_size_and_hands and test_checkpoint cover chosen and forced saves, voluntary failure, size, occupied hands, grapple and both shoves. The table handles movement under decision 010. See dash-source.md 24. |
| 3, 5 | test_protection_checkpoint and test_chained_prompt_privacy exercise an intervening Reaction and prompt audiences. test_checkpoint covers direct, Inspiration, chosen save and automatic failure commits. |
| 10–14, 16 | test_known_charmer checks tracked concentration. Other charm sources, protected moves, special prohibitions, Hydra and Marilith, Monk DCs, specific monster attacks and granted alternatives need separate review. See dash-source.md 25–30. |
| 15 | test_recheck_exit covers a second attacker after a Grapple stops movement. The DM rechecks facts for each attack. Automated simultaneous ordering and interruption of a mapped route remain open. See dash-source.md 33. |

## Independent review · 2026-12-22

oa_checkpoint reproduced a privacy leak when a guard declined Protection and the next guard’s prompt appeared in the response. The server now filters chained responses by prompt owner. test_chained_prompt_privacy checks two guards. The reviewer verified the fix, failed writes including a save followed by Inspiration, dashboard preview isolation and the two WebSocket close paths. All 31 signed Phase 1 cases passed again before renewing the five affected fingerprints.

oa_review cleared the ordinary action after checking the SRD, both inventories, 25 focused cases, the exit recheck and associated evidence. The implementer ran the browser flow. Phase 2 remains open.

After CI exposed three older tests that relied on the leak, oa_review and oa_checkpoint verified that each next responder retrieves their own prompt and the previous responder cannot see it. The original damage, ordering and Pact slot assertions still pass. oa_checkpoint reran all 31 signed cases and cleared SAVE_MIGRATION and SNAPSHOT for renewal.
