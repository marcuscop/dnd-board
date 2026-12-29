"""Independent and controlled mounts and declared unseating triggers, SRD 5.2.1 pp. 15–16."""
from dataclasses import replace
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, StrictBool, StrictInt

from dnd_board.application.action_service import ActionServiceError, finish_test, log_dice, store_roll
from dnd_board.application.character_state_service import update_condition_state
from dnd_board.application.history import record_event
from dnd_board.application.movement import is_prone
from dnd_board.application.save_choice import SaveRequest, offer_save, voluntary_save
from dnd_board.character_sheet import (
    AbilityType, ConditionType, CreatureSize, TokenKind, build_saving_throw_roll_payload, condition_immunity_blocks,
    condition_saving_throw_forced_failure_conditions,
)
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.encounter import EncounterStatus, participant_state, replace_participant_state


class Action(StrEnum):
    MOUNT = "mount"
    DISMOUNT = "dismount"
    CLEAR = "clear"
    FORCED = "forced"
    RIDER_PRONE = "riderProne"
    MOUNT_PRONE = "mountProne"


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Action
    mount: str
    spent: StrictInt
    confirmed: StrictBool
    controlled: StrictBool = False
    trained: StrictBool = False


def plan(room, player, rider, turn, request, sheets):
    encounter = room.encounter
    if not encounter or encounter.turnId != turn or encounter.status != EncounterStatus.ACTIVE:
        raise ActionServiceError(409, "Refresh the active encounter")
    states = {s.participantId: s for s in encounter.participantStates}
    mount = next((s for s in sheets if s.id == request.mount), None)
    if (not mount or rider.id == mount.id or rider.id not in states or mount.id not in states
            or rider.kind != TokenKind.CHARACTER or mount.kind != TokenKind.CHARACTER):
        raise ActionServiceError(409, "Choose two distinct character participants")
    state = states[rider.id]
    action = request.action
    if not request.confirmed or state.movementSpent != request.spent:
        raise ActionServiceError(409, "Confirm the current circumstances and movement")
    if request.controlled != request.trained or (request.controlled and action != Action.MOUNT):
        raise ActionServiceError(400, "Confirm training when taking control")
    if action == Action.MOUNT:
        if request.controlled and (states[mount.id].mountId or any(
                s.controlling and s.mountId == mount.id for s in states.values())):
            raise ActionServiceError(409, "Choose an available mount without another controller")
        if state.mountId or ConditionType.DEAD in mount.conditions:
            raise ActionServiceError(409, "Check the current mount")
        if (rider.creatureSize == CreatureSize.GARGANTUAN or mount.creatureSize == CreatureSize.TINY
                or rider.creatureSize and mount.creatureSize and rider.creatureSize.value >= mount.creatureSize.value):
            raise ActionServiceError(409, "The mount must be at least one size larger")
        # Never create a cycle, even if the table supplied previously unknown sizes.
        seen = {rider.id}
        actor = mount.id
        while actor:
            if actor in seen:
                raise ActionServiceError(409, "A creature cannot carry itself")
            seen.add(actor)
            actor = states[actor].mountId
    elif state.mountId != mount.id:
        raise ActionServiceError(409, "Check the current mount")
    if action == Action.CLEAR:
        if player.player_key != "dm":
            raise ActionServiceError(403, "Only the DM can correct a riding link")
        return f"End ride on {mount.name} · DM correction", state
    if action in (Action.MOUNT, Action.DISMOUNT):
        if (encounter.currentParticipantId != rider.id or rider.speed <= 0 or is_prone(rider)
                or ConditionType.DEAD in rider.conditions):
            raise ActionServiceError(409, "Requires your turn and the ability to move")
        cost = rider.speed // 2
        total = state.movementSpent + cost
        if total > rider.speed + sum(d.feet for d in rider.dashes):
            raise ActionServiceError(409, "Not enough movement left")
        mode = "controlled · trained" if request.controlled else "independent"
        label = (f"Mount {mount.name} · {mode} · willing, suitable, larger and within 5 ft"
                 if action == Action.MOUNT else f"Dismount {mount.name}")
        return f"{label} · spend {cost} ft", replace(state, movementSpent=total, controlling=request.controlled,
                                                     mountId=mount.id if action == Action.MOUNT else None)
    if ((action == Action.RIDER_PRONE and not is_prone(rider))
            or (action == Action.MOUNT_PRONE and not is_prone(mount))):
        raise ActionServiceError(409, "Apply the triggering Prone condition first")
    reason = {Action.FORCED: "about to move against its will", Action.RIDER_PRONE: "rider knocked Prone",
              Action.MOUNT_PRONE: "mount knocked Prone"}[action]
    return f"Stay on {mount.name} · {reason} · DC 10 Dexterity save", state


async def ride(room, player, rider, turn, request, operations):
    label, state = plan(room, player, rider, turn, request, operations.all_sheets(room))
    if request.action in (Action.MOUNT, Action.DISMOUNT, Action.CLEAR):
        if request.action == Action.CLEAR:
            state = replace(state, mountId=None, controlling=False)
        room.encounter = replace_participant_state(room.encounter, state)
        if state.controlling:
            mount = participant_state(room.encounter, state.mountId)
            # On first taking control, open the mounting-turn Action only. Do not
            # refresh Reactions, features, or anything spent before a remount.
            if mount.directedRound != room.encounter.round:
                mount = replace(mount, resources=tuple(
                    replace(r, current=min(1, r.maximum)) if r.resource == ResourceId.ACTION else r
                    for r in mount.resources))
            room.encounter = replace_participant_state(room.encounter, replace(
                mount, directedRound=room.encounter.round, directedTurn=turn))
        record_event(room, player, rider.id, "movement", f"{rider.name} · {label}")
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
        return {"outcome": label, "movementSpent": state.movementSpent, "mountId": state.mountId}

    ability = AbilityType.DEXTERITY

    async def decide(fail):
        roll = (voluntary_save(rider, ability, 10, label) if fail else
                build_saving_throw_roll_payload(rider, player.player_key, ability))
        roll.roller = player.player_key
        roll.label = f"{label} · {roll.label}"
        roll.testDifficultyClass = 10
        roll.ridingSave = True
        if fail or roll.automaticSaveFailure:
            return await store_roll(room, roll, operations)
        return await finish_test(room, rider, roll, operations)

    if rider.askBeforeSave and not condition_saving_throw_forced_failure_conditions(rider, ability):
        return offer_save(room, SaveRequest(rider, ability, 10, label), decide)
    return await decide(False)


async def finish_save(room, roll, operations):
    if roll.testSucceeded:
        roll.label += " · stays mounted"
    else:
        state = participant_state(room.encounter, roll.sheetId)
        room.encounter = replace_participant_state(room.encounter, replace(state, mountId=None, controlling=False))
        rider = next(s for s in operations.all_sheets(room) if s.id == roll.sheetId)
        roll.label += " · falls off · choose an unoccupied space within 5 ft of the mount"
        if condition_immunity_blocks(rider, ConditionType.PRONE):
            roll.label += " · immune to Prone"
        else:
            if ConditionType.PRONE not in rider.conditions:
                update_condition_state(room, rider, ConditionType.PRONE, True, operations.state_persistence)
            roll.label += " · lands Prone"
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
    return await log_dice(room, roll, operations)
