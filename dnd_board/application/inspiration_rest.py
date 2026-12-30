"""Stage Short Rest dice without applying healing or recovery during a decision."""
from collections.abc import Awaitable, Callable
from time import time_ns
from uuid import uuid4
from typing import Any

from dnd_board.application.inspiration import offer_inspiration
from dnd_board.application.rest_service import rest_name
from dnd_board.application.room_state import PendingRest, Room
from dnd_board.character_sheet import (
    HIT_DIE_RESOURCES, ability_modifier, CharacterSheet, RollPayload, RollResolutionMode, RollSource, SheetSectionType, dice_formula, enum_key,
)
from dnd_board.rules.rest import HitDieSpend, apply_hit_dice, draw_hit_dice, validate_hit_die_spends
from dnd_board.rules.shared.resources import ResourceId


RestRolls = dict[str, dict[ResourceId, RollPayload]]


async def stage_hit_dice(
    room: Room,
    sheets: list[CharacterSheet],
    rest: PendingRest,
    commit: Callable[[RestRolls], Awaitable[dict[str, Any]]],
) -> dict[str, Any] | None:
    """Offer each group as rolled. Keeping one group leaves later groups eligible."""
    rolls: RestRolls = {}
    groups = ((sheet, spend) for sheet in sheets for spend in rest.hitDiceBySheet.get(sheet.id, []))

    async def advance():
        for sheet, spend in groups:
            roll = hit_die_roll(sheet, spend)

            async def resume(chosen: RollPayload):
                rolls[sheet.id][spend.resource] = chosen
                await advance()
                # Only the initial DM request should receive the DM's sheet projection.
                return {"roomId": room.id}

            rolls.setdefault(sheet.id, {})[spend.resource] = roll
            if await offer_inspiration(room, sheet, roll, resume):
                return None
        return await commit(rolls)

    return await advance()


def hit_die_roll(sheet: CharacterSheet, spend: HitDieSpend) -> RollPayload:
    die, dice = draw_hit_dice(spend)
    key = enum_key(spend.resource)
    return RollPayload(
        id=uuid4().hex, sheetId=sheet.id, tokenId=sheet.tokenId,
        roller=sheet.owner, source=RollSource(SheetSectionType.RESOURCES, key, "shortRest"),
        sourceLabel="Short Rest", label="Hit Dice", resolution=RollResolutionMode.NONE,
        iconUrl=None, dice=list(dice), diceType=die, die=dice_formula(len(dice), die),
        modifier=0, modifierBreakdown=[], total=sum(dice), createdAt=time_ns(),
    )


def has_dice(sheet: CharacterSheet) -> bool:
    return any(r.resource in HIT_DIE_RESOURCES.values() and r.currentUses > 0 for r in sheet.resources)


def results(sheet: CharacterSheet, chosen: list[tuple[ResourceId, RollPayload]]):
    return apply_hit_dice(sheet, [(key, tuple(roll.dice)) for key, roll in chosen])


def dice_choice(rest: PendingRest | None, sheets: list[CharacterSheet], viewer: str):
    if not rest or not rest.diceChoice:
        return None
    sheet = next((s for s in sheets if s.id == rest.diceQueue[0]), None)
    if not sheet or viewer not in ("dm", sheet.owner):
        return None
    hp, history = results(sheet, rest.diceResults.get(sheet.id, []))
    remaining = {row.resource: row.remaining for row in history}
    sizes = {resource: size for size, resource in HIT_DIE_RESOURCES.items()}
    return {
        "id": rest.diceChoice, "sheetId": sheet.id, "name": rest_name(sheet, sheets),
        "hp": hp, "maximum": sheet.hp.max, "modifier": ability_modifier(sheet.abilityScores.constitution),
        "pools": [{"resource": enum_key(r.resource), "size": sizes[r.resource],
                   "left": remaining.get(r.resource, r.currentUses)}
                  for r in sheet.resources if r.resource in sizes],
        "history": [{"size": h.die.value, "value": h.rolls[0], "restored": h.hitPointsRestored}
                    for h in history],
    }


async def choose_die(room: Room, sheet: CharacterSheet, key: ResourceId):
    rest = room.pending_rest
    chosen = rest.diceResults.get(sheet.id, [])
    spend = HitDieSpend(key, 1)
    validate_hit_die_spends(sheet, [HitDieSpend(key, 1 + sum(k == key for k, _ in chosen))])
    roll = hit_die_roll(sheet, spend)
    rest.diceChoice = None

    async def keep(final):
        # A rejected response may have restored a copy of the pending rest.
        current = room.pending_rest
        current.diceResults.setdefault(sheet.id, []).append((key, final))
        current.diceChoice = uuid4().hex
        return {"roomId": room.id}

    if not await offer_inspiration(room, sheet, roll, keep):
        await keep(roll)
