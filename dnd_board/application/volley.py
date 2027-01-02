"""Lock simultaneous dart assignments before casting. Resolve through the shared selection loop."""
from dataclasses import dataclass, replace
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from dnd_board.application.action_service import (
    ActionOperations, ActionServiceError, _declare_spell, _spell_effect_instance_count,
    assert_activation_allowed, assert_spell_cast_allowed, clear_conditions_after_event,
    find_spell, uses_pact_slot, validate_spell_slot_level,
)
from dnd_board.application.declarations import Selection
from dnd_board.application.history import public_subject, record_event
from dnd_board.application.hit_spells import hit_spell_declaration
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import (
    Cover, cover_from_origin,
    CharacterSheet, ConditionType, SpellEntry, active_cover_conditions,
    build_spell_damage_roll_payload, enum_label, spell_cast_key,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.shared.resources import allows_slot_instead


class Cast(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    castKey: str
    slot: StrictInt | None = Field(default=None, ge=1)
    targets: list[str]
    invalid: StrictInt = Field(default=0, ge=0)
    confirmed: StrictBool
    intent: str = Field(default="", max_length=160)


@dataclass(frozen=True)
class Allocation:
    spell: SpellEntry
    recipients: tuple[CharacterSheet, ...]
    label: str


def allocate(room: Room, sheet: CharacterSheet, request: Cast, visible: list[CharacterSheet]) -> Allocation:
    spell = find_spell(sheet, request.castKey)
    if not spell.mechanics or not spell.mechanics.readyDartsBlockedBy:
        raise ActionServiceError(409, "Choose a spell with simultaneous darts")
    if not request.confirmed:
        raise ActionServiceError(409, "Confirm components, sight, range and a clear path")
    if any(part.castKey == spell_cast_key(sheet, spell) for part in sheet.spellParts):
        raise ActionServiceError(409, "Finish the paid cast using its remaining cards")
    slot = request.slot
    if slot is None and not spell.resourceId:
        raise ActionServiceError(409, "Choose a spell slot")
    if slot and spell.resourceId and not allows_slot_instead(spell.resourceId):
        raise ActionServiceError(409, "This source cannot use a spell slot")
    validate_spell_slot_level(sheet, spell, slot)
    count = _spell_effect_instance_count(sheet, spell, 0, slot, None)
    if len(request.targets) + request.invalid != count:
        raise ActionServiceError(409, f"Assign exactly {count} darts")
    available = {s.id: s for s in visible if public_subject(room, s.id)}
    if any(key not in available for key in request.targets):
        raise ActionServiceError(404, "Choose visible creatures")
    assigned = [available[key] for key in request.targets]
    if any(s.id != sheet.id and cover_from_origin(s) == Cover.TOTAL for s in assigned):
        raise ActionServiceError(409, "Total Cover blocks this spell")
    recipients = tuple(s for s in assigned if ConditionType.DEAD not in s.conditions)
    payment = f"Level {slot} slot" if slot else "Free cast"
    if uses_pact_slot(spell):
        payment = f"Pact Magic · Level {slot}"
    parts = [enum_label(spell.name)]
    if spell.source:
        parts.append(enum_label(spell.source))
    if spell.quickeningCost:
        parts.append("Quickened")
    parts.append(payment)
    if recipients:
        parts.append(", ".join(s.name for s in recipients))
    if count > len(recipients):
        parts.append(f"No effect on {count - len(recipients)} invalid dart(s)")
    return Allocation(spell, recipients, " · ".join(parts))


def bind_darts(sheet, player, spell, level, recipients):
    """Use distinct queue keys so a volley never consumes an existing draggable card."""
    rolls = []
    for index, target in enumerate(recipients):
        if spell.mechanics.readyDartsBlockedBy in active_cover_conditions(target):
            continue
        roll = build_spell_damage_roll_payload(sheet, player.player_key, spell, 0, level, index)
        roll.source = replace(roll.source, actionId="dart-" + uuid4().hex)
        rolls.append((target.id, roll))
    return rolls


async def cast(room: Room, player: Player, sheet: CharacterSheet, request: Cast, turn: str | None,
               visible: list[CharacterSheet], actions: ActionOperations):
    plan = allocate(room, sheet, request, visible)
    spell = plan.spell
    await assert_activation_allowed(room, sheet, player, spell.castingTime, enum_label(spell.name),
                                    "Cast all darts", actions, ActionCategory.MAGIC, turn)
    await assert_spell_cast_allowed(room, sheet, player, spell, actions, request.slot)

    async def finish(interrupted: bool):
        clear_conditions_after_event(room, sheet, actions.state_persistence, activating=True, is_spell=True)
        result = plan.label
        if interrupted:
            result = f"{enum_label(spell.name)} · Interrupted"
        else:
            rolls = bind_darts(sheet, player, spell, request.slot or spell.level, plan.recipients)
            if len(rolls) < len(plan.recipients):
                result += f" · Shield blocked {len(plan.recipients) - len(rolls)} dart(s)"
            if rolls:
                room.selection = Selection(sheet.id, [], False, None, projectiles=rolls)
        record_event(room, player, sheet.id, "spell", f"{sheet.name} · {result}")
        await actions.broadcast_sheets(room)
        return {"outcome": result, "interrupted": interrupted}

    return await _declare_spell(room, sheet, player, spell, hit_spell_declaration(sheet, spell, "casting"),
                                request.slot, actions, turn, after_cast=finish)
