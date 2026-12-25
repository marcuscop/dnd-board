"""Select one physical die from an unresolved roll for Heroic Inspiration."""

from dataclasses import dataclass, replace
import random
from typing import TypeVar

from dnd_board.character_sheet import DieReplacement, RollDamageComponent, RollPayload, RollResolutionMode, reapply_damage_minimum
from dnd_board.rules.shared.character_effects import attack_scores_critical, resolved_amount_effect_node, resolved_d20
from dnd_board.rules.shared.resources import ResourceId


@dataclass(frozen=True)
class _Die:
    component: int | None
    position: int
    sides: int
    value: int
    label: str
    modifier: int | None = None


_Group = TypeVar("_Group", RollPayload, RollDamageComponent)


def _group_dice(group: _Group, component: int | None, label: str) -> list[_Die]:
    dice = [
        _Die(component, i, group.diceType.value, value, f"{label} #{i + 1}")
        for i, value in enumerate(group.dice)
    ]
    for j, modifier in enumerate(group.modifierBreakdown):
        if modifier.diceType is None:
            continue
        for i, value in enumerate(modifier.dice or []):
            dice.append(_Die(component, i, modifier.diceType.value, value, f"{modifier.source} #{i + 1}", j))
    return dice


def _dice(roll: RollPayload) -> list[_Die]:
    attack = roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS
    dice = []
    # Standalone multi-component damage mirrors its first dice and aggregates all modifiers.
    if attack or not roll.damageComponents:
        dice.extend(_group_dice(roll, None, "Attack" if attack else roll.label))
    for j, part in enumerate(roll.damageComponents or []):
        damage = part.damageType.name.title() if part.damageType else "Untyped"
        dice.extend(_group_dice(part, j, f"{damage} damage {j + 1}"))
    return dice


def _replace_die(group: _Group, die: _Die, value: int) -> _Group:
    delta = value - die.value
    if die.modifier is None:
        dice = list(group.dice)
        dice[die.position] = value
        for index, part in enumerate(group.modifierBreakdown):
            if part.minimumDieResult is None:
                continue
            floor = part.minimumDieResult
            adjustment = max(0, floor - value) - max(0, floor - die.value)
            parts = list(group.modifierBreakdown)
            parts[index] = replace(part, value=part.value + adjustment)
            return replace(group, dice=dice, total=group.total + delta + adjustment,
                           modifier=group.modifier + adjustment, modifierBreakdown=parts)
        return replace(group, dice=dice, total=group.total + delta)

    entries = list(group.modifierBreakdown)
    entry = entries[die.modifier]
    dice = list(entry.dice or [])
    dice[die.position] = value
    if entry.subtract:
        delta = -delta
    entries[die.modifier] = replace(entry, dice=dice, value=entry.value + delta)
    return replace(group, modifierBreakdown=entries, modifier=group.modifier + delta, total=group.total + delta)


def options(roll: RollPayload) -> list[dict]:
    return [dict(sides=die.sides, value=die.value, label=die.label) for die in _dice(roll)]


def reroll(roll: RollPayload, index: int) -> RollPayload:
    choices = _dice(roll)
    if type(index) is not int or not 0 <= index < len(choices):
        raise ValueError("Invalid die index")
    die = choices[index]
    value = random.randint(1, die.sides)
    record = DieReplacement(die.value, value, ResourceId.HEROIC_INSPIRATION)
    updated = replace(roll, dieReplacements=[*(roll.dieReplacements or []), record])
    attack = roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS
    affected_nodes = None
    if die.component is None:
        updated = reapply_damage_minimum(_replace_die(updated, die, value))
        if attack or roll.d20TestType is not None or roll.die in ("2d20kh1", "2d20kl1"):
            if die.modifier is not None:
                return updated
            natural = resolved_d20(updated)
            updated.total = natural + roll.modifier
            if attack:
                # Resolution prepares extra damage dice once the attack is final.
                updated.criticalHit = attack_scores_critical(updated)
            return updated
        delta = updated.total - roll.total
        if roll.pendingEffect is not None and not (roll.effectInputs and roll.effectInputs.amounts):
            updated.pendingEffect = resolved_amount_effect_node(roll.pendingEffect, updated.total)
    else:
        components = list(roll.damageComponents or [])
        part = components[die.component]
        affected_nodes = part.effectNodeIds
        changed = reapply_damage_minimum(_replace_die(part, die, value))
        delta = changed.total - part.total
        components[die.component] = changed
        updated.damageComponents = components
        if not attack:
            updated.total += delta
            if die.component == 0:
                updated.dice = changed.dice
            if die.modifier is not None or changed.modifier != part.modifier:
                updated.modifier += changed.modifier - part.modifier
                updated.modifierBreakdown = [entry for group in components for entry in group.modifierBreakdown]

    if roll.effectInputs is not None:
        # Single-component spells may share one rolled amount across several nodes.
        updated.effectInputs = replace(roll.effectInputs, amounts=[
            replace(entry, amount=entry.amount + delta)
            if affected_nodes is None or entry.effectNodeId in affected_nodes else entry
            for entry in roll.effectInputs.amounts
        ])
    return updated
