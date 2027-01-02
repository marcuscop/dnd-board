"""Self-directed spells with a table-adjudicated outcome and server-owned costs."""
from dataclasses import dataclass, replace
from enum import Enum, auto

from dnd_board.application.action_service import (
    ActionOperations, ActionServiceError, _declare_spell, assert_activation_allowed,
    assert_spell_cast_allowed, consume_action_resources,
)
from dnd_board.application.history import record_event
from dnd_board.application.hit_spells import hit_spell_declaration
from dnd_board.application.room_state import ActiveConcentration, Player, Room
from dnd_board.character_sheet import (
    CharacterSheet, SPELL_SOURCE_ABILITIES, SpellEntry, SpellStatus, TimeEconomy,
    enum_key, enum_label, spell_cast_key,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.equipment import equipment_definition
from dnd_board.rules.shared.resources import ResourceCost, ResourceId
from dnd_board.rules.spells import spell_entry


class Method(Enum):
    SLOT = auto()
    RITUAL = auto()
    ITEM = auto()


@dataclass(frozen=True)
class CastingOption:
    key: str
    label: str
    requirement: str
    spell: SpellEntry
    method: Method
    slot: int | None = None


# An Action spell plus ten minutes, with six seconds per round.
RITUAL_EXTRA_ACTIONS = 10 * 60 // 6


def component_note(spell: SpellEntry) -> str:
    components = ", ".join(map(enum_label, spell.components))
    if spell.tableEffect.material:
        components += f" ({spell.tableEffect.material})"
    return components


def casting_options(sheet: CharacterSheet):
    rituals = {}
    if any(feature.mechanics and feature.mechanics.spellbookRituals for feature in sheet.features):
        for spell in sheet.spellbook:
            if spell.ritual and spell.tableEffect:
                rituals[spell.id] = (spell, "Read from your spellbook. ")
    for spell in sheet.spells:
        if not spell.tableEffect:
            continue
        if spell.ritual:
            rituals[spell.id] = (spell, "")
        # Only ordinary class preparations offer a personal slot here.
        if spell.resourceId or spell.source not in SPELL_SOURCE_ABILITIES:
            continue
        for pool in sheet.resources:
            level = pool.spellSlotLevel
            if level and level >= spell.level and pool.currentUses:
                pact = pool.resource == ResourceId.PACT_MAGIC_SLOTS
                prefix = "pact" if pact else "slot"
                payment = pool.resource if pact else ResourceId.SPELL_SLOT
                label = pool.name if pact else f"Level {level} slot"
                yield CastingOption(
                    f"{prefix}-{spell_cast_key(sheet, spell)}-{level}",
                    f"{enum_label(spell.name)} · {spell.sourceLabel} · {label}",
                    component_note(spell),
                    replace(spell, resourceCosts=(ResourceCost(payment),)), Method.SLOT, level,
                )
    for spell, requirement in rituals.values():
        if spell.castingTime != TimeEconomy.ACTION or spell.castingDuration:
            continue
        yield CastingOption(
            f"ritual-{enum_key(spell.id)}", f"{enum_label(spell.name)} · Ritual",
            requirement + component_note(spell)
            + ". No slot. Concentrate for 10 minutes plus one Action. Take Magic each turn.",
            replace(spell, concentration=True, resourceCosts=(), status=SpellStatus()), Method.RITUAL,
        )
    for item in sheet.equipment:
        definition = equipment_definition(item.definitionId) if item.definitionId else None
        if not definition or not definition.wornSpell or not item.quantity or item.slot != definition.wornSlot:
            continue
        spell = spell_entry(definition.wornSpell)
        if spell and spell.tableEffect:
            yield CastingOption(
                f"item-{item.id}", f"{enum_label(spell.name)} · {item.name}",
                "Wear this item. No components or spell slot.",
                replace(spell, components=[], resourceCosts=(), status=SpellStatus()), Method.ITEM,
            )


async def cast(room: Room, player: Player, sheet: CharacterSheet, key: str, turn: str | None,
               slot: int | None, operations: ActionOperations):
    active = room.active_concentrations.get(sheet.id)

    async def publish(summary: str):
        record_event(room, player, sheet.id, "casting", f"{sheet.name} · {summary}")
        operations.save(room)
        await operations.broadcast_sheets(room)
        await operations.broadcast_room(room)
        return {"roomId": room.id, "outcome": summary}

    if key in {"continue", "stop"}:
        if slot is not None or not active or not active.ritualActionsLeft:
            raise ActionServiceError(409, "No matching ritual in progress")
        if key == "stop":
            del room.active_concentrations[sheet.id]
            return await publish(f"{active.spellName} · Ritual abandoned")
        key = f"ritual-{enum_key(active.spellId)}"
        continuing = True
    else:
        continuing = False

    choices = [o for o in casting_options(sheet) if o.key == key and o.slot == slot]
    if len(choices) != 1:
        raise ActionServiceError(409, "Choose an available casting source and payment")
    option = choices[0]
    spell = option.spell
    label = enum_label(spell.name)
    ritual = option.method == Method.RITUAL
    payload = hit_spell_declaration(sheet, spell, "casting")
    await assert_activation_allowed(room, sheet, player, spell.castingTime, label, "Cast",
                                    operations, ActionCategory.MAGIC, turn)
    if continuing:
        from dnd_board.rules.shared.condition_effects import casting_restriction
        if reason := casting_restriction(sheet, spell):
            raise ActionServiceError(409, reason)
        if room.encounter:
            if active.ritualTurn == room.encounter.turnId:
                raise ActionServiceError(409, "Continue on your next turn")
            await consume_action_resources(room, sheet, player, (), payload, operations,
                                           activation=TimeEconomy.ACTION, category=ActionCategory.MAGIC, turn_id=turn)
            active.ritualActionsLeft -= 1
            active.ritualTurn = room.encounter.turnId
            if active.ritualActionsLeft:
                return await publish(f"{label} · {active.ritualActionsLeft} Magic actions left")
        del room.active_concentrations[sheet.id]
        return await publish(f"{label} · {spell.tableEffect.summary}")

    await assert_spell_cast_allowed(room, sheet, player, spell, operations, slot)

    async def finish(interrupted: bool):
        if interrupted:
            return await publish(f"{option.label} · Interrupted")
        if ritual:
            room.active_concentrations[sheet.id] = ActiveConcentration(
                sheet.id, spell.id, label, [], ritualActionsLeft=RITUAL_EXTRA_ACTIONS,
                ritualTurn=room.encounter.turnId if room.encounter else None,
            )
            return await publish(f"{option.label} · Started concentrating")
        return await publish(f"{option.label} · {spell.tableEffect.summary}")

    return await _declare_spell(room, sheet, player, spell, payload, slot, operations, turn, after_cast=finish)
