# 006 · Choosing to fail a saving throw

Accepted 2026-12-21. The [2024 saving throw rule](https://www.dndbeyond.com/sources/dnd/br-2024/playing-the-game#SavingThrows) allows a creature to accept failure before rolling. Requiring input for every automatic save would pause play even when the player always wants to resist.

The default is to roll. The owner or DM can enable **Ask before saving throws** per character on the sheet. Store this preference with the character. With it enabled, the owner or DM can roll or accept failure on an ordinary save, including a save caused by another character. An inevitable failure needs no choice. Preserve the pending decision through reconnects. Decision 002 governs interrupted actions after a process restart.

Failure by choice applies the failed outcome without drawing dice or spending reroll resources. If the player rolls, resolve post-roll choices under decision 005. Death saves follow decision 003 and use a die. Requiring the die here is a table ruling on the specific death save procedure. The preference does not control whether the DM advances a turn.

Verify the sheet and board in tests/e2e/save-choices.spec.ts and the nested cases in tests/test_inspiration_saves.py and tests/test_save_state.py. Revisit the preference when character control is shared between accounts or new kinds of saving throws are introduced.
