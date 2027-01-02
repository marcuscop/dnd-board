# Improvised weapons · 2027-01-01

Compared [obj154_source](improvised-source.md) with SRD 5.2.1 pp. 7–8, 15–16, 89–91, 177 and 183, [decision 154](../../docs/decisions/154-improvised.md), the core ledger and [shared tests](../../tests/test_improvised.py).

- The three shared rows cover misuse and equivalent weapons, base proficiency and damage, and range. The table identifies misuse and confirms access. Only the DM sets the ruling. Attacks resolve on approval, including defenses, rerolls and ordinary costs. Improvised attacks do not add permanent equipment.
- Compare a 1d4 throw with a Javelin equivalent, a melee blow with a Club or Glaive equivalent, and a Dexterity Dagger throw. The existing improvised training grant is exercised as an interaction. Individual feat coverage remains separate. Preserve ordinary gear uses, including dedicated save effects. See tests for invalid modes, denied costs, retargeting, nearby enemies, critical dice, submersion, failed writes, retry and reload.
- The broader Ready row stays partial for handling, ammunition and Loading. The DM confirms a wielded object and the specific departure for a melee reaction. [Browser flows](../../tests/e2e/improvised.spec.ts) cover Quick Search, sheet, character-card targets and DM adjudication.

Independent checks

- obj154_checkpoint cleared all five affected contracts across 54 tests. A 120-foot Javelin equivalent survived a failed save, retry and reload. Damage applied once and a duplicate approval returned 404.
- obj154_review passed all 21 focused cases and checked the reach and range of all 51 listed equivalents. A spear throw failed at 61 feet and rolled with Disadvantage at 60. A Glaive Opportunity Attack failed at 11 feet and resolved at 10. Both successful attacks survived write failure, retry and reload.
- The implementation pass ran seven Chromium flows covering player review, Ready and Opportunity Attacks. The reaction test closes the mover’s sheet to inspect the attacking card.
