"""Environmental hazards and shared Constitution saves, SRD 5.2.1 pp. 181–196."""
from dataclasses import replace
from enum import StrEnum
from uuid import uuid4

from dnd_board.application.action_service import ActionServiceError, finish_test, log_dice, store_roll
from dnd_board.application.character_state_service import update_exhaustion_state
from dnd_board.application.history import record_event
from dnd_board.application.save_choice import SaveRequest, offer_save, voluntary_save
from dnd_board.character_sheet import (
    AbilityType, ConditionType, DamageType, SpeedMode, TokenKind, WaterExposure,
    build_saving_throw_roll_payload, condition_immunity_blocks, condition_saving_throw_forced_failure_conditions,
    effective_damage_resistances,
)


class Hazard(StrEnum):
    DEEP = "deep"
    FRIGID = "frigid"


async def record(room, player, sheet, hazard, minutes, revision, depth, adapted, operations):
    current = room.exposures.get(sheet.id, WaterExposure("initial"))
    if sheet.kind != TokenKind.CHARACTER or current.revision != revision:
        raise ActionServiceError(409, "Check the character and exposure timer")
    deep = hazard == Hazard.DEEP
    elapsed = current.deep if deep else current.frigid
    label = "Deep water" if deep else "Frigid water"
    if minutes == 0:
        if not (elapsed or (not deep and current.immersed)) or depth is not None or adapted:
            raise ActionServiceError(409, "No matching exposure to end")
        total = 0
        outcome = "exposure ended"
    else:
        if minutes < 0 or ConditionType.DEAD in sheet.conditions:
            raise ActionServiceError(409, "Confirm elapsed time for a living creature")
        total = elapsed + minutes
        outcome = None
        if deep:
            if depth is None or depth <= 100 or adapted or minutes > 60 - elapsed % 60:
                raise ActionServiceError(409, "Confirm swimming deeper than 100 ft up to the next hour")
            label += f" · swimming at {depth} ft"
            if total % 60:
                outcome = "no save due"
            elif any(rate.mode == SpeedMode.SWIM for rate in sheet.specialSpeeds):
                outcome = "Swim Speed · no save"
        else:
            threshold = sheet.abilityScores.constitution
            if depth is not None or minutes > max(1, threshold - elapsed + 1):
                raise ActionServiceError(409, "Stop at the next minute requiring a save")
            if total <= threshold:
                outcome = "within Constitution allowance"
            elif adapted or DamageType.COLD in sheet.damageImmunities or DamageType.COLD in effective_damage_resistances(sheet):
                reason = "natural adaptation" if adapted else "Cold immunity or resistance"
                outcome = f"{reason} · automatic success"
        label += f" · {total} min"

    updated = replace(current, revision=uuid4().hex, **{hazard.value: total})
    if not deep:
        updated = replace(updated, immersed=bool(total))
    if outcome:
        room.exposures[sheet.id] = updated
        record_event(room, player, sheet.id, "exposure", f"{sheet.name} · {label} · {outcome}")
        await operations.broadcast_sheets(room)
        return {"roomId": room.id, "outcome": outcome}

    ability = AbilityType.CONSTITUTION

    async def decide(fail):
        roll = (voluntary_save(sheet, ability, 10, label) if fail else
                build_saving_throw_roll_payload(sheet, player.player_key, ability))
        roll.roller = player.player_key
        roll.label = f"{label} · DC 10 · {roll.label}"
        roll.testDifficultyClass = 10
        roll.exposureAfterSave = updated
        if fail or roll.automaticSaveFailure:
            return await store_roll(room, roll, operations)
        return await finish_test(room, sheet, roll, operations)

    if sheet.askBeforeSave and not condition_saving_throw_forced_failure_conditions(sheet, ability):
        return offer_save(room, SaveRequest(sheet, ability, 10, label), decide)
    return await decide(False)


async def finish_save(room, roll, operations):
    sheet = next(s for s in operations.all_sheets(room) if s.id == roll.sheetId)
    room.exposures[sheet.id] = roll.exposureAfterSave
    roll = replace(roll, exposureAfterSave=None)
    return await finish_exhaustion_save(room, sheet, roll, operations)


async def finish_exhaustion_save(room, sheet, roll, operations):
    if not roll.testSucceeded:
        if condition_immunity_blocks(sheet, ConditionType.EXHAUSTION):
            roll.label += " · immune to Exhaustion"
        elif sheet.exhaustionLevel >= 6:
            # A DM can clear Dead without reducing Exhaustion. Preserve that correction.
            roll.label += " · Exhaustion unchanged · 6 total"
        else:
            total = sheet.exhaustionLevel + 1
            update_exhaustion_state(room, sheet, total, operations.state_persistence)
            roll.label += f" · +1 Exhaustion · {total} total"
            if total == 6:
                roll.label += " · Dead"
    await operations.broadcast_sheets(room)
    await operations.broadcast_room(room)
    return await log_dice(room, roll, operations)


async def march_save(room, player, sheet, operations):
    """Resolve one durable obligation, retaining it until the final kept die."""
    dc = room.rest_progress.march_dc
    label = f"Extended travel · hour {dc - 2}"

    async def commit(roll):
        progress = room.rest_progress
        room.rest_progress = replace(progress, revision=uuid4().hex, marchSaves=progress.marchSaves[1:])
        return await finish_exhaustion_save(room, sheet, roll, operations)

    return await environmental_save(room, player, sheet, operations, dc, label, commit)


async def environmental_save(room, player, sheet, operations, dc, label, commit, *,
                             ability=AbilityType.CONSTITUTION, advantage=False, disadvantage_source=None):

    async def decide(fail):
        roll = (voluntary_save(sheet, ability, dc, label) if fail else
                build_saving_throw_roll_payload(sheet, player.player_key, ability, extra_advantage=advantage,
                                                disadvantage_source=disadvantage_source))
        roll.roller = player.player_key
        roll.label = f"{label} · DC {dc} · {roll.label}"
        roll.testDifficultyClass = dc
        if fail or roll.automaticSaveFailure:
            return await commit(roll)
        return await finish_test(room, sheet, roll, operations, continuation=commit)

    if sheet.askBeforeSave and not condition_saving_throw_forced_failure_conditions(sheet, ability):
        return offer_save(room, SaveRequest(sheet, ability, dc, label), decide)
    return await decide(False)


async def temperature(room, player, sheet, interval, operations):
    if interval.outcome:
        room.temperatures[sheet.id] = interval.state
        record_event(room, player, sheet.id, "temperature", f"{sheet.name} · {interval.label} · {interval.outcome}")
        await operations.broadcast_sheets(room)
        return {"outcome": interval.outcome}

    async def commit(roll):
        room.temperatures[sheet.id] = interval.state
        return await finish_exhaustion_save(room, sheet, roll, operations)

    return await environmental_save(room, player, sheet, operations, interval.dc, interval.label, commit,
                                   advantage=interval.advantage, disadvantage_source=interval.disadvantage)
