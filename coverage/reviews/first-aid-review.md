# First aid · 2026-12-24

[Source inventory](first-aid-source.md) frozen at eaaea02. See [Help](help-source.md) §§9–10, [decision 042](../../docs/decisions/042-first-aid.md), [API evidence](../../tests/test_first_aid.py) and [browser flow](../../tests/e2e/first-aid.spec.ts).

- §§1–3, 8–9. Keep the original manual confirmation row. Add player first aid, patient eligibility, action payment, review, ordinary and trained checks, prior assistance, final die choice, persistence and source-specific unconsciousness. The table confirms physical access. Test both approval policies, stale patients and denied attempts. Keep non-player asset exceptions open.
- §§4–5. Existing dying and ordered HP tests cover death saves, new damage, recovery, independent unconsciousness and Temporary HP. History & HP retains the manual recovery instruction and HP correction under decision 003. No automated clock.
- §§6, 11. Reopen all three knockout rows as Missing. The game lacks a melee decision, a distinct knockout source and its associated rest. Confirm that first aid for stabilization cannot wake an unrelated unconscious character at 1 HP.
- §§7, 10. The inventory tests exercise the separate Healer’s Kit action and charge. Neither this check nor the kit establishes coverage of Search, spells or other feature exceptions.

On 2026-12-24 aid_review compared the SRD, inventories, ledger, gameplay and controls. A legacy helper without a condition override could act at 0 HP. After the eligibility fix the reviewer verified all 16 first-aid cases and the independent reproduction. The implementer also exercised the browser flow.

On 2026-12-24 aid_checkpoint found that a failed manual stabilization could leave an empty condition override in an older room. DM stabilization now uses the shared checkpoint. The reviewer passed all 31 signed cases, 16 first-aid cases and eight probes including prompt visibility, rollback, retry and reload. All five Phase 1 reviews retain clearance. Phase 2 remains open.
