# Contested checks · 2026-12-28

Compare [nested_source](nested-source.md) frozen in dfb254f, [DESIGN](../../DESIGN.md), [005](../../docs/decisions/005-heroic-inspiration.md), [083](../../docs/decisions/083-contested-checks.md), [D20 tests](../d20.json), [contests](../../tests/test_nested_checks.py) and [Chromium](../../tests/e2e/contest.spec.ts). SRD 5.2.1 pp. 6–8 and 183 cover the shared roll mechanics. Neither Lucky nor Grappling Strike appears in the pinned SRD. Keep their publication audits open. This review checks whether the interpreter honors declared check interactions.

Reproduced the [footwear finding](footwear-review.md) before editing. The defender’s result was final despite a qualifying check interaction. Both contestants now use the ordinary check path, returning their final roll to the suspended contest. A die added by an interaction can still offer Inspiration without restarting the interaction. Existing save and attack paths remain separate. A failed final write uses the same retained result on an identical retry.

The 96 focused backend cases passed after correcting a test that expected Poisoned to disappear when its Disadvantage was canceled. Six Chromium scenarios passed. Two players saw separate prompts in order, with dice and totals. The defender reloaded before spending Lucky.

On 2026-12-28 flame_checkpoint cleared all five Phase 1 records for renewal after 33 signed cases, nine nested check tests, six related regressions and six independent probes. Covered cross-owner decisions, private results, restart, repeated failed writes, retry and condition preservation.

On 2026-12-28 flame_review compared the shared SRD rules, source inventory, design, decisions, ledger and implementation. All 60 backend cases passed. Four independent probes covered sequential choices, declined and unauthorized responses, separate one-use DM rulings, keeping a worse replacement die, checkpoint retry and restart. The reviewer cleared engine parity only.
