"""Inventory operations for the live party. Prices always come from the catalog."""
from collections.abc import Iterator
from dataclasses import dataclass, replace
from enum import Enum
from uuid import uuid4

from dnd_board.character_sheet import (
    AbilityScores, AbilityType, AttackAction, AttackActionType, AttackRangeType, CurrencyUnit,
    EquipmentItem, EquipmentSlot, EquipmentType, Purse, SpellId, WeaponProperty, enum_key, enum_label,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.equipment import SAMPLE_TOOLS, EquipmentDefinition, EquipmentId, equipment_definition, equipment_item
from dnd_board.rules.shared.effects import WeaponAttackModification, WeaponAttackOption, WeaponAttackOptionId


class Use(str, Enum):
    CONSUME = "consume"
    STABILIZE = "stabilize"
    KNOCK = "knock"


@dataclass(frozen=True)
class Stock:
    use: Use | None = None
    charges: int | None = None
    category: ActionCategory = ActionCategory.ITEM
    spell: SpellId | None = None


STOCK = {
    EquipmentId.DAGGER: Stock(),
    EquipmentId.ARROWS: Stock(),
    EquipmentId.BOLTS: Stock(),
    EquipmentId.ACID: Stock(),
    EquipmentId.OIL: Stock(),
    EquipmentId.LAMP: Stock(),
    EquipmentId.MAP: Stock(),
    EquipmentId.CROWBAR: Stock(),
    EquipmentId.CANDLES: Stock(),
    EquipmentId.TORCHES: Stock(),
    EquipmentId.HOODED_LANTERN: Stock(),
    EquipmentId.BULLSEYE_LANTERN: Stock(),
    EquipmentId.TINDERBOX: Stock(),
    EquipmentId.HOLY_WATER: Stock(),
    EquipmentId.ALCHEMISTS_FIRE: Stock(),
    **{key: Stock() for key in SAMPLE_TOOLS.values()},
    EquipmentId.RATIONS: Stock(Use.CONSUME),
    EquipmentId.HEALERS_KIT: Stock(Use.STABILIZE, 10),
    EquipmentId.SENTINEL_SHIELD: Stock(),
    EquipmentId.CHIME_OF_OPENING: Stock(Use.KNOCK, 10, ActionCategory.MAGIC, SpellId.KNOCK),
}
CP = {CurrencyUnit.GP: 100, CurrencyUnit.SP: 10, CurrencyUnit.CP: 1}


def balance(purse):
    return purse.gold * CP[CurrencyUnit.GP] + purse.silver * CP[CurrencyUnit.SP] + purse.copper


def change(value):
    if value < 0:
        raise ValueError("Insufficient coins")
    gold, rest = divmod(value, CP[CurrencyUnit.GP])
    silver, copper = divmod(rest, CP[CurrencyUnit.SP])
    return Purse(copper, silver, gold)


def catalog():
    return [dict(id=enum_key(key), name=f"{d.name} × {d.packSize}" if d.packSize > 1 else d.name, price=d.costLabel if d.cost.money else None, use=stock.use, charges=stock.charges)
            for key, stock in STOCK.items() if (d := equipment_definition(key))]


def price(key, count):
    money = equipment_definition(key).cost.money
    if money is None:
        raise ValueError("This item is only available as a DM grant")
    return money.quantity * CP[money.unit] * count


def acquire(sheet, key, count):
    stock = STOCK[key]
    if count != 1 and stock.use != Use.CONSUME:
        raise ValueError("Acquire individual equipment one at a time")
    return add_pieces(sheet, key, count * equipment_definition(key).packSize)


def add_pieces(sheet, key, count):
    stock = STOCK[key]
    item = equipment_item(key, quantity=count)
    item.id = "item-" + uuid4().hex
    item.inventoryManaged = True
    item.charges = stock.charges
    sheet.equipment = [*(sheet.equipment or []), item]
    return item


def take(sheet, item, count):
    if item.slot != EquipmentSlot.CARRIED:
        raise ValueError("Unequip the item first")
    if count > item.quantity:
        raise ValueError("Insufficient quantity")
    remaining = item.quantity - count
    weight = item.weight / item.quantity
    sheet.equipment = [
        original if original.id != item.id else replace(original, quantity=remaining, weight=weight * remaining)
        for original in sheet.equipment if original.id != item.id or remaining
    ]
    return replace(item, id="item-" + uuid4().hex if remaining else item.id,
                   quantity=count, weight=weight * count, equipped=False)


def weapon_options(definition: EquipmentDefinition, scores: AbilityScores) -> list[WeaponAttackOption]:
    ranged = definition.attackRange == AttackRangeType.RANGED
    thrown = WeaponProperty.THROWN in definition.properties
    abilities = [AbilityType.DEXTERITY if ranged else AbilityType.STRENGTH]
    if WeaponProperty.FINESSE in definition.properties:
        abilities = [AbilityType.STRENGTH, AbilityType.DEXTERITY]
        if scores.dexterity > scores.strength:
            abilities.reverse()

    ranges = [definition.attackRange]
    if thrown and not ranged:
        ranges.append(AttackRangeType.RANGED)
    options = []
    for attack_range in ranges:
        throwing = thrown and attack_range == AttackRangeType.RANGED
        label = "Throw" if throwing else enum_label(attack_range)
        strength = WeaponAttackOptionId.THROW_STRENGTH if throwing else WeaponAttackOptionId.STRENGTH
        dexterity = WeaponAttackOptionId.THROW_DEXTERITY if throwing else WeaponAttackOptionId.DEXTERITY
        for ability in abilities:
            options.append(WeaponAttackOption(
                strength if ability == AbilityType.STRENGTH else dexterity,
                f"{label} · {enum_label(ability)}",
                WeaponAttackModification(
                    fixedAbility=ability,
                    attackRange=attack_range,
                    attackType=AttackActionType.THROWN_WEAPON if throwing else AttackActionType.STANDARD,
                ),
            ))
    return options


def catalog_attack(
    item: EquipmentItem, definition: EquipmentDefinition, scores: AbilityScores, action: AttackAction | None = None,
) -> AttackAction:
    """Keep custom mechanics and spell abilities. Normalize ordinary physical attacks."""
    if action and (action.attackType == AttackActionType.UNARMED_STRIKE or action.mechanics is not None
                   or action.weaponAttackOptions or action.ability not in (AbilityType.STRENGTH, AbilityType.DEXTERITY)):
        return action
    options = weapon_options(definition, scores)
    if action is None:
        action = AttackAction(item.id, item.name, options[0].modification.fixedAbility,
                              definition.damageDiceCount, definition.damageDiceType, damageType=definition.damageType)
    else:
        # Keep a legal authored default, including a lower Finesse ability.
        options.sort(key=lambda option: (
            option.modification.attackRange != action.attackRange,
            option.modification.fixedAbility != action.ability,
        ))
    default = options[0].modification
    if WeaponProperty.VERSATILE in definition.properties and item.slot == EquipmentSlot.TWO_HANDS:
        from dnd_board.character_sheet import DiceType
        action = replace(action, damageDiceType={DiceType.D6: DiceType.D8, DiceType.D8: DiceType.D10}[definition.damageDiceType])
    return replace(
        action, ability=default.fixedAbility, attackRange=default.attackRange,
        attackType=default.attackType, weaponCategory=definition.weaponCategory,
        properties=list(dict.fromkeys([*definition.properties, *(action.properties or [])])),
        weaponAttackOptions=options if len(options) > 1 else None,
    )


def sheet_weapon_attacks(
    attacks: list[AttackAction], equipment: list[EquipmentItem], scores: AbilityScores,
) -> Iterator[AttackAction]:
    weapons = {item.id: item for item in equipment if item.itemType == EquipmentType.WEAPON}
    for action in attacks:
        item = weapons.pop(action.id, None)
        definition = equipment_definition(item.definitionId) if item and item.definitionId else None
        if definition and definition.weaponTraining is not None:
            action = catalog_attack(item, definition, scores, action)
        yield action
    for item in weapons.values():
        if item.inventoryManaged or item.conjuredBy or item.magicWeapon:
            definition = equipment_definition(item.definitionId) if item.definitionId else None
            if definition and definition.weaponTraining:
                yield catalog_attack(item, definition, scores)
