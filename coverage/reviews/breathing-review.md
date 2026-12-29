# Holding breath and suffocation · 2026-12-27

Compare the [independent inventory](underwater-source.md) frozen in 7130e03 with [059](../../docs/decisions/059-breathing.md), [time](../core.json), [Exhaustion](../conditions.json), [API tests](../../tests/test_breathing.py) and [Chromium](../../tests/e2e/breathing.spec.ts).

- Split the breath allowance out of the turn-end requirement. Exercise negative, zero and positive modifiers, the last protected round, choking, Exhaustion immunity, interrupted turns and roster changes. A mount can spend one round of breath yet have two affected turns in a round.
- Distinguish suffocation levels from general Exhaustion across corrections, level changes, rests, death and restoring air. Check private history, rejected edits, failed writes, retry and reload. Chromium follows the same creature from the DM and player views.
- Keep both rows Partial. The DM handles special causes and breathing abilities. Turn owners cannot yet choose the order of simultaneous end effects. See 059 for provisional timing and recovery.

On 2026-12-27 flame_review and flame_checkpoint both reproduced a stale Invisibility condition in the party save after lethal suffocation. A level change could bring back the spell effect. Persist the conditions remaining after concentration cleanup. The gameplay reviewer cleared the fix after all 20 breathing tests and separate shared-turn recovery and level-change probes.

flame_checkpoint also reproduced a failed manual Exhaustion save leaving live state changed. Protect both correction routes. The reviewer cleared all five affected Phase 1 records after the fixes with 31 signed cases, 20 breathing cases and eight independent probes. These covered interrupted Heroism on shared turns, rollback, restart, retry, stale revisions, released mounts, private assets and legacy saves.
