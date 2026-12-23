"""Ordinary Ready declarations survive turn changes until the owner's next start."""
from dataclasses import replace
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from dnd_board.application import dodge, movement
from dnd_board.application.action_service import ActionOperations, ActionServiceError, assert_activation_allowed
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import CharacterSheet, MovementAction, ReadiedAction, ReadyResponse, SpeedMode, TimeEconomy
from dnd_board.rules.encounter import EncounterState, EncounterStatus, participant_state, replace_participant_state


class Declare(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    trigger: str = Field(min_length=1, max_length=160)
    response: ReadyResponse
    perceivable: StrictBool


class Respond(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    finished: StrictBool
    mode: SpeedMode | None = None


def actors(encounter: EncounterState | None) -> set[str]:
    return {p.participantId for p in encounter.participantStates if p.readied} if encounter else set()


def declarations(room: Room, actor: str) -> tuple[ReadiedAction, ...]:
    return participant_state(room.encounter, actor).readied


async def take(room: Room, player: Player, sheet: CharacterSheet, turn: str, request: Declare | Respond,
               operations: ActionOperations):
    encounter = room.encounter
    if not encounter or encounter.status != EncounterStatus.ACTIVE or encounter.turnId != turn:
        raise ActionServiceError(409, "Check the current turn")
    if isinstance(request, Declare):
        if not request.perceivable or encounter.currentParticipantId != sheet.id:
            raise ActionServiceError(409, "Choose a perceivable trigger on your turn")
        plan = ReadiedAction(uuid4().hex, request.trigger, request.response)
        cost = TimeEconomy.ACTION
    else:
        plan = next((a for a in sheet.readied if a.id == request.id), None)
        if not plan or not request.finished:
            raise ActionServiceError(409, "Confirm the declared trigger just finished")
        if request.mode and plan.response not in (ReadyResponse.DASH, ReadyResponse.MOVE):
            raise ActionServiceError(400, "This response does not use a speed")
        cost = TimeEconomy.REACTION

    authorization = await assert_activation_allowed(
        room, sheet, player, cost, "Ready", plan.response.value, operations, turn_id=turn,
    )
    commit_action_authorization(room, sheet.id, authorization)
    state = participant_state(room.encounter, sheet.id)
    if isinstance(request, Declare):
        state = replace(state, readied=(*state.readied, plan))
        outcome = f"Ready {plan.response.value} until next turn"
    else:
        state = replace(state, readied=tuple(a for a in state.readied if a.id != plan.id))
        if plan.response == ReadyResponse.DODGE:
            state = replace(state, dodging=dodge.eligible(sheet))
            outcome = "Dodging until next turn" if state.dodging else "Dodge without benefits at zero Speed"
        else:
            rate = movement.current_rate(sheet, request.mode)
            if plan.response == ReadyResponse.MOVE:
                if not rate.feet:
                    raise ActionServiceError(409, "Cannot move at zero Speed")
                outcome = f"Move up to {rate.feet} ft ({rate.mode.value}). Check departures before moving."
            else:
                state, outcome = movement.apply(state, MovementAction(plan.response.value), rate)
        outcome = f"Reaction · {plan.response.value} · {outcome}"
    room.encounter = replace_participant_state(room.encounter, state)
    record_event(room, player, sheet.id, "ready", f"{sheet.name} · {outcome}")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"outcome": outcome}
