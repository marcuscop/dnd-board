# Extreme heat and cold · 2026-12-30

Compared the [independent inventory](weather-source.md), [106](../../docs/decisions/106-temperature.md) and the [core ledger](../core.json) with the party sheet, environmental reports, shared Constitution saves and durable Exhaustion.

Both reviewers reproduced incorrect history when the DM cleared Dead at six Exhaustion. The next failed save claimed seven levels and reimposed Dead. As in 105, preserve the correction when no additional level can be gained. The [regression](../../tests/test_temperature.py) checks the roll, persisted history and character after reload. This fix also covers extended travel and water saves.

TypeScript and three Chromium flows passed after isolating the daily supplies selector and disabling temperature reports during pending reviews. The [browser test](../../tests/e2e/temperature.spec.ts) covers partial hours, reload, owner choice, heat escalation, water access, cold gear and player visibility.

The implementer reran 121 focused tests. clock_review cleared 53 temperature, travel and water cases and five independent probes. clock_checkpoint cleared those 53 cases, 33 signed Phase 1 cases and seven additional probes covering legacy backup, private decisions, interruptions, nested Inspiration and retries after manual revival across all three hazards. All five affected Phase 1 records cleared for renewal.

Keep uninterrupted hours, water reset, automatic successes counting toward escalation, DM-confirmed protection and event ordering provisional. Creature assets, automatic shelter, magic gear and remaining save modifiers stay open. No phase sign-off.
