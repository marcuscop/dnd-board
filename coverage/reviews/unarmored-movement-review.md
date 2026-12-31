# Conditional class Speed increases · 2026-12-31

Compared the [independent inventory](unarmored-movement-source.md), [decision 126](../../docs/decisions/126-unarmored-movement.md), [core ledger](../core.json), [backend tests](../../tests/test_unarmored_movement.py) and [browser flow](../../tests/e2e/unarmored-movement.spec.ts).

- speed126_source identified the five Monk thresholds and the independent Barbarian increase. The old movement row lacked the multiclass, derived speed and equipment interactions. Split those checks and track the separate Strength penalty for armor. Keep Acrobatic Movement and remaining special speed sources open.
- The implementer ran 172 focused cases and two Chromium flows. The Monk 2 Step test now expects a 55-foot Dash from a 45-foot Fly Speed. Verified that Roving-derived rates inherit the conditional increase once and equipment changes preserve movement spent. The sheet displays active and suppressed bonuses. A previously approved amount remains fixed while an outstanding Step proposal with a changed amount requires a new declaration.
- speed126_checkpoint passed 50 linked and related cases and 17 independent probes. Verified equipment, Dash, Step, travel, changed proposals, failed writes, same-room retries and reload. Phase 1 fingerprints remain current.
- speed126_review cleared 171 linked and related cases and 16 independent probes including Thief climbing, multiclass stacking, duplicate Longstrider, Shield restrictions, Stunned and Dash persistence.

The order of modifiers and existing Dash timing remain provisional. Phase 2 remains in progress.
