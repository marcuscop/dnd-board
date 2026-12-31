"""SRD 5.2.1 pp. 50, 91, 190. Check equipment at the strike."""
from dataclasses import dataclass

from dnd_board.character_sheet import (
    AbilityType, CharacterSheet, ClassType, EquipmentSlot, EquipmentType, WeaponCategory,
    WeaponProperty, ability_modifier, enum_key, worn_armor,
)
from dnd_board.rules.equipment import WeaponTrainingCategory, WeaponTrainingProfile, equipment_definition


@dataclass(frozen=True)
class StrikeTraining:
    source: ClassType
    ability: AbilityType
    weapons: WeaponTrainingProfile

    def available(self, sheet: CharacterSheet) -> bool:
        if not any(c.name == self.source and c.level >= 1 for c in sheet.classes):
            return False
        conjured = sheet.activeConcentration and sheet.activeConcentration.conjuredWeapon
        if worn_armor(sheet.equipment) or (conjured and conjured.present):
            return False
        for item in sheet.equipment:
            if item.slot not in (EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND, EquipmentSlot.TWO_HANDS):
                continue
            if item.itemType == EquipmentType.SHIELD:
                return False
            if item.itemType == EquipmentType.WEAPON:
                definition = equipment_definition(item.definitionId) if item.definitionId else None
                if (not definition or definition.weaponCategory != WeaponCategory.MELEE
                        or not self.weapons.permits(definition)):
                    return False
        return True


MARTIAL_ARTS = StrikeTraining(
    ClassType.MONK, AbilityType.DEXTERITY,
    WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE,), (WeaponProperty.LIGHT,)),
)


def strike_dcs(sheet: CharacterSheet) -> dict[str, int]:
    abilities = [AbilityType.STRENGTH]
    if MARTIAL_ARTS.available(sheet):
        abilities.append(MARTIAL_ARTS.ability)
    return {enum_key(a): 8 + sheet.proficiencyBonus + ability_modifier(getattr(sheet.abilityScores, enum_key(a)))
            for a in abilities}
