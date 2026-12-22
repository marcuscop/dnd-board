# Resume gameplay development

Work on `dev`. Inspect `git status -sb`, `git worktree list` and recent commits first. If another worktree already has `dev`, use that checkout and preserve unrelated edits. Refresh this handoff when the next task changes. The [rules ledger](../coverage/README.md) owns the detailed status.

## Current work

Phase 2, **Actions and timing**. The last gameplay change was `b0dc217`, Hunter’s Mark, following Divine Smite in `b07c7d4`. Both have tested casting paths and open requirements. See [decisions 019](decisions/019-hit-spells.md) and [020](decisions/020-hunters-mark.md). Phase 2 still needs independent inventory reconciliation and sign-off. Keep the phase open while any requirement remains unresolved.

## Next batch

1. First pass saved in [slotless casting](../coverage/reviews/slotless-source.md) on 2026-12-21. Reconciliation underway. Start with **ritual casting**, then **magic-item casting**. The shared question is when casting a spell uses the turn’s spell slot allowance. Give a fresh source auditor only that scope and [SRD 5.2.1](https://www.dndbeyond.com/srd), starting at pp. 104–105 and following relevant cross-references. Preserve the dated first pass before comparing it with the project.
2. Follow the [three-role process](../coverage/README.md#independent-review). Compare the inventory with [actions and combat](../coverage/reviews/actions-combat-source.md) and split “Check slotless rituals and magic items against the turn allowance” in [core.json](../coverage/core.json). Keep unresolved exceptions visible. The next related entry covers noncasting slot expenditure.
3. Trace `spell_payment` and `_declare_spell` in [action_service.py](../dnd_board/application/action_service.py) and `check_cast_payment` in [resource_service.py](../dnd_board/application/resource_service.py). Test both orders with a paid cast, denial paths, resource balances, interruption and reload where applicable. Respect [DESIGN.md](../DESIGN.md) when extending shared mechanics. Existing spell-specific branches for Hunter’s Mark need follow-up before treating them as reusable.
4. Run the linked tests, dashboard validation and applicable checks in [AGENTS.md](../AGENTS.md). Record independent review and fixes. Run `npm run audit -- --phase 2` for remaining blockers. Only open the phase PR from `dev` to `main` once the phase passes review and audit.

## Table judgment

Use [spatial adjudication](decisions/001-geography.md) for facts the engine cannot infer. A reminder can explain a constraint without interrupting play. Ask for a ruling when the answer changes a mechanical outcome, such as close hits against an Unconscious target. Track the human judgment separately from the automated consequence. A reminder alone does not establish coverage. Apply the [completion policy](../coverage/README.md#completion-policy) to each requirement.
