"""Resolve the attacker's replacement before publishing any zero-HP consequences."""
from dataclasses import replace

from dnd_board.application.campaign_state import Knockout
from dnd_board.application.history import public_subject
from dnd_board.application.save_choice import SaveRequest
from dnd_board.rules.shared.effects import (
    AttackRollEffect, AttackRollType, ConditionChangeEffect, ConditionOperation, DamageEffect, HealingEffect,
)
from dnd_board.character_sheet import AttackActionType, AttackRangeType, ConditionType as C, SheetSectionType, TokenKind


def interrupt(room, key):
    if state := room.knockouts.get(key):
        room.knockouts[key] = replace(state, resting=False)


def recover(room, key, conditions):
    state = room.knockouts.pop(key, None)
    if state and state.addedUnconscious:
        return [c for c in conditions if c != C.UNCONSCIOUS]
    return list(conditions)


def resolve(room, target, effect, result):
    key = target.id
    update = next((u for u in result.sheetUpdates or [] if u.sheetId == key), None)
    hp = result.targetHp
    applied = (update.appliedEffects or []) if update else []
    previous = room.knockouts.get(key)
    if effect:
        state = next((p.state for p in effect.participants if p.sheet.id == key), None)
        if state and state.attackDamage and state.attackDamage.knockout:
            if C.UNCONSCIOUS not in result.targetConditions:
                return None
            added = previous.addedUnconscious if previous else C.UNCONSCIOUS not in target.conditions
            return Knockout(added)
    if previous:
        for entry in applied:
            change = entry.effect
            if isinstance(change, ConditionChangeEffect) and change.condition == C.UNCONSCIOUS:
                if change.operation == ConditionOperation.ADD:
                    previous = replace(previous, addedUnconscious=False)
                elif change.operation == ConditionOperation.REMOVE and C.UNCONSCIOUS not in result.targetConditions:
                    return None
        if (not effect and hp.current > target.hp.current) or any(
                isinstance(e.effect, HealingEffect) and e.amount for e in applied):
            if hp.current and previous.addedUnconscious:
                result.targetConditions = [c for c in result.targetConditions if c != C.UNCONSCIOUS]
                if update:
                    update.conditions = result.targetConditions
            elif not hp.current and previous.addedUnconscious:
                # A later drop in the same sequence now owns Unconscious.
                dying = update.dyingResult
                if dying and dying.progress:
                    update.dyingResult = replace(dying, progress=replace(dying.progress, addedUnconscious=True))
            return None
        if result.damageTaken or any(isinstance(e.effect, DamageEffect) and e.amount for e in applied):
            return replace(previous, resting=False)
    return previous


def choose_at_damage(room, pending, damage):
    """Pause after defenses and before any after-damage predicates see a drop to zero."""
    context = pending.active.context
    source, target = context.source, context.target
    state = context.targetState
    hit = state.attackDamage
    roll = pending.roll
    if (not hit or hit.knockout is not None or damage.owningAttackNodeId != hit.node
            or not source or source.id != roll.sheetId or target.id != pending.targetSheetId
            # A nested spell attack can inherit its parent weapon card's source and range.
            or hit.node.path or not isinstance(roll.pendingEffect, AttackRollEffect)
            or roll.pendingEffect.attack.attackType != AttackRollType.WEAPON
            or roll.source.section != SheetSectionType.ATTACKS or roll.attackRange != AttackRangeType.MELEE
            or roll.attackType == AttackActionType.THROWN_WEAPON
            or target.kind != TokenKind.CHARACTER or not public_subject(room, target.id)
            or hit.before.current <= 0 or state.hitPoints.current or state.hitPoints.max <= 0
            or not state.dyingResult or C.DEAD in target.conditions):
        return
    hit.knockout = yield SaveRequest(source, None, None, f"{roll.label} would reduce {target.name} to 0 HP", knockout=True)
    if not hit.knockout:
        return
    state.hitPoints = replace(state.hitPoints, current=1)
    state.dyingResult = state.deathSaves = None
    state.conditions = [c for c in state.conditions if c not in (C.DEAD, C.UNCONSCIOUS)]
    if C.UNCONSCIOUS not in target.conditionImmunities:
        state.conditions.append(C.UNCONSCIOUS)
        if C.PRONE not in target.conditionImmunities and C.PRONE not in state.conditions:
            state.conditions.append(C.PRONE)
        context.outcomes.append("knocked out at 1 HP · Short Rest started")
    else:
        context.outcomes.append("remains at 1 HP · immune to Unconscious")
