"""Hunter's Mark belongs to the caster's concentration, including after a transfer."""
from dataclasses import replace
from enum import StrEnum

from dnd_board.application.action_service import (
    ActionOperations, ActionServiceError, _declare_spell, assert_activation_allowed, PACT_PREFIX, pact_variant,
    assert_spell_cast_allowed, consume_action_resources, validate_spell_slot_level,
)
from dnd_board.application.character_state_service import clear_active_concentration
from dnd_board.application.history import public_subject, record_event
from dnd_board.application.hit_spells import hit_spell_damage, hit_spell_declaration
from dnd_board.application.room_state import ActiveConcentration, Player, Room
from dnd_board.character_sheet import (
    CharacterSheet, ClassType, DiceType, SpellId, TimeEconomy, enum_label, spell_cast_key,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.shared.effects import ApplyEffect
from dnd_board.rules.shared.resources import ResourceCost, ResourceId, allows_slot_instead
from dnd_board.rules.spells import ranger_spell_entry


class MarkAction(StrEnum):
    CAST = "cast"
    MOVE = "move"
    END = "end"


def mark_damage(room: Room, caster: CharacterSheet, target: CharacterSheet) -> ApplyEffect | None:
    active = room.active_concentrations.get(caster.id)
    if not active or active.spellId != SpellId.HUNTER_S_MARK or active.markedTargetId != target.id:
        return None
    spell = ranger_spell_entry(SpellId.HUNTER_S_MARK)
    damage = hit_spell_damage(caster, target, spell, None)
    if any(c.name == ClassType.RANGER and c.level >= 20 for c in caster.classes):
        part = damage.effect
        return ApplyEffect(replace(part, amount=replace(part.amount, diceType=DiceType.D10)))
    return damage


async def change_mark(
    room: Room, player: Player, caster: CharacterSheet, target: CharacterSheet | None,
    action: MarkAction, key: str | None, slot: int | None, turn: str | None,
    operations: ActionOperations,
):
    label = enum_label(SpellId.HUNTER_S_MARK)
    active = room.active_concentrations.get(caster.id)
    if action != MarkAction.CAST and (not active or active.spellId != SpellId.HUNTER_S_MARK):
        raise ActionServiceError(409, "No active mark")

    async def publish(summary: str):
        record_event(room, player, caster.id, "mark", f"{caster.name} · {label} · {summary}")
        operations.save(room)
        await operations.broadcast_sheets(room)
        if action == MarkAction.MOVE:
            await operations.broadcast_room(room)
        return {"roomId": room.id, "outcome": summary}

    if action == MarkAction.END:
        clear_active_concentration(room, caster.id, operations.state_persistence)
        return await publish("Ended concentration")
    if target is None or not public_subject(room, target.id):
        raise ActionServiceError(404, "Choose a visible creature")
    if action == MarkAction.MOVE:
        if not active.canMoveMark or target.id == active.markedTargetId:
            raise ActionServiceError(409, "Move to another creature after the marked creature drops to zero HP")
        await assert_activation_allowed(room, caster, player, TimeEconomy.BONUS_ACTION, label, "Move",
                                        operations, ActionCategory.OTHER, turn)
        payload = hit_spell_declaration(caster, ranger_spell_entry(SpellId.HUNTER_S_MARK))
        await consume_action_resources(room, caster, player, (), payload, operations,
                                       activation=TimeEconomy.BONUS_ACTION, turn_id=turn)
        active.markedTargetId = target.id
        active.canMoveMark = False
        return await publish(f"Moved to {target.name}")

    pact = bool(key and key.startswith(PACT_PREFIX))
    if pact:
        key = key.removeprefix(PACT_PREFIX)
    candidates = [s for s in caster.spells if s.id == SpellId.HUNTER_S_MARK and spell_cast_key(caster, s) == key]
    if len(candidates) > 1:
        raise ActionServiceError(409, "Choose a unique preparation of Hunter’s Mark")
    if not candidates:
        raise ActionServiceError(404, "Choose a prepared source of Hunter’s Mark")
    spell, = candidates
    if slot is None and not spell.resourceId:
        raise ActionServiceError(409, "Choose a spell slot")
    if slot is not None and spell.resourceId and not allows_slot_instead(spell.resourceId):
        raise ActionServiceError(409, "This source cannot use a spell slot")
    spell = replace(spell, resourceCosts=(ResourceCost(spell.resourceId or ResourceId.SPELL_SLOT),))
    if pact:
        spell = pact_variant(spell)
    validate_spell_slot_level(caster, spell, slot)
    await assert_activation_allowed(room, caster, player, spell.castingTime, label, "Cast",
                                    operations, ActionCategory.MAGIC, turn)
    await assert_spell_cast_allowed(room, caster, player, spell, operations, slot)
    payload = hit_spell_declaration(caster, spell)

    async def finish(interrupted: bool):
        if interrupted:
            return await publish("Interrupted")
        level = slot or 1
        hours = 24 if level >= 5 else 8 if level >= 3 else 1
        room.active_concentrations[caster.id] = ActiveConcentration(
            caster.id, spell.id, label, [], target.id, hours,
        )
        cost = f"Level {slot} slot" if slot else "Free cast"
        if pact:
            cost = f"Pact Magic · {cost}"
        return await publish(f"{cost} on {target.name}")

    return await _declare_spell(room, caster, player, spell, payload, slot, operations, turn, after_cast=finish)
