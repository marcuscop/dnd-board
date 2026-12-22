# Resume gameplay development

Work on `dev`. Inspect `git status -sb`, `git worktree list` and recent commits first. If another worktree already has `dev`, use that checkout and preserve unrelated edits. Refresh this handoff when the next task changes. The [rules ledger](../coverage/README.md) owns the detailed status.

## Current work

Phase 2, **Actions and timing**. Font of Magic now exchanges points and ordinary slots using server-projected controls. See [decision 022](decisions/022-resource-exchanges.md), [reconciliation](../coverage/reviews/noncasting-review.md) and tests/test_font.py.

The Comprehend Languages batch covers ordinary payment, ritual casting and the worn Helm of Comprehending Languages. See [decision 021](decisions/021-slotless.md) and [independent review](../coverage/reviews/slotless-review.md). The reviewed cases passed. Other durations, charged items, scrolls, stored spells and table rulings remain open in [core.json](../coverage/core.json). Phase 2 needs inventory reconciliation and sign-off.

## Verification · 2026-12-22

The full backend run started after the ritual batch (873e855) and before Font changes passed 1,203 tests. For Font (640a84b), 207 targeted regression cases passed, including dashboard checks. The final tests/test_font.py passed 18 cases. TypeScript, production build, all 41 browser flows and the 31 signed audit cases passed. The three browser cases for armor, exchanges and rituals passed again after the activation label update.

The Phase 2 audit remains blocked with 0 of 58 tracked records signed off. Review the scope inventory and resolve remaining requirements before treating any entire record as audited.

## Open regression before the next batch

On local `dev` at `051dff4`, forcing `write_room_save` to raise `OSError` during Comprehend Languages left the live action spent and a history entry recorded. The paid cast also spent a slot. The ritual instead started concentration. Reloading hid both failures by restoring the old snapshot.

Start in [table_spells.py](../dnd_board/application/table_spells.py) and [test_table_spells.py](../tests/test_table_spells.py). Follow the [failed checkpoint tests](../coverage/README.md#failed-checkpoint-tests) for both cases. Check whether the worn item and ritual continuation share the fix. Record the review outcome here before moving on.

At review time `origin/dev` was `de8b064`. Five commits through `051dff4` were local only. Recheck the live remote and include outstanding delivery and CI status in the next handoff.

## Next batch

1. Continue with **Eldritch Smite**. The [independent noncasting inventory](../coverage/reviews/noncasting-source.md) was frozen in 7ad55ac. Its [reconciliation](../coverage/reviews/noncasting-review.md) splits the requirements in core.json. Obtain a fresh source pass on the prerequisites for this interaction, including Pact Magic and Pact of the Blade, from [SRD 5.2.1](https://www.dndbeyond.com/srd) pp. 26, 70–74 and relevant cross-references. Preserve it before comparison.
2. Model Pact Magic separately from ordinary slot trackers. Check the slot source on conversion and casting, and tie a qualifying hit to an actual pact weapon. Compare the hit window in dnd_board/application/hit_spells.py with [decision 019](decisions/019-hit-spells.md). Keep noncasting expenditure independent of spell declaration, Quickening and Spell Recall.
3. Test both orders with paid casting, cross-turn hits, denial, reload, critical damage, size and Prone, and Divine Smite on the same hit. Follow the [three-role process](../coverage/README.md#independent-review) through review and fixes. The existing chime path in inventory_service.py also needs a separate review of item spell restrictions.

Run the linked tests, dashboard validation, applicable checks in AGENTS.md and `npm run audit -- --phase 2`. Preserve open requirements under decisions 019–020. Only open a dev-to-main PR after review and phase audit pass.

## Table judgment

Use [spatial adjudication](decisions/001-geography.md) for facts the engine cannot infer. A reminder can explain a constraint without interrupting play. Ask for a ruling when the answer changes a mechanical outcome, such as close hits against an Unconscious target. Track the human judgment separately from the automated consequence. A reminder alone does not establish coverage. Apply the [completion policy](../coverage/README.md#completion-policy) to each requirement.
