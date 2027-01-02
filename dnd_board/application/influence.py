"""Influence a public NPC. SRD 5.2.1 pp. 177–178, 182–184."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PrivateAttr, StrictBool, StrictInt

from dnd_board.application.action_service import (
    ActionServiceError, assert_activation_allowed, assisted_check, finish_test, log_dice, validate_ability_roll,
)
from dnd_board.application.campaign_state import FailedAppeal
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import public_subject, record_outcome
from dnd_board.character_sheet import (
    CheckBonus, ConditionType, CreatureType, D20DisadvantageSource, SkillType, TimeEconomy, TokenKind,
)


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    response: Literal["Willing", "Unwilling", "Hesitant"]
    distinct: StrictBool = False
    attitude: Literal["Friendly", "Indifferent", "Hostile"] = "Indifferent"
    ability: str | None = None
    skill: str | None = None
    understood: StrictBool = False
    beastOrMonstrosity: StrictBool = False
    dc: StrictInt | None = None
    waitMinutes: StrictInt = Field(default=1440, ge=0, le=52560000)


class Appeal(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    target: str
    approach: str = Field(min_length=1, max_length=160)
    _decision: Decision | None = PrivateAttr(default=None)


def expired(room):
    now = room.rest_progress.trackedSeconds
    room.failed_appeals = [a for a in room.failed_appeals if a.until > now]


def review(room, actor, request, sheets, turn):
    target = next((s for s in sheets if s.id == request.target), None)
    if turn != (room.encounter.turnId if room.encounter else None):
        raise ActionServiceError(409, "Check the current turn")
    if (not target or target.kind != TokenKind.ASSET or target.id == actor.id
            or not public_subject(room, actor.id) or not public_subject(room, target.id)
            or room.tokens[target.id].owner != "dm"):
        raise ActionServiceError(409, "Choose a visible NPC other than yourself")
    waits = [a for a in room.failed_appeals if a.actor == actor.id and a.target == target.id
             and a.until > room.rest_progress.trackedSeconds]
    normalized = " ".join(request.approach.casefold().split())
    for a in waits:
        if normalized == " ".join(a.approach.casefold().split()):
            raise ActionServiceError(409, f"Try a different approach or wait {a.until - room.rest_progress.trackedSeconds} more game seconds")
    return target, dict(dc=max(15, target.abilityScores.intelligence), waits=[a.approach for a in waits],
                        target=target.id)


def charmer(room, actor, target):
    return (ConditionType.CHARMED in target.conditions and ConditionType.CHARMED not in target.suppressedConditions
            and any(source.targetSheetId == target.id and source.casterSheetId == actor.id
                    and source.condition == ConditionType.CHARMED
                    for active in room.active_concentrations.values() for source in active.conditionSources))


async def take(room, player, actor, request, sheets, turn, operations):
    target, details = review(room, actor, request, sheets, turn)
    decision = request._decision
    if not decision or (details["waits"] and not decision.distinct):
        raise ActionServiceError(409, "Confirm a different approach or decline the request")
    label = f"Influence {target.name} · {request.approach} · {decision.response}"
    check = decision.response == "Hesitant"
    if check:
        dc = decision.dc if decision.dc is not None else details["dc"]
        if not decision.ability:
            raise ActionServiceError(400, "Choose an ability check")
        ability, skill, _ = validate_ability_roll(decision.ability, decision.skill, None, dc)
        if skill in (SkillType.DECEPTION, SkillType.PERSUASION) and not decision.understood:
            raise ActionServiceError(409, "Confirm the NPC understands you")
        if skill == SkillType.ANIMAL_HANDLING:
            eligible = {CreatureType.BEAST, CreatureType.MONSTROSITY}
            if not (eligible.intersection(target.creatureTypes) if target.creatureTypes else decision.beastOrMonstrosity):
                raise ActionServiceError(409, "Confirm a Beast or Monstrosity")
    authorization = await assert_activation_allowed(room, actor, player, TimeEconomy.ACTION, label, label, operations, turn_id=turn)
    commit_action_authorization(room, actor.id, authorization)
    if not check:
        outcome = label + (" · Complies in its own way" if decision.response == "Willing" else " · Refuses")
        record_outcome(room, player.player_key, actor.id, "influence", outcome)
        room.last_review[player.player_key] = outcome
        await operations.broadcast_room(room)
        return {"roomId": room.id, "outcome": outcome}

    advantage = []
    if decision.attitude == "Friendly":
        advantage.append("Friendly")
    if charmer(room, actor, target):
        advantage.append("Charmer")
    roll = assisted_check(room, actor, player.player_key, ability, skill,
                          check_bonus=CheckBonus(" + ".join(advantage), 0, "", True) if advantage else None,
                          penalty=D20DisadvantageSource.HOSTILE if decision.attitude == "Hostile" else None)
    roll.testDifficultyClass = dc
    roll.label = f"{label} · {roll.label}" if decision.attitude != "Indifferent" else f"{label} · Indifferent · {roll.label}"

    async def commit(final):
        if final.testSucceeded:
            final.label += " · Complies"
        elif decision.waitMinutes:
            until = room.rest_progress.trackedSeconds + decision.waitMinutes * 60
            room.failed_appeals.append(FailedAppeal(actor.id, target.id, request.approach, until))
            final.label += f" · Same approach blocked for {decision.waitMinutes} min"
        await operations.broadcast_room(room)
        return await log_dice(room, final, operations)

    return await finish_test(room, actor, roll, operations, continuation=commit)
