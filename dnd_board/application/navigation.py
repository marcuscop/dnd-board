"""SRD 5.2.1 p. 98. Confirm a specific wayfinding use of an accurate map."""
from dnd_board.character_sheet import (
    AbilityType, EquipmentSlot, EquipmentType, RollModifierBreakdown, SkillType, enum_value,
)
from dnd_board.rules.equipment import EquipmentId


def consultation(actor, ability, skills, map_item, wayfinding):
    if map_item is None and not wayfinding:
        return None
    if (not wayfinding or not map_item or enum_value(AbilityType, ability) != AbilityType.WISDOM
            or not skills or len(skills) != 1 or enum_value(SkillType, skills[0]) != SkillType.SURVIVAL):
        raise ValueError("Confirm accurate Map consultation for Wisdom (Survival) wayfinding")
    if map_item == "shared":
        source = "Shared Map"
    else:
        items = [i for i in actor.equipment if i.id == map_item]
        if (len(items) != 1 or items[0].definitionId != EquipmentId.MAP or items[0].quantity <= 0
                or items[0].slot != EquipmentSlot.CARRIED or items[0].itemType != EquipmentType.GEAR):
            raise ValueError("Check the carried Map")
        source = items[0].name
        if sum(i.definitionId == EquipmentId.MAP and i.quantity > 0 and i.slot == EquipmentSlot.CARRIED
               for i in actor.equipment) > 1:
            source += f" #{map_item[-6:]}"
    return RollModifierBreakdown(source, 5, "Accurate Map consulted for wayfinding in the depicted area")
