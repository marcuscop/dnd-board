"""Table-declared geometry for ordinary movement, SRD 5.2.1 pp. 14, 86."""
from dataclasses import dataclass
from enum import StrEnum

from dnd_board.application.action_service import ActionServiceError
from dnd_board.application.character_state_service import update_condition_state
from dnd_board.application.history import record_event
from dnd_board.character_sheet import CharacterSheet, ConditionType, CreatureSize, condition_immunity_blocks


class Passage(StrEnum):
    ORDINARY = "ordinary"
    ALLY = "ally"
    INCAPACITATED = "incapacitated"
    NIMBLENESS = "nimbleness"


@dataclass(frozen=True)
class Space:
    mover: str = ""
    occupant: str = ""
    passage: Passage = Passage.ORDINARY
    stop: bool = False

    def sizes(self, sheet: CharacterSheet) -> tuple[CreatureSize, CreatureSize]:
        try:
            mover = CreatureSize[self.mover.upper()]
            other = CreatureSize[self.occupant.upper()]
        except KeyError:
            raise ActionServiceError(400, "Confirm both creature sizes") from None
        if sheet.creatureSize and sheet.creatureSize != mover:
            raise ActionServiceError(409, "Check the mover’s current size")
        return mover, other

    def crossing(self, sheet: CharacterSheet) -> tuple[str, bool]:
        mover, other = self.sizes(sheet)
        if self.stop:
            raise ActionServiceError(409, "Cannot willingly stop in another creature’s space")
        gap = other.value - mover.value
        free = other == CreatureSize.TINY or self.passage == Passage.ALLY
        if self.passage == Passage.NIMBLENESS and gap < 1:
            raise ActionServiceError(409, "Halfling Nimbleness requires a larger occupant")
        if not free and self.passage == Passage.ORDINARY and abs(gap) < 2:
            raise ActionServiceError(409, "No ordinary passage through this space")
        return f"{mover.name.title()} passing through {other.name.title()} ({self.passage})", not free

    def end_turn(self, room, player, sheet, persistence):
        mover, other = self.sizes(sheet)
        prone = ConditionType.PRONE
        if mover == CreatureSize.TINY or mover.value > other.value:
            result = "no Prone from sharing"
        elif condition_immunity_blocks(sheet, prone):
            result = "immune to Prone"
        elif prone in sheet.conditions:
            result = "already Prone"
        else:
            update_condition_state(room, sheet, prone, True, persistence)
            result = "fell Prone"
        record_event(room, player, sheet.id, "movement",
                     f"{sheet.name} · ended turn sharing space ({mover.name.title()} with {other.name.title()}) · {result}")
