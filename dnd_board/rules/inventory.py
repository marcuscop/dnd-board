"""Inventory operations for the live party. Prices always come from the catalog."""
from dataclasses import dataclass, replace
from enum import Enum
from uuid import uuid4

from dnd_board.character_sheet import (
    AbilityType, AttackAction, CurrencyUnit, EquipmentSlot, EquipmentType,
    Purse, WeaponProperty, enum_key,
)
from dnd_board.rules.equipment import EquipmentId, equipment_definition, equipment_item


class Use(str, Enum):
    CONSUME = "consume"
    STABILIZE = "stabilize"


@dataclass(frozen=True)
class Stock:
    use: Use | None = None
    charges: int | None = None


STOCK = {
    EquipmentId.DAGGER: Stock(),
    EquipmentId.RATIONS: Stock(Use.CONSUME),
    EquipmentId.HEALERS_KIT: Stock(Use.STABILIZE, 10),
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
    return [dict(id=enum_key(key), name=d.name, price=d.costLabel, use=stock.use, charges=stock.charges)
            for key, stock in STOCK.items() if (d := equipment_definition(key))]


def price(key, count):
    money = equipment_definition(key).cost.money
    return money.quantity * CP[money.unit] * count


def acquire(sheet, key, count):
    stock = STOCK[key]
    if count != 1 and stock.use != Use.CONSUME:
        raise ValueError("Acquire individual equipment one at a time")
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


def inventory_attacks(equipment, scores):
    for item in equipment:
        if not item.inventoryManaged or item.itemType != EquipmentType.WEAPON:
            continue
        definition = equipment_definition(item.definitionId)
        dex = WeaponProperty.FINESSE in definition.properties and scores.dexterity > scores.strength
        yield AttackAction(item.id, item.name, AbilityType.DEXTERITY if dex else AbilityType.STRENGTH,
                           definition.damageDiceCount, definition.damageDiceType, damageType=definition.damageType,
                           properties=list(definition.properties), attackRange=definition.attackRange,
                           weaponCategory=definition.weaponCategory)
