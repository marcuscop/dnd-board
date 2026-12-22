# Noncasting slot expenditure · 2026-12-22

Independent auditor **noncasting_source** supplied the [first pass](noncasting-source.md) preserved in 7ad55ac. **Codex** compared it with the [actions inventory](actions-combat-source.md), the generic noncasting test and the existing spell allowance, Quickened Spell and Spell Recall rows.

Both inventories distinguish spending a slot from casting. The old generic test calls the resource service directly. It proves the payment distinction but leaves player access, costs, timing, persistence and triggers untested. The first pass adds those requirements, including the reverse exchange. Page 66 also specifies minimum class levels for creating each slot. Decision 022 records the cap and timing interpretations. Ordinary casting on another turn and free Divine Smite have separate tests. Keep their interactions with Pact Magic open until a pact weapon and distinct slot source exist.

The implementation covers conversion and creation with ordinary slot pools. The ledger separates those paths from Eldritch Smite, which additionally requires invocation access, a weapon binding, a once-per-turn hit decision, Force damage and optional Prone. The combined effect must preserve Divine Smite as a separate spell declaration.

## Independent review · 2026-12-22

Reviewer **review** checked the source and both inventories against the sheet controls, exchange handler, persistence and tests. The initial denial tests for minimum levels also lacked the destination slot pool. The corrected cases inspect the grant below and at each threshold with nine additional Wizard levels. Another case now verifies off-turn conversion leaves both Reaction and casting allowance available. The reviewer reran all 17 Font cases and accepted the ordinary-pool rows.

Reviewer **checkpoints** inspected decision 002 and all five signed Phase 1 records against the runtime and server changes. The 29 distinct signed nodes passed all 31 cases before digest renewal. The reviewer identified an in-memory rollback risk after a failed save. The exchange now restores balances, capacity, encounter and history on failure. The final 17 cases include a forced disk failure and successful retry.

The implementer also verified an authored exchange with a different cost, reward and Action timing, bringing tests/test_font.py to 18 cases. A Playwright failure exposed duplicate sibling keys on sheet controls. Distinct keys restored the Armor Class update and all 41 browser cases passed. The armor, ritual and exchange cases passed again after generalizing the displayed activation label.
