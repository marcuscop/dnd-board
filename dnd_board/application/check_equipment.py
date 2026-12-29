"""SRD 5.2.1 pp. 97–98. Equipment used for a specific check."""
from dnd_board.application.unarmed import free_hands
from dnd_board.character_sheet import AbilityType, CheckBonus, EquipmentSlot, EquipmentType, SkillType, enum_value
from dnd_board.rules.equipment import EquipmentId


def carried_source(actor, key, definition):
    items = [i for i in actor.equipment if i.id == key]
    carried = [i for i in actor.equipment if i.definitionId == definition and i.quantity > 0
               and i.slot == EquipmentSlot.CARRIED and i.itemType == EquipmentType.GEAR]
    if len(items) != 1 or items[0] not in carried:
        raise ValueError(f"Check the carried {definition.value}")
    return items[0].name + (f" #{key[-6:]}" if len(carried) > 1 else "")


def bonus(actor, ability, skills, map_item, wayfinding, crowbar, leverage):
    if crowbar is not None or leverage:
        if (not crowbar or not leverage or enum_value(AbilityType, ability) != AbilityType.STRENGTH
                or map_item is not None or wayfinding or free_hands(actor) < 1):
            raise ValueError("Confirm Crowbar leverage and a free hand for this Strength check")
        source = carried_source(actor, crowbar, EquipmentId.CROWBAR)
        return CheckBonus(source, 0, "Using the Crowbar where leverage applies", advantage=True)
    if map_item is None and not wayfinding:
        return None
    if (not wayfinding or not map_item or enum_value(AbilityType, ability) != AbilityType.WISDOM
            or not skills or len(skills) != 1 or enum_value(SkillType, skills[0]) != SkillType.SURVIVAL):
        raise ValueError("Confirm accurate Map consultation for Wisdom (Survival) wayfinding")
    if map_item == "shared":
        source = "Shared Map"
    else:
        source = carried_source(actor, map_item, EquipmentId.MAP)
    return CheckBonus(source, 5, "Accurate Map consulted for wayfinding in the depicted area")
