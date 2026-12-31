# Light weapon follow-ups · 2026-12-31

Compared the [source inventory](light-follow-source.md), [120](../../docs/decisions/120-light-follow.md), [039](../../docs/decisions/039-readied-attack.md), [119](../../docs/decisions/119-martial-rolls.md) and [core ledger](../core.json). Split the former Martial Arts follow-up item and the bond interaction. The scope is a single qualifying opener and a separate wielded weapon. Keep multiple openers, weapon changes, ammunition, Loading, mastery and competing effects open.

- light120_source checked SRD 5.2.1 before implementation. Opposite hands are illustrative. Nick requires mastery and the source leaves the weapon carrying it ambiguous.
- Implementation checks cover [Light attacks](../../tests/test_light_follow.py), [sheet and Quick Search targeting](../../tests/e2e/light-follow.spec.ts), TypeScript, submerged range, weapon bonds, Ready and the dashboard. A critical hit with Two-Weapon Fighting exposed a doubled negative modifier. The style now restores only the missing part.
- light120_checkpoint cleared all five stale Phase 1 records after 33 signed cases, ten initial Light cases and seven extra probes. These exercised deferred Inspiration, private prompts, untargeted rolls, stale proposals, DM approval, automatic misses, failed writes, same-room retry and reload. The signed audit passed again after renewal.
- light120_review found that an ability could trigger another grant through the underlying weapon’s activation. The reviewer also reproduced duplicate ability bonuses and a thrown melee weapon receiving a crossbow rider. Corrected all three and retained own-turn readied Attack behavior under 039. The independent rerun passed 99 linked and related tests and ten probes. Full Crossbow Expert verification remains open for the 2024 Player’s Handbook.

Phase 2 remains in progress.
