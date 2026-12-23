"""A paid declaration followed by Magic actions under the same concentration."""
from enum import StrEnum
from time import time_ns

from dnd_board.application.action_service import (
    ActionOperations, ActionServiceError, _declare_spell, assert_activation_allowed,
    assert_spell_cast_allowed, consume_action_resources, find_spell, store_outgoing_roll,
    validate_spell_slot_level,
)
from dnd_board.application.history import record_event
from dnd_board.application.room_state import ActiveConcentration, Player, Room
from dnd_board.character_sheet import (
    CharacterSheet, SustainedArea, TimeEconomy, enum_label, spell_cast_key,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.shared.character_effects import build_direct_spell_damage_roll_payload
from dnd_board.rules.shared.resources import allows_slot_instead


class AreaAction(StrEnum):
    CAST = "cast"
    STRIKE = "strike"
    END = "end"


async def change(room: Room, player: Player, sheet: CharacterSheet, action: AreaAction,
                 key: str | None, slot: int | None, storm: bool | None, confirmed: bool,
                 started: int | None, strikes: int | None, turn: str | None, operations: ActionOperations):
    active = room.active_concentrations.get(sheet.id)
    area = active.area if active else None
    casting = action == AreaAction.CAST
    if casting:
        if not key or storm is None or started is not None or strikes is not None:
            raise ActionServiceError(409, "Select a preparation and confirm the weather at casting")
        spell = find_spell(sheet, key, area=True)
        if slot is None and not spell.resourceId:
            raise ActionServiceError(409, "Choose a spell slot")
        if slot is not None and spell.resourceId and not allows_slot_instead(spell.resourceId):
            raise ActionServiceError(409, "This source cannot use a slot")
        validate_spell_slot_level(sheet, spell, slot)
    else:
        if not area or area.startedAt != started or area.strikes != strikes:
            raise ActionServiceError(409, "This action no longer matches the current casting")
        if any(v is not None for v in (key, slot, storm)):
            raise ActionServiceError(409, "Use the original casting and weather")
        if action == AreaAction.END:
            del room.active_concentrations[sheet.id]
            record_event(room, player, sheet.id, "spell", f"{sheet.name} · Ended {active.spellName}")
            await operations.broadcast_sheets(room)
            return {"roomId": room.id}
        spell = find_spell(sheet, area.castKey, area=True)
        slot, storm = area.level, area.storm

    if not confirmed:
        raise ActionServiceError(409, "Confirm the placement and visible strike point")
    if any(r.areaStrike and r.sheetId == sheet.id for r in room.pending_rolls.values()):
        raise ActionServiceError(409, "Resolve or clear the previous strike first")
    label = enum_label(spell.name)
    rule = spell.mechanics.sustainedArea
    activation = spell.castingTime if casting else TimeEconomy.ACTION
    await assert_activation_allowed(room, sheet, player, activation, label, "Cast" if casting else "Strike",
                                    operations, ActionCategory.MAGIC, turn)
    if casting:
        await assert_spell_cast_allowed(room, sheet, player, spell, operations, slot)
    level = slot or spell.level
    try:
        roll = build_direct_spell_damage_roll_payload(
            sheet, player.player_key, spell, 0, level, None, None,
            bonus_dice=rule.stormDice if storm else 0,
        )
    except ValueError as error:
        raise ActionServiceError(409, str(error)) from error
    roll.areaStrike = 1 if casting else area.strikes + 1

    async def finish(interrupted: bool):
        if interrupted:
            record_event(room, player, sheet.id, "spell", f"{sheet.name} · {label} interrupted")
            await operations.broadcast_sheets(room)
            return {"roomId": room.id, "interrupted": True}
        if casting:
            effect = SustainedArea(spell_cast_key(sheet, spell), level, storm, rule.casterTurns, time_ns() // 1000)
            room.active_concentrations[sheet.id] = ActiveConcentration(sheet.id, spell.id, label, [], area=effect)
        else:
            area.strikes += 1
        room.area_hits[sheet.id] = (roll.id, set())
        await operations.broadcast_sheets(room)
        return await store_outgoing_roll(room, sheet, roll, operations)

    if casting:
        return await _declare_spell(room, sheet, player, spell, roll, slot, operations, turn, after_cast=finish)
    await consume_action_resources(room, sheet, player, (), roll, operations,
                                   activation=activation, category=ActionCategory.MAGIC, turn_id=turn)
    return await finish(False)
