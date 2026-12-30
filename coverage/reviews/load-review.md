# Carrying capacity · 2026-12-30

Compared the [independent inventory](load-source.md), [115](../../docs/decisions/115-carrying-capacity.md) and [core ledger](../core.json) with projected abilities, effective size, special speeds, Dash, travel, history and approval. Added explicit limits alongside the existing speed and grapple requirements. Keep grapple movement costs separate from declared load.

- The implementer ran 193 focused cases and 56 follow-up load and builder cases, TypeScript and two Chromium flows, including [Quick Search, reload and release](../../tests/e2e/loads.spec.ts). The initial release stored integer zero where the codec expected a float. Corrected the default and verified release across reload.
- clock_review cleared 61 linked and related cases plus three probes covering invalidated loads with Dash active, Strength changes before approval and Powerful Build at larger sizes.
- clock_checkpoint cleared 33 signed and 19 load cases plus five probes covering legacy backup, stale turns and revisions, review privacy and failed writes during voluntary saves, Lucky and Heroic Inspiration on ice. A new character clears any leftover load for that slot.
- The checkpoint reviewer reran all 52 cases and confirmed that rejected creation preserves both loads. Filling the slot cleared only the orphan and preserved the other character’s 5-foot cap across restart.

All five signed records cleared for renewal. Weight declarations, size confirmation and the movement restriction for invalidated loads remain provisional. Phase 2 stays open.
