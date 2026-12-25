# 029 · Character builder access

Existing behavior recorded 2026-12-22. See [campaign authority](002-campaign-state.md) and [NPCs](004-inventory.md).

## Who can create a character?

The party has eight player slots. The DM can select any unoccupied slot. A player can open the builder only from their own valid player URL while their slot is empty. Hide the builder when the party is full. NPCs do not consume player slots.

The server checks the requested slot, occupancy and party limit independently of the UI. This protects existing characters when another client fills a slot while a form is open. A player URL identifies the selected slot and does not authenticate a person.

## Verification

Compare [the builder visibility checks](../../src/builder/CharacterBuilderPanel.tsx) and [the character creation endpoint](../../dnd_board/server.py). The [builder tests](../../tests/test_character_builder.py) include `test_player_slot_url_can_create_character_for_empty_slot`. Check occupied slots, another player’s slot, and a full party when changing access. Revisit this decision if the party limit or ownership model changes.
