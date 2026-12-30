# Strong Wind · 2026-12-30

Compared the [independent inventory](wind-source.md), [110](../../docs/decisions/110-strong-wind.md) and [core ledger](../core.json) against attack rolls, sandstorm Perception, ordinary fog, exposed fires, movement, encounter order and falls.

- The implementer ran 195 focused cases and 51 follow-up cases. TypeScript and five Chromium flows passed, including [fog dispersal, flight, Quick Search and turn end](../../tests/e2e/wind.spec.ts).
- clock_review cleared 14 wind cases and three independent probes covering dismounts, fog during attacks and weather after reload. The reviewer found that the warning could omit the mount. The queue now names each affected participant directed this turn, including after release.
- clock_checkpoint reproduced removal of a flying mount bypassing the landing requirement. The same check now covers roster removal and turn end. After the fix, 33 signed Phase 1 cases, 14 wind cases and seven independent probes passed, including legacy saves, privacy, dismount and reload, fog, Oil and interrupted fall retries. An additional projection probe confirmed that directedThisTurn survives reload through the underlying turn state and stays out of saves. All five affected records cleared for renewal.

Keep attacker exposure, concealment, protected flames, sandstorm confirmation and DM-assisted landing provisional. Specific spells, geometry and creature assets remain open. No phase sign-off.
