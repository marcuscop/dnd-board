# 015 · Initiative for identical creatures

Accepted 2026-12-21. The [SRD 5.2.1 combat rules, p. 13](https://media.dndbeyond.com/compendium-images/srd/5.2/SRD_CC_v5.2.1.pdf#page=13) give identical creatures in a group one Initiative roll. They keep separate turns. The DM settles ties involving monsters and may set the final order.

The DM identifies identical NPCs by assigning a group number during setup. The server checks ability scores, creature types, challenge rating, Initiative modifiers, surprise and queued rulings before rolling. Split the group if its members differ on these inputs. Individual current HP, unrelated conditions, names and locations may differ. Group numbers are temporary. The accepted order and each creature’s resources persist independently.

A DM can create another NPC with the same generated stats on the board. The saved copy retains the original generation seed and challenge rating even after the original disappears. Damage, active effects, position, trade settings and inventory stay independent. Existing NPCs retain their own generation seeds. Revisit this approach when the game supports published monster templates and their printed Initiative modifiers and scores (p. 254).

See tests/test_group_initiative.py and tests/e2e/initiative-groups.spec.ts.
