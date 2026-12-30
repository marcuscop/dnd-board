"""Slippery Ice (SRD 5.2.1 p. 196). Geometry belongs to the table."""
from uuid import uuid4

from dnd_board.application.action_service import ActionServiceError, log_dice
from dnd_board.application.character_state_service import update_condition_state
from dnd_board.application.exposure import environmental_save
from dnd_board.application.history import record_event
from dnd_board.application.room_state import Player
from dnd_board.character_sheet import AbilityType, ConditionType, IceState, TokenKind, condition_immunity_blocks


def first_entry(sheet, turn):
    return not sheet.ice or (not sheet.ice.present and sheet.ice.entered != turn)


async def resolve(room, player, sheet, label, operations, apply=None):
    async def commit(roll):
        if apply:
            apply()
        if not roll.testSucceeded:
            if condition_immunity_blocks(sheet, ConditionType.PRONE):
                roll.label += " · immune to Prone"
            elif ConditionType.PRONE in sheet.conditions:
                roll.label += " · already Prone"
            else:
                update_condition_state(room, sheet, ConditionType.PRONE, True, operations.state_persistence)
                roll.label += " · falls Prone"
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
        return await log_dice(room, roll, operations)

    return await environmental_save(room, player, sheet, operations, 10, label, commit, ability=AbilityType.DEXTERITY)


async def start(room, sheet, operations):
    if ConditionType.DEAD in sheet.conditions:
        return {}
    player = Player("ice", "DM", "dm", None, room.id)
    return await resolve(room, player, sheet, "Slippery Ice · turn start", operations)


async def cross(room, player, sheet, present, label, operations, move=None):
    current = sheet.ice or IceState()
    turn = room.encounter.turnId if room.encounter else None
    save = present and turn and first_entry(sheet, turn)

    def apply():
        if move:
            move()
        if current.present != present:
            room.ice[sheet.id] = IceState(uuid4().hex, present, turn if save else current.entered)
        record_event(room, player, sheet.id, "movement", f"{sheet.name} · {label}")

    if save:
        return await resolve(room, player, sheet, "Slippery Ice · first entry", operations, apply)
    apply()
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"outcome": label}


async def report(room, player, sheet, present, revision, operations):
    current = sheet.ice or IceState()
    if sheet.kind != TokenKind.CHARACTER or (present and ConditionType.DEAD in sheet.conditions):
        raise ActionServiceError(400, "Select a living party character")
    if revision != current.revision or current.present == present:
        raise ActionServiceError(409, "Check current ice position")
    label = "On Slippery Ice" if present else "Left Slippery Ice"
    return await cross(room, player, sheet, present, label, operations)
