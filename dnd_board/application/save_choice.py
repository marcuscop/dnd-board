"""Pause before drawing any dice for a player-controlled saving throw."""
from __future__ import annotations

from collections.abc import Awaitable, Callable, Generator
from dataclasses import dataclass
from time import time_ns
from typing import Any, TYPE_CHECKING
from uuid import uuid4

from dnd_board.character_sheet import (
    AbilityRollType, AbilityType, CharacterSheet, D20TestType, DiceType, RollPayload,
    RollResolutionMode, RollSource, SheetSectionType, enum_key, enum_label,
)

if TYPE_CHECKING:
    from dnd_board.application.room_state import Room


@dataclass(frozen=True)
class SaveRequest:
    sheet: CharacterSheet
    ability: AbilityType | None
    dc: int | None
    label: str
    abilities: tuple[AbilityType, ...] = ()
    knockout: bool = False


@dataclass(frozen=True)
class PendingSave:
    id: str
    request: SaveRequest
    resume: Callable[[bool, AbilityType], Awaitable[dict[str, Any]]]

    def public(self):
        request = self.request
        if request.knockout:
            return dict(id=self.id, sheetId=request.sheet.id, name=request.sheet.name,
                        label=request.label, knockout=True)
        if request.abilities:
            return dict(id=self.id, sheetId=request.sheet.id, name=request.sheet.name,
                        label=request.label, dc=request.dc, abilities=[enum_key(a) for a in request.abilities])
        return dict(id=self.id, sheetId=request.sheet.id, name=request.sheet.name,
                    label=f"{request.label} · {enum_label(request.ability)} save", dc=request.dc)


def choose_failure(sheet, ability, dc, label) -> Generator[SaveRequest, bool, bool]:
    if not sheet.askBeforeSave:
        return False
    return (yield SaveRequest(sheet, ability, dc, label))


def offer_save(room: Room, request: SaveRequest, resume):
    if room.pending_save is not None:
        raise RuntimeError("Finish the current saving throw first")
    async def decide(fail: bool, ability: AbilityType):
        if request.abilities:
            return await resume(fail, ability)
        return await resume(fail)

    room.pending_save = PendingSave(uuid4().hex, request, decide)
    return {"roomId": room.id, "saveChoice": room.pending_save.public()}


def voluntary_save(sheet: CharacterSheet, ability: AbilityType, dc: int | None, label: str) -> RollPayload:
    return failed_save(sheet, ability, dc, label, automatic=False)


def failed_save(sheet: CharacterSheet, ability: AbilityType, dc: int | None, label: str, *, automatic: bool) -> RollPayload:
    reason = "Automatic failure" if automatic else "Voluntary failure"
    return RollPayload(
        id=uuid4().hex, sheetId=sheet.id, tokenId=sheet.tokenId, roller=sheet.owner,
        source=RollSource(SheetSectionType.ABILITY_SCORES, enum_key(ability), enum_key(AbilityRollType.SAVE)),
        sourceLabel=label, label=f"{enum_label(ability)} Save · {reason}",
        resolution=RollResolutionMode.NONE, iconUrl=None, dice=[], diceType=DiceType.D20,
        die="d20", modifier=0, modifierBreakdown=[], total=0, createdAt=time_ns(),
        d20TestType=D20TestType.SAVING_THROW, testDifficultyClass=dc,
        voluntarySaveFailure=None if automatic else True, automaticSaveFailure=True if automatic else None,
    )
