"""Help on a skill or tool check, SRD 5.2.1 pp. 182–183."""
from dataclasses import replace
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, StrictBool

from dnd_board.application.action_service import ActionServiceError, assert_activation_allowed
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import public_subject, record_event
from dnd_board.character_sheet import ProficiencyLevel, SkillType, TimeEconomy, enum_key, enum_label, enum_value
from dnd_board.rules.encounter import ActionCategory, CheckHelp, EncounterStatus, participant_state, replace_participant_state


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target: str
    skill: str | None = None
    tool: str | None = None
    confirmed: StrictBool


def active(encounter):
    return tuple(h for state in encounter.participantStates for h in state.checkHelp) if encounter else ()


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
    ally, skill, tool, label = validate(room, sheet, request, operations.all_sheets(room))
    authorization = await assert_activation_allowed(
        room, sheet, player, TimeEconomy.ACTION, "Help", "Help", operations, ActionCategory.OTHER, turn,
    )
    commit_action_authorization(room, sheet.id, authorization)
    state = participant_state(room.encounter, sheet.id)
    grant = CheckHelp(uuid4().hex, ally.id, skill, tool, label)
    room.encounter = replace_participant_state(room.encounter, replace(state, checkHelp=(*state.checkHelp, grant)))
    outcome = f"{sheet.name} helps {ally.name} · {label}"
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
