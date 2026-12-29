# Barbarian and Monk sheet foundations · 2026-12-29

Compare the [independent inventory](martial-base-source.md) and [recovery timing](optional-recovery-source.md) with [093](../../docs/decisions/093-martial-foundations.md) and the [core ledger](../core.json). Neither class could be loaded on an authored sheet. The d12 and d8 rest resources, alternative AC selector and Initiative Advantage engine already existed.

- [Backend cases](../../tests/test_martial_foundations.py) cover class and multiclass defaults, thresholds, distinct and shared Hit Dice, short and long recovery, invalid spending, owner permissions, write failure, retry and reload. Check cancellation with Surprise, both AC formulas alongside Mage Armor, shield eligibility, armor and saved choices.
- The implementer ran [Chromium](../../tests/e2e/martial-foundations.spec.ts) alongside the existing armor and Initiative pool flows. Check owner adjustments and AC selection across reload, live updates after a DM rest and the Feral Instinct label.
- flame_review cleared 60 tests and independently checked catalog proficiency and Advantage cancellation with Champion. Verified the PDF page labels for Feral Instinct on p. 29 and Primal Champion on p. 30. flame_checkpoint cleared 176 tests and five probes covering repeated spending, rollback, tracker collisions and AC preference restoration. All signed fingerprints remained current. Both reviewers confirmed the existing empty save list convention. Clarified the decision to distinguish an empty list from a nonempty override.

These checks cover authored defaults and passive effects only. Keep skill and tool selection, level progression, other class mechanics, optional Initiative recovery and broader attack and rest rows open. No class or phase sign-off.
