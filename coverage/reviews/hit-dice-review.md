# Sequential Hit Dice review · 2026-12-29

Compared [hitdice_source](hit-dice-source.md), [099](../../docs/decisions/099-hit-dice.md) and [Rests and time](../core.json). The preset path could not let a character see healing before choosing another die. The new option stages one die at a time, preserving the order of mixed sizes and applying the same healing calculation to preview and commit. Retain preset counts and existing eligibility checks.

- The implementer verified the [server paths](../../tests/test_rest_dice.py), 31 timing and Inspiration cases, TypeScript and five targeted Chromium flows including [two live clients and reload](../../tests/e2e/rest-dice.spec.ts). The final pooling change passed 12 focused cases including Durable.
- flame_review ran 38 cases and found that two authored trackers of the same size inflated the pool. Combine their spent counts once against class levels and test both generated and authored pools after reload. Use the shared character label for duplicate names during Inspiration too. The reviewer cleared five cases and independently verified that two rolls reduced a saved 3/5 pool to 1/5 across reload.
- flame_checkpoint cleared all five campaign records with 80 repository cases and three independent probes including visibility, migration, deferred recovery, failed writes, retry and restart. All 75 follow-up cases passed after the pooling correction, including saved overrides and Long Rest recovery.

Nonparty creatures, special recovery modifiers, spell-granted rests, automatic interruption detection and the Long Rest clock remain outside this review. No phase sign-off.
