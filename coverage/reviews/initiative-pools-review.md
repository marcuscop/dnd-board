# Class pools on Initiative · 2026-12-29

Compared the [frozen inventory](initiative-pools-source.md) at 28bb828 with [092](../../docs/decisions/092-initiative-pools.md), [089](../../docs/decisions/089-initiative-recovery.md) and the [core ledger](../core.json). Existing Initiative recovery handled Improve Fate. Neither class had an owner pool. A target balance now complements additive and full recovery.

- [Backend evidence](../../tests/test_initiative_pools.py) covers class thresholds with multiclass levels, low Charisma, balances above the target, both rests, fixed scores, physical rolls and final Heroic Inspiration decisions. Force save failures for corrections, confirmed table rolls and resumed rerolls. Verify authorization, no early publication, rollback, retry and reload.
- [Chromium](../../tests/e2e/initiative-pools.spec.ts) checks the live owner sheet, recovery hints, DM scores and roll summaries, manual spending and reload. The implementer ran this alongside charges and Initiative recovery.
- The implementer reproduced a failed correction that left live state changed. Use the shared checkpoint. Both reviewers found that pending Lucky prompts also allowed unsaved changes. Defer corrections until resolution. flame_review found an authored tracker displaying class recovery it lacked. Use the authored description and policy and reserve custom IDs.
- flame_review cleared 30 focused tests after the fixes. flame_checkpoint cleared five affected Phase 1 records after 134 signed and focused cases and seven independent probes including approval, repeat failures, dual Inspiration, legacy balances and visibility. The implementer reran 415 cases around sheet corrections.

Keep recipient dice, transformations, optional conversion, other recovery choices and the broader Initiative inventory open. No phase sign-off.
