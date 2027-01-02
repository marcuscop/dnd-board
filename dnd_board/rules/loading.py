"""Identify a fired Loading weapon for one activation. SRD 5.2.1 p. 90."""
from dnd_board.character_sheet import AttackRangeType, WeaponProperty, attack_equipment_item, effective_attack_action
from dnd_board.rules.equipment import equipment_definition


def fired_weapon(sheet, attack, option=None, *, improvised=False):
    item = attack_equipment_item(sheet, attack)
    definition = equipment_definition(item.definitionId) if item and item.definitionId else None
    if WeaponProperty.LOADING not in (attack.properties or ()) and (
        not definition or WeaponProperty.LOADING not in definition.properties
    ):
        return None
    # Only inspect the firing mode of a Loading weapon. Other attacks resolve
    # their own spell or ability choices in the normal roll builder.
    if effective_attack_action(sheet, attack, option).attackRange != AttackRangeType.RANGED:
        return None
    if definition and any(
        feature.mechanics and definition.equipmentId in feature.mechanics.ignoresLoading
        for feature in sheet.features
    ):
        return None
    if improvised:
        # Virtual equipment gets a new id per roll. The DM confirms the same name per object.
        return "object:" + " ".join(item.name.casefold().split())
    return "weapon:" + attack.id
