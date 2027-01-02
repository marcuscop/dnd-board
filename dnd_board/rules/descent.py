"""Overlapping equal grants share one route, with an independent timer per casting."""
from dataclasses import replace

from dnd_board.character_sheet import Descent, SheetSectionType, TimedCast, TimedSource
from dnd_board.rules.shared.condition_effects import condition_blocks_all_actions, condition_definition


def grant(condition):
    definition = condition_definition(condition)
    return definition.descent if definition else None


def sync(room, actor, conditions, *, grants=(), roll=None):
    current = room.descents.get(actor)
    if current and current.condition not in conditions:
        room.descents.pop(actor)
        current = None
    for condition in conditions:
        rule = grant(condition)
        if not rule:
            continue
        if current and current.condition != condition:
            continue
        state = current or Descent(condition, rule.rate, rule.rounds)
        if condition in grants and roll.source.section == SheetSectionType.SPELLS:
            if any(source.castId == roll.id for source in state.sources):
                return
            # Preserve the actual remaining time of older saves and manual grants.
            prior = (current.sources or (TimedSource(current.rounds),)) if current else ()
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
