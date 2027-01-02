"""Hide and Search, SRD 5.2.1 pp. 10, 62, 183–184, 187."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, StrictBool

from dnd_board.application.action_service import (
    ActionServiceError, assert_activation_allowed, assisted_check, finish_test, log_dice,
)
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import public_subject, record_outcome
from dnd_board.character_sheet import AbilityType, ConditionType, Hidden, RollResolutionMode, SkillType, TimeEconomy
from dnd_board.rules.shared.check_senses import CheckSenses


class Attempt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    cover: Literal["Heavily Obscured", "Three-Quarters Cover", "Total Cover", "Larger creature"]
    unseen: StrictBool
    bonus: StrictBool = False


class Search(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: str
    revision: str
    enemy: StrictBool
    cue: Literal["hearing", "other"]


def describe(room, actor, request, sheets, turn):
    if turn != (room.encounter.turnId if room.encounter else None):
        raise ActionServiceError(409, "Check the current turn")
    if isinstance(request, Attempt):
        if actor.hidden:
            raise ActionServiceError(409, "Already hidden")
        if not request.unseen:
            raise ActionServiceError(409, "Get out of every enemy’s line of sight")
        if request.cover == "Larger creature" and not actor.hideBehindLarger:
            raise ActionServiceError(409, "No feature allows hiding behind a larger creature")
        if request.bonus and not actor.bonusHide:
            raise ActionServiceError(409, "No feature allows Hide as a Bonus Action")
        cost = f"{actor.bonusHide} · Bonus Action" if request.bonus else "Action"
        cover = request.cover if request.cover != "Larger creature" else "Obscured by a creature at least one size larger"
        return f"Hide · {cost} · {cover} · Outside enemy sight · DC 15 Dexterity (Stealth)"
    target = next((s for s in sheets if s.id == request.target and public_subject(room, s.id)), None)
    if (not target or actor.id == target.id or not target.hidden or target.hidden.revision != request.revision
            or not request.enemy or actor.unaware):
        raise ActionServiceError(409, "Confirm awareness, an available cue and a currently hidden enemy")
    cue = "Independent cue"
    if request.cue == "hearing":
        cue = "Requires hearing" + (" · Deafened · Automatic failure" if actor.deafened else "")
    return f"Search · {target.name} · {cue} · DC {target.hidden.dc} Wisdom (Perception)"


async def take(room, player, actor, request, sheets, turn, operations):
    label = describe(room, actor, request, sheets, turn)
    hide = isinstance(request, Attempt)
    cost = TimeEconomy.BONUS_ACTION if hide and request.bonus else TimeEconomy.ACTION
    authorization = await assert_activation_allowed(room, actor, player, cost, label, label, operations, turn_id=turn)
    commit_action_authorization(room, actor.id, authorization)
    if hide:
        roll = assisted_check(room, actor, player.player_key, AbilityType.DEXTERITY, SkillType.STEALTH)
        roll.testDifficultyClass = 15
        roll.label = (f"{actor.bonusHide} · Hide" if request.bonus else "Hide") + " · " + roll.label
    else:
        target = next(s for s in sheets if s.id == request.target)
        roll = assisted_check(room, actor, player.player_key, AbilityType.WISDOM, SkillType.PERCEPTION,
                              senses=CheckSenses(hearing=request.cue == "hearing"))
        roll.testDifficultyClass = target.hidden.dc
        roll.label = f"Search for {target.name} · {roll.label}"

    async def commit(final):
        if final.testSucceeded:
            if hide:
                room.hiding[actor.id] = Hidden(final.total, final.id)
                final.label += f" · Hidden · Discovery DC {final.total}"
            else:
                clear(room, target)
                final.label += " · Enemy found · Hide ended"
        await operations.broadcast_room(room)
        return await log_dice(room, final, operations)

    if roll.automaticCheckFailure:
        return await commit(roll)
    return await finish_test(room, actor, roll, operations, continuation=commit)


def clear(room, sheet):
    room.hiding.pop(sheet.id)
    sheet.hidden = None
    blocked = room.suppressed_conditions.get(sheet.id, [])
    if ConditionType.INVISIBLE in blocked and ConditionType.INVISIBLE not in sheet.conditions:
        blocked.remove(ConditionType.INVISIBLE)


def end(room, sheet, actor, reason):
    if sheet.id in room.hiding:
        clear(room, sheet)
        record_outcome(room, actor, sheet.id, "hide", f"{sheet.name} · Hide ended · {reason}")
        return True
    return False

def reveal_attack(room, sheet, roll):
    if roll.dice and not roll.automaticMiss and roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS:
        return end(room, sheet, roll.roller, "Attack roll · Reveal location on hit or miss")
    return False
