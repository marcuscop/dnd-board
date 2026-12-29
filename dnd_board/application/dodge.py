"""Dodge belongs to the encounter participant, including during other turns."""
from dataclasses import replace

from dnd_board.application.action_service import ActionOperations, ActionServiceError, assert_activation_allowed
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import CharacterSheet, TimeEconomy
from dnd_board.rules.encounter import ActionCategory, EncounterState, participant_state, replace_participant_state
from dnd_board.rules.shared.condition_effects import condition_blocks_all_actions


def actors(encounter: EncounterState | None) -> set[str]:
    return {p.participantId for p in encounter.participantStates if p.dodging} if encounter else set()


def eligible(sheet: CharacterSheet) -> bool:
    return sheet.speed > 0 and not any(
        condition_blocks_all_actions(c) for c in sheet.conditions if c not in sheet.suppressedConditions
    )


def end(room: Room, actor: str) -> None:
    state = participant_state(room.encounter, actor)
    room.encounter = replace_participant_state(room.encounter, replace(state, dodging=False))


async def take(room: Room, player: Player, sheet: CharacterSheet, turn: str, operations: ActionOperations, *, directed=False):
    if not room.encounter:
        raise ActionServiceError(409, "Start initiative to track Dodge until your next turn")
    authorization = await assert_activation_allowed(
        room, sheet, player, TimeEconomy.ACTION, "Dodge", "Dodge", operations, ActionCategory.MOUNT if directed else ActionCategory.OTHER, turn,
    )
    commit_action_authorization(room, sheet.id, authorization)
    state = participant_state(room.encounter, sheet.id)
    benefit = eligible(sheet)
    room.encounter = replace_participant_state(room.encounter, replace(state, dodging=benefit))
    outcome = "Dodges until next turn" if benefit else "Dodges without benefits at zero Speed"
    record_event(room, player, sheet.id, "dodge", f"{sheet.name} · {outcome}")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"roomId": room.id, "dodging": benefit}
