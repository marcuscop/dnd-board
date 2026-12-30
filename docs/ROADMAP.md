# Delivery sequence

Each phase includes tests, visible player feedback and DM controls where relevant. Implement dependencies early when needed to prove an interaction.

| Phase | Outcome | Status | Depends on | Deliverables | Exit example |
| --- | --- | --- | --- | --- | --- |
| 0 | Development tools | Complete | - | Rules ledger / Batch verification / Disposable test campaigns | Inspect catalog gaps, trace one rule to evidence, run isolated browser tests |
| 1 | Campaign state and history | Complete | 0 | Save migration / Event visibility / DM corrections / Restart recovery | Load old saves, apply a DM correction, restart, verify state and visibility for two players |
| 2 | Core mechanics | In progress | 1 | D20 tests and proficiency / Actions and timing / Combat and damage / Conditions / Dying and recovery / Rest and time | Resolve checks, turns, damage, conditions, death and rests with fixed dice |
| 3 | Inventory | In progress | 1, 2 | Currency and quantities / Equipment slots / Consumable charges / Trading | Buy, transfer, equip and consume items across reloads |
| 4 | Core feats | In progress | 2, 3 | Eligibility / Choice grants / Passive effects / Limited uses | Audit prerequisites, choices and effects by mechanic |
| 5 | Character creation | Planned | 3, 4 | Species / Backgrounds / Languages and skills / Starting loadouts | Combine species, background, abilities, languages and starting gear |
| 6 | Spellcasting | Planned | 2, 3 | Components / Preparation / Slot costs / Concentration and interruptions | Prepare, upcast, interrupt and end concentration |
| 7 | Classes | Planned | 5, 6 | Class progression / Subclasses / Multiclass rules / Feature interactions | Level through subclasses and test multiclass grants and costs |
| 8 | Spell catalog | Planned | 6, 7 | Spell lists / Effect families / Scaling / Manual targeting | Review core spells in groups with common effects |
| 9 | Creatures | Planned | 2, 7 | Creature templates / Independent instances / NPC actions / Encounter setup / Combat from hostile declarations | Instantiate independent NPCs from an editable template |
| 10 | Magic items | Planned | 3, 6 | Attunement / Charges / Persistent modifiers / Loot | Attune, spend charges and remove effects |
| 11 | World building | Planned | 1, 9 | Locations and connections / Scenes / Quests / Relationships | Link locations, scenes, quests and NPC relationships |
| 12 | Player interactions | Planned | 9, 11 | Dialogue / Exploration / Transactions / Persistent consequences / Escalation to combat | Resolve exploration, dialogue, trade and persistent outcomes |
| 13 | Optional maps | Planned | 11, 12 | Optional backgrounds / Map transitions / Visibility / Travel | Change maps while retaining a playable mapless scene |
| 14 | Campaign editor | Planned | 10, 12, 13 | Authoring tools / Revision controls / Reusable assets / Live overrides | Author, revise and override a running session |
| 15 | Expansion | Planned | 14 | Source selection / Custom definitions / Optional AI review | Enable optional books and homebrew per campaign, evaluate AI separately |

In Phase 9, offer the DM encounter setup from a hostile declaration before committing the action. Preselect the actor and targets. Let the DM change participants, resolve outside combat or decline. Apply Initiative and Surprise before the opening action. Recheck the intent on the actor’s turn. Use Phase 11 relationships for suggestions and Phase 12 interaction outcomes for additional triggers. Keep the final roster with the DM.

Class order follows coverage/manifest.json. Work through 2024 core content before additional books. Expand the inventory for each family before measuring completion.

### Phase 2 action workflow

[Declaration and DM review](decisions/035-action-declarations.md) and the quick bar ship together. Test both direct and reviewed play for each new action family. Retain sheet controls for discovery, special choices and manual adjudication. Migrate specialized target controls as their rules are audited.

## Review order

Phase 1 passed review against the single-process campaign contract in decisions 002 and 004. Phases 2–4 are reopened. Hold Phase 5 and the Phase 4 merge until their dependencies pass review. Exit examples are regression scenarios. Completion requires a reviewed source inventory, audited requirements, passing evidence and completed dependencies. Phase 0 tracks tooling only.

The Hollow Keep uses two preset fighters, including one who selects Durable. It exercises purchases, transfers, combat, recovery and reloads. Use focused tests to cover the other branches of each rule.
