"""Cast once, then manifest or attack under the same Concentration."""
from dataclasses import replace
from enum import StrEnum
from time import time_ns

from dnd_board.application.action_service import (
    ActionOperations, ActionServiceError, _declare_spell, assert_activation_allowed,
    assert_spell_cast_allowed, clear_conditions_after_event, find_spell, store_outgoing_roll,
    validate_spell_slot_level,
)
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.hit_spells import hit_spell_declaration
from dnd_board.application.room_state import ActiveConcentration, Player, Room
from dnd_board.application.unarmed import free_hands
from dnd_board.character_sheet import (
    CharacterSheet, ConjuredWeapon, TimeEconomy, enum_label, spell_cast_key, spell_casting_ability,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.shared.character_effects import build_direct_spell_damage_roll_payload
from dnd_board.rules.shared.resources import allows_slot_instead


class Action(StrEnum):
    CAST = "cast"
    STRIKE = "strike"
    RELEASE = "release"
    EVOKE = "evoke"
    END = "end"


async def change(room: Room, player: Player, sheet: CharacterSheet, action: Action,
                 key: str | None, slot: int | None, confirmed: bool, started: int | None,
                 revision: int | None, turn: str | None, operations: ActionOperations):
    active = room.active_concentrations.get(sheet.id)
    weapon = active.conjuredWeapon if active else None

    async def publish(label):
        record_event(room, player, sheet.id, "spell", f"{sheet.name} · {label}")
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
        return {"roomId": room.id, "outcome": label}

    if action == Action.CAST:
        if not key or started is not None or revision is not None:
            raise ActionServiceError(409, "Select a spell preparation")
        spell = find_spell(sheet, key, conjured=True)
        if slot is None and not spell.resourceId:
            raise ActionServiceError(409, "Choose a slot")
        if slot is not None and spell.resourceId and not allows_slot_instead(spell.resourceId):
            raise ActionServiceError(409, "This preparation cannot use a slot")
        validate_spell_slot_level(sheet, spell, slot)
    else:
        if not weapon or (started, revision) != (weapon.startedAt, weapon.revision) or key or slot is not None:
            raise ActionServiceError(409, "Check the original casting and current weapon state")
        if action == Action.END:
            del room.active_concentrations[sheet.id]
            return await publish(f"Ended {active.spellName}")
        if weapon.present == (action == Action.EVOKE):
            raise ActionServiceError(409, "Check whether the weapon is present")
        if action == Action.RELEASE:
            weapon.present = False
            weapon.revision += 1
            return await publish(f"Released {active.spellName} · still concentrating")
        spell = find_spell(sheet, weapon.castKey, conjured=True)
        if spell.id != active.spellId or spell.status != weapon.preparation:
            raise ActionServiceError(409, "Restore the original preparation")

    if not confirmed:
        raise ActionServiceError(409, "Confirm the hand, components or melee target")
    try:
        ability = spell_casting_ability(sheet, spell)
    except ValueError as exc:
        raise ActionServiceError(409, str(exc)) from exc
    casting = action == Action.CAST
    if not casting and ability != weapon.ability:
        raise ActionServiceError(409, "Restore the original casting ability")
    strike = action == Action.STRIKE
    if strike and not room.selection:
        raise ActionServiceError(409, "Choose a target within reach")
    # Starting new Concentration releases any previous conjured weapon.
    available = free_hands(sheet) + int(bool(casting and weapon and weapon.present))
    if available < (0 if strike else 1):
        raise ActionServiceError(409, "Free a hand first")
    label = enum_label(spell.name)
    activation = TimeEconomy.ACTION if strike else spell.castingTime
    auth = await assert_activation_allowed(room, sheet, player, activation, label, action.value,
                                           operations, ActionCategory.MAGIC, turn)
    if casting:
        await assert_spell_cast_allowed(room, sheet, player, spell, operations, slot)

        async def finish(interrupted: bool):
            clear_conditions_after_event(room, sheet, operations.state_persistence, activating=True, is_spell=True)
            if interrupted:
                return await publish(f"{label} interrupted")
            state = ConjuredWeapon(spell_cast_key(sheet, spell), replace(spell.status), ability,
                                   slot or spell.level, spell.mechanics.conjuredWeapon.casterTurns, time_ns() // 1000)
            room.active_concentrations[sheet.id] = ActiveConcentration(
                sheet.id, spell.id, label, [], conjuredWeapon=state)
            return await publish(f"Evoked {label} · attack with a Magic action")

        return await _declare_spell(room, sheet, player, spell, hit_spell_declaration(sheet, spell, "casting"),
                                    slot, operations, turn, after_cast=finish)

    if strike:
        roll = build_direct_spell_damage_roll_payload(
            sheet, player.player_key, spell, 0, weapon.level, None, None)
        roll.conjuredStrike = True
    commit_action_authorization(room, sheet.id, auth)
    weapon.revision += 1
    if strike:
        await operations.broadcast_room(room)
        return await store_outgoing_roll(room, sheet, roll, operations)
    weapon.present = True
    return await publish(f"Evoked {label} again")
