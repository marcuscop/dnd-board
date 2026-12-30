# Heavy Precipitation · 2026-12-30

Compared the [independent inventory](rain-source.md), [109](../../docs/decisions/109-precipitation.md) and [core ledger](../core.json) against the active and passive Perception paths, sheet state, portable lights, Burning and ground Oil.

- The implementer ran 179 focused cases and 99 follow-up cases after review. TypeScript and five Chromium flows passed, including [player, DM and tool sight checks](../../tests/e2e/precipitation.spec.ts).
- clock_review reproduced a rain failure on older characters without equipment and a lost sight declaration on Navigator’s Tools. Read optional equipment, forward the sight flag through tool review and resolution, and disable Oil weather changes during review. The reviewer cleared all 16 precipitation cases and seven independent probes after the fixes.
- clock_checkpoint cleared 33 signed Phase 1 cases and 16 precipitation cases plus five probes covering legacy backups, private interruptions, failed-write retries, Oil occupancy and hit limits, flame transfers and dousing, and single payment after a failed tool check save. All five affected records cleared for renewal.

Keep geometry, exposed Lamp and protected Lantern classification, relighting, ordinary Burning and remaining Oil duration provisional. Special flames, other locations and creature assets remain open. No phase sign-off.
