"""Declared distances for weapon attacks, SRD 5.2.1 pp. 15–16, 90–91."""
from time import time_ns

from dnd_board.application.action_service import ActionServiceError
from dnd_board.character_sheet import (
    AttackActionType, AttackRangeType, DiceType, RollPayload, RollResolutionMode,
    RollSource, SheetSectionType, WeaponCategory, attack_equipment_item, effective_attack_action, enum_key, melee_reach,
)
from dnd_board.rules.equipment import equipment_definition


def reach(sheet, attack, option=None):
    if option and option.startswith("bond-"):
        from dnd_board.application.weapon_bonds import select_attack
        return melee_reach(select_attack(sheet, attack, option))
    return melee_reach(effective_attack_action(sheet, attack, option))


def check_reach(limit, feet, close):
    if feet is not None:
        if not 0 <= feet <= limit:
            raise ActionServiceError(409, f"Choose a target within {limit} feet for this attack")
        if close is not None and close != (feet <= 5):
            raise ActionServiceError(409, "Check the target distance")
        return feet <= 5
    if close is False and limit == 5:
        raise ActionServiceError(409, "This attack requires a target within 5 feet")
    return close


def limits(sheet, attack, option=None):
    if attack.weaponCategory == WeaponCategory.IMPROVISED:
        return (20, 60) if attack.attackRange == AttackRangeType.RANGED else None
    item = attack_equipment_item(sheet, attack)
    definition = equipment_definition(item.definitionId) if item and item.definitionId else None
    if not definition or not definition.normalRangeFeet or not definition.longRangeFeet:
        return None
    if option and option.startswith("bond-"):
        from dnd_board.application.weapon_bonds import select_attack
        attack = select_attack(sheet, attack, option)
        option = None
    effective = effective_attack_action(sheet, attack, option)
    if effective.attackRange != AttackRangeType.RANGED and effective.attackType != AttackActionType.THROWN_WEAPON:
        return None
    return definition.normalRangeFeet, definition.longRangeFeet


def check(bounds, feet, target, close=None):
    if not bounds:
        if feet is not None:
            raise ActionServiceError(409, "Weapon mode or submersion changed. Check the attack")
        return False
    normal, maximum = bounds
    if not target or feet is None or feet < 0:
        raise ActionServiceError(409, "Choose a target and confirm weapon distance")
    if feet > maximum:
        raise ActionServiceError(409, f"Beyond maximum range of {maximum} ft")
    if close is not None and close != (feet <= 5):
        raise ActionServiceError(409, "Check the target distance")
    return feet > normal


def selected(room, sheet, player, attack, option):
    selection = room.selection
    feet = selection.distanceFeet if selection else None
    if feet is not None and (limit := reach(sheet, attack, option)):
        check_reach(limit, feet, selection.close)
        return None, False
    if check(limits(sheet, attack, option), feet, selection and selection.remaining):
        if sheet.underwater:
            return miss(sheet, player, effective_attack_action(sheet, attack, option), feet), False
        return None, True
    return None, False


def miss(sheet, player, attack, feet):
    # Pay the attack normally, without creating attack or damage dice for a
    # predetermined outcome. Never put this result in the draggable roll queue.
    now = time_ns()
    return RollPayload(
        id=f"roll-{now}", sheetId=sheet.id, tokenId=sheet.tokenId, roller=player.player_key,
        source=RollSource(SheetSectionType.ATTACKS, attack.id, enum_key(RollResolutionMode.ATTACK_VS_ARMOR_CLASS)),
        sourceLabel=attack.name, resolution=RollResolutionMode.ATTACK_VS_ARMOR_CLASS,
        label=f"Underwater · automatic miss at {feet} ft", iconUrl=None, dice=[], diceType=DiceType.D20,
        die="", modifier=0, modifierBreakdown=[], total=0, createdAt=now, attackHit=False,
        automaticMiss=True, attackRange=AttackRangeType.RANGED, withinFiveFeet=False,
        attackAbility=attack.ability, attackType=attack.attackType, attackKind=attack.attackKind,
        pendingEffect=attack.mechanics.activatedEffects[0] if attack.mechanics and attack.mechanics.activatedEffects else None,
    )
