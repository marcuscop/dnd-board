"""Concentration benefits shared by all recipients of a single declaration."""
from time import time_ns

from dnd_board.application.action_service import (
    ActionOperations, ActionServiceError, _declare_spell, assert_activation_allowed,
    assert_spell_cast_allowed, find_spell, validate_spell_slot_level,
)
from dnd_board.application.history import public_subject, record_event
from dnd_board.application.hit_spells import hit_spell_declaration
from dnd_board.application.room_state import ActiveConcentration, Player, Room
from dnd_board.character_sheet import (
    CharacterSheet, ConditionType, TurnProtection, ability_modifier, enum_key, enum_label, spell_casting_ability,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.shared.resources import allows_slot_instead


async def cast(room: Room, player: Player, caster: CharacterSheet, targets: list[CharacterSheet],
               invalid: int, confirmed: bool, key: str, slot: int | None, turn: str | None,
               operations: ActionOperations):
    spell = find_spell(caster, key, protection=True)
    rule = spell.mechanics.turnProtection
    if not confirmed:
        raise ActionServiceError(409, "Confirm components, willingness, touch and clear paths")
    if slot is None and not spell.resourceId:
        raise ActionServiceError(409, "Choose a spell slot")
    if slot is not None and spell.resourceId and not allows_slot_instead(spell.resourceId):
        raise ActionServiceError(409, "This source cannot use a spell slot")
    validate_spell_slot_level(caster, spell, slot)
    level = slot or spell.level
    limit = 1 + (level - spell.level) * rule.extraTargetsPerLevel
    if invalid < 0 or not 1 <= len(targets) + invalid <= limit or len({t.id for t in targets}) != len(targets):
        raise ActionServiceError(409, f"Choose 1 to {limit} distinct targets")
    if any(not public_subject(room, t.id) for t in targets):
        raise ActionServiceError(404, "Choose visible creatures")
    recipients = [t for t in targets if ConditionType.DEAD not in t.conditions]
    try:
        ability = spell_casting_ability(caster, spell)
    except ValueError as error:
        raise ActionServiceError(409, str(error)) from error
    amount = max(0, ability_modifier(getattr(caster.abilityScores, enum_key(ability))))
    label = enum_label(spell.name)
    await assert_activation_allowed(room, caster, player, spell.castingTime, label, "Cast",
                                    operations, ActionCategory.MAGIC, turn)
    await assert_spell_cast_allowed(room, caster, player, spell, operations, slot)

    async def finish(interrupted: bool):
        result = "Interrupted"
        if not interrupted:
            if recipients:
                grant = TurnProtection([t.id for t in recipients], rule.immunity, amount,
                                       rule.casterTurns, level, time_ns() // 1000)
                room.active_concentrations[caster.id] = ActiveConcentration(
                    caster.id, spell.id, label, [], protection=grant,
                )
            result = ", ".join(t.name for t in recipients)
            failed = invalid + len(targets) - len(recipients)
            if failed:
                result = f"{result} · No effect on {failed} invalid target(s)".strip(" ·")
        record_event(room, player, caster.id, "spell", f"{caster.name} · {label} L{level} · {result}")
        await operations.broadcast_sheets(room)
        return {"roomId": room.id, "outcome": result}

    return await _declare_spell(room, caster, player, spell, hit_spell_declaration(caster, spell, "casting"),
                                slot, operations, turn, after_cast=finish)


def applicable(room: Room, target: str) -> dict[str, TurnProtection]:
    strongest = {}
    for active in room.active_concentrations.values():
        grant = active.protection
        if grant and target in grant.targets:
            old = strongest.get(active.spellName)
            if not old or (grant.temporary, grant.startedAt) > (old.temporary, old.startedAt):
                strongest[active.spellName] = grant
    return strongest


def project(room: Room, sheet: CharacterSheet) -> None:
    grants = applicable(room, sheet.id)
    sheet.conditionImmunities = list(dict.fromkeys([*sheet.conditionImmunities, *(g.immunity for g in grants.values())]))
    sheet.protections = [f"{name} · Immune to {enum_label(g.immunity)} · {g.temporary} temporary HP at turn start"
                         for name, g in grants.items()]


def start_turn(room: Room, sheet: CharacterSheet, turn: str) -> bool:
    if room.protection_turn == (turn, sheet.id):
        return False
    room.protection_turn = (turn, sheet.id)
    active = room.active_concentrations.get(sheet.id)
    changed = False
    if active and not active.movementSpell and (effect := active.timed):
        if active.repeatedAttack:
            active.repeatedAttack.feyFear.clear()
        effect.remaining -= 1
        if effect.remaining <= 0:
            del room.active_concentrations[sheet.id]
        changed = True
    amount = max((g.temporary for g in applicable(room, sheet.id).values()), default=0)
    current = room.temporary_hit_points.get(sheet.tokenId, sheet.hp.temporary)
    if amount and amount != current and ConditionType.DEAD not in sheet.conditions:
        if current:
            room.protection_choice = (sheet.id, amount)
        else:
            room.temporary_hit_points[sheet.tokenId] = amount
        changed = True
    return changed
