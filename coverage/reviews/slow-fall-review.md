# Slow Fall · 2026-12-31

Compared the [independent inventory](slow-fall-source.md), [decision 128](../../docs/decisions/128-slow-fall.md), [core ledger](../core.json), [backend cases](../../tests/test_slow_fall.py) and [browser flow](../../tests/e2e/acrobatic-movement.spec.ts).

- slow128_source distinguished the Reaction when falling from the liquid entry check. Split the single missing row into nine immediate landing checks. Keep timed descents, prevention by magic and refresh between trigger and landing open.
- The implementer ran 167 focused cases and three Chromium flows. Verified Quick Search through reload into the sheet, including both unavailable landing Reactions. Covered a Monk 4 taking 33 rolled damage reduced to 13, then 6 with Resistance and 12 with Vulnerability. Temporary HP absorbed all 12 and the Monk landed Prone.
- slow128_checkpoint passed 78 cases and 12 independent probes covering standalone and surface landings, direct use and DM review, failed writes before and after a delayed Concentration choice, same-room retries and restart. All five Phase 1 fingerprints remain current.
- slow128_review cleared all nine rows with 78 focused tests and six independent scenarios. Verified eligibility after spending actions, declining and short drops, off-turn immunity, massive damage, rejected travel and DM-approved liquid landings across reload. No blocking findings.

Phase 2 remains in progress. Apply the immediate landing assumption only when the table has confirmed the fall and resolved any prior prevention.
