# Flurry of Blows · 2026-12-31

Compared the [independent inventory](flurry-source.md) to [122](../../docs/decisions/122-flurry.md), the [core ledger](../core.json), the Focus pool, [121](../../docs/decisions/121-bonus-strike.md) and the attack, control, movement and turn paths.

- flurry122_source checked SRD 5.2.1. Flurry grants its own sequence from Monk 2. The Monk 10 upgrade preserves the cost. Equipment controls the Martial Arts substitutions separately. See the existing rest and initiative evidence for Focus recovery.
- The implementer ran 139 focused cases and checked [sheet and Quick Search](../../tests/e2e/flurry.spec.ts) through player and DM sessions. The first browser attempt stopped at the expected distance question after a knockdown. Added the ruling and [regressions](../../tests/test_flurry.py) for denied distance on attacks and control options.
- flurry122_checkpoint cleared all five stale records with 33 signed cases, 16 Flurry cases and 16 independent probes. Verified payment across restarts including free play, expiry, abandonment, approval, automatic and chosen saves, privacy, Inspiration, failed writes and retry in the same room.
- flurry122_review checked 123 linked and related cases plus 11 probes. Corrected out-of-reach control approval and disabled unavailable control strikes. Confirmed Fighter Extra Attack, target changes, occupied hands, Shield, changed equipment and stale part denials. After extracting the typed grant and cost the reviewer reran all 16 Flurry cases and the independent [multipart activation test](../../tests/test_encounter.py).

The ordinary Monk 5 Extra Attack grant is missing independently of Flurry. Track it separately. Keep the movement assumption provisional and leave class riders, special anatomy, Slow and Haste exceptions open. Phase 2 remains in progress.
