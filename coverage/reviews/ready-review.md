# Ready · timing, movement and defense

2026-12-22 · English SRD 5.2.1 pp. 10, 14–15, 180–181 and 186–187. See [the frozen inventory](ready-source.md) at 59fda56 and [decision 033](../../docs/decisions/033-ready.md).

## Reconciliation

The seven Ready checks in actions-combat-source.md and core.json correspond to source items 1–5 and 7–9. The earlier list combined perception and declaration, omitted how to handle repeated occurrences, and left action-specific restrictions in separate batches. Keep those cross-references.

- 1–4. tests/test_ready.py covers declaration, owner control, Action Surge, competing Reactions, stale requests, own-turn responses, ignoring, round changes, removal, expiry and reload. The table confirms perception, timing and simultaneous order. Ignoring an occurrence leaves the declaration available for a fresh occurrence. See tests/e2e/ready.spec.ts.
- 5. Move uses current Speed, including special speeds, with the existing departure check. Dash adds allowance only. Readied Dash and Disengage clear at the end of the response turn, including off-turn uses. These close dash-source.md 16 and 32 for ordinary initiative. Dodge begins after the trigger per dodge-source.md 11. Check test_movement, test_response_turn and test_window.
- 6. The general response choice stays Partial. Readied Attack and other actions remain open. Check off-turn Extra Attack limits separately when adding Attack.
- 7–9. Spell entries were Unverified. They are Missing. No casting route yet binds a declaration to a held spell. Check Action Surge, payment, interruptions, loss, release, targeting and later duration together. Keep Heroism, Counterspell, Quickened Spell and additional feature interactions open.

## Review

oa_checkpoint found that public sheets disclosed trigger text and response IDs. Both sheet endpoints now filter those details to the controller and DM. The reviewer verified the fix, failed writes, deferred expiry through an Inspiration award, retry and reload, and reran all 31 signed cases before clearing five Phase 1 fingerprints. The browser test exposed duplicate controls from a shared React key. Ready now has a distinct key.

oa_review checked the SRD against both inventories, the related Dash and Dodge requirements, the ledger and the gameplay paths. All 16 Ready cases passed, including eight failed writes. A separate three-participant probe confirmed private projection, round rollover and off-turn Disengage expiry. The reviewer verified the distinct React keys and cleared the shared timing and four supported responses. The implementer ran the browser test. Phase 2 stays open.
