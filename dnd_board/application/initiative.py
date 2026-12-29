"""Post-roll exchanges in DM setup. Only the accepted order is durable."""
from dataclasses import dataclass, replace
from uuid import uuid4

from pydantic import BaseModel, StrictBool, StrictInt

from dnd_board.application.room_state import Room
from dnd_board.character_sheet import CharacterSheet, ConditionType
from dnd_board.rules.equipment import held_advantages
from dnd_board.rules.encounter import EncounterParticipant, OpeningTurn
from dnd_board.rules.shared.condition_effects import incapacitating_conditions
from dnd_board.rules.shared.effects import CalculationType, ModifierOperation, ModifierScope


def advantage_features(sheet: CharacterSheet) -> list[str]:
    return [
        feature.name for feature in sheet.features if feature.mechanics and any(
            mod.calculation == CalculationType.INITIATIVE and mod.operation == ModifierOperation.ADVANTAGE
            and mod.scope == ModifierScope.OWNER and not mod.predicates
            for mod in feature.mechanics.passiveModifiers
        )
    ] + [name for name, rule in held_advantages(sheet) if rule.initiative]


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


class TableRolls(BaseModel, extra="forbid"):
    tableTotals: dict[str, StrictInt]
    rolled: list[str]
    turnId: str | None = None

    def results(self, room: Room, sheets: dict[str, CharacterSheet]) -> list[dict]:
        if self.turnId != (room.encounter.turnId if room.encounter else None):
            raise ValueError("Reopen setup to record rolls for the current turn")
        if (not self.rolled or len(set(self.rolled)) != len(self.rolled)
                or not set(self.rolled) <= self.tableTotals.keys() <= sheets.keys()):
            raise ValueError("Select the combatants who rolled and check their totals")
        return [dict(participantId=key, total=value, tableRoll=key in self.rolled)
                for key, value in self.tableTotals.items()]


class Exchange(BaseModel):
    holder: str
    ally: str
    willing: StrictBool


class ExchangedOrder(BaseModel):
    participants: list[EncounterParticipant]
    draft: str
    swaps: list[Exchange]


def finish_roll(room: Room, sheets: dict[str, CharacterSheet], results: list[dict], rolled: set[str]) -> None:
    room.initiative_draft = None
    if room.encounter:
        return
    totals = {row["participantId"]: row["total"] for row in results}
    available = {key for key in rolled if eligible(sheets[key])}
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


def opening_turns(ordered: tuple[EncounterParticipant, ...], sheets: dict[str, CharacterSheet],
                  sequence: list[str] | None) -> tuple[OpeningTurn, ...]:
    """The first occurrence is the regular slot. The DM orders equal counts."""
    if sequence is None:
        return ()
    ids = [p.participantId for p in ordered]
    totals = {p.participantId: p.initiative for p in ordered}
    if list(dict.fromkeys(sequence)) != ids:
        raise ValueError("Check the first-round roster and regular turn order")
    seen = set()
    turns = []
    counts = []
    for key in sequence:
        if key not in seen:
            seen.add(key)
            counts.append(totals[key])
            continue
        penalty = next((f.mechanics.firstRoundTurnPenalty for f in sheets[key].features
                        if f.mechanics and f.mechanics.firstRoundTurnPenalty), None)
        if not penalty or any(turn.participantId == key for turn in turns):
            raise ValueError("This participant cannot take another first-round turn")
        counts.append(totals[key] - penalty)
        turns.append(OpeningTurn(key, penalty, len(seen)))
    if list(totals.values()) == sorted(totals.values(), reverse=True) and counts != sorted(counts, reverse=True):
        raise ValueError("Check the Initiative count of each extra turn")
    return tuple(turns)


def revised_turns(previous: tuple[EncounterParticipant, ...], turns: tuple[OpeningTurn, ...],
                  ordered: tuple[EncounterParticipant, ...]) -> tuple[OpeningTurn, ...]:
    """Preserve accepted ties when filtering. Reposition surviving grants after corrections."""
    if not turns or previous == ordered:
        return turns
    totals = {p.participantId: p.initiative for p in ordered}
    filtered = tuple(p for p in previous if p.participantId in totals)
    revised = []
    for turn in turns:
        if turn.participantId not in totals:
            continue
        if filtered == ordered:
            after = sum(p.participantId in totals for p in previous[:turn.after])
        else:
            score = totals[turn.participantId] - turn.penalty
            first = list(totals).index(turn.participantId)
            after = next((i for i, p in enumerate(ordered) if i > first and p.initiative < score), len(ordered))
        revised.append(replace(turn, after=after))
    if filtered == ordered:
        return tuple(revised)
    return tuple(sorted(revised, key=lambda turn: (turn.after, turn.penalty - totals[turn.participantId])))
