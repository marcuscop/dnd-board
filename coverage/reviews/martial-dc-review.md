# Martial Arts DCs · 2026-12-30

Compared the [source inventory](martial-dc-source.md), [118](../../docs/decisions/118-martial-dc.md), [core ledger](../core.json), [Monk foundations](martial-base-source.md) and [reaction inventory](opportunity-source.md). Split the missing substitution from the attack and damage roll work. Use the existing free hand, size, attack payment, defender choice and hold mechanics. Keep other grants, damage substitutions, class entry and specific exceptions open. The shared save and escape DC follows p. 190 and decision 010.

- The implementer ran 126 focused cases, 17 dashboard tests, TypeScript and eight browser cases including [Quick Search through reload](../../tests/e2e/martial-dc.spec.ts). Fixed the push test to find the movement instruction in history even when followed by the defender’s save entry.
- clock_checkpoint cleared 33 signed cases, 16 Martial Arts cases and five probes. Checked private responses, failed writes during resumed Inspiration under both reactions and approval, automatic failures, stale approvals and the retained escape DC after losing eligibility. All five affected records cleared for renewal.
- clock_review verified the printed pages, ledger, equipment catalog, DC selection and UI paths. All 39 linked and related tests and four probes passed, including lower Dexterity, two-handed weapons, changed DCs at approval and ineligible reactions.

No outstanding findings for the audited DC paths. Phase 2 remains open.

Local verification passed 3,267 backend cases, 33 signed checks and eight campaign tests. The combined command reported a frontend failure when the inventory scenario hit its 30-second total timeout. It passed alone in 9.1 seconds and in 15.9 seconds on a complete frontend rerun. Build and all 157 Chromium cases passed without changes to tests or timeouts.
