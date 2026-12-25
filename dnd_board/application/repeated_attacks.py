"""Melee attacks sustained by one paid spell. Geometry stays with the table."""
from dataclasses import replace
from enum import StrEnum
from time import time_ns

from dnd_board.application import arcane_hand as hand
from dnd_board.application.action_service import (
    ActionOperations, ActionServiceError, _declare_spell, assert_activation_allowed, assert_spell_cast_allowed,
    clear_conditions_after_event, find_spell, store_outgoing_roll, validate_spell_slot_level,
)
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.hit_spells import hit_spell_declaration
from dnd_board.application.room_state import ActiveConcentration, Player, Room
from dnd_board.character_sheet import (
    ArcaneHand, CharacterSheet, RepeatedAttack, SpellId, RollPayload, SpellEntry,
    build_spell_damage_roll_payload, enum_label, spell_cast_key, spell_casting_ability,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.shared.resources import allows_slot_instead


class Action(StrEnum):
    OPEN = "open"
    PLACE = "place"
    MOVE = "move"
    STRIKE = "strike"
    END = "end"
    RELEASE = "release"
    ATHLETICS = "athletics"
    ACROBATICS = "acrobatics"


async def publish(room, player, sheet, operations, label):
    record_event(room, player, sheet.id, "spell", f"{sheet.name} · {label}")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"roomId": room.id, "outcome": label}


async def cast(room: Room, player: Player, sheet: CharacterSheet, spell: SpellEntry, slot: int | None,
               turn: str | None, operations: ActionOperations, attack: RollPayload | None = None, *, opening: bool = False,
               mode: hand.Mode | None = None, target: str | None = None):
    label = enum_label(spell.name)
    try:
        ability = spell_casting_ability(sheet, spell)
        if opening:
            attack = build_spell_damage_roll_payload(sheet, player.player_key, spell, spell_slot_level=slot)
    except ValueError as exc:
        raise ActionServiceError(409, str(exc)) from exc

    async def finish(interrupted: bool):
        if interrupted or not attack:
            clear_conditions_after_event(room, sheet, operations.state_persistence, activating=True, is_spell=True)
        if interrupted:
            return await publish(room, player, sheet, operations, f"{label} interrupted")
        rule = spell.mechanics.repeatedAttack
        state = RepeatedAttack(spell_cast_key(sheet, spell), replace(spell.status), ability,
                               slot or spell.level, time_ns() // 1000, room.encounter.turnId if room.encounter else None,
                               rule.casterTurns, rule.moveFeet, relocation=rule.relocation)
        if mode:
            state.hand = ArcaneHand(sheet.hp.max, sheet.hp.max, interposing=mode == hand.Mode.INTERPOSE)
        room.active_concentrations[sheet.id] = ActiveConcentration(sheet.id, spell.id, label, [], repeatedAttack=state)
        if mode and not attack:
            return await hand.command(room, player, sheet, spell, mode, target, operations)
        if not attack:
            return await publish(room, player, sheet, operations, f"Placed {label} without attacking")
        # A repeat or recast must not overwrite an unassigned opening attack.
        attack.source.actionId += f"-cast-{state.startedAt}"
        attack.repeatedAttack = False
        return await store_outgoing_roll(room, sheet, attack, operations)

    return await _declare_spell(room, sheet, player, spell, attack or hit_spell_declaration(sheet, spell, "casting"),
                                slot, operations, turn, after_cast=finish)


