# Falling and flight loss · 2026-12-25

Compare the [inventory](fall-source.md) frozen in aee295f against [decision 054](../../docs/decisions/054-falling.md), the [ledger](../core.json), [gameplay tests](../../tests/test_falling.py) and [Chromium flow](../../tests/e2e/falling.spec.ts).

- Link both occurrences of flight loss and landing Prone to the same gameplay checks. Resolve a single declared fall. Check active Prone, Incapacitated through Stunned, Fly Speed reduced by Grappled, exhausted movement with positive Fly Speed, hover, rejection and stale approval. Use the existing displaced movement ruling for falling past a creature.
- Check full tens, the 20d6 cap, immunity, temporary HP, positive damage, mitigated zero, existing Prone, knockout at zero and massive damage. Test both liquid skills around DC 15, declining, payment on failure, off-turn use, recharge, interrupted concentration and restoration after failed writes. Reuse the normal damage pipeline.
- The table declares flight, cause, hover and distance. No ongoing altitude simulation. Keep the inventory’s special effects, traps, strong wind, expiring flight, equipment, Slow Fall and Feather Fall open for their own checks. Separate mounted falls and slippery ice. No phase sign-off.

On 2026-12-25 flame_checkpoint cleared all five affected records after 31 signed cases, 27 falling cases and four independent probes. Checked DM-only asset privacy, interrupted Inspiration, Lucky and concentration choices, restart, rollback, retry, replay denial and Reaction persistence.

On 2026-12-25 flame_review cleared all 27 falling tests and independently checked chained choices and rollback. The reviewer identified an unavailable Reaction that could reach approval, missing loading and pending proposal guards, and a stale resource display on turn advance. Check condition eligibility from the sheet and Reaction payment from live encounter state. Revalidate both before proposal and execution. The browser flow verified both controls, including restored Reaction availability on turn advance with sheet polling blocked.
