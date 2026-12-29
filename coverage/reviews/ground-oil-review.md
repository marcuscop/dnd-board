# Ground Oil · 2026-12-28

Compare the [inventory](oil-source.md) frozen in 1dd4c4e with [067](../../docs/decisions/067-ground-oil.md), [Actions and timing](../core.json), [ground Oil cases](../../tests/test_ground_oil.py) and [Chromium](../../tests/e2e/ground-oil.spec.ts).

- Verify a named public square from the quick bar and sheet, one carried flask, level ground within 5 feet, Utilize or eligible Fast Hands, approval and revalidation. Require the DM to confirm ignition separately.
- Cover entry, re-entry, shared turn ends, expiry, overlapping patches, elapsed time, Fire defenses, coating and Concentration. Exercise failed writes and retries for placement, approval, controls, damage, resumed saves, expiry and rests.
- Leave geometry, ignition sources, elapsed time outside initiative and unlit cleanup assisted. Keep the shared limit provisional. Track fuel separately in the [lighting inventory](light-source.md).

On 2026-12-28 flame_review cleared Partial coverage after 16 focused cases and independent probes. Fixed the damage log to name the patch entered when several are occupied. Ignore stale Fast Hands selections after eligibility changes. Confirmed rider and mount Concentration prompts resolve separately on the shared turn.

On 2026-12-28 flame_checkpoint cleared five Phase 1 records after 31 signed cases, 20 ground Oil tests and 16 independent probes. Removing the last patch left hit memory outside rollback protection. Retain the limit through repouring, protect it independently and clear it on turn change, rest and initiative boundaries. Added four failed-write regressions. Refresh sheets on initiative changes and release the old clock on encounter end. Verified privacy, legacy saves, restart, retries and shared turns.
