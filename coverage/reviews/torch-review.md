# Candles and Torches · 2026-12-28

Compare the [source inventory](light-source.md) frozen by light_source in 7568c0b with [069](../../docs/decisions/069-candles-torches.md), [Actions and timing and Damage](../core.json), [lighting and attack cases](../../tests/test_torch.py), [stock](../../tests/test_inventory.py) and [Chromium](../../tests/e2e/torch.spec.ts).

- Confirm one unit per ignition, a Bonus Action with Tinderbox, elapsed time and expiry, split IDs and weights, transfer, reload and table-confirmed snuffing. Use full review on Lighting under [068](../../docs/decisions/068-lighting.md).
- Check card targeting, wielding, Simple training, underwater penalties, fixed damage, Extra Attack, Critical Hit, readied attacks, Opportunity Attack exclusion, Inspiration ownership, stale review and coating. Keep the lit requirement and interrupted burn timing provisional. Other ignition sources, magic items, visibility and unusual riders remain open.

On 2026-12-28 flame_review cleared Partial coverage after 19 cases plus lighting, inventory and independent probes. Deny standalone Torch damage on both declaration and execution. Repeated requests after two attacks now leave HP unchanged. Confirmed expiry and resistance. Clarified held Torch and free hand guidance. Corrected the Opportunity Attack test to exercise DM eligibility.

On 2026-12-28 flame_checkpoint cleared five Phase 1 records after 78 checks including 31 signed cases and 15 independent probes. Broadcast sheet changes after slot commits. Protect rests, grants and overflow replies with or without an active light. Verified rollback before retry, split stacks, transfers, privacy, interrupted expiry and restart. Expanded the rest regression to check short and long rests with both lit and snuffed equipment.
