# Extended travel · 2026-12-30

Compared [march_source](march-source.md), [104](../../docs/decisions/104-extended-travel.md) and the [core ledger](../core.json) with stage completion, save interruption and recovery paths. Count completed effective travel hours separately for each traveler. Keep recorded time and distance unchanged by altitude. Stop before another threshold could pass. Persist the next saves with the clock and commit each kept result once.

- The implementer ran 64 travel, exposure, time and rest cases, followed by old-stage migration and WebSocket scene protection tests. TypeScript and five Chromium flows passed including [extended travel](../../tests/e2e/march.spec.ts), the mounted hour and both activity tabs.
- Both reviewers reproduced scene clearing during a pending travel save. The WebSocket guard now prevents clearing or deleting tokens until the queue finishes. [Regression](../../tests/test_march.py) includes release after resolution.
- clock_review cleared 24 journey and march tests and three independent probes including different DCs, fractional carry and natural 20 below DC.
- clock_checkpoint cleared five signed Phase 1 records, 33 signed cases, 11 march cases and four probes including persisted NPC effects, privacy, restart during save decisions, stale replies, failed writes and retry.

Keep daily rollover, acclimation confirmation and effective-hour timing provisional. Separate special travel items, mount teams, vehicles, daily supplies, class-specific recovery and sustained high speeds. No phase sign-off.
