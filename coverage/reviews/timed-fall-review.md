# Timed fall protection · 2026-12-31

Compared the [source inventory](timed-fall-source.md), [decision 129](../../docs/decisions/129-timed-fall.md), [ledger](../core.json), [backend tests](../../tests/test_timed_fall.py) and [browser flow](../../tests/e2e/timed-fall.spec.ts).

- fall129_source identified the trigger, recipients, casting costs, time limit, overlapping grants, independent landing and ordinary impact consequences. The single open ledger entry mixed active protection with casting and Reaction timing. Split out eleven active protection checks. Keep multi-target declarations, independent source removal, earlier Reaction choices and continuous item protection open.
- The implementer ran 137 focused cases and four Chromium flows. Verified a resolved spell on another creature, a second rate through a test definition, and both direct and movement-linked falls. Quick Search started a 95-foot descent. Reload retained the last 35 feet and the next round landed only that creature.
- fall129_checkpoint cleared 49 Phase 1 requirements across 30 nodes and all five changed fingerprints. Eight additional probes included deferred rest, private NPC history, failed writes, same-room retries and restart. Added permanent coverage for initial grants and declarations, short rests, journeys and NPC deletion. All 18 timed descent cases passed. The 31 dashboard and wind checks passed after renewing the five signatures.
- fall129_review cleared the eleven active descent rows against the fourteen source points. Passed 102 focused cases and ten extra probes covering suppression, reassertion, expiry, rest rollback, Incapacitated and off-turn landings, Concentration, liquids and nonparticipants. No blocking findings.

Keep the immediate first step and impact distance after expiry provisional. Phase 2 remains in progress.
