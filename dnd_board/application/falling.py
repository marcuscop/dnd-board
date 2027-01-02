"""SRD 5.2.1 pp. 130, 182. Shared standalone and movement landings."""
import random
from dataclasses import replace
from enum import StrEnum
from time import time_ns

from dnd_board.application.action_service import (
    ActionServiceError, assert_activation_allowed, assisted_check, finish_test, log_dice, publish_self_resolution,
)
from dnd_board.application.character_state_service import apply_roll_result_flow, update_condition_state
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.resolution_service import run_resolution
from dnd_board.application.room_state import Player
from dnd_board.rules import descent
from dnd_board.rules.weather import record_flight
from dnd_board.rules.encounter import ActionCategory, authorize_activation
from dnd_board.rules.shared.condition_effects import activation_blocking_condition
from dnd_board.character_sheet import (
    AbilityType, ConditionType, DamageType, DiceType, RollModifierBreakdown, RollPayload, RollResolutionMode,
    RollSource, SheetSectionType, SkillType, TimeEconomy, condition_immunity_blocks, enum_label,
)


class Entry(StrEnum):
    PROTECTED = "protected"
    PROTECTED_LIQUID = "protectedLiquid"
    PROTECTED_SLOW = "protectedSlow"
    PROTECTED_SLOW_LIQUID = "protectedSlowLiquid"
    ATHLETICS_FIRST = "athleticsFirst"
    ACROBATICS_FIRST = "acrobaticsFirst"
    CANCEL = "cancel"
    DRY = "dry"
    LIQUID = "liquid"
    ATHLETICS = "athletics"
    ACROBATICS = "acrobatics"
    SLOW_DRY = "slowDry"
    SLOW_LIQUID = "slowLiquid"

    @property
    def slow(self):
        return self in (Entry.SLOW_DRY, Entry.SLOW_LIQUID, Entry.PROTECTED_SLOW, Entry.PROTECTED_SLOW_LIQUID)

    @property
    def protected(self):
        return self in (Entry.PROTECTED, Entry.PROTECTED_LIQUID, Entry.PROTECTED_SLOW, Entry.PROTECTED_SLOW_LIQUID)

    @property
    def spends_reaction(self):
        return self.slow or self in (Entry.ATHLETICS, Entry.ACROBATICS, Entry.ATHLETICS_FIRST, Entry.ACROBATICS_FIRST)

    @property
    def liquid_first(self):
        return self in (Entry.ATHLETICS_FIRST, Entry.ACROBATICS_FIRST)


def slow_fall(sheet):
    return next((f.mechanics.fallReactionReduction for f in sheet.features
                 if f.mechanics and f.mechanics.fallReactionReduction), 0)


def condition_allows_entry(sheet):
    blocked = activation_blocking_condition(sheet.conditions, TimeEconomy.REACTION,
                                            explicit_suppressions=sheet.suppressedConditions)
    return blocked is None


def protection_label(sheet, state):
    names = [enum_label(state.condition)] if state.condition and state.condition not in sheet.suppressedConditions else []
    names.extend(item.name for item in sheet.equipment if item.id in state.worn)
    return " + ".join(names)


def plan(sheet, feet, entry, flying, hover, encounter, impact_id=None, dm=False):
    pending = sheet.delayedImpact
    if impact_id != (pending.id if pending else None):
        raise ActionServiceError(409, "Check the pending landing")
    if entry == Entry.CANCEL:
        if not dm or not pending or sheet.descent:
            raise ActionServiceError(403, "Only the DM can clear a pending impact after protection ends")
        return "DM cleared the pending fall without impact"
    if pending and (entry.slow or flying):
        raise ActionServiceError(409, "This fall has already started")
    if entry.liquid_first and not (pending and pending.reduction):
        raise ActionServiceError(409, "No previous Slow Fall to combine with liquid entry")
    if feet < 1:
        raise ActionServiceError(400, "Enter the distance fallen in whole feet")
    if hover or (flying and not sheet.flightLoss):
        raise ActionServiceError(409, "No ordinary loss of flight. Check hover and current conditions.")
    state = sheet.descent
    safe = bool(sheet.descentRates)
    if len(sheet.descentRates) > 1 and not state.chosenRate:
        raise ActionServiceError(409, "Conflicting descent rates. Resolve the applicable protection with the DM")
    if state and state.remaining and safe:
        raise ActionServiceError(409, "Descent already in progress")
    if bool(safe) != entry.protected:
        raise ActionServiceError(409, "Check current fall protection and landing")
    reaction = ""
    if entry.spends_reaction:
        if not sheet.entryConditionAllowsReaction or not authorize_activation(
                encounter, sheet.id, TimeEconomy.REACTION, ActionCategory.OTHER).allowed:
            raise ActionServiceError(409, "An available Reaction is required")
        if entry.slow:
            if not slow_fall(sheet):
                raise ActionServiceError(409, "Slow Fall is unavailable")
            reaction = f" · Reaction · Slow Fall reduces damage by up to {slow_fall(sheet)}"
        else:
            reaction = f" · Reaction · DC 15 {entry.value.removesuffix('First').capitalize()} for half"
    if safe:
        surface = "liquid" if entry in (Entry.PROTECTED_LIQUID, Entry.PROTECTED_SLOW_LIQUID) else "ground"
        rate = state.rate
        result = ("protected landing" if state.worn or feet <= rate * state.rounds
                  else "protection expires before landing · resolve impact separately")
        duration = f"{state.rounds} rounds left" if not state.worn else "while worn"
        return (f"Fall {feet} ft · {surface} · {protection_label(sheet, state)} · {rate} ft per round"
                f" · {duration} · {result}{reaction}")
    label = f"Fall {feet} ft · {min(feet // 10, 20)}d6 Bludgeoning"
    if flying:
        label += f" · flying without hover · {sheet.flightLoss}"
    if sheet.weather and sheet.weather.aloft:
        label += " · landing in Strong Wind"
    if entry not in (Entry.DRY, Entry.SLOW_DRY):
        label += " · liquid"
    if entry == Entry.LIQUID:
        label += " · no Reaction"
    if pending:
        label += f" · delayed impact · {pending.remaining} ft remaining at loss of protection"
        if pending.reduction:
            label += f" · prior Slow Fall up to {pending.reduction}"
            if reaction:
                label += " · halve first" if entry.liquid_first else " · reduce first"
    return label + reaction


