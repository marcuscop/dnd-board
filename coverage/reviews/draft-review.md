# Drawn land vehicles · 2026-12-30

Compared the [independent inventory](draft-source.md), [114](../../docs/decisions/114-drawn-vehicles.md) and [core ledger](../core.json) with draft capacity, stage validation, player checks, timing and persistence. Applied the specific land vehicle rule on p. 12 to drawn vehicles with no listed mph. Split Airship from the earlier combined entry. Keep ordinary carrying, dragging, lifting and pushing separate.

- The implementer ran 96 focused tests, TypeScript and five Chromium flows. The [mixed wagon test](../../tests/e2e/draft.spec.ts) exercises the limit, excess weight, player view and completed distance.
- clock_review cleared 45 linked and related tests plus two independent probes covering exhausted mount allowance, Arctic gear, mixed teams, fractional overloads and stale stage requests.
- clock_checkpoint cleared all five records with 33 signed tests, 13 drawn vehicle cases and six probes covering legacy migration and backup, prior vessel saves, sustained carry, cancellation, stale requests, private projections and interrupted altitude saves with failed writes and retries.

Keep the pace ruling and DM-confirmed team, load, route and passenger restrictions provisional. No phase sign-off.
