# 008 · Choosing an Armor Class calculation

Accepted 2026-12-21. [SRD 5.2.1 p. 7](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=7) lets a character choose among available AC calculations. An automatic maximum alone would prevent legal choices. Prompting whenever a bonus changes would interrupt play.

Use the highest eligible result by default. The character's controller or DM can select a formula when more than one qualifies. The standard option includes any existing authored AC. Apply shield training and eligible bonuses once. A minimum such as Barkskin remains a floor. Save the preference with the campaign token, recompute the totals from current effects and ignore unavailable choices. A stored choice can apply again if the same option returns.

Tests in tests/test_armor_choice.py and tests/e2e/armor.spec.ts cover selection, permissions, suppression and reload. Revisit the lifetime of a selection when implementing more class formulas or rules for ending spells on equipment changes.
