"""Step of the Wind and optional shared travel, SRD 5.2.1 pp. 50–52."""
from dataclasses import replace

from pydantic import BaseModel, StrictBool

from dnd_board.application import movement
from dnd_board.application.action_service import ActionServiceError, assert_activation_allowed
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.resource_service import spend_sheet_resources
from dnd_board.character_sheet import ConditionType, CreatureSize, MovementAction, SpeedMode, TokenKind
from dnd_board.rules.encounter import ActionCategory, EncounterStatus, participant_state, replace_participant_state
from dnd_board.rules.martial_arts import step_of_the_wind


class Request(BaseModel, extra="forbid"):
    focused: StrictBool
    mode: SpeedMode = SpeedMode.SPEED
    passenger: str | None = None
    confirmed: StrictBool = False


def plan(room, sheet, turn, request, sheets):
    encounter = room.encounter
    if (not encounter or encounter.status != EncounterStatus.ACTIVE or encounter.turnId != turn
            or encounter.currentParticipantId != sheet.id):
        raise ActionServiceError(409, "Use Step of the Wind on your turn")
    option = step_of_the_wind(sheet, request.focused)
    if not option or any(not any(r.resource == cost.resource and r.currentUses >= cost.amount
                                 for r in sheet.resources) for cost in option.costs):
        raise ActionServiceError(409, "Check Monk level and available Focus Points")
    rate = movement.current_rate(sheet, request.mode)
    label = f"Step of the Wind · Bonus Action · Dash +{rate.feet} ft ({rate.mode.value})"
    if option.disengage:
        label += " + Disengage · Double jump distance · 1 Focus"
    if request.passenger is not None:
        target = next((s for s in sheets if s.id == request.passenger), None)
        if (not option.passenger or not request.confirmed or not target or target.id == sheet.id
                or target.kind != TokenKind.CHARACTER or ConditionType.DEAD in target.conditions
                or target.creatureSize in (CreatureSize.HUGE, CreatureSize.GARGANTUAN)
                or not any(p.participantId == target.id for p in encounter.participantStates)):
            raise ActionServiceError(409, "Choose a willing participant within 5 ft, Large or smaller")
        label += f" · Move with {target.name} ({target.id}) · willing, within 5 ft, Large or smaller"
    elif request.confirmed:
        raise ActionServiceError(400, "Choose the passenger to confirm")
    return label, rate, option


async def take(room, player, sheet, turn, request, sheets, operations):
    label, rate, option = plan(room, sheet, turn, request, sheets)
    authorization = await assert_activation_allowed(
        room, sheet, player, option.activation, label, label, operations, ActionCategory.OTHER, turn,
    )
    spend_sheet_resources(room, sheet, option.costs)
    commit_action_authorization(room, sheet.id, authorization)
    state, _ = movement.apply(participant_state(room.encounter, sheet.id), MovementAction.DASH, rate)
    if option.disengage:
        state, _ = movement.apply(state, MovementAction.DISENGAGE, rate)
    state = replace(state, jumpMultiplier=max(state.jumpMultiplier, option.jump_multiplier),
                    passengerId=request.passenger)
    room.encounter = replace_participant_state(room.encounter, state)
    record_event(room, player, sheet.id, "movement", f"{sheet.name} · {label}")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"roomId": room.id, "outcome": label}
