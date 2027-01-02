"""SRD 5.2.1 pp. 64, 93–94, 191. Validate a listed tool task before rolling."""
from dataclasses import dataclass
from enum import IntEnum
from uuid import uuid4

from dnd_board.application.action_service import (
    ActionServiceError, assert_activation_allowed, assisted_check, validate_perception, consume_action_resources, finish_test,
)
from dnd_board.application.history import public_subject
from dnd_board.application.unarmed import free_hands
from dnd_board.character_sheet import (
    AbilityType, EquipmentSlot, EquipmentType, SkillType, TimeEconomy, TokenKind,
    enum_key, enum_label, enum_value, thief_level_three,
)
from dnd_board.rules.encounter import ActionCategory, EncounterStatus, authorize_activation
from dnd_board.rules.equipment import SAMPLE_TOOLS
from dnd_board.rules.shared.condition_effects import activation_blocking_condition
from dnd_board.rules.shared.tool_types import SELECTABLE_TOOL_TYPES, ToolType
from dnd_board.rules.tools import tool_definition, utilize_actions


class Alchemy(IntEnum):
    IDENTIFY = 0
    FIRE = 1


@dataclass(frozen=True)
class Plan:
    tool: ToolType
    skill: SkillType | None
    ability: AbilityType
    cost: TimeEconomy
    dc: int
    label: str
    patch: str | None
    footwear_wearer: str | None
    footwear: str | None
    scrap: str | None
    inquiry: bool


def character_label(room, recipient):
    if any(t.kind == TokenKind.CHARACTER and t.id != recipient.id and t.name == recipient.name
           for t in room.tokens.values()):
        return f"{recipient.name} ({recipient.id})"
    return recipient.name


STOWED = "@unworn"


def footwear_label(room, token):
    if token.kind == TokenKind.ASSET:
        return f"{token.name} ({token.id})"
    return character_label(room, token)


def check_wearer(room, wearer, name):
    names = [pair["name"] for pair in room.footwear.values()]
    names.extend(label for pairs in room.stowed_footwear.values() for label in pairs.values())
    if any(label.casefold() == name.casefold() for label in names):
        raise ActionServiceError(409, "Give the pair a distinct public name")
    if wearer == STOWED:
        return "Unworn · Keep with the maker"
    if not public_subject(room, wearer) or wearer in room.footwear:
        raise ActionServiceError(409, "Choose a public wearer without modified footwear")
    return f"Worn by {footwear_label(room, room.tokens[wearer])}"


def put_away(room, holder, name):
    room.stowed_footwear.setdefault(holder, {})[uuid4().hex] = name


def modify_footwear(room, roll):
    check_wearer(room, roll.footwearWearer, roll.footwearName)
    if roll.footwearWearer == STOWED:
        put_away(room, roll.sheetId, roll.footwearName)
    else:
        room.footwear[roll.footwearWearer] = {"name": roll.footwearName, "revision": uuid4().hex}
    roll.label += " · Footwear modified"


def sample_tool(tools):
    selected = enum_value(ToolType, tools[0]) if tools else None
    return selected if selected in SAMPLE_TOOLS else None


def supplies(item, tool):
    # Background gear in older saves uses the canonical tool id without a catalog definition.
    return (item.slot == EquipmentSlot.CARRIED and item.quantity > 0 and item.itemType == EquipmentType.GEAR
            and (item.definitionId == SAMPLE_TOOLS[tool] or
                 item.definitionId is None and item.id == enum_key(tool)))


