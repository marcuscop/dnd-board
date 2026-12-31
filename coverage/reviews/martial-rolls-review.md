# Martial Arts rolls · 2026-12-31

Compared the [independent inventory](martial-rolls-source.md), [119](../../docs/decisions/119-martial-rolls.md), [118](../../docs/decisions/118-martial-dc.md) and [core ledger](../core.json) with the sheet, Quick Search, public attack endpoints, readied and opportunity options. Split the old combined requirement into eligibility, progression, damage, approval and interaction cases. Retain the normal fixed strike and existing restrictions on special follow-ups.

- The implementer ran 162 focused cases, four direct write regressions, TypeScript and seven browser cases including [sheet and Quick Search](../../tests/e2e/martial-rolls.spec.ts). Corrected damage assertions to read persisted HP. The dashboard initially reported five stale records as expected. All 17 dashboard cases passed after review and renewal.
- rolls119_checkpoint found that basic untargeted attacks and damage rolls could bypass rollback, including a resumed Inspiration choice. Extended the existing checkpoint to those actions. All 33 signed and 23 Martial Arts cases passed after the fix. Twelve additional probes covered privacy, failed writes, retry, reload, direct assignment, bonded weapons, stale approvals and resumed reactions. All five signed records cleared for renewal.
- rolls119_review verified the printed pages, code and ledgers. All 48 linked and related cases plus four probes passed, including the twelve qualifying catalog weapons, mixed hands, negative Dexterity and underwater spear modes. Updated Quick Search to recognize Martial Arts on bonded weapons by option label.

Keep special follow-ups, competing spell replacements and custom effects open. Phase 2 remains in progress.
