"""One paid sequence of independent Unarmed Strikes. SRD 5.2.1 pp. 50–51."""
from dataclasses import replace
from uuid import uuid4

from dnd_board.character_sheet import Flurry
from dnd_board.rules.encounter import (
    ActivationKey, ActivationKind, participant_state, replace_participant_state,
)
from dnd_board.rules.martial_arts import FLURRY, ordinary_strike


def project(sheet, actions):
    total = FLURRY.count(sheet)
    paid = next((a for a in actions if a.key.kind == ActivationKind.STRIKE_SEQUENCE
                 and a.key.sourceId == FLURRY.source), None)
    if not total and not paid:
        return
    focus = next((r.currentUses for r in sheet.resources if r.resource == FLURRY.costs[0].resource), 0)
    if paid:
        index = paid.remainingPartIds[0]
        sheet.flurry = Flurry(paid.key.optionId, index + 1, paid.remainingPartIds[-1] + 1, focus)
    else:
        sheet.flurry = Flurry(f"start-{total}", 1, total, focus)


def key(sheet, request, bonus=False, attack=None, *, ending=False):
    from dnd_board.application.action_service import ActionServiceError

    state = sheet.flurry
    if not state or request != f"{state.key}/{state.strike}" or bonus:
        raise ActionServiceError(409, "Check the current Flurry of Blows strike")
    if ending:
        if state.strike == 1:
            raise ActionServiceError(409, "No active Flurry of Blows")
    else:
        if (not FLURRY.count(sheet)
                or (attack is not None and not ordinary_strike(attack))):
            raise ActionServiceError(409, "Flurry of Blows requires Monk level 2 and an Unarmed Strike")
        if state.strike == 1 and not state.focus:
            raise ActionServiceError(409, "Flurry of Blows requires 1 Focus Point")
    return ActivationKey(ActivationKind.STRIKE_SEQUENCE, FLURRY.source, uuid4().hex if state.strike == 1 else state.key)


def label(sheet):
    state = sheet.flurry
    cost = "1 Focus · Bonus Action" if state.strike == 1 else "paid"
    return f"Flurry of Blows · {state.strike}/{state.total} · {cost}"


def end(room, sheet, request):
    active = key(sheet, request, ending=True)
    if room.encounter:
        state = participant_state(room.encounter, sheet.id)
        remaining = tuple(a for a in state.activeActions if a.key != active)
        room.encounter = replace_participant_state(room.encounter, replace(state, activeActions=remaining))
    else:
        remaining = [a for a in room.active_casts[sheet.id] if a.key != active]
        if remaining:
            room.active_casts[sheet.id] = remaining
        else:
            del room.active_casts[sheet.id]
