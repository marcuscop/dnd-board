# Waterborne travel · 2026-12-30

Compared the [independent inventory](vessel-source.md), [113](../../docs/decisions/113-waterborne.md) and [core ledger](../core.json) against the vessel catalog, stage rates, save timing, visibility, Quick Search and DM controls. The previous combined vehicle entry now separates drawn vehicles, Airship, other vessel rules and magic exceptions from ordinary water travel. Waterborne uses the shared terrain table without pace modifiers.

- The implementer ran 113 focused cases, TypeScript and four Chromium flows including [downstream travel and player Navigation](../../tests/e2e/vessel.spec.ts). A full 24 hours stops for all sixteen extended travel saves.
- clock_review checked the individual printed pages, implementation and evidence in both directions. All 32 linked tests and two independent probes passed, including mixed altitude and acclimation at the daily limit and fractional current and towing across reloads.
- clock_checkpoint cleared 33 signed cases and nine vessel cases plus six probes covering legacy migration, backup, private distance, stale stages, voluntary failure, Lucky, Inspiration, multi-person saves, retry, cancellation, rest and daily reset. All five signed records cleared for renewal.

Keep effective crew, available propulsion, quarter mph inputs, the shared daily limit and passenger saves provisional. No phase sign-off.
