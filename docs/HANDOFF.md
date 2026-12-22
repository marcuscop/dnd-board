# Resume gameplay development

Work on `dev`. Inspect `git status -sb`, `git worktree list` and recent commits first. If another worktree already has `dev`, use that checkout and preserve unrelated edits. Refresh this handoff when the next task changes. The [rules ledger](../coverage/README.md) owns the detailed status.

## Current work

Phase 2, **Actions and timing**. The Comprehend Languages batch covers ordinary payment, ritual casting and the worn Helm of Comprehending Languages. See [decision 021](decisions/021-slotless.md) and [independent review](../coverage/reviews/slotless-review.md). The reviewed cases passed. Other durations, charged items, scrolls, stored spells and table rulings remain open in [core.json](../coverage/core.json). Phase 2 needs inventory reconciliation and sign-off.

## Next batch

The fresh auditor noncasting_source preserved [noncasting slot expenditure](../coverage/reviews/noncasting-source.md) on 2026-12-22. Reconcile that list against the [actions inventory](../coverage/reviews/actions-combat-source.md) and core.json. Start with Font of Magic, then Eldritch Smite. Keep paid and free casts distinct from slot conversion and on-hit expenditure. Follow the [three-role process](../coverage/README.md#independent-review) through implementation and re-review.

Run the linked tests, dashboard validation, applicable checks in AGENTS.md and `npm run audit -- --phase 2`. Preserve open requirements under decisions 019–020. Only open a dev-to-main PR after review and phase audit pass.

## Table judgment

Use [spatial adjudication](decisions/001-geography.md) for facts the engine cannot infer. A reminder can explain a constraint without interrupting play. Ask for a ruling when the answer changes a mechanical outcome, such as close hits against an Unconscious target. Track the human judgment separately from the automated consequence. A reminder alone does not establish coverage. Apply the [completion policy](../coverage/README.md#completion-policy) to each requirement.
