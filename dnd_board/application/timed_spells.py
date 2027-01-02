"""Advance and dismiss ordinary timed grants alongside special descent routes."""
from dataclasses import replace

from dnd_board.application import falling
from dnd_board.application.action_service import ActionServiceError
from dnd_board.application.character_state_service import update_condition_state
from dnd_board.application.history import record_event
from dnd_board.rules.timed_spells import remaining


def update_timed_conditions(room, persistence, *, rounds=0, dismissed=None):
    for actor, conditions in list(room.timed_conditions.items()):
        for condition, sources in conditions.items():
            active = remaining(sources, rounds, dismissed)
            if active:
                room.timed_conditions[actor][condition] = active
            else:
                target = persistence.rebuild_sheet(room, actor)
                if not target:
                    raise ActionServiceError(409, "Check the remaining recipients")
                update_condition_state(room, target, condition, False, persistence)


def elapse(room, rounds, persistence):
    if not rounds:
        return
    update_timed_conditions(room, persistence, rounds=rounds)
    for key, roll in list(room.pending_rolls.items()):
        if roll.timedRounds:
            if rounds >= roll.timedRounds:
                del room.pending_rolls[key]
            else:
                room.pending_rolls[key] = replace(roll, timedRounds=roll.timedRounds - rounds)
    falling.elapse(room, rounds, persistence)


async def dismiss(room, player, caster, cast_id, operations):
    cast = next((c for c in caster.timedCasts if c.castId == cast_id), None)
    if not cast:
        raise ActionServiceError(409, "Check the current casting")
    if cast.blocked:
        raise ActionServiceError(409, "Cannot dismiss a spell while Incapacitated")
    for key, roll in list(room.pending_rolls.items()):
        if roll.id == cast_id and roll.sheetId == caster.id and roll.timedRounds:
            del room.pending_rolls[key]
    update_timed_conditions(room, operations.state_persistence, dismissed=(caster.id, cast_id))
    falling.dismiss(room, player, caster, cast_id, operations)
    record_event(room, player, caster.id, "spell", f"{caster.name} · Dismissed {cast.name}")
    await operations.broadcast_sheets(room)
