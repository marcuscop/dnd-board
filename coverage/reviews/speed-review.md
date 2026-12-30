# Sustained high Speed travel · 2026-12-30

Compared the [independent first pass](speed-source.md), [112](../../docs/decisions/112-sustained-speed.md) and [ledger](../core.json) with stage rates, time accounting, extended travel and persistence. Split the combined entry to keep specific carriers and automatic eligibility open.

The first pass used continuous text whose page numbers sometimes precede adjacent material. PDFKit verification against individual SRD 5.2.1 pages gives Round Down pp. 5 and 187, ordinary pace and mounts p. 12, Phantom Steed p. 152, Wind Walk p. 174, special travel p. 192, Environmental Effects p. 195, Carpet of Flying p. 215, Feather Token Bird p. 221 and Horseshoes of a Zephyr p. 226. Corrected related travel, daily intake (p. 185), cold gear (p. 96), ice, precipitation and wind references in the ledger and tests. The original source inventories remain unchanged.

- The implementer ran 88 focused cases. TypeScript and three Chromium flows passed including [three Fast hours](../../tests/e2e/sustained-travel.spec.ts), mounted travel and an interrupted march.
- clock_review cleared 28 sustained and ordinary travel tests, two independent probes and the final precision guard. The page corrections above address the review findings.
- clock_checkpoint cleared all five signed records with 33 Phase 1 and 15 sustained cases plus six probes covering migration and backup, stale state, private rolls, voluntary failure, Lucky, Inspiration, retries at altitude, browser limits, rest and day reset.

Keep eligibility, duration and whole miles across matching stretches provisional. No phase sign-off.
