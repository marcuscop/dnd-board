"""Breath holding and suffocation. SRD 5.2.1 pp. 13, 181, 189."""
from dataclasses import replace
from enum import StrEnum
from uuid import uuid4

from dnd_board.application.action_service import ActionServiceError
from dnd_board.application.character_state_service import update_exhaustion_state
from dnd_board.application.history import record_event
from dnd_board.application.room_state import Player
from dnd_board.character_sheet import BreathState, ConditionType, ability_modifier, condition_immunity_blocks


class Action(StrEnum):
    HOLD = "hold"
    CHOKE = "choke"
    RESUME = "resume"
    ELAPSE = "elapse"


def capacity(sheet):
    return max(5, 10 * (1 + ability_modifier(sheet.abilityScores.constitution)))


def participant(room, actor):
    return bool(room.encounter and any(p.participantId == actor for p in room.encounter.participants))


def change(room, player, sheet, action, revision, rounds, persistence):
    state = room.breathing.get(sheet.id)
    if (state.revision if state else None) != revision:
        raise ActionServiceError(409, "Breathing changed. Refresh the sheet")
    if action != Action.RESUME and ConditionType.DEAD in sheet.conditions:
        raise ActionServiceError(409, "Cannot begin or advance suffocation after death")
    if action == Action.ELAPSE:
        if not state or participant(room, sheet.id) or not 1 <= rounds <= 1000:
            raise ActionServiceError(409, "Advance 1–1000 rounds only outside the initiative order")
        advance(room, player, sheet, rounds, persistence)
        return
    if action == Action.RESUME:
        if not state:
            raise ActionServiceError(409, "Already breathing")
        del room.breathing[sheet.id]
        if state.levels:
            update_exhaustion_state(room, sheet, sheet.exhaustionLevel - state.levels, persistence)
        label = f"Air restored · removed {state.levels} suffocation Exhaustion"
    else:
        if state and (action == Action.HOLD or not state.remaining):
            raise ActionServiceError(409, "Cannot reset breath without restoring air")
        remaining = capacity(sheet) if action == Action.HOLD else 0
        room.breathing[sheet.id] = BreathState(uuid4().hex, remaining)
        label = f"Holding breath · {remaining} rounds" if remaining else "Choking · no breath remaining"
    record_event(room, player, sheet.id, "breathing", f"{sheet.name} · {label}")


def advance(room, player, sheet, rounds, persistence, round_key=None):
    state = room.breathing[sheet.id]
    protected = min(rounds, state.remaining)
    remaining = state.remaining - protected
    gain = 0 if condition_immunity_blocks(sheet, ConditionType.EXHAUSTION) else min(
        rounds - protected, 6 - sheet.exhaustionLevel,
    )
    room.breathing[sheet.id] = replace(state, revision=uuid4().hex, remaining=remaining,
                                      levels=state.levels + gain, lastRound=round_key)
    label = f"Holding breath · {remaining} rounds" if remaining else "Out of breath"
    if gain:
        total = sheet.exhaustionLevel + gain
        update_exhaustion_state(room, sheet, total, persistence)
        label = f"Suffocating · +{gain} Exhaustion · {total} total"
        if total == 6:
            label += " · Dead"
    record_event(room, player, sheet.id, "breathing", f"{sheet.name} · {label}")


def finish_turn(room, sheet, persistence):
    state = room.breathing.get(sheet.id)
    if not state or ConditionType.DEAD in sheet.conditions:
        return False
    encounter = room.encounter
    key = f"{encounter.encounterId}/{encounter.round}"
    # A mount can act independently and then share another turn this round.
    if state.remaining and state.lastRound == key:
        return False
    actor = Player("turn", "Turn end", "system", None, room.id)
    advance(room, actor, sheet, 1, persistence, key)
    return True
