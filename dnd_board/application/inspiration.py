"""Hold a rolled result before it changes the world or triggers another reaction."""
from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from typing import Any, TYPE_CHECKING
from uuid import uuid4

from dnd_board.application.resource_service import spend_sheet_resources
from dnd_board.character_sheet import CharacterSheet, RollPayload, RollResolutionMode
from dnd_board.rules.shared import inspiration
from dnd_board.rules.shared.resources import ResourceCost, ResourceId

if TYPE_CHECKING:
    from dnd_board.application.room_state import Room


Resume = Callable[[RollPayload], Awaitable[dict[str, Any]]]


@dataclass
class PendingInspiration:
    id: str
    sheet: CharacterSheet
    roll: RollPayload
    resume: Resume

    def public(self) -> dict[str, Any]:
        label = self.roll.label
        if self.roll.source.actionId == "concentration-save":
            label += f" · {self.roll.total} vs DC {self.roll.testDifficultyClass}"
            if self.roll.die in ("2d20kh1", "2d20kl1"):
                label += " · Advantage" if self.roll.die == "2d20kh1" else " · Disadvantage"
        return dict(id=self.id, sheetId=self.sheet.id, label=label,
                    dice=inspiration.options(self.roll))


def available(room: Room, sheet: CharacterSheet) -> bool:
    tracker = next((t for t in sheet.resources if t.resource == ResourceId.HEROIC_INSPIRATION), None)
    return tracker is not None and room.resource_uses.get(sheet.tokenId, {}).get(tracker.id, tracker.currentUses) > 0


async def offer_outgoing_inspiration(room: Room, sheet: CharacterSheet, roll: RollPayload, resume: Resume):
    # A distraction can add a die or cancel Disadvantage. Wait for the target
    # before offering a choice that might otherwise spend a reroll on a lost die.
    # The DM can correct allies before a card is dropped.
    distracted = room.encounter and any(
        sheet.id not in (state.participantId, grant.target)
        for state in room.encounter.participantStates for grant in state.attackHelp)
    nearby = roll.nearbyEnemy or (room.selection and room.selection.actor == sheet.id and room.selection.nearbyEnemy)
    if (roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS
            and (distracted or nearby) and available(room, sheet)):
        return await resume(replace(roll, inspirationAtTarget=True))
    return await offer_inspiration(room, sheet, roll, resume) or await resume(roll)


async def offer_inspiration(room: Room, sheet: CharacterSheet, roll: RollPayload, resume: Resume):
    if not available(room, sheet) or not inspiration.options(roll):
        return None
    if room.pending_inspiration is not None:
        raise RuntimeError("Finish the pending Inspiration decision first")
    pending = PendingInspiration(uuid4().hex, sheet, roll, resume)
    room.pending_inspiration = pending
    return {"roomId": room.id, "inspiration": pending.public()}


async def finish_inspiration(room: Room, pending: PendingInspiration, sheet: CharacterSheet, index: int | None):
    roll = pending.roll
    if index is not None:
        roll = inspiration.reroll(roll, index)
        spent = spend_sheet_resources(room, sheet, (ResourceCost(ResourceId.HEROIC_INSPIRATION),))
        roll.resourcesSpent = [*(roll.resourcesSpent or []),
                               *(replace(update, ownerSheetId=sheet.id) for update in spent)]
    # The continuation can produce another roll for a different character.
    room.pending_inspiration = None
    return await pending.resume(roll)


def single_die(sheet: CharacterSheet, label: str, sides: int, value: int, modifier: int = 0) -> RollPayload:
    from time import time_ns
    from dnd_board.character_sheet import DiceType, RollResolutionMode, RollSource, SheetSectionType

    return RollPayload(
        id=uuid4().hex, sheetId=sheet.id, tokenId=sheet.tokenId, roller=sheet.owner,
        source=RollSource(SheetSectionType.ABILITY_SCORES, sheet.id, "roll"),
        sourceLabel=sheet.name, label=label, iconUrl=None, resolution=RollResolutionMode.NONE,
        dice=[value], diceType=DiceType(sides), die=f"d{sides}", modifier=modifier, modifierBreakdown=[],
        total=value + modifier, createdAt=time_ns(),
    )


def award_targets(room: Room, sheets: list[CharacterSheet]) -> list[CharacterSheet]:
    from dnd_board.character_sheet import TokenKind

    return [sheet for sheet in sheets if sheet.kind == TokenKind.CHARACTER and not available(room, sheet)
            and any(r.resource == ResourceId.HEROIC_INSPIRATION for r in sheet.resources)]


def give_inspiration(room: Room, sheet: CharacterSheet) -> None:
    tracker = next(r for r in sheet.resources if r.resource == ResourceId.HEROIC_INSPIRATION)
    room.resource_uses.setdefault(sheet.tokenId, {})[tracker.id] = 1


@dataclass(frozen=True)
class InspirationAward:
    sheet_id: str
    turn_feature: str | None = None


def offer_turn_award(room: Room, sheet: CharacterSheet) -> bool:
    if not award_targets(room, [sheet]):
        return False
    for feature in sheet.features:
        if feature.mechanics and feature.mechanics.optionalTurnStartInspiration:
            room.inspiration_awards[uuid4().hex] = InspirationAward(sheet.id, feature.name)
            return True
    return False


def queue_excess(room: Room, sheet: CharacterSheet, sheets: list[CharacterSheet]) -> str:
    if not award_targets(room, sheets):
        return f"{sheet.name} already has Heroic Inspiration. No eligible party member remains."
    room.inspiration_awards[uuid4().hex] = InspirationAward(sheet.id)
    return f"{sheet.name} received excess Heroic Inspiration"


def visible_awards(room: Room, sheets: list[CharacterSheet], player_key: str, dm: bool) -> list[dict]:
    if not room.inspiration_awards:
        return []
    targets = [dict(sheetId=s.id, name=s.name) for s in award_targets(room, sheets)]
    return [
        dict(id=key, sheetId=sheet.id, name=sheet.name, turnFeature=award.turn_feature,
             targets=[] if award.turn_feature else targets)
        for key, award in room.inspiration_awards.items()
        for sheet in sheets if sheet.id == award.sheet_id and (dm or sheet.owner == player_key)
    ]
