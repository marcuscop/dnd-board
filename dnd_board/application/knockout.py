"""Resolve the attacker's replacement before publishing any zero-HP consequences."""
from dataclasses import replace

from dnd_board.rules.dying import Knockout
from dnd_board.application.history import public_subject
from dnd_board.application.save_choice import SaveRequest
from dnd_board.rules.shared.effects import AttackRollEffect, AttackRollType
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
    # An ordered effect may include several hits, healing and independent damage.
    # Its working state already processed those in order. Plain cards have no such state.
    if effect:
        for participant in effect.participants:
            if participant.sheet.id == target.id:
                return participant.state.knockout
    previous = room.knockouts.get(target.id)
    if previous and result.targetHp.current > target.hp.current:
        if previous.addedUnconscious:
            result.targetConditions = [c for c in result.targetConditions if c != C.UNCONSCIOUS]
        return None
    if previous and result.damageTaken:
        return replace(previous, resting=False)
    return previous


def _melee_hit(pending, node):
    # Use the executing attack. The card may hold multiple attacks of different kinds.
    frame = next((f for f in reversed(pending.active.execution.stack) if f.effectNodeId == node), None)
    if not frame or not isinstance(frame.effect, AttackRollEffect):
        return False
    attack = frame.effect.attack
    if attack.attackType == AttackRollType.SPELL:
        return attack.attackRange == AttackRangeType.MELEE
    roll = pending.roll
    return (not node.path and roll.source.section == SheetSectionType.ATTACKS
            and roll.attackRange == AttackRangeType.MELEE and roll.attackType != AttackActionType.THROWN_WEAPON)


def choose_at_damage(room, pending, damage):
    """Pause after defenses and before any after-damage predicates see a drop to zero."""
    context = pending.active.context
    source, target = context.source, context.target
    state = context.targetState
    hit = state.attackDamage
    roll = pending.roll
    if (not hit or hit.knockout is not None or damage.owningAttackNodeId != hit.node
            or not source or source.id != roll.sheetId or target.id != pending.targetSheetId
            or not _melee_hit(pending, hit.node)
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
        added = state.knockout.addedUnconscious if state.knockout else hit.saves.addedUnconscious
        state.knockout = Knockout(added)
        state.interruptedConcentration = True
        state.conditions.append(C.UNCONSCIOUS)
        if C.PRONE not in target.conditionImmunities and C.PRONE not in state.conditions:
            state.conditions.append(C.PRONE)
        context.outcomes.append("knocked out at 1 HP · Short Rest started")
    else:
        context.outcomes.append("remains at 1 HP · immune to Unconscious")
