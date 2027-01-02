"""Ordinary ammunition for party weapons, SRD 5.2.1 pp. 89, 91, 96, 255."""
from dnd_board.character_sheet import (
    AttackRangeType, EquipmentSlot, TokenKind, WeaponProperty, attack_equipment_item,
    effective_attack_action, enum_key, enum_value,
)
from dnd_board.rules.equipment import EquipmentId, equipment_definition
from dnd_board.rules.inventory import add_pieces, take
from dnd_board.rules.shared.resources import ResourceId


def supply(sheet, attack):
    if sheet.kind != TokenKind.CHARACTER:
        return None
    item = attack_equipment_item(sheet, attack)
    definition = equipment_definition(item.definitionId) if item and item.definitionId else None
    if not definition or not definition.ammunition:
        return None
    return definition


def tracker_costs(attack):
    # Explicit campaign ammunition costs retain their own resource trackers.
    return tuple(c for c in attack.resourceCosts if c.resource in (ResourceId.ARROWS, ResourceId.BOLTS))


def stacks(sheet, key):
    return [item for item in sheet.equipment if item.definitionId == key
            and item.slot == EquipmentSlot.CARRIED and item.quantity > 0]


def label(sheet, attack):
    definition = supply(sheet, attack)
    if definition and not tracker_costs(attack):
        key = definition.ammunition
        return f"{key.value} · {sum(i.quantity for i in stacks(sheet, key))}"


def prepare(sheet, attack, option=None, *, improvised=False):
    from dnd_board.application.action_service import ActionServiceError
    from dnd_board.application.unarmed import free_hands

    definition = supply(sheet, attack)
    if not definition or effective_attack_action(sheet, attack, option).attackRange != AttackRangeType.RANGED:
        return None
    # The DM confirms the actual grip for a virtual item, whose slot is synthetic.
    if not improvised:
        hands = free_hands(sheet)
        if hands < 0:
            raise ActionServiceError(409, "Free the hands needed to wield this weapon")
        if not hands and WeaponProperty.TWO_HANDED not in definition.properties and not any(
            f.mechanics and definition.equipmentId in f.mechanics.loadsWithoutFreeHand for f in sheet.features
        ):
            raise ActionServiceError(409, "Free a hand to load this weapon")
    if tracker_costs(attack):
        return None
    key = definition.ammunition
    available = stacks(sheet, key)
    if not available:
        raise ActionServiceError(409, f"No {key.value} available. Carry matching ammunition before firing.")
    item = available[0]
    if sum(i.id == item.id for i in sheet.equipment) != 1:
        raise ActionServiceError(409, "Ammunition stacks need distinct equipment IDs")
    return item


def spend(room, sheet, inventory, item):
    take(inventory, item, 1)
    if item.quantity == 1:
        room.equipment_slots.get(sheet.id, {}).pop(item.id, None)
    if room.encounter:
        if inventory.ammunitionFight != room.encounter.encounterId:
            inventory.ammunitionFight = room.encounter.encounterId
            inventory.ammunitionSpent = {}
        key = enum_key(item.definitionId)
        inventory.ammunitionSpent[key] = inventory.ammunitionSpent.get(key, 0) + 1


def recover(owner, command):
    used = owner.ammunitionSpent
    if not used or not command.revision or owner.ammunitionFight != command.revision or not command.minute:
        raise ValueError("Confirm one minute spent searching after this fight")
    amounts = command.recovered
    if (not amounts or set(amounts) != set(used) or sum(amounts.values()) > sum(used.values()) // 2
            or any(n < 0 or n > used[k] for k, n in amounts.items())):
        raise ValueError("Recover at most half the shots, rounded down, from the types fired")
    summary = []
    for key, n in amounts.items():
        kind = enum_value(EquipmentId, key)
        if kind not in (EquipmentId.ARROWS, EquipmentId.BOLTS):
            raise ValueError("Unknown ammunition")
        if n:
            add_pieces(owner, kind, n)
        summary.append(f"{n} {kind.value}")
    owner.ammunitionSpent = {}
    owner.ammunitionFight = None
    return "Recovered after 1 minute · " + ", ".join(summary)
