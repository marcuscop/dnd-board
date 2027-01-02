"""Equal timed spell benefits share one condition while retaining each casting."""
from dataclasses import replace

from dnd_board.character_sheet import ConditionType, SheetSectionType, TimedCast, TimedSource
from dnd_board.rules import descent
from dnd_board.rules.shared.condition_effects import condition_blocks_all_actions


# Ordinary time spans without a separate end condition or Concentration.
DURATIONS = {ConditionType.JUMP: 10}


def duration(condition):
    protection = descent.grant(condition)
    return protection.rounds if protection else DURATIONS.get(condition)


def sync(room, actor, conditions, *, grants=(), roll=None):
    descent.sync(room, actor, conditions, grants=grants, roll=roll)
    existing = room.timed_conditions.get(actor, {})
    current = {}
    for condition in conditions:
        if condition not in DURATIONS:
            continue
        sources = existing.get(condition, ())
        rounds = DURATIONS[condition]
        if condition in grants and roll.source.section == SheetSectionType.SPELLS:
            if not any(s.castId == roll.id for s in sources):
                source = TimedSource(roll.timedRounds or rounds, roll.id, roll.sheetId, roll.sourceLabel)
                sources = tuple(sorted((*sources, source), key=lambda s: s.castId))
        # Old saves and manual conditions have no known caster or starting time.
        current[condition] = sources or (TimedSource(rounds),)
    if current:
        room.timed_conditions[actor] = current
    else:
        room.timed_conditions.pop(actor, None)


def remaining(sources, rounds, dismissed):
    return tuple(replace(s, rounds=s.rounds - rounds) for s in sources
                 if s.rounds > rounds and (s.caster, s.castId) != dismissed)


def recipients(room):
    for actor, state in room.descents.items():
        yield actor, state.sources
    for actor, conditions in room.timed_conditions.items():
        for sources in conditions.values():
            yield actor, sources


def cast_options(room, sheet, names):
    casts = {TimedSource(r.timedRounds, r.id, r.sheetId, r.sourceLabel): []
             for r in room.pending_rolls.values() if r.timedRounds and r.sheetId == sheet.id}
    for actor, sources in recipients(room):
        for source in sources:
            if source.caster == sheet.id:
                casts.setdefault(source, [])
                if actor in names:
                    casts[source].append(names[actor])
    blocked = any(condition_blocks_all_actions(c) for c in sheet.conditions if c not in sheet.suppressedConditions)
    return tuple(TimedCast(s.castId, s.name, s.rounds, tuple(targets), blocked)
                 for s, targets in sorted(casts.items(), key=lambda item: item[0].castId))
