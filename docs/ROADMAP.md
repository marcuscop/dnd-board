# Delivery sequence

Each phase includes tests, visible player feedback and DM controls where relevant. Implement dependencies early when needed to prove an interaction.

| Phase | Outcome | Exit example |
| --- | --- | --- |
| 0 | Development tools | Inspect catalog gaps, trace one rule to evidence, run isolated browser tests |
| 1 | Campaign state and history | Load old saves, apply a DM correction, restart, verify state and visibility for two players |
| 2 | Core mechanics | Resolve checks, turns, damage, conditions, death and rests with fixed dice |
| 3 | Inventory | Buy, transfer, equip and consume items across reloads |
| 4 | Core feats | Audit prerequisites, choices and effects by mechanic |
| 5 | Character creation | Combine species, background, abilities, languages and starting gear |
| 6 | Spellcasting | Prepare, upcast, interrupt and end concentration |
| 7 | Classes | Level through subclasses and test multiclass grants and costs |
| 8 | Spell catalog | Review core spells in groups with common effects |
| 9 | Creatures | Instantiate independent NPCs from an editable template |
| 10 | Magic items | Attune, spend charges and remove effects |
| 11 | World building | Link locations, scenes, quests and NPC relationships |
| 12 | Player interactions | Resolve exploration, dialogue, trade and persistent outcomes |
| 13 | Optional maps | Change maps while retaining a playable mapless scene |
| 14 | Campaign editor | Author, revise and override a running session |
| 15 | Expansion | Enable optional books and homebrew per campaign, evaluate AI separately |

Class order follows coverage/manifest.json. Work through 2024 core content before additional books. Expand the inventory for each family before measuring completion.

## Next design review

For [issue #1](https://github.com/marcuscop/dnd-board/issues/1), agree on stable IDs, template updates versus live overrides, save migration and rollback, and which events each player may see. Keep sockets and connections outside persisted data. Prove the transition with one legacy save and a restart test before migrating the rest.
