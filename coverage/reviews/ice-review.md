# Slippery Ice · 2026-12-30

Compared the [independent inventory](ice-source.md), [107](../../docs/decisions/107-slippery-ice.md) and [core ledger](../core.json) against ground movement, displacement, turn boundaries and the shared save path. Entry counts per creature across all ice on any one turn. The start save remains independent. Leave geometry and simultaneous ordering provisional.

The implementer ran 146 focused cases, then all 15 ice cases including the added Lucky retry. TypeScript and four Chromium cases passed, including [Quick Search, owner choice and DM displacement](../../tests/e2e/ice.spec.ts).

clock_review found Quick Search advertised ice to unsupported assets. Limited the terms to party Move and Crawl. TypeScript and the browser case passed again. Independent review cleared all 15 ice cases and three probes for nested choices and Dodge expiry.

clock_checkpoint cleared 33 Phase 1 cases and 15 ice cases plus nine probes for first write and legacy backup, approval into voluntary failure, concentration after Burning into an ice save, private replies, restarts and failed-write retries. All five affected Phase 1 records cleared for renewal.

Keep separate work open for magic gear, situational modifiers, assets, automatic linkage to other movement and Thin Ice. No phase sign-off.
