"""Resolve loss of grip and end equipment benefits at the triggering checkpoint."""
from dataclasses import replace

from dnd_board.character_sheet import ConditionType, EquipmentSlot, EquipmentType
from dnd_board.rules.equipment import EQUIPMENT_DEFINITIONS
from dnd_board.rules.shared.condition_effects import suppressed_conditions


def drop_held(room, sheet):
    """Carried represents loss of grip. The table handles item locations and strapped shields."""
    from dnd_board.application.character_state_service import set_equipment_slot
    hands = {EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND, EquipmentSlot.TWO_HANDS}
    for item in sheet.equipment:
        if item.slot in hands and item.itemType != EquipmentType.SHIELD:
            set_equipment_slot(room, sheet, item.id, EquipmentSlot.CARRIED)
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
    if not tracked(room):
        return
    roster = [(normalize(m.id, f"player-{i + 1}"), m) for i, m in enumerate(room.party.members)]
    released, dead = set(), set()
    for key, member in roster:
        config = member.sheet
        conditions = room.condition_overrides.get(key, config.conditions or [] if config else [])
        explicit = room.suppressed_conditions.get(key, [])
        immune = config.conditionImmunities or [] if config else []
        active = set(conditions).difference(explicit, suppressed_conditions(conditions, explicit), immune)
        if ConditionType.DEAD in active:
            dead.add(key)
        if ConditionType.UNCONSCIOUS in active or ConditionType.DEAD in active:
            released.add(key)
    if not released:
        return
    members = None
    slots = None
    lost = []
    for index, (key, member) in enumerate(roster):
        config = member.sheet
        if not config or not config.equipment:
            continue
        equipment = None
        for i, item in enumerate(config.equipment):
            definition = EQUIPMENT_DEFINITIONS.get(item.definitionId)
            if not definition or not (definition.heldAdvantage or definition.wornBenefit):
                continue
            current = room.equipment_slots.get(key, {}).get(item.id, item.slot)
            if (definition.heldAdvantage and key in released and item.itemType != EquipmentType.SHIELD
                    and current in (EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND)):
                if slots is None:
                    slots = dict(room.equipment_slots)
                slots[key] = {**slots.get(key, {}), item.id: EquipmentSlot.CARRIED}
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
    if slots is not None:
        room.equipment_slots = slots
    if lost:
        from dnd_board.rules.descent import remove_worn
        room.descents, room.impacts = dict(room.descents), dict(room.impacts)
        for actor, item_id in lost:
            remove_worn(room, actor, item_id)
