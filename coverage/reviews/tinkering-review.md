# Tinker’s Tools · 2026-12-28

Compare the independent [inventory](utilize-source.md) frozen in 2dcfaa2 with [074](../../docs/decisions/074-tinkers-tools.md), [Actions and timing](../core.json), [tinkering](../../tests/test_tinkering.py), [shared checks](../../tests/test_d20_audit.py), [inventory](../../tests/test_inventory.py), [lighting](../../tests/test_lighting.py) and [Chromium](../../tests/e2e/tinkering.spec.ts).

The check existed. Missing pieces were ownership, naming, individual items, transfer and expiry. Keep Craft separate. The table confirms scrap and resolves function and weight. Use one minute per successful check. A second creation never extends the first.

On 2026-12-28 flame_review cleared 15 tinkering and 96 shared tests. Independent probes included two identically named creations, simultaneous lamp and item timers, level change, interrupted rest, rollback and transfer. Checked the ledger and decision. The Chromium scenario exercises quick search, skill choice, DM approval, Give and expiry from Inventory.

On 2026-12-28 flame_checkpoint cleared five Phase 1 records after 65 checks, including interrupted turns and rests, rollback, retry and reload. Both reviewers reproduced a legacy player ID hiding an expiry event and a redundant Carried slot assignment surviving expiry. Normalize IDs for history and reject slot changes for temporary items. Both reviewers verified the fixes after reload.
