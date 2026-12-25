"""Stage Short Rest dice without applying healing or recovery during a decision."""
from collections.abc import Awaitable, Callable
from time import time_ns
from typing import Any

from dnd_board.application.inspiration import offer_inspiration
from dnd_board.application.room_state import PendingRest, Room
from dnd_board.character_sheet import (
    CharacterSheet, RollPayload, RollResolutionMode, RollSource, SheetSectionType, dice_formula, enum_key,
)
from dnd_board.rules.rest import draw_hit_dice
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
            die, dice = draw_hit_dice(spend)
            key = enum_key(spend.resource)
            roll = RollPayload(
                id=f"{rest.id}-{sheet.id}-{key}", sheetId=sheet.id, tokenId=sheet.tokenId,
                roller=sheet.owner, source=RollSource(SheetSectionType.RESOURCES, key, "shortRest"),
                sourceLabel="Short Rest", label="Hit Dice", resolution=RollResolutionMode.NONE,
                iconUrl=None, dice=list(dice), diceType=die, die=dice_formula(len(dice), die),
                modifier=0, modifierBreakdown=[], total=sum(dice), createdAt=time_ns(),
            )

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
