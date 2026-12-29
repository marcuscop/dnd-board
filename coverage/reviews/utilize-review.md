# Tool tasks and Alchemist’s Supplies · 2026-12-28

Compare the [inventory](utilize-source.md) frozen in 2dcfaa2 with [071](../../docs/decisions/071-tool-utilize.md), [Actions and timing](../core.json), [task cases](../../tests/test_utilize.py), [all 58 checks](../../tests/test_d20_audit.py), [Help](../../tests/test_check_help.py) and [Chromium](../../tests/e2e/utilize.spec.ts).

- Keep ordinary checks separate. Match one task, its ability and its DC. Preserve Expertise, combined skill and tool Advantage, Help and cancellation. Check both action costs, review labels and timing. Confirm catalog pricing and weight against the tool definition.
- Require carried Alchemist’s Supplies on the two specific tasks. Reject stale approvals after transfer, occupancy or equipment changes. Verify DC equality and failure, Oil ignition after rerolls, no immediate damage and turn-end damage. Leave sample knowledge and other fires assisted.
- Other tools still need individual availability and effect review. Track Reliable Talent independently.

On 2026-12-28 flame_checkpoint cleared five Phase 1 records after 31 signed cases, 19 Utilize cases, 36 Help and D20 audit cases and 10 independent probes. Verified stale approvals, privacy, blocked mutations, legacy equipment, multiple prompts, restart, failed write, retry and duplicate denial. Assigned the explicit Tool category to Alchemist’s Supplies.

On 2026-12-28 flame_review cleared 071 and its ledger entry after 59 distinct backend cases including all 24 Utilize tests. Independent probes confirmed occupied hands prevent spending, a failed Inspiration reroll leaves both squares unlit and a successful Fast Hands check lights only the selected square across reload.
