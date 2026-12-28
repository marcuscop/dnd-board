# Oil coating · 2026-12-28

Compare the [source inventory](oil-source.md) frozen in 1dd4c4e with [066](../../docs/decisions/066-oil-coating.md), [Actions and timing](../core.json), [Oil cases](../../tests/test_oil.py), [stock](../../tests/test_inventory.py) and [Chromium](../../tests/e2e/oil.spec.ts).

- The catalog already specified one pound and 1 SP. Add inventory stock and an attack replacement. Check ownership, quantity, free hand, distance, Total Cover, half cover, DC equality and blindness. Confirm a known target and path. Spend the flask on either outcome and preserve remaining attacks.
- Verify guided choices, voluntary failure, Inspiration, review, readied response, failed writes and restart. Confirm the coating persists through reload, refreshes without stacking, dries on time and supports DM expiry and completed rests.
- Verify actual Fire damage before adding the bonus once. Check a spell save, grouped components, non-Fire damage, rounding to zero, immunity, resistance and vulnerability, a single damage reduction roll, temporary HP, Concentration and separate ignition and Burning ticks. Exercise the generic adjustment with Cold.
- Keep the timing assumptions provisional. Objects, damage thresholds and exceptional effects remain open. Track ground Oil and device fuel separately as Missing. Compare the Alchemist’s Fire row with the repeated Fire test.

On 2026-12-28 flame_review cleared the Partial coating scope after 36 Oil and inventory cases and four focused reruns after the typed coating change. Independent probes confirmed that 1 resisted Fire caused no bonus, a subsequent Burning tick of 3 dealt 4 through resistance, and one combined hit at zero HP cost one death save failure. Review found a stale Alchemist’s Fire note and missing ground and fuel entries. Updated the ledger.

On 2026-12-28 flame_checkpoint cleared the five Phase 1 records after 60 signed, Oil and inventory cases and 13 independent probes. Repeated 31 signed cases and 16 targeted checks after the final damage change. Verified legacy saves, rollback, retry, reload, cross-owner decisions, privacy, shared turns, manual drying and rest.

The first full browser run exposed duplicate Water exposure panels on the DM sheet. Give sibling controls distinct React keys. flame_review checked the fix. Verify a single panel before and after drying. The rerun exposed a separate Flame Blade test race during reload. Wait for in-flight HTTP intercepts when removing the mock. The complete Chromium rerun passed all 102 cases.
