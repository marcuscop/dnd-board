"""Burning hazard, SRD 5.2.1 p. 178. The table establishes ignition."""
import random
from time import time_ns
from uuid import uuid4

from dnd_board.application.action_service import ActionServiceError, assert_activation_allowed, publish_self_resolution
from dnd_board.application.character_state_service import apply_roll_result_flow, update_condition_state
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.resolution_service import run_resolution
from dnd_board.rules.encounter import ActionCategory, authorize_activation
from dnd_board.rules.shared.condition_effects import activation_blocking_condition
from dnd_board.character_sheet import (
    Precipitation, ConditionType, DamageType, DiceType, RollPayload, RollResolutionMode, RollSource,
    SheetSectionType, TimeEconomy, TokenKind, condition_immunity_blocks,
)


def confirm(room, player, sheet, active, revision):
    if sheet.kind != TokenKind.CHARACTER or sheet.burning != revision or active == bool(sheet.burning):
        raise ActionServiceError(409, "Check the character and current fire")
    if active:
        if sheet.weather and sheet.weather.precipitation == Precipitation.RAIN:
            raise ActionServiceError(409, "Heavy rain extinguishes open flames")
        if sheet.underwater:
            raise ActionServiceError(409, "A submerged fire goes out")
        room.burning[sheet.id] = uuid4().hex
        label = "Burning · 1d4 Fire at turn start"
    else:
        del room.burning[sheet.id]
        label = "Fire extinguished"
    record_event(room, player, sheet.id, "environment", f"{sheet.name} · {label}")


def validate(room, sheet, revision, confirmed, turn):
    if not sheet.burning or revision != sheet.burning or sheet.kind != TokenKind.CHARACTER:
        raise ActionServiceError(409, "Check the current fire")
    if turn != (room.encounter.turnId if room.encounter else None):
        raise ActionServiceError(409, "Check the current turn")
    if room.encounter and any(p.participantId == sheet.id and p.mountId for p in room.encounter.participantStates):
        raise ActionServiceError(409, "Dismount before rolling on the ground")
    if (not confirmed or ConditionType.PRONE in sheet.suppressedConditions
            or condition_immunity_blocks(sheet, ConditionType.PRONE)
            or (ConditionType.PRONE not in sheet.conditions and sheet.speed <= 0)):
        raise ActionServiceError(409, "You must be able to take Prone and roll on the ground")
    return "Extinguish self · Action · roll on the ground and remain Prone"


def proposal(room, sheet, revision, confirmed, turn):
    label = validate(room, sheet, revision, confirmed, turn)
    auth = authorize_activation(room.encounter, sheet.id, TimeEconomy.ACTION, ActionCategory.OTHER)
    if not auth.allowed:
        raise ActionServiceError(409, auth.reason or "No Action available")
    if activation_blocking_condition(sheet.conditions, TimeEconomy.ACTION,
                                     explicit_suppressions=sheet.suppressedConditions):
        raise ActionServiceError(409, "Cannot take an Action in this condition")
    return label


async def extinguish(room, player, sheet, revision, confirmed, turn, operations):
    label = validate(room, sheet, revision, confirmed, turn)
    auth = await assert_activation_allowed(room, sheet, player, TimeEconomy.ACTION,
                                           "Extinguish", label, operations, turn_id=turn)
    commit_action_authorization(room, sheet.id, auth)
    if ConditionType.PRONE not in sheet.conditions:
        update_condition_state(room, sheet, ConditionType.PRONE, True, operations.state_persistence)
    del room.burning[sheet.id]
    record_event(room, player, sheet.id, "environment", f"{sheet.name} · {label}")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"roomId": room.id, "outcome": label}


async def damage(room, sheet, operations):
    face = random.randint(1, 4)
    now = time_ns()
    roll = RollPayload(
        id=f"burning-{now}", sheetId=sheet.id, tokenId=sheet.tokenId, roller="dm",
        source=RollSource(SheetSectionType.DICE_ROLLER, "burning", "damage"),
        sourceLabel="Burning", resolution=RollResolutionMode.APPLY_DAMAGE,
        label="Burning · 1d4 Fire", iconUrl=None, dice=[face], diceType=DiceType.D4,
        die="d4", modifierBreakdown=[], modifier=0, total=face, createdAt=now, damageType=DamageType.FIRE,
    )
    flow = apply_roll_result_flow(room, roll, sheet, None, None, operations.all_sheets(room),
                                  operations.state_persistence)

    async def publish(result):
        response = await publish_self_resolution(room, roll, result, operations)
        await operations.broadcast_sheets(room)
        return response

    return await run_resolution(room, flow, publish)
