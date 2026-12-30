"""DM reports actual consumption, independent of inventory and elapsed time."""
from dataclasses import replace
from uuid import uuid4

from dnd_board.application.action_service import ActionServiceError, log_dice
from dnd_board.application.character_state_service import update_exhaustion_state
from dnd_board.application.exposure import environmental_save
from dnd_board.application.history import record_event
from dnd_board.character_sheet import (
    ClassType, ConditionType, DailyIntake, TokenKind, condition_immunity_blocks, enum_key,
)

# SRD pp. 181, 186. Pounds of food and gallons of water have identical thresholds.
NEEDS = {"tiny": 0.25, "small": 1, "medium": 1, "large": 4, "huge": 16, "gargantuan": 64}
FOODLESS_LIMIT = 5
FOOD_DC = 10


async def record(room, player, sheet, request, operations):
    state = room.intake.get(sheet.id, DailyIntake())
    if sheet.kind != TokenKind.CHARACTER or ConditionType.DEAD in sheet.conditions:
        raise ActionServiceError(409, "Choose a living party character")
    if request.revision != state.revision:
        raise ActionServiceError(409, "Refresh the daily intake report")
    size = request.size
    if size not in NEEDS or (sheet.creatureSize and size != enum_key(sheet.creatureSize)):
        raise ActionServiceError(400, "Confirm the character's size")
    need = NEEDS[size]
    state = replace(state, revision=uuid4().hex, size=size)
    if request.provided:
        if request.food is not None or request.water is not None:
            raise ActionServiceError(400, "Confirm full intake separately from day end")
        if request.provided == "food" and not state.fed:
            state = replace(state, foodless=0, malnutrition=0, fed=True)
        elif request.provided == "water" and not state.hydrated:
            state = replace(state, dehydration=0, hydrated=True)
        else:
            raise ActionServiceError(409, "Already recorded the full amount")
        room.intake[sheet.id] = state
        summary = f"{sheet.name} · Full daily {request.provided} consumed · no automatic recovery"
        record_event(room, player, sheet.id, "supplies", summary)
        await operations.broadcast_sheets(room)
        return {"summary": summary}

    food, water = request.food, request.water
    if food is None or water is None or min(food, water) < 0:
        raise ActionServiceError(400, "Report both daily totals")
    if (state.fed and food < need) or (state.hydrated and water < need):
        raise ActionServiceError(400, "Include the full amount already consumed")

    streak = 0 if food else state.foodless + 1
    immune = condition_immunity_blocks(sheet, ConditionType.EXHAUSTION)
    monk = sum(c.level for c in sheet.classes if c.name == ClassType.MONK) >= 10
    exempt = immune or monk

    async def commit(roll=None):
        # Both hazards occur at day end. Roll before applying either new penalty.
        hungry = streak >= FOODLESS_LIMIT or (roll is not None and not roll.testSucceeded)
        thirst = int(not exempt and water < need / 2 and sheet.exhaustionLevel < 6)
        hunger = int(not exempt and hungry and sheet.exhaustionLevel + thirst < 6)
        updated = DailyIntake(
            revision=state.revision, days=state.days + 1, size=size, foodless=streak,
            dehydration=0 if water >= need else state.dehydration + thirst,
            malnutrition=0 if food >= need else state.malnutrition + hunger,
        )
        room.intake[sheet.id] = updated
        notes = [sheet.name, f"Supply day {updated.days}", f"{food:g} lb food", f"{water:g} gal water"]
        if exempt:
            notes.append("Self-Restoration" if monk else "Exhaustion immunity")
        if streak:
            notes.append(f"{streak} day(s) without food")
        if thirst:
            notes.append("Dehydration +1 Exhaustion")
        if hunger:
            notes.append("Malnutrition +1 Exhaustion")
        if thirst or hunger:
            level = sheet.exhaustionLevel + thirst + hunger
            update_exhaustion_state(room, sheet, level, operations.state_persistence)
            if level == 6:
                notes.append("Dead")
        summary = " · ".join(notes)
        record_event(room, player, sheet.id, "supplies", summary)
        await operations.broadcast_sheets(room)
        await operations.broadcast_room(room)
        if roll is not None:
            if hunger:
                roll.label += " · +1 Exhaustion"
            result = await log_dice(room, roll, operations)
            return {**result, "summary": summary}
        return {"summary": summary}

    if not exempt and 0 < food < need / 2:
        return await environmental_save(room, player, sheet, operations, FOOD_DC, "Malnutrition", commit)
    return await commit()
