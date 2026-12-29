"""Ordinary Ready declarations survive turn changes until the owner's next start."""
from dataclasses import replace
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from dnd_board.application import dodge, movement, reaction_attack
from dnd_board.application.action_service import ActionServiceError, assert_activation_allowed
from dnd_board.application.resolution_service import ResolutionOperations
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import public_subject, record_event
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import AttackKind, CharacterSheet, MovementAction, ReadiedAction, ReadyResponse, SpeedMode, TimeEconomy, attack_needs_distance
from dnd_board.rules.encounter import (
    ActionCategory, ActivationKey, ActivationKind, ActiveActionActivation, EncounterState, EncounterStatus,
    participant_state, replace_participant_state,
)
from dnd_board.rules.shared.character_effects import character_allocation_value
from dnd_board.rules.shared.effects import CalculationType


class Declare(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    trigger: str = Field(min_length=1, max_length=160)
    response: ReadyResponse
    perceivable: StrictBool


class Attack(reaction_attack.Strike):
    model_config = ConfigDict(extra="forbid")
    target: str


class Respond(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    finished: StrictBool
    mode: SpeedMode | None = None
    attack: Attack | None = None


def actors(encounter: EncounterState | None) -> set[str]:
    return {p.participantId for p in encounter.participantStates if p.readied} if encounter else set()


def declarations(room: Room, actor: str) -> tuple[ReadiedAction, ...]:
    return participant_state(room.encounter, actor).readied


async def take(room: Room, player: Player, sheet: CharacterSheet, turn: str, request: Declare | Respond,
               resolution: ResolutionOperations):
    operations = resolution.action_operations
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
        if plan.response == ReadyResponse.ATTACK:
            if not request.attack:
                raise ActionServiceError(400, "Choose the attack and its target")
            return await respond_attack(room, player, sheet, turn, plan, request.attack, resolution)
        if request.attack:
            raise ActionServiceError(400, "This declaration does not allow an attack")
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
                if state.mountId:
                    raise ActionServiceError(409, "Dismount before moving independently")
                if not rate.feet:
                    raise ActionServiceError(409, "Cannot move at zero Speed")
                if movement.is_prone(sheet):
                    if rate.mode != SpeedMode.SPEED:
                        raise ActionServiceError(409, "Crawl using ground Speed while Prone")
                    outcome = f"Crawl up to {rate.feet // 2} ft on ordinary ground. Check costs and departures."
                else:
                    outcome = f"Move up to {rate.feet} ft ({rate.mode.value}). Check departures before moving."
            else:
                state, outcome = movement.apply(state, MovementAction(plan.response.value), rate)
        outcome = f"Reaction · {plan.response.value} · {outcome}"
    room.encounter = replace_participant_state(room.encounter, state)
    record_event(room, player, sheet.id, "ready", f"{sheet.name} · {outcome}")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"outcome": outcome}


async def respond_attack(room: Room, player: Player, sheet: CharacterSheet, turn: str, plan: ReadiedAction,
                         attack: Attack, resolution: ResolutionOperations):
    sheets = resolution.all_sheets(room)
    target = next((s for s in sheets if s.id == attack.target and public_subject(room, s.id)), None)
    if target is None:
        raise ActionServiceError(409, "Choose a current encounter participant")
    if not attack.control and player.player_key != "dm" and (
        target.dodging or attack_needs_distance(target)
    ):
        raise ActionServiceError(409, "Ask the DM to confirm distance or sight for this attack")
    own_turn = room.encounter.currentParticipantId == sheet.id
    count = character_allocation_value(
        sheet, CalculationType.ATTACKS_PER_ACTION, participant_sheets=sheets,
    ) if own_turn else 1
    result = await reaction_attack.strike(room, player, sheet, target, turn, attack, AttackKind.READIED, resolution)
    finish_attack(room, player, sheet, plan, count)
    await resolution.broadcast_room(room)
    await resolution.action_operations.broadcast_sheets(room)
    return {**result, "outcome": "Reaction · Readied Attack"}


def finish_attack(room, player, sheet, plan, count):
    # Keep the declaration on a denied attack. A successful response may already
    # have changed the participant's Reaction, even if a later decision is pending.
    state = participant_state(room.encounter, sheet.id)
    state = replace(state, readied=tuple(a for a in state.readied if a.id != plan.id))
    if count > 1:
        # Ordinary attacks and unarmed replacements consume this same entitlement.
        # Preserve any unfinished attacks from a separate Action Surge activation.
        key = ActivationKey(ActivationKind.ATTACK_ACTION, "attack")
        prior = sum(a.remainingParts for a in state.activeActions if a.key == key)
        remaining = ActiveActionActivation(key, ActionCategory.ATTACK, tuple(range(1, count + prior)))
        state = replace(state, activeActions=(*(a for a in state.activeActions if a.key != key), remaining))
    room.encounter = replace_participant_state(room.encounter, state)
    record_event(room, player, sheet.id, "ready", f"{sheet.name} · Reaction · Readied Attack")
