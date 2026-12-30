"""Ambient temperature exposure. SRD 5.2.1 pp. 92, 96–97, 195."""
from dataclasses import dataclass
from uuid import uuid4

from dnd_board.character_sheet import (
    ArmorCategory, ConditionType, CreatureSize, D20DisadvantageSource, DamageType,
    TemperatureExposure, TokenKind, effective_damage_resistances, enum_key, worn_armor,
)
from dnd_board.rules.equipment import EquipmentId

COLD = 0
HEAT = 100
HOUR = 60
COLD_DC = 10
FIRST_HEAT_DC = 5


@dataclass(frozen=True)
class ColdProtection:
    label: str
    automatic: bool
    sizes: tuple[CreatureSize, ...] = ()


# Use is confirmed by the DM. Carried gear can be shared and gives no passive benefit.
PROTECTION = {
    enum_key(EquipmentId.BEDROLL): ColdProtection(
        "Inside a Bedroll (one Small or Medium creature)", True, (CreatureSize.SMALL, CreatureSize.MEDIUM)),
    enum_key(EquipmentId.BLANKET): ColdProtection("Wrapped in a Blanket", False),
}


@dataclass(frozen=True)
class Interval:
    state: TemperatureExposure
    label: str
    outcome: str | None = None
    dc: int | None = None
    advantage: bool = False
    disadvantage: D20DisadvantageSource | None = None


def options(sheet):
    armor = worn_armor(sheet.equipment)
    return {
        "coldGear": {key: rule.label for key, rule in PROTECTION.items()
                     if not rule.sizes or not sheet.creatureSize or sheet.creatureSize in rule.sizes},
        "unknownArmor": bool(armor and armor.armorCategory is None),
        "heatPenalty": bool(armor and armor.armorCategory in (ArmorCategory.MEDIUM, ArmorCategory.HEAVY)),
    }


def plan(sheet, request) -> Interval:
    current = sheet.temperature or TemperatureExposure()
    if sheet.kind != TokenKind.CHARACTER or request.revision != current.revision:
        raise ValueError("Check the character and current temperature interval")
    empty = TemperatureExposure(uuid4().hex)
    temp = request.fahrenheit
    if request.minutes == 0:
        if not current.minutes or any(v is not None for v in (temp, request.water, request.protection, request.armor)):
            raise ValueError("No matching exposure to end")
        return Interval(empty, f"Temperature exposure · {current.minutes} min", "exposure ended")
    if ConditionType.DEAD in sheet.conditions or temp is None or COLD < temp < HEAT:
        raise ValueError("Confirm extreme temperature exposure for a living character")
    heat = temp >= HEAT
    if current.fahrenheit is not None and (current.fahrenheit >= HEAT) != heat:
        raise ValueError("End the previous exposure first")
    limit = HOUR if heat and request.water else HOUR - current.minutes % HOUR
    if not 1 <= request.minutes <= limit:
        raise ValueError("Stop at the next hour")
    label = f"Extreme {'heat' if heat else 'cold'} · {temp:g}°F"
    gear = options(sheet)
    if heat:
        if request.water is None or request.protection is not None:
            raise ValueError("Confirm access to drinkable water")
        if request.water:
            if request.armor is not None:
                raise ValueError("No armor ruling needed with water")
            return Interval(empty, f"{label} · {request.minutes} min with drinkable water", "no save · heat count reset")
        if gear["unknownArmor"] != (request.armor is not None):
            raise ValueError("Confirm armor weight only for unclassified worn armor")
    elif request.water is not None or request.armor is not None or (
        request.protection is not None and request.protection not in gear["coldGear"]
    ):
        raise ValueError("Check cold protection and size")

    total = current.minutes + request.minutes
    state = TemperatureExposure(empty.revision, total, temp)
    label += f" · {total} min"
    if total % HOUR:
        return Interval(state, label, "no save due")
    dc = FIRST_HEAT_DC + total // HOUR - 1 if heat else COLD_DC
    damage = DamageType.FIRE if heat else DamageType.COLD
    if damage in sheet.damageImmunities or damage in effective_damage_resistances(sheet):
        return Interval(state, label, f"{damage.name.title()} immunity or resistance · automatic success")
    protection = PROTECTION.get(request.protection)
    if protection and protection.automatic:
        return Interval(state, label, f"{protection.label} · automatic success")
    if protection:
        return Interval(state, f"{label} · {protection.label} · Advantage", dc=dc, advantage=True)
    if heat and (request.armor or gear["heatPenalty"]):
        return Interval(state, f"{label} · Armor Disadvantage", dc=dc,
                        disadvantage=D20DisadvantageSource.HEAT_ARMOR)
    return Interval(state, label, dc=dc)
