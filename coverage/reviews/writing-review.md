# Protective writing, handwriting and wax seals · 2026-12-28

Compare the independent [tool inventory](utilize-source.md) from 2dcfaa2 and [writing_source inventory](writing-source.md) with [078](../../docs/decisions/078-writing.md), [Actions and timing](../core.json), [writing](../../tests/test_writing.py), [all tool checks](../../tests/test_d20_audit.py), [stock](../../tests/test_inventory.py) and [Chromium](../../tests/e2e/writing.spec.ts).

The existing three Dexterity checks had the published DCs but lacked kit validation, named work and the handwriting limit. Added carried tools and stock, public labels and a count of 1–10 with confirmation of someone else’s handwriting. Kept seal duplication separate. Tested success and failure, legacy kits, package versus gold, transfer, Fast Hands, approval, checkpoint retry and reload. Chromium covered all three tasks, including clearing the label and count when switching to a seal. Protection, acceptance and actual document contents stay at the table. Craft, spells and class feature coverage remain separate.

On 2026-12-28 flame_review reread the pinned SRD, compared both inventories with the decision, ledger and implementation, and passed 69 backend cases. Independent probes confirmed malformed counts and tasks fail, a Thief can spend separate action types for handwriting and a seal, and Expertise, tool proficiency and Heroic Inspiration produce one final result after a failed write.

On 2026-12-28 flame_checkpoint cleared 133 repository tests and 30 independent probes including all ten counts, stale transfers, ordinary checks, older kits, privacy, approval, rerolls, rollback and recovery. The five Phase 1 fingerprints remain current. Neither review found blockers.
