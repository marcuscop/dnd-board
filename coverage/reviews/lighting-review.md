# Ordinary Lamps and Lanterns · 2026-12-28

Compare the [source inventory](light-source.md) frozen by light_source in 7568c0b with [068](../../docs/decisions/068-lighting.md), [Actions and timing](../core.json), [lighting tests](../../tests/test_lighting.py), [inventory](../../tests/test_inventory.py) and [Chromium](../../tests/e2e/lighting.spec.ts).

- The catalog already had weights and prices. Add stock, per-instance fuel and hood state, full approval, quick action and sheet controls. Cover a single Oil debit, Tinderbox timing, relighting, exhaustion, Fast Hands and hood changes. Check illumination patterns, independent devices and transfers.
- Keep the timing and filling assumptions provisional. Leave aim, visibility, external ignition costs and weather assisted. Keep other fires, Candles, Torches, authored stacks and magic items open.

On 2026-12-28 flame_review cleared Partial coverage after 23 focused cases and independent checks of concurrent devices, stale approval, single-participant expiry and refill. Clarified external DM confirmation and distinguished duplicate devices.

On 2026-12-28 flame_checkpoint cleared five Phase 1 records after 80 checks including 14 independent probes. Register the new state with the party loader. A rejected Inspiration reply during Short Rest restored a copy of the pending rest, so the callback could leave it stuck. Match the stable rest ID. Verify failed writes, denied replies, restart and retry, interrupted rounds, legacy saves, transfers and privacy.

The prior 1dd4c4e Chromium run timed out waiting for a retry alert. A delayed sheet GET reproduced the failure. Show the alert before reconciliation and request a fresh snapshot even during polling. flame_review checked both fixes independently. The two interruption tests and the complete 104-case Chromium run passed after the changes.
