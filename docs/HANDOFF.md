# Resume gameplay development

Work on `dev`. Inspect `git status -sb`, `git worktree list` and recent commits first. If another worktree already has `dev`, use that checkout and preserve unrelated edits. Refresh this handoff when the next task changes. The [rules ledger](../coverage/README.md) owns the detailed status.

## Current work

Phase 2, **Actions and timing**. [Weapon bonds](decisions/024-weapon-bonds.md) now support all 28 melee conjurations, touching a uniquely identified party magic weapon, replacing a bond, death and DM-confirmed separation. Direct attacks offer ability and damage choices. Read the [frozen list](../coverage/reviews/blade-source.md) at dd3efb4 and [review](../coverage/reviews/blade-review.md). Tests live in tests/test_weapon_bonds.py and tests/e2e/blade.spec.ts.

The [Pact Magic batch](decisions/023-pact-spending.md) includes independent balances and recovery, conversion, table casting, Counterspell, and Eldritch Smite on an authored bonded weapon. See [first pass](../coverage/reviews/pact-source.md) frozen at 102aecb and [reconciliation and independent review](../coverage/reviews/pact-review.md). Tests live in tests/test_pact_magic.py, tests/test_eldritch_smite.py and tests/e2e/pact.spec.ts.

The earlier [Font](decisions/022-resource-exchanges.md) and [ritual](decisions/021-slotless.md) batches remain part of the same open inventory. Keep decisions 019–020 and the outstanding items in [core.json](../coverage/core.json) in scope.

## Verification · 2026-12-22

Independent reviewers cleared the scoped bond changes and the five affected Phase 1 records. All 29 weapon bond cases, 44 browser flows, TypeScript, production build, 16 dashboard cases and 31 signed audit cases passed. Phase 2 audit still reports 0 of 58 tracked records signed off. Check the exact tip on origin/dev and its CI on resume.

## Casting checkpoint review · 2026-12-22

Independent reviewer **review** checked decisions 002 and 021, the slotless inventory and live casting paths. The first fix missed condition removal in the live party when replacing concentration. The revised snapshot includes the party. Blocked rolls retain their history. All twelve failure cases in tests/test_table_spells.py passed, including replacement, ritual completion, Counterspell, saving throw and Inspiration retries. All 31 signed Phase 1 cases passed before digest renewal.

## Next batch

1. Extend explicit Pact payment to level-only casting controls, including repeated parts and Hunter’s Mark. Preserve cast keys, Quickening, Spell Recall, recovery and decision 009. Check untyped NPC targets and DM size decisions. Keep the chime in inventory_service.py on a separate item restrictions review.
2. Keep BL-01, 07–08 and 11–16 open for progression, focus enforcement, weapon transformations, dependent attacks and the broader item rules. Campaign authors currently supply invocation choices, unique equipment IDs, magicWeapon and attunedTo. Separate the mounted Lance exception, Loading and Light follow-ups from the direct attack evidence. Review these against the original source before expanding coverage.
3. Reconcile the remaining action, combat, condition and rest inventories in both directions. Follow the three-role process, run the linked evidence and both audits. Run campaign verification at the phase boundary. Only open a dev-to-main PR after independent review and phase audit pass.

## Table judgment

Use [spatial adjudication](decisions/001-geography.md) for facts the engine cannot infer. A reminder can explain a constraint without interrupting play. Ask for a ruling when the answer changes a mechanical outcome, such as close hits against an Unconscious target. Track the human judgment separately from the automated consequence. A reminder alone does not establish coverage. Apply the [completion policy](../coverage/README.md#completion-policy) to each requirement.
