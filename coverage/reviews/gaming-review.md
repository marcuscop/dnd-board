# Gaming Sets · 2026-12-28

Compare the independent [tool inventory](utilize-source.md) from 2dcfaa2 and [gaming_source inventory](gaming-source.md) with [080](../../docs/decisions/080-gaming-sets.md), [Actions and timing](../core.json), [Gaming Sets](../../tests/test_gaming.py), [all tool checks](../../tests/test_d20_audit.py), [stock](../../tests/test_inventory.py) and [Chromium](../../tests/e2e/gaming.spec.ts).

The two checks already appeared in the catalog. Added stock for each variant, matching carried or explicitly shared sets, a public game label and a participant choice for cheating detection. Tested each proficiency, both sides of each DC, payment, training, Fast Hands, private identification, stale approvals and persistence. The DM handles the private answer and any stakes. Keep feature-specific interactions and extra actions in their own audits.

Chromium covered public card targeting, confirmation after selection, clearing the participant and label when switching tasks, shared play on the sheet and DM review of both checks. The [existing Dice Set scenario](../../tests/e2e/board-and-sheet.spec.ts) encountered the free-hand guard while Marina held a sword and shield. The test now stows and restores her sword. All 13 focused browser tests and 113 focused backend tests passed.

On 2026-12-28 flame_checkpoint cleared 80 focused cases and nine independent probes covering stale participants and sets, shared use, privacy, Lucky, Heroic Inspiration, failed checkpoints, retries and reload. All five Phase 1 fingerprints remained current.

On 2026-12-28 flame_review compared both inventories with the pinned SRD, decision, ledger, sheet, quick bar and browser scenarios. All 93 backend tests passed. Independent probes covered duplicate participant names and Inspiration retry after a failed write, Incapacitated denial, a failed private Fast Hands check and a successful ordinary check on the same turn.
