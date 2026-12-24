"""Check assistance and attack distraction, SRD 5.2.1 pp. 182–183."""
from dataclasses import replace
from time import time_ns
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, StrictBool

from dnd_board.application.action_service import ActionServiceError, assert_activation_allowed
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import public_subject, record_event
from dnd_board.character_sheet import RollResolutionMode, ProficiencyLevel, SkillType, TimeEconomy, enum_key, enum_label, enum_value
from dnd_board.rules.encounter import ActionCategory, AttackHelp, CheckHelp, EncounterStatus, participant_state, replace_participant_state


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: str
    skill: str | None = None
    tool: str | None = None
    confirmed: StrictBool


class Allies(BaseModel):
    model_config = ConfigDict(extra="forbid")
    allies: list[str]


class Distract(Allies):
    enemy: str
    withinFiveFeet: StrictBool


def active(encounter):
    return tuple(h for state in encounter.participantStates for h in (*state.checkHelp, *state.attackHelp)) if encounter else ()


def validate(room, sheet, request, sheets):
    ids = {s.participantId for s in room.encounter.participantStates} if room.encounter else set()
    ally = next((s for s in sheets if s.id == request.target), None)
    if (not ally or ally.id == sheet.id or not all(i in ids and public_subject(room, i) for i in (sheet.id, ally.id))):
        raise ActionServiceError(409, "Choose another public participant in initiative")
    if not request.confirmed:
        raise ActionServiceError(400, "Confirm an ally close enough for verbal or physical assistance")
    if (request.skill is None) == (request.tool is None):
        raise ActionServiceError(400, "Choose one skill or tool")
    if request.skill is not None:
        skill = enum_value(SkillType, request.skill)
        if skill and any(s.name == enum_key(skill) and s.proficiency != ProficiencyLevel.NONE for s in sheet.skills):
            return ally, skill, None, enum_label(skill)
    else:
        for tool in sheet.trained_tools:
            if enum_key(tool) == request.tool:
                return ally, None, tool, tool.value
    raise ActionServiceError(400, "Choose a skill or tool you are proficient with")


async def take(room, player, sheet, turn, request, operations):
    sheets = operations.all_sheets(room)
    if isinstance(request, Distract):
        enemy, allies = distraction(room, sheet, request, sheets)
    else:
        ally, skill, tool, label = validate(room, sheet, request, sheets)
    authorization = await assert_activation_allowed(
        room, sheet, player, TimeEconomy.ACTION, "Help", "Help", operations, ActionCategory.OTHER, turn,
    )
    commit_action_authorization(room, sheet.id, authorization)
    state = participant_state(room.encounter, sheet.id)
    if isinstance(request, Distract):
        grant = AttackHelp(uuid4().hex, enemy.id, tuple(s.id for s in allies), time_ns())
        state = replace(state, attackHelp=(*state.attackHelp, grant))
        outcome = f"{sheet.name} distracts {enemy.name} · Help"
    else:
        grant = CheckHelp(uuid4().hex, ally.id, skill, tool, label)
        state = replace(state, checkHelp=(*state.checkHelp, grant))
        outcome = f"{sheet.name} helps {ally.name} · {label}"
    room.encounter = replace_participant_state(room.encounter, state)
    record_event(room, player, sheet.id, "help", outcome)
    return {"outcome": outcome}


async def dismiss(room, player, sheet, turn, grant_id):
    if player.player_key != "dm":
        raise ActionServiceError(403, "Only the DM can rule assistance impossible")
    if not room.encounter or room.encounter.turnId != turn or room.encounter.status != EncounterStatus.ACTIVE:
        raise ActionServiceError(409, "Check the current turn")
    state = next((s for s in room.encounter.participantStates if s.participantId == sheet.id), None)
    if not state or not any(h.id == grant_id for h in state.checkHelp):
        raise ActionServiceError(409, "This assistance has ended")
    remaining = tuple(h for h in state.checkHelp if h.id != grant_id)
    room.encounter = replace_participant_state(room.encounter, replace(state, checkHelp=remaining))
    record_event(room, player, sheet.id, "help", f"{sheet.name} · DM ruled assistance impossible")
    return {"outcome": "Assistance removed"}


def participants(room, helper, enemy, allies, sheets):
    ids = {p.participantId for p in room.encounter.participantStates} if room.encounter else set()
    visible = {s.id: s for s in sheets if s.id in ids and public_subject(room, s.id)}
    chosen = [helper.id, enemy, *allies]
    if len(chosen) != len(set(chosen)) or not set(chosen) <= visible.keys():
        raise ActionServiceError(409, "Choose distinct public participants in initiative")
    return visible[enemy], [visible[a] for a in allies]


def distraction(room, helper, request, sheets):
    if not request.withinFiveFeet:
        raise ActionServiceError(400, "Confirm an enemy within 5 feet")
    return participants(room, helper, request.enemy, request.allies, sheets)


def correct(room, player, helper, turn, grant_id, request, sheets):
    if player.player_key != "dm":
        raise ActionServiceError(403, "Only the DM can correct alliances")
    if not room.encounter or room.encounter.turnId != turn or room.encounter.status != EncounterStatus.ACTIVE:
        raise ActionServiceError(409, "Check the current turn")
    state = next((p for p in room.encounter.participantStates if p.participantId == helper.id), None)
    grant = next((h for h in state.attackHelp if h.id == grant_id), None) if state else None
    if not grant:
        raise ActionServiceError(409, "This distraction has ended")
    enemy, allies = participants(room, helper, grant.target, request.allies, sheets)
    updated = replace(grant, allies=tuple(a.id for a in allies))
    grants = tuple(updated if h == grant else h for h in state.attackHelp)
    room.encounter = replace_participant_state(room.encounter, replace(state, attackHelp=grants))
    record_event(room, player, helper.id, "help", f"DM updated allies for {helper.name} distracting {enemy.name}")
    return {"outcome": "Allies updated"}


def apply_attack(room, roll, source, target):
    """Bind once at targeting. A previously rolled card cannot gain a newer distraction."""
    if not room.encounter or not source or roll.attackHelp or roll.resolution != RollResolutionMode.ATTACK_VS_ARMOR_CLASS:
        return roll
    for helper in room.encounter.participantStates:
        matches = tuple(h for h in helper.attackHelp if h.target == target.id
                        and source.id in h.allies and h.startedAt <= roll.createdAt)
        if matches:
            remaining = tuple(h for h in helper.attackHelp if h not in matches)
            room.encounter = replace_participant_state(room.encounter, replace(helper, attackHelp=remaining))
            roll = replace(roll, attackHelp=True)
    return roll
