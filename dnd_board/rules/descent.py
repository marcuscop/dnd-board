"""Overlapping equal grants share one route, with an independent timer per casting."""
from dataclasses import replace

from dnd_board.character_sheet import Descent, SheetSectionType, TimedCast, TimedSource
from dnd_board.rules.equipment import worn_descent
from dnd_board.rules.shared.condition_effects import condition_blocks_all_actions, condition_definition


def grant(condition):
    definition = condition_definition(condition)
    return definition.descent if definition else None


def worn_rates(sheet, state):
    # Only sources worn at the original trigger can protect this fall.
    if state and state.remaining and not state.worn:
        return {}
    return {item.id: rule.rate for item in sheet.equipment
            if (not state or not state.remaining or item.id in state.worn)
            and (rule := worn_descent(sheet.id, sheet.equipment, item)[0])}


def rates(sheet, state, worn):
    values = set(worn.values())
    if state.condition and state.condition not in sheet.suppressedConditions:
        values.add(state.rate)
    return tuple(sorted(values))


def effective_rate(state, options):
    if len(options) == 1:
        return options[0]
    return state.chosenRate if state.chosenRate in options else None


def project(room, sheet):
    sheet.delayedImpact = room.impacts.get(sheet.id)
    state = room.descents.get(sheet.id)
    if sheet.delayedImpact:
        return
    worn = worn_rates(sheet, state)
    if not state and worn:
        state = Descent(None, min(worn.values()), 0)
    if state:
        # Caster identities are private. Worn IDs refer only to this sheet.
        sheet.descentRates = rates(sheet, state, worn)
        selected = effective_rate(state, sheet.descentRates)
        sheet.descent = replace(state, sources=(), worn=tuple(worn), rate=selected or state.rate,
                                chosenRate=selected if len(sheet.descentRates) > 1 else None)
        if state.remaining and not sheet.descentRates:
            sheet.delayedImpact = state.impact()


def remove_worn(room, actor, item_id):
    state = room.descents.get(actor)
    if not state or item_id not in state.worn:
        return
    state = replace(state, chosenRate=None, worn=tuple(i for i in state.worn if i != item_id))
    if state.condition or state.worn:
        room.descents[actor] = state
    else:
        del room.descents[actor]
        if state.remaining:
            room.impacts[actor] = state.impact()


def reconcile_worn(room, actor, equipment):
    from dnd_board.character_sheet import apply_equipment_slot_overrides

    state = room.descents.get(actor)
    if state and state.worn:
        items = apply_equipment_slot_overrides(equipment, room.equipment_slots.get(actor, {}))
        valid = {item.id for item in items if worn_descent(actor, items, item)[0]}
        for item_id in set(state.worn) - valid:
            remove_worn(room, actor, item_id)


def sync(room, actor, conditions, *, grants=(), roll=None):
    current = room.descents.get(actor)
    if current and current.condition and current.condition not in conditions:
        if current.worn and current.remaining:
            current = replace(current, condition=None, rounds=0, sources=(), chosenRate=None)
            room.descents[actor] = current
        else:
            room.descents.pop(actor)
            current = None
    for condition in conditions:
        rule = grant(condition)
        if not rule:
            continue
        if current and current.condition and current.condition != condition:
            continue
        state = current or Descent(condition, rule.rate, rule.rounds)
        if not state.condition:
            state = replace(state, condition=condition, rate=rule.rate, rounds=rule.rounds, chosenRate=None)
        if condition in grants and roll.source.section == SheetSectionType.SPELLS:
            if any(source.castId == roll.id for source in state.sources):
                return
            # Preserve the actual remaining time of older saves and manual grants.
            prior = (current.sources or (TimedSource(current.rounds),)) if current and current.condition else ()
            source = TimedSource(roll.timedRounds or rule.rounds, roll.id, roll.sheetId, roll.sourceLabel)
            # A manual roll may be assigned after a later cast. Use casting order.
            sources = tuple(sorted((*prior, source), key=lambda item: item.castId))
            state = replace(state, rounds=sources[-1].rounds, sources=sources)
        # Renewed protection resumes the same fall without granting a second initial step.
        if pending := room.impacts.pop(actor, None):
            state = replace(state, remaining=pending.remaining, liquid=pending.liquid,
                            distance=pending.distance, reduction=pending.reduction, routeId=pending.id)
        room.descents[actor] = state
        break


def tick(state):
    if not state.sources:
        return replace(state, rounds=state.rounds - 1)
    active = tuple(replace(s, rounds=s.rounds - 1) for s in state.sources if s.rounds > 1)
    return replace(state, rounds=active[-1].rounds if active else 0, sources=active)


def cast_options(room, sheet, names):
    casts = {TimedSource(r.timedRounds, r.id, r.sheetId, r.sourceLabel): []
             for r in room.pending_rolls.values() if r.timedRounds and r.sheetId == sheet.id}
    for actor, state in room.descents.items():
        for source in state.sources:
            if source.caster == sheet.id:
                casts.setdefault(source, [])
                if actor in names:
                    casts[source].append(names[actor])
    blocked = any(condition_blocks_all_actions(c) for c in sheet.conditions if c not in sheet.suppressedConditions)
    return tuple(TimedCast(s.castId, s.name, s.rounds, tuple(targets), blocked)
                 for s, targets in sorted(casts.items(), key=lambda item: item[0].castId))
