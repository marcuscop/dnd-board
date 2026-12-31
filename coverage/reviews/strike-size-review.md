# Ordinary Unarmed Strike size eligibility · 2026-12-30

Compared the [source inventory](strike-size-source.md), [117](../../docs/decisions/117-strike-size.md) and [core ledger](../core.json) against ordinary strikes, Opportunity Attacks and readied attacks. The auditor verified page boundaries against the PDF after text extraction interspersed footers. The older reaction checks already compared actual sizes. Ordinary strikes relied on the table even with both sizes known. All three paths now share the same gate. Existing free hand, save, damage, escape and movement checks remain separate. Keep monk DCs, actual size-changing effects and special anatomy open.

- The implementer ran 106 focused cases, 17 dashboard tests, TypeScript and seven Chromium cases including [card selection and approval](../../tests/e2e/strike-size.spec.ts). Used Stunned in the automatic failure regression because Unconscious already projects Prone.
- clock_checkpoint cleared all 33 signed and 13 size tests and eight probes for failed release, both escape results, resumed Inspiration, defender privacy, automatic saves, hidden targets and stale approvals. All five affected records cleared for renewal.
- clock_review ran 48 linked and related cases and checked damage, late size changes, free hands and resumed approval. Two public Guards with identical sizes produced indistinguishable proposals. Added IDs for duplicate names in the picker and proposal, then reran the independent reproduction and four review cases. Cleared after the fix.

The first full run was stopped during backend execution to restart with the duplicate-name correction. Phase 2 remains open.
The checkpoint reviewer reconfirmed all 48 cases including duplicate names, plus a privacy and retry probe. Private namesakes remain hidden.
