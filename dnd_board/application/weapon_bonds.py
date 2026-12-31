"""Weapon bonds. A touch does not transfer an item or change its attunement."""
from dataclasses import dataclass, replace
from enum import StrEnum
from uuid import uuid4

from dnd_board.application.action_service import ActionServiceError, assert_activation_allowed
from dnd_board.application.character_state_service import end_unequipped_effects
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.unarmed import free_hands
from dnd_board.character_sheet import (
    AbilityType, AttackAction, AttackActionType, CharacterSheet, EquipmentSlot,
    EquipmentType, WeaponProperty, attack_equipment_item, enum_key, enum_label,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.equipment import equipment_item
from dnd_board.rules.shared.effects import WeaponAbilityReference, WeaponAttackModification, WeaponDamageTypeReference
from dnd_board.rules.shared.weapon_effects import apply_weapon_attack_modification


class BondAction(StrEnum):
    CONJURE = "conjure"
    TOUCH = "touch"
    SEPARATED = "separated"


def grant(sheet):
    return next((f for f in sheet.features if f.mechanics and f.mechanics.weaponBond), None)


def control(sheet):
    feature = grant(sheet)
    if not feature:
        return None
    rule = feature.mechanics.weaponBond
    current = feature.mechanics.proficientWeaponId
    item = next((i for i in sheet.equipment if i.id == current), None)
    return dict(name=feature.name, description=feature.description, current=current,
                weapon=item.name if item else current, distance=rule.distanceFeet,
                minutes=rule.separationMinutes, activation=enum_key(feature.activation),
                forms=[dict(key=enum_key(form), name=enum_label(form)) for form in rule.forms])


def end_bond(room, config, actor):
    previous = config.pactWeaponId
    config.pactWeaponId = None
    if not previous:
        return
    if any(i.id == previous and i.conjuredBy == actor for i in config.equipment or []):
        config.equipment = [i for i in config.equipment if i.id != previous]
        room.equipment_slots.get(actor, {}).pop(previous, None)
        end_unequipped_effects(room, actor, previous)


def conjure(sheet, rule, key):
    form = next((form for form in rule.forms if enum_key(form) == key), None)
    if not form:
        raise ActionServiceError(409, "Choose a listed melee weapon")
    item = equipment_item(form)
    item.id = "weapon-" + uuid4().hex
    item.conjuredBy = sheet.id
    # Replacing a conjuration frees its hand before the new item appears.
    held = [i for i in sheet.equipment if i.conjuredBy != sheet.id]
    available = free_hands(replace(sheet, equipment=held))
    if available < 1:
        raise ActionServiceError(409, "Free a hand before conjuring")
    from dnd_board.rules.equipment import equipment_definition
    if WeaponProperty.TWO_HANDED in equipment_definition(form).properties and available == 2:
        item.slot = EquipmentSlot.TWO_HANDS
    elif any(i.slot == EquipmentSlot.MAIN_HAND for i in held):
        item.slot = EquipmentSlot.OFF_HAND
    else:
        item.slot = EquipmentSlot.MAIN_HAND
    return item


async def change(room, player, sheet, members, action, key, holder, confirmed, turn, operations):
    feature = grant(sheet)
    if not feature or sheet.id not in members:
        raise ActionServiceError(409, "No weapon bond feature")
    config = members[sheet.id].sheet
    rule = feature.mechanics.weaponBond
    old = config.pactWeaponId
    if action == BondAction.SEPARATED:
        if player.player_key != "dm":
            raise ActionServiceError(403, "Only the DM can confirm separation")
        if not old or key != old or not confirmed:
            raise ActionServiceError(409, "Confirm uninterrupted separation for the current bond")
        summary = f"Bond ended · over {rule.distanceFeet} feet for {rule.separationMinutes} minute{'' if rule.separationMinutes == 1 else 's'}"
    else:
        if action == BondAction.CONJURE:
            item = conjure(sheet, rule, key)
            summary = f"Conjured {item.name}"
        else:
            matches = [(owner, item) for owner, member in members.items() if member.sheet
                       for item in member.sheet.equipment or [] if item.id == key]
            if not confirmed or len(matches) != 1 or matches[0][0] != holder:
                raise ActionServiceError(409, "Confirm touch of a unique weapon instance")
            item = matches[0][1]
            if (not item.magicWeapon or item.itemType != EquipmentType.WEAPON or item.quantity != 1
                    or item.attunedTo not in (None, sheet.id)
                    or any(owner != sheet.id and member.sheet and member.sheet.pactWeaponId == key
                           for owner, member in members.items())):
                raise ActionServiceError(409, "Weapon is ineligible, attuned or already bonded")
            summary = f"Bonded to {item.name}"
        authorization = await assert_activation_allowed(
            room, sheet, player, feature.activation, feature.name, summary, operations, ActionCategory.FEATURE, turn,
        )
        commit_action_authorization(room, sheet.id, authorization)
    end_bond(room, config, sheet.id)
    if action != BondAction.SEPARATED:
        if action == BondAction.CONJURE:
            config.equipment = [*(config.equipment or []), item]
        config.pactWeaponId = item.id
    record_event(room, player, sheet.id, "weaponBond", f"{sheet.name} · {feature.name} · {summary}")
    await operations.broadcast_sheets(room)
    await operations.broadcast_room(room)
    return {"outcome": summary}


@dataclass(frozen=True)
class BondAttack:
    key: str
    label: str
    modification: WeaponAttackModification


def attack_choices(sheet: CharacterSheet, attack: AttackAction):
    feature = grant(sheet)
    if not feature or feature.mechanics.proficientWeaponId != attack.id or not attack_equipment_item(sheet, attack):
        return
    rule = feature.mechanics.weaponBond
    seen = set()
    for option in attack.weaponAttackOptions or [None]:
        base = option.modification if option else WeaponAttackModification()
        if base.ability == WeaponAbilityReference.SOURCE_SPELLCASTING:
            continue
        ability = base.fixedAbility or attack.ability
        abilities = (ability,)
        if ability in (AbilityType.STRENGTH, AbilityType.DEXTERITY):
            abilities += (rule.alternateAbility,)
        for selected in abilities:
            for damage in (attack.damageType, *rule.alternateDamage):
                throwing = (base.attackType or attack.attackType) == AttackActionType.THROWN_WEAPON
                key = "-".join(["bond", "throw" if throwing else "attack", enum_key(selected), enum_key(damage)])
                if base.damageDice and base.fixedAbility:
                    key += f"-die{base.damageDice.thresholds[0].dice.diceType.value}"
                if key in seen:
                    continue
                seen.add(key)
                label = ("Throw · " if throwing else "") + f"{enum_label(selected)} · {enum_label(damage)}"
                if base.damageDice and base.fixedAbility:
                    label += f" · Martial Arts 1d{base.damageDice.thresholds[0].dice.diceType.value}"
                yield BondAttack(key, label, replace(base, fixedAbility=selected,
                                 damageType=WeaponDamageTypeReference.FIXED, fixedDamageType=damage))


def select_attack(sheet, attack, key):
    choice = next((c for c in attack_choices(sheet, attack) if c.key == key), None)
    if not choice:
        raise ActionServiceError(409, "Choose an available bonded weapon option")
    return apply_weapon_attack_modification(sheet, attack, choice.modification)