async def change(room: Room, player: Player, sheet: CharacterSheet, action: Action,
                 key: str | None, slot: int | None, confirmed: bool, started: int | None,
                 revision: int | None, turn: str | None, operations: ActionOperations,
                 mode: hand.Mode | None = None):
    if mode and action not in (Action.OPEN, Action.STRIKE):
        raise ActionServiceError(409, "Choose a hand command")
    if action in (Action.ATHLETICS, Action.ACROBATICS):
        return await hand.escape(room, player, sheet, action, started, revision, turn, operations)
    if action in (Action.PLACE, Action.OPEN):
        spell = find_spell(sheet, key or "")
        rule = spell.mechanics and spell.mechanics.repeatedAttack
        if not rule or not confirmed or started is not None or revision is not None:
            raise ActionServiceError(409, "Confirm placement")
        if action == Action.PLACE and not rule.optionalOpening:
            raise ActionServiceError(409, "This spell requires an opening attack")
        if bool(mode) != (spell.id == SpellId.BIGBY_S_HAND):
            raise ActionServiceError(409, "Check the hand command")
        target = hand.validate(room, sheet, mode) if mode else None
        if action == Action.OPEN and (not rule.opening or (not room.selection and mode != hand.Mode.INTERPOSE)):
            raise ActionServiceError(409, "Choose a creature and confirm reach")
        if slot is None and not spell.resourceId:
            raise ActionServiceError(409, "Choose a slot")
        if slot is not None and spell.resourceId and not allows_slot_instead(spell.resourceId):
            raise ActionServiceError(409, "This preparation cannot use a slot")
        validate_spell_slot_level(sheet, spell, slot)
        await assert_activation_allowed(room, sheet, player, spell.castingTime, enum_label(spell.name),
                                        "Place", operations, ActionCategory.MAGIC, turn)
        await assert_spell_cast_allowed(room, sheet, player, spell, operations, slot)
        return await cast(room, player, sheet, spell, slot, turn, operations,
                          opening=action == Action.OPEN and mode in (None, hand.Mode.FIST), mode=mode, target=target)

    active = room.active_concentrations.get(sheet.id)
    state = active.repeatedAttack if active else None
    if not state or (started, revision) != (state.startedAt, state.revision) or key or slot is not None:
        raise ActionServiceError(409, "Check the ongoing casting and try again")
    if action == Action.END:
        del room.active_concentrations[sheet.id]
        return await publish(room, player, sheet, operations, f"Ended {active.spellName}")

    if action == Action.RELEASE:
        if not state.hand or not state.hand.victim:
            raise ActionServiceError(409, "No hand hold to release")
        hand.change(active, victim=None, escapeDC=0)
        return await hand.result(room, player, sheet, "Released hold", operations)
    if bool(state.hand) != bool(mode):
        raise ActionServiceError(409, "Check the hand command")
    target = hand.validate(room, sheet, mode, state.hand) if mode else None
    if not confirmed or (action == Action.MOVE and (not state.moveFeet or state.relocation)):
        raise ActionServiceError(409, "Confirm reach and any movement")
    if action == Action.STRIKE and not room.selection and mode != hand.Mode.INTERPOSE:
        raise ActionServiceError(409, "Choose a creature")
    spell = find_spell(sheet, state.castKey)
    try:
        if (spell.id != active.spellId or spell.status != state.preparation
                or spell_casting_ability(sheet, spell) != state.ability):
            raise ActionServiceError(409, "Restore the original preparation")
    except ValueError as exc:
        raise ActionServiceError(409, str(exc)) from exc
    rule = spell.mechanics and spell.mechanics.repeatedAttack
    if not rule:
        raise ActionServiceError(409, "This spell cannot repeat")
    if mode != hand.Mode.CRUSH and rule.laterTurnsOnly and room.encounter and room.encounter.turnId == state.castTurn:
        raise ActionServiceError(409, "Use the spell on a later turn")
    auth = await assert_activation_allowed(room, sheet, player, rule.activation, active.spellName,
                                           action.value, operations, ActionCategory.MAGIC, turn)
    commit_action_authorization(room, sheet.id, auth)
    if mode:
        if mode == hand.Mode.CRUSH:
            hand.change(active)
        else:
            hand.change(active, interposing=mode == hand.Mode.INTERPOSE, cover=False)
            if mode != hand.Mode.FIST:
                return await hand.command(room, player, sheet, spell, mode, target, operations)
    else:
        state.revision += 1
    if action == Action.MOVE:
        return await publish(room, player, sheet, operations, f"Moved {active.spellName} up to {rule.moveFeet} feet")
    roll = (hand.crush(sheet, player, spell, state.level) if mode == hand.Mode.CRUSH else
            build_spell_damage_roll_payload(sheet, player.player_key, spell, spell_slot_level=state.level))
    roll.repeatedAttack = True
    await operations.broadcast_room(room)
    return await store_outgoing_roll(room, sheet, roll, operations)
