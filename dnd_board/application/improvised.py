"""One DM-adjudicated use of an object. SRD 5.2.1 pp. 7, 90–91, 183."""
from dataclasses import replace
from functools import cache
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr

from dnd_board.application.action_service import ActionServiceError, _create_attack_action_for
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, AttackAction, AttackActionType, AttackRangeType, DamageType, DiceType, EquipmentItem,
    EquipmentSlot, EquipmentType, WeaponCategory, WeaponProperty, attack_action_with_default_mechanics,
    effective_attack_action, enum_key, enum_label,
)
from dnd_board.rules.equipment import EQUIPMENT_DEFINITIONS, WeaponTrainingCategory
from dnd_board.rules.feats import has_weapon_proficiency
from dnd_board.rules.inventory import catalog_attack, weapon_options


class Use(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    objectName: str = Field(min_length=1, max_length=60)
    mode: Literal["melee", "throw", "shoot"]
    _ruling: str | None = PrivateAttr(default=None)


class Reaction(Use):
    ruling: str


@cache
def profiles():
    """Keys are server-listed choices, never client-provided weapon stats."""
    rows = {}
    for key, definition in EQUIPMENT_DEFINITIONS.items():
        if definition.weaponTraining not in (WeaponTrainingCategory.SIMPLE, WeaponTrainingCategory.MARTIAL):
            continue
        for option in weapon_options(definition, AbilityScores(10, 10, 10, 10, 10, 10)):
            mod = option.modification
            mode = ("throw" if mod.attackType == AttackActionType.THROWN_WEAPON else
                    "shoot" if mod.attackRange == AttackRangeType.RANGED else "melee")
            grips = [WeaponProperty.TWO_HANDED in definition.properties]
            if mode == "melee" and WeaponProperty.VERSATILE in definition.properties:
                grips.append(True)
            for two in grips:
                code = f"{enum_key(key)}-{enum_key(option.id)}" + ("-two" if two else "")
                label = f"{definition.name} · {enum_label(mod.fixedAbility)}" + (" · two hands" if two else "")
                normal = definition.normalRangeFeet if mode != "melee" else None
                maximum = definition.longRangeFeet if normal else 10 if WeaponProperty.REACH in definition.properties else 5
                rows[code] = (dict(id=code, mode=mode, label=label, normal=normal, maximum=maximum),
                              definition, enum_key(option.id), two)
    return rows


@cache
def choices():
    return dict(damage=[dict(id=enum_key(d), label=enum_label(d)) for d in DamageType],
                weapons=[row[0] for row in profiles().values()])


def prepare(sheet, use, ruling):
    key = "improvised-" + uuid4().hex
    item = EquipmentItem(key, use.objectName, itemType=EquipmentType.WEAPON, slot=EquipmentSlot.MAIN_HAND)
    row = profiles().get(ruling)
    if row:
        info, definition, option, two = row
        if info["mode"] != use.mode:
            raise ActionServiceError(409, "Choose an equivalent that supports this attack mode")
        item.definitionId = definition.equipmentId
        if two:
            item.slot = EquipmentSlot.TWO_HANDS
        attack = catalog_attack(item, definition, sheet.abilityScores)
        name = f"{use.objectName} as {definition.name}"
    else:
        damage = next((d for d in DamageType if enum_key(d) == ruling), None)
        if not damage or use.mode == "shoot":
            raise ActionServiceError(409, "Choose a damage type or valid equivalent weapon")
        thrown = use.mode == "throw"
        name = f"Improvised {use.mode} · {use.objectName}"
        option = None
        attack = AttackAction(key, name, AbilityType.DEXTERITY if thrown else AbilityType.STRENGTH,
                              1, DiceType.D4, damageType=damage, weaponCategory=WeaponCategory.IMPROVISED,
                              proficient=has_weapon_proficiency(sheet, WeaponTrainingCategory.IMPROVISED),
                              attackType=AttackActionType.THROWN_WEAPON if thrown else AttackActionType.STANDARD,
                              attackRange=AttackRangeType.RANGED if thrown else AttackRangeType.MELEE)
    # The virtual item exists only while deriving this attack. Never grant or persist inventory.
    sheet = replace(sheet, equipment=[*sheet.equipment, item])
    attack = effective_attack_action(sheet, attack, option)
    attack = attack_action_with_default_mechanics(replace(attack, name=name, weaponAttackOptions=None))
    return replace(sheet, attacks=[*sheet.attacks, attack]), attack


async def take(room, player, sheet, use, turn, operations):
    sheet, attack = prepare(sheet, use, use._ruling)
    return await _create_attack_action_for(room, player, sheet, attack, operations, turn_id=turn, improvised=True)
