"""Post-roll exchanges in DM setup. Only the accepted order is durable."""
from dataclasses import dataclass
from uuid import uuid4

from pydantic import BaseModel, StrictBool

from dnd_board.application.room_state import Room
from dnd_board.character_sheet import CharacterSheet, ConditionType
from dnd_board.rules.encounter import EncounterParticipant
from dnd_board.rules.shared.condition_effects import incapacitating_conditions
from dnd_board.rules.shared.effects import CalculationType, ModifierOperation, ModifierScope


def advantage_features(sheet: CharacterSheet) -> list[str]:
    return [
        feature.name for feature in sheet.features if feature.mechanics and any(
            mod.calculation == CalculationType.INITIATIVE and mod.operation == ModifierOperation.ADVANTAGE
            and mod.scope == ModifierScope.OWNER and not mod.predicates
            for mod in feature.mechanics.passiveModifiers
        )
    ]


def eligible(sheet: CharacterSheet) -> bool:
    active = set(sheet.conditions) - set(sheet.suppressedConditions)
    return not active.intersection((*incapacitating_conditions, ConditionType.DEAD))


def swap_source(sheet: CharacterSheet) -> str | None:
    return next((f.name for f in sheet.features if f.mechanics and f.mechanics.initiativeSwap), None)


@dataclass(frozen=True)
class InitiativeDraft:
    id: str
    totals: dict[str, int]
    holders: set[str]
    available: set[str]


class Exchange(BaseModel):
    holder: str
    ally: str
    willing: StrictBool


class ExchangedOrder(BaseModel):
    participants: list[EncounterParticipant]
    draft: str
    swaps: list[Exchange]


def finish_roll(room: Room, sheets: dict[str, CharacterSheet], results: list[dict]) -> None:
    room.initiative_draft = None
    if room.encounter:
        return
    totals = {row["participantId"]: row["total"] for row in results}
    available = {key for key in totals if eligible(sheets[key])}
    holders = {key for key in available if swap_source(sheets[key])}
    if not holders or len(available) < 2:
        return
    draft = InitiativeDraft(uuid4().hex, totals, holders, available)
    room.initiative_draft = draft
    for row in results:
        key = row["participantId"]
        if key in holders:
            row["swap"] = dict(draft=draft.id, source=swap_source(sheets[key]),
                               allies=[other for other in totals if other in available and other != key])


def validate_order(room: Room, request: ExchangedOrder, sheets: dict[str, CharacterSheet]) -> None:
    draft = room.initiative_draft
    if not draft or request.draft != draft.id or not request.swaps or room.encounter:
        raise ValueError("Check the latest Initiative roll")
    totals = draft.totals.copy()
    remaining = draft.holders.copy()
    for swap in request.swaps:
        a, b = swap.holder, swap.ally
        if (not swap.willing or a == b or a not in remaining or b not in draft.available
                or a not in sheets or b not in sheets or not swap_source(sheets[a])
                or not eligible(sheets[a]) or not eligible(sheets[b])):
            raise ValueError("Confirm a willing ally and check both combatants before swapping Initiative")
        remaining.remove(a)
        totals[a], totals[b] = totals[b], totals[a]
    if len(request.participants) != len(totals) or {p.participantId: p.initiative for p in request.participants} != totals:
        raise ValueError("The roster or totals changed. Roll Initiative again or enter the order manually")
