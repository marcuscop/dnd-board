"""One effective rate per falling creature, independent of the other recipients."""
from dataclasses import replace

from dnd_board.character_sheet import Descent
from dnd_board.rules.shared.condition_effects import condition_definition


def grant(condition):
    definition = condition_definition(condition)
    return definition.descent if definition else None


def sync(room, actor, conditions, *, reapplied=None):
    current = room.descents.get(actor)
    if current and current.condition not in conditions:
        room.descents.pop(actor)
        current = None
    for condition in conditions:
        rule = grant(condition)
        if not rule:
            continue
        if not current:
            room.descents[actor] = Descent(condition, rule.rate, rule.rounds)
        elif condition == reapplied == current.condition:
            # A new identical grant extends coverage without granting another step.
            room.descents[actor] = replace(current, rounds=max(rule.rounds, current.rounds))
        break