async def resolve(room, player, sheet, turn, feet, entry, flying, hover, operations, impact_id=None):
    label = plan(sheet, feet, entry, flying, hover, room.encounter, impact_id, player.player_key == "dm")
    if entry == Entry.CANCEL:
        del room.impacts[sheet.id]
        record_event(room, player, sheet.id, "movement", f"{sheet.name} · {label}")
        await operations.broadcast_sheets(room)
        return {"outcome": label}
    if entry.spends_reaction:
        auth = await assert_activation_allowed(room, sheet, player, TimeEconomy.REACTION,
                                               "Slow Fall" if entry.slow else "Liquid entry",
                                               label, operations, turn_id=turn)
        commit_action_authorization(room, sheet.id, auth)
    if entry.protected:
        state = replace(room.descents.get(sheet.id, sheet.descent), worn=sheet.descent.worn,
                        remaining=feet, distance=feet, routeId=str(time_ns()),
                        liquid=entry in (Entry.PROTECTED_LIQUID, Entry.PROTECTED_SLOW_LIQUID),
                        reduction=slow_fall(sheet) if entry.slow else 0)
        if entry.slow:
            record_event(room, player, sheet.id, "movement", f"{sheet.name} · {label}")
        record_flight(room, sheet, False)
        outcome = descend(room, player, sheet, state, operations.state_persistence, sheet.descent.rate)
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
        return {"outcome": outcome}
    if entry in (Entry.DRY, Entry.LIQUID):
        return await impact(room, sheet, feet, label, operations)
    if entry.slow:
        return await impact(room, sheet, feet, label, operations, reduction=slow_fall(sheet))
    ability, skill = ((AbilityType.STRENGTH, SkillType.ATHLETICS) if entry in (Entry.ATHLETICS, Entry.ATHLETICS_FIRST)
                      else (AbilityType.DEXTERITY, SkillType.ACROBATICS))
    check = assisted_check(room, sheet, player.player_key, ability, skill)
    check.testDifficultyClass = 15
    check.fallFeet = feet
    check.liquidFirst = entry.liquid_first
    check.label = f"{label} · {check.label}"
    return await finish_test(room, sheet, check, operations)


