"""Resolve loss of grip and end equipment benefits at the triggering checkpoint."""
from dataclasses import replace

from dnd_board.character_sheet import ConditionType, EquipmentSlot, EquipmentType
from dnd_board.rules.equipment import EQUIPMENT_DEFINITIONS
from dnd_board.rules.shared.condition_effects import suppressed_conditions


HANDS = {EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND, EquipmentSlot.TWO_HANDS}


def release_items(room, actor, equipment):
    """Record loss of grip without changing ownership or unstrapping shields."""
    from dnd_board.application.character_state_service import end_unequipped_effects

    slots = room.equipment_slots.get(actor, {})
    released = [item.id for item in equipment if item.itemType != EquipmentType.SHIELD
                and slots.get(item.id, item.slot) in HANDS]
    if not released:
        return
    # Saving a staged correction must never mutate the live room's dictionaries.
    room.equipment_slots = {**room.equipment_slots, actor: {**slots, **dict.fromkeys(released, EquipmentSlot.CARRIED)}}
    room.ongoing_effects = dict(room.ongoing_effects)
    for item_id in released:
        end_unequipped_effects(room, actor, item_id)


def drop_held(room, sheet):
    release_items(room, sheet.id, sheet.equipment)
    active = room.active_concentrations.get(sheet.id)
    weapon = active.conjuredWeapon if active else None
    if weapon and weapon.present:
        weapon.present = False
        weapon.revision += 1


def tracked(room):
    return room.party and any(
        (definition := EQUIPMENT_DEFINITIONS.get(item.definitionId)) and (definition.heldAdvantage or definition.wornBenefit)
        for member in room.party.members if member.sheet
        for item in member.sheet.equipment or []
    )


def release(room, normalize):
    """Copy only changed state so staged saves and failed writes cannot leak edits."""
    from dnd_board.application.protections import applicable

    if not room.party:
        return
    roster = [(normalize(m.id, f"player-{i + 1}"), m) for i, m in enumerate(room.party.members)]
    released, dead = set(), set()
    for key, member in roster:
        config = member.sheet
        conditions = room.condition_overrides.get(key, config.conditions or [] if config else [])
        explicit = room.suppressed_conditions.get(key, [])
        immune = config.conditionImmunities or [] if config else []
        active = set(conditions).difference(explicit, suppressed_conditions(conditions, explicit), immune)
        if ConditionType.UNCONSCIOUS in active:
            active.difference_update(grant.immunity for grant in applicable(room, key).values())
        if ConditionType.DEAD in active:
            dead.add(key)
        if ConditionType.UNCONSCIOUS in active:
            released.add(key)
    if not released and not dead:
        return
    members = None
    lost = []
    for index, (key, member) in enumerate(roster):
        config = member.sheet
        if not config or not config.equipment:
            continue
        if key in released:
            release_items(room, key, config.equipment)
        if not dead:
            continue
        equipment = None
        for i, item in enumerate(config.equipment):
            definition = EQUIPMENT_DEFINITIONS.get(item.definitionId)
            if not definition or not (definition.heldAdvantage or definition.wornBenefit):
                continue
            # Preserve 095's death handling without treating death alone as Unconscious.
            if key in dead and definition.heldAdvantage:
                release_items(room, key, [item])
            if item.attunedTo in dead:
                if equipment is None:
                    equipment = list(config.equipment)
                equipment[i] = replace(item, attunedTo=None)
                if definition.wornDescent and definition.wornDescent.requiresAttunement:
                    lost.append((key, item.id))
        if equipment is not None:
            if members is None:
                members = list(room.party.members)
            members[index] = replace(member, sheet=replace(config, equipment=equipment))
    if members is not None:
        room.party = replace(room.party, members=members)
    if lost:
        from dnd_board.rules.descent import remove_worn
        room.descents, room.impacts = dict(room.descents), dict(room.impacts)
        for actor, item_id in lost:
            remove_worn(room, actor, item_id)
