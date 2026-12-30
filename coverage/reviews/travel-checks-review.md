# Travel Terrain checks · 2026-12-30

Compared the [independent source inventory](travel-checks-source.md), [111](../../docs/decisions/111-travel-checks.md) and [core ledger](../core.json) with the shared stage, ability check, approval, equipment and projection paths. The earlier combined entry now distinguishes the ten overland rows from Waterborne, still open with vehicle travel.

- The implementer ran 90 focused cases after corrections. TypeScript and the [mounted Mountain journey](../../tests/e2e/journey.spec.ts) passed, including the DM distance roll and player Quick Search.
- Both independent reviewers reproduced failed writes escaping recovery for ordinary travel checks and interrupted rolls without equipment or weather. Include all ability checks during an active stage in the gameplay checkpoint. Added automatic and Heroic Inspiration failure and retry cases.
- clock_review verified the revised evidence and cleared ten travel checks and four independent probes.
- clock_checkpoint cleared 33 signed Phase 1 tests and ten travel checks plus five independent probes for Forage, ordinary Survival, Lucky, Inspiration and private encounter distance. Confirmed failed writes retry once and distance has no saved or shared side effects. All five records cleared for renewal.

The DM confirms task, timing, terrain, distance use and consequences. Keep skill defaults provisional. No phase sign-off.
