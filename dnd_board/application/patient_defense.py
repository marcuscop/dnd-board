"""Patient Defense and Heightened Focus, SRD 5.2.1 pp. 50–52."""
from dataclasses import replace
import random

from dnd_board.application import dodge, movement
from dnd_board.application.action_service import ActionServiceError, assert_activation_allowed, log_dice
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.inspiration import offer_inspiration, single_die
from dnd_board.application.resource_service import spend_sheet_resources
from dnd_board.character_sheet import RollSource, SheetSectionType
from dnd_board.rules.encounter import ActionCategory, participant_state, replace_participant_state
from dnd_board.rules.martial_arts import patient_defense


def plan(sheet, focused):
    grant = patient_defense(sheet)
    if not grant or (focused and grant.focus < 1):
        raise ActionServiceError(409, "Check Monk level and available Focus Points")
    return grant.focused if focused else grant.free


async def take(room, player, sheet, turn, focused, operations):
    if not room.encounter:
        raise ActionServiceError(409, "Start initiative to track Patient Defense")
    grant = plan(sheet, focused)
    label = grant.label
    authorization = await assert_activation_allowed(
        room, sheet, player, grant.activation, label, label, operations, ActionCategory.OTHER, turn,
    )
    commit_action_authorization(room, sheet.id, authorization)
    state, _ = movement.apply(participant_state(room.encounter, sheet.id), grant.movement,
                              movement.current_rate(sheet, None))
    spend_sheet_resources(room, sheet, grant.costs)
    if grant.dodge:
        state = replace(state, dodging=dodge.eligible(sheet))
        if not state.dodging:
            label += " · No Dodge benefit at zero Speed"
    room.encounter = replace_participant_state(room.encounter, state)
    record_event(room, player, sheet.id, "movement", f"{sheet.name} · {label}")

    async def finish(roll=None):
        result = {"roomId": room.id}
        if roll:
            if sheet.hp.temporary and sheet.hp.temporary != roll.total:
                room.protection_choice = (sheet.id, roll.total)
            else:
                room.temporary_hit_points[sheet.tokenId] = roll.total
            result = await log_dice(room, roll, operations)
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
        return result

    if not grant.temporary_die:
        return await finish()
    sides = grant.temporary_die.value
    dice = [random.randint(1, sides) for _ in range(2)]
    base = single_die(sheet, "Patient Defense · Temporary HP", sides, dice[0])
    roll = replace(base, dice=dice, total=sum(dice), die=f"2d{sides}",
                   source=RollSource(SheetSectionType.FEATURES, "patientDefense", "temporaryHp"))
    if prompt := await offer_inspiration(room, sheet, roll, finish):
        return prompt
    return await finish(roll)