async def impact(room, sheet, feet, label, operations, check=None, *, reduction=0):
    # Environmental dice belong to the hazard. Only the entry check is the creature's roll.
    dice = [random.randint(1, 6) for _ in range(min(feet // 10, 20))]
    raw = sum(dice)
    halved = check is not None and check.testSucceeded
    if sheet.delayedImpact:
        reduction = sheet.delayedImpact.reduction
        if check and reduction:
            label += " · prior Slow Fall · " + ("halve first" if check.liquidFirst else "reduce first")
    total = raw
    breakdown = []
    if halved and check.liquidFirst:
        breakdown.append(RollModifierBreakdown("Liquid entry", total // 2 - total))
        total //= 2
    if reduction:
        breakdown.append(RollModifierBreakdown("Slow Fall", -min(total, reduction)))
        total = max(0, total - reduction)
    if halved and not check.liquidFirst:
        breakdown.append(RollModifierBreakdown("Liquid entry", total // 2 - total))
        total //= 2
    now = time_ns()
    roll = RollPayload(
        id=f"fall-{now}", sheetId=sheet.id, tokenId=sheet.tokenId, roller="dm",
        source=RollSource(SheetSectionType.DICE_ROLLER, "fall", "damage"),
        sourceLabel="Falling", resolution=RollResolutionMode.APPLY_DAMAGE,
        label=label + (" · halved" if halved else ""), iconUrl=None, dice=dice, diceType=DiceType.D6,
        die="d6", modifier=total - raw, total=total, createdAt=now, damageType=DamageType.BLUDGEONING,
        modifierBreakdown=breakdown,
    )
    flow = apply_roll_result_flow(room, roll, sheet, None, None, operations.all_sheets(room),
                                  operations.state_persistence)

    async def publish(result):
        room.impacts.pop(sheet.id, None)
        if sheet.descent and sheet.descent.condition:
            # Landing also ends a currently suppressed grant.
            landed = next(s for s in operations.all_sheets(room) if s.id == sheet.id)
            update_condition_state(room, landed, sheet.descent.condition, False, operations.state_persistence)
        room.descents.pop(sheet.id, None)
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


def descend(room, player, sheet, state, persistence, allowance):
    distance = min(allowance, state.remaining)
    left = state.remaining - distance
    if left:
        room.descents[sheet.id] = replace(state, remaining=left)
        outcome = f"Descended {distance} ft · {left} ft remaining"
    else:
        if state.condition:
            update_condition_state(room, sheet, state.condition, False, persistence)
        room.descents.pop(sheet.id, None)
        surface = "liquid" if state.liquid else "ground"
        outcome = f"Descended {distance} ft · landed on {surface} · no fall damage"
    record_event(room, player, sheet.id, "movement", f"{sheet.name} · {protection_label(sheet, state)} · {outcome}")
    return outcome


def elapse(room, rounds, persistence):
    for key, roll in list(room.pending_rolls.items()):
        if roll.timedRounds and rounds:
            if rounds >= roll.timedRounds:
                del room.pending_rolls[key]
            else:
                room.pending_rolls[key] = replace(roll, timedRounds=roll.timedRounds - rounds)
    if not room.descents or not rounds:
        return
    clock = Player("time", "DM", "dm", None, room.id)
    for actor, state in list(room.descents.items()):
        sheet = persistence.rebuild_sheet(room, actor)
        if not sheet:
            room.descents.pop(actor, None)
            continue
        worn = descent.worn_rates(sheet, state)
        state = replace(state, worn=tuple(worn))
        left = rounds
        while left:
            if state.condition:
                state = descent.tick(state)
                if not state.rounds:
                    update_condition_state(room, sheet, state.condition, False, persistence)
                    label = f"{sheet.name} · {enum_label(state.condition)} expired"
                    if state.remaining and not worn:
                        room.impacts[actor] = state.impact()
                        label += f" · {state.remaining} ft remaining · confirm fall distance and resolve impact separately"
                    record_event(room, clock, actor, "movement", label)
                    if not state.remaining or not worn:
                        room.descents.pop(actor, None)
                        break
                    state = replace(state, condition=None, sources=(), chosenRate=None)
            # After all timers end, consume the remaining interval in one bounded step.
            steps = 1 if state.condition else left
            left -= steps
            room.descents[actor] = state
            rates = descent.rates(sheet, state, worn)
            rate = descent.effective_rate(state, rates)
            if state.remaining and rate:
                descend(room, clock, sheet, state, persistence, rate * steps)
                if actor not in room.descents:
                    break
                state = room.descents[actor]


async def dismiss(room, player, caster, cast_id, operations):
    cast = next((c for c in caster.timedCasts if c.castId == cast_id), None)
    if not cast:
        raise ActionServiceError(409, "Check the current casting")
    if cast.blocked:
        raise ActionServiceError(409, "Cannot dismiss a spell while Incapacitated")
    for key, roll in list(room.pending_rolls.items()):
        if roll.id == cast_id and roll.sheetId == caster.id and roll.timedRounds:
            del room.pending_rolls[key]
    for actor, state in list(room.descents.items()):
        active = tuple(s for s in state.sources if (s.caster, s.castId) != (caster.id, cast_id))
        if active == state.sources:
            continue
        if active:
            room.descents[actor] = replace(state, rounds=active[-1].rounds, sources=active)
            continue
        target = operations.state_persistence.rebuild_sheet(room, actor)
        if not target:
            raise ActionServiceError(409, "Check the remaining recipients")
        update_condition_state(room, target, state.condition, False, operations.state_persistence)
        if state.remaining and not target.descent.worn:
            room.descents.pop(actor, None)
            room.impacts[actor] = state.impact()
            record_event(room, player, actor, "movement",
                         f"{target.name} · {state.remaining} ft remaining · confirm impact separately")
    record_event(room, player, caster.id, "spell", f"{caster.name} · Dismissed {cast.name}")
    await operations.broadcast_sheets(room)
