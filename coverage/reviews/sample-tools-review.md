# Food, drink and object checks · 2026-12-28

Compare the [frozen inventory](utilize-source.md) from 2dcfaa2 with [072](../../docs/decisions/072-sample-tools.md), [Actions and timing](../core.json), [sample cases](../../tests/test_samples.py), [shared checks](../../tests/test_utilize.py), [D20](../../tests/test_d20_audit.py), [inventory](../../tests/test_inventory.py) and [Chromium](../../tests/e2e/utilize.spec.ts).

All nine listed checks existed. Seven tools lacked catalog ownership validation, public sample names and targeted review. Keep the DM’s answer separate. Neither a successful detection nor improved flavor changes a condition or food safety. Match the previous 24 hours on both container checks. Keep other equipment interactions such as the Magnifying Glass and class exceptions such as Reliable Talent open.

On 2026-12-28 flame_review checked the source, decision, ledger and 83 backend cases. Verified seven purchases for 141 GP, use after reload, legacy IDs, Fast Hands and wrong-tool rejection. Cooking and brewing cannot select or ignite Oil. Added an unlit Oil square to the Chromium cooking scenario after review.

On 2026-12-28 flame_checkpoint cleared five Phase 1 records after 31 signed cases, 24 Utilize cases, 30 inventory and D20 cases, 28 sample cases and 14 independent probes. Checked transfer, privacy, interrupted approval with Inspiration and Lucky, blocked writes, rollback, retry and restart. Corrected the test assertion to allow empty condition lists.
