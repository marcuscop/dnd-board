"""SRD 5.2.1 p. 182. The table declares one landing, independent of travel."""
import random
from enum import StrEnum
from time import time_ns

from dnd_board.application.action_service import (
    ActionServiceError, assert_activation_allowed, assisted_check, finish_test, log_dice, publish_self_resolution,
)
from dnd_board.application.character_state_service import apply_roll_result_flow, update_condition_state
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.resolution_service import run_resolution
from dnd_board.rules.weather import record_flight
from dnd_board.rules.encounter import ActionCategory, authorize_activation
from dnd_board.rules.shared.condition_effects import activation_blocking_condition
from dnd_board.character_sheet import (
    AbilityType, ConditionType, DamageType, DiceType, RollModifierBreakdown, RollPayload, RollResolutionMode,
    RollSource, SheetSectionType, SkillType, TimeEconomy, condition_immunity_blocks,
)


class Entry(StrEnum):
    DRY = "dry"
    LIQUID = "liquid"
    ATHLETICS = "athletics"
    ACROBATICS = "acrobatics"


def condition_allows_entry(sheet):
    blocked = activation_blocking_condition(sheet.conditions, TimeEconomy.REACTION,
                                            explicit_suppressions=sheet.suppressedConditions)
    return blocked is None


def plan(sheet, feet, entry, flying, hover, encounter):
    if feet < 1:
        raise ActionServiceError(400, "Enter the distance fallen in whole feet")
    if hover or (flying and not sheet.flightLoss):
        raise ActionServiceError(409, "No ordinary loss of flight. Check hover and current conditions.")
    label = f"Fall {feet} ft · {min(feet // 10, 20)}d6 Bludgeoning"
    if flying:
        label += f" · flying without hover · {sheet.flightLoss}"
    if sheet.weather and sheet.weather.aloft:
        label += " · landing in Strong Wind"
    if entry != Entry.DRY:
        label += " · liquid"
        if entry != Entry.LIQUID:
            if not sheet.entryConditionAllowsReaction or not authorize_activation(
                    encounter, sheet.id, TimeEconomy.REACTION, ActionCategory.OTHER).allowed:
                raise ActionServiceError(409, "Liquid entry requires an available Reaction")
            label += f" · Reaction · DC 15 {entry.value.capitalize()} for half"
        else:
            label += " · no Reaction"
    return label


async def resolve(room, player, sheet, turn, feet, entry, flying, hover, operations):
    label = plan(sheet, feet, entry, flying, hover, room.encounter)
    if entry in (Entry.DRY, Entry.LIQUID):
        return await impact(room, sheet, feet, label, operations)
    auth = await assert_activation_allowed(room, sheet, player, TimeEconomy.REACTION,
                                           "Liquid entry", label, operations, turn_id=turn)
    commit_action_authorization(room, sheet.id, auth)
    ability, skill = ((AbilityType.STRENGTH, SkillType.ATHLETICS) if entry == Entry.ATHLETICS
                      else (AbilityType.DEXTERITY, SkillType.ACROBATICS))
    check = assisted_check(room, sheet, player.player_key, ability, skill)
    check.testDifficultyClass = 15
    check.fallFeet = feet
    check.label = f"{label} · {check.label}"
    return await finish_test(room, sheet, check, operations)


async def impact(room, sheet, feet, label, operations, check=None):
    # Environmental dice belong to the hazard. Only the entry check is the creature's roll.
    dice = [random.randint(1, 6) for _ in range(min(feet // 10, 20))]
    raw = sum(dice)
    halved = check is not None and check.testSucceeded
    total = raw // 2 if halved else raw
    now = time_ns()
    roll = RollPayload(
        id=f"fall-{now}", sheetId=sheet.id, tokenId=sheet.tokenId, roller="dm",
        source=RollSource(SheetSectionType.DICE_ROLLER, "fall", "damage"),
        sourceLabel="Falling", resolution=RollResolutionMode.APPLY_DAMAGE,
        label=label + (" · halved" if halved else ""), iconUrl=None, dice=dice, diceType=DiceType.D6,
        die="d6", modifier=total - raw, total=total, createdAt=now, damageType=DamageType.BLUDGEONING,
        modifierBreakdown=[RollModifierBreakdown("Liquid entry", total - raw)] if halved else [],
    )
    flow = apply_roll_result_flow(room, roll, sheet, None, None, operations.all_sheets(room),
                                  operations.state_persistence)

    async def publish(result):
        record_flight(room, sheet, False)
        if result.damageTaken > 0:
            current = next(s for s in operations.all_sheets(room) if s.id == sheet.id)
            if condition_immunity_blocks(current, ConditionType.PRONE):
                result.outcome += " · immune to Prone"
            elif ConditionType.PRONE not in current.conditions:
                update_condition_state(room, current, ConditionType.PRONE, True, operations.state_persistence)
                result.targetConditions = [*current.conditions, ConditionType.PRONE]
                result.outcome += " · landed Prone"
        if check:
            await log_dice(room, check, operations)
        response = await publish_self_resolution(room, roll, result, operations)
        if check:
            response["entryCheck"] = check.testSucceeded
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
        return response

    return await run_resolution(room, flow, publish)
