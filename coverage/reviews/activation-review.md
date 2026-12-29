# Charged item timing · 2026-12-29

Reconciled the [activation inventory](activation-source.md) with [096](../../docs/decisions/096-item-activation.md) and the [core ledger](../core.json). Existing tool and Oil support left the managed inventory path charging an ordinary action for every kit and chime. Slotless Knock also bypassed the separate levelled spell record under 018.

- [Backend](../../tests/test_item_activation.py) checks both action categories, eligibility, restricted extra actions, both orders of Quickened Spell, approval, denial, failed writes, retry and restart. The implementer ran 77 focused cases and reran all 13 final activation cases. Both [Chromium flows](../../tests/e2e/magic-item.spec.ts) passed including selection by card, targeted review of both items and charge counts after reload.
- flame_review and flame_checkpoint both reproduced stale turn IDs accepted after combat ended. Compare the submitted turn with the current turn even outside combat. flame_review also found same-named patients indistinguishable in the approval. Use the shared character label in both selectors, proposals and history. All 13 cases and independent stale-turn and patient probes cleared.
- flame_checkpoint cleared all five affected campaign records after 99 checks including 16 independent probes. The final 64 checks covered the duplicate-name update including a private NPC, event visibility and recovery.

Only the two managed charged uses are covered here. Keep potion timing, other item grants, general item spell restrictions, reactions and the remaining activation checklist open. Preserve DM adjudication of access and object effects. No family or phase sign-off.