def plan(room, actor, *, task, tool, skill, ability, difficultyClass, item, subject, patch, revision,
         confirmed, bonus, turnId, wearer=None, detail=None, qualified=False, requiresHearing=False, **_):
    if not tool or len(tool) != 1 or len(task) != 1 or skill and len(skill) != 1:
        raise ActionServiceError(400, "Choose one tool, one task and at most one skill")
    selected = enum_value(ToolType, tool[0])
    training = enum_value(SkillType, skill[0]) if skill else None
    tasks = utilize_actions(selected) if selected in SELECTABLE_TOOL_TYPES else ()
    index = task[0]
    if not 0 <= index < len(tasks) or skill and not training:
        raise ActionServiceError(400, "Check the tool task and skill")
    validate_perception(actor, training, requiresHearing)
    entry = tasks[index]
    stat = tool_definition(selected).ability
    if enum_value(AbilityType, ability) != stat or difficultyClass not in (None, entry.dc):
        raise ActionServiceError(400, "Use the listed ability and DC")
    if (turnId != (room.encounter.turnId if room.encounter else None)
            or room.encounter and room.encounter.status != EncounterStatus.ACTIVE):
        raise ActionServiceError(409, "Check the current turn")
    label = entry.description
    work = entry.work
    if qualified != bool(work and work.requirement):
        raise ActionServiceError(400, "Check the task's specific requirements")
    if detail is not None and not (work and (work.detail or work.participant)):
        raise ActionServiceError(400, "Unexpected task detail")
    cobbler = selected == ToolType.COBBLERS_TOOLS
    makeup = selected == ToolType.DISGUISE_KIT
    if wearer is not None and not (cobbler or makeup):
        raise ActionServiceError(400, "Only footwear and makeup take a wearer")
    footwear = None
    scrap = None
    if selected in SAMPLE_TOOLS:
        fire = selected == ToolType.ALCHEMISTS_SUPPLIES and index == Alchemy.FIRE
        items = [i for i in actor.equipment if i.id == item]
        shared = work and work.sharedSet and item == "@shared"
        carried = len(items) == 1 and supplies(items[0], selected)
        if actor.kind != TokenKind.CHARACTER or not confirmed or not (shared or carried) or free_hands(actor) < 1:
            raise ActionServiceError(409, "Confirm the supplies, access, free hand and task requirements")
        if shared:
            label += " · Shared set"
        if patch is not None:
            area = room.ground_oil.get(patch)
            if (not fire or subject is not None or not area or area.lit or area.exposed or area.revision != revision):
                raise ActionServiceError(409, "Check the Oil square")
            label += f" · Ground Oil · {area.location}"
        else:
            name = (subject or "").strip()
            if not 1 <= len(name) <= 80 or revision is not None:
                raise ActionServiceError(400, "Name the subject of the task")
            if fire and any(p.location.casefold() == name.casefold() for p in room.ground_oil.values()):
                raise ActionServiceError(409, "Select the Oil square directly")
            if work:
                label += f" · {work.subject} · {name}"
                if work.participant:
                    if detail == "@table":
                        participant = "Identified privately to DM"
                    else:
                        token = room.tokens.get(detail)
                        if not token or token.kind != TokenKind.CHARACTER or token.id == actor.id:
                            raise ActionServiceError(409, "Choose another character or identify the participant to the DM")
                        participant = character_label(room, token)
                    label += f" · Participant · {participant}"
                if work.detail:
                    value = (detail or "").strip()
                    if not 1 <= len(value) <= 80 or (work.choices and value not in work.choices):
                        raise ActionServiceError(400, "Check the design or task choice")
                    if value in work.sleightChoices:
                        if training not in (None, SkillType.SLEIGHT_OF_HAND):
                            raise ActionServiceError(400, "Use Sleight of Hand for this lock")
                        training = SkillType.SLEIGHT_OF_HAND
                    label += f" · {work.detail} · {value}"
                if work.requirement:
                    label += f" · {work.requirement}"
            else:
                label += f" · {name}"
            if selected == ToolType.TINKERS_TOOLS:
                scrap = name
            if makeup:
                recipient = room.tokens.get(wearer)
                if not recipient or recipient.kind != TokenKind.CHARACTER:
                    raise ActionServiceError(409, "Choose a character to wear the makeup")
                label += f" · Wearer · {character_label(room, recipient)}"
            if cobbler:
                footwear = name
                label += f" · {check_wearer(room, wearer, name)}"
    elif any(v is not None for v in (item, subject, patch, revision)) or confirmed:
        raise ActionServiceError(400, "Unexpected tool target")
    if bonus and not thief_level_three(actor.classes):
        raise ActionServiceError(409, "Fast Hands requires Thief level 3")
    cost = TimeEconomy.BONUS_ACTION if bonus else TimeEconomy.ACTION
    auth = authorize_activation(room.encounter, actor.id, cost, ActionCategory.ITEM)
    if not auth.allowed or activation_blocking_condition(actor.conditions, cost, explicit_suppressions=actor.suppressedConditions):
        raise ActionServiceError(409, auth.reason or "Cannot use this tool now")
    timing = "Fast Hands · Bonus Action" if bonus else "Action"
    if bonus and selected == ToolType.THIEVES_TOOLS:
        route = "Sleight of Hand" if training == SkillType.SLEIGHT_OF_HAND else "Use an Object · Utilize"
        label += f" · {timing} · {route}"
    else:
        label += f" · Utilize · {timing}"
    return Plan(selected, training, stat, cost, entry.dc, label, patch, wearer if cobbler else None, footwear, scrap, entry.inquiry)


def proposal(plan):
    skill = f" + {enum_label(plan.skill)}" if plan.skill else ""
    return f"{plan.tool.value} · {plan.label} · {enum_label(plan.ability)}{skill} DC {plan.dc}"


async def perform(room, player, actor, use, turn, operations, check_bonus=None, *, lightly_obscured=False, requires_hearing=False):
    await assert_activation_allowed(room, actor, player, use.cost, use.tool.value, use.label, operations,
                                    category=ActionCategory.ITEM, turn_id=turn)
    roll = assisted_check(room, actor, player.player_key, use.ability, use.skill, use.tool,
                          check_bonus=check_bonus, lightly_obscured=lightly_obscured, requires_hearing=requires_hearing)
    roll.label = f"{use.label} · {roll.label}"
    roll.testDifficultyClass = use.dc
    roll.utilizeTask = True
    roll.sampleInquiry = use.inquiry
    roll.ignitePatch = use.patch
    roll.footwearWearer = use.footwear_wearer
    roll.footwearName = use.footwear
    roll.scrapName = use.scrap
    await consume_action_resources(room, actor, player, (), roll, operations, activation=use.cost,
                                   category=ActionCategory.ITEM, turn_id=turn)
    return await finish_test(room, actor, roll, operations)
