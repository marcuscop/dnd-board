"""Movement allowances and ordinary departures, SRD 5.2.1 pp. 14–15, 180–181, 185, 188."""
from dataclasses import replace
from enum import StrEnum

from dnd_board.application.action_service import ActionOperations, ActionServiceError, assert_activation_allowed
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import (
    CharacterSheet, MovementAction, MovementRate, SpeedMode, TimeEconomy, condition_adjusted_speed_for_exhaustion,
)
from dnd_board.rules.encounter import ActionCategory, EncounterParticipantState, EncounterState, participant_state, replace_participant_state


class Departure(StrEnum):
    OWN = "own"
    TELEPORT = "teleport"
    DISPLACED = "displaced"


def actors(encounter: EncounterState | None) -> set[str]:
    return {p.participantId for p in encounter.participantStates if p.dashes or p.disengaged} if encounter else set()


def project(sheet: CharacterSheet, encounter: EncounterState | None) -> None:
    sheet.specialSpeeds = [
        MovementRate(rate.mode, max(0, condition_adjusted_speed_for_exhaustion(
            rate.feet, sheet.conditions, sheet.exhaustionLevel, sheet.ongoingEffects, sheet.suppressedConditions,
        )))
        for rate in sheet.specialSpeeds if rate.mode != SpeedMode.SPEED
    ]
    if sheet.id in actors(encounter):
        state = participant_state(encounter, sheet.id)
        sheet.dashes = state.dashes
        sheet.disengaged = state.disengaged


def departure_provokes(sheet: CharacterSheet, departure: Departure, visible: bool, leaves: bool) -> bool:
    return leaves and visible and departure == Departure.OWN and not sheet.disengaged


async def take(room: Room, player: Player, sheet: CharacterSheet, turn: str, action: MovementAction,
               bonus: bool, mode: SpeedMode | None, operations: ActionOperations):
    if not room.encounter:
        raise ActionServiceError(409, "Start initiative to track movement actions")
    if bonus and action not in sheet.bonusMovementActions:
        raise ActionServiceError(409, "No Bonus Action permission for this action")
    if action == MovementAction.DISENGAGE and mode is not None:
        raise ActionServiceError(400, "Disengage does not choose a speed")
    rate = current_rate(sheet, mode)
    label = action.value.capitalize()
    cost = TimeEconomy.BONUS_ACTION if bonus else TimeEconomy.ACTION
    authorization = await assert_activation_allowed(
        room, sheet, player, cost, label, label, operations, ActionCategory.OTHER, turn,
    )
    commit_action_authorization(room, sheet.id, authorization)
    state, outcome = apply(participant_state(room.encounter, sheet.id), action, rate)
    room.encounter = replace_participant_state(room.encounter, state)
    payment = "Bonus Action" if bonus else "Action"
    record_event(room, player, sheet.id, action.value, f"{sheet.name} · {label} ({payment}) · {outcome}")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"roomId": room.id, "extraMovement": sum(r.feet for r in state.dashes),
            "disengaged": state.disengaged}


def current_rate(sheet: CharacterSheet, mode: SpeedMode | None) -> MovementRate:
    rate = MovementRate(SpeedMode.SPEED, max(0, sheet.speed))
    if mode and mode != SpeedMode.SPEED:
        rate = next((r for r in sheet.specialSpeeds if r.mode == mode), None)
        if rate is None:
            raise ActionServiceError(400, "This creature lacks that speed")
    return rate


def apply(state: EncounterParticipantState, action: MovementAction, rate: MovementRate) -> tuple[EncounterParticipantState, str]:
    if action == MovementAction.DASH:
        state = replace(state, dashes=(*state.dashes, rate))
        outcome = f"+{rate.feet} ft this turn ({rate.mode.value})"
    else:
        state = replace(state, disengaged=True)
        outcome = "movement no longer provokes Opportunity Attacks this turn"
    return state, outcome
