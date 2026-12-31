"""Move selected existing holds. SRD pp. 87, 182 and decision 116."""
from dataclasses import dataclass

from pydantic import BaseModel, Field

from dnd_board.application.action_service import ActionServiceError
from dnd_board.character_sheet import CharacterSheet, ConditionType, CreatureSize
from dnd_board.rules.feats import GeneralFeatType, has_general_feat


@dataclass(frozen=True)
class Transport:
    label: str = ""
    charges: int = 0
    mover: str = ""


def size(sheet: CharacterSheet, declared: str) -> CreatureSize:
    try:
        value = CreatureSize[declared.upper()]
    except KeyError:
        raise ActionServiceError(400, "Confirm each creature’s size") from None
    if sheet.creatureSize and value != sheet.creatureSize:
        raise ActionServiceError(409, "Check current creature sizes")
    return value


class Holds(BaseModel, extra="forbid"):
    mover: str
    passengers: dict[str, str] = Field(min_length=1)

    def quote(self, actor: CharacterSheet, visible: list[CharacterSheet]) -> Transport:
        mover = size(actor, self.mover)
        held = {g.targetId for g in actor.grapples if g.sourceId == actor.id}
        wrestler = has_general_feat(actor, GeneralFeatType.GRAPPLER)
        labels = []
        charges = 0
        for key, declared in self.passengers.items():
            target = next((s for s in visible if s.id == key), None)
            if (key not in held or not target or ConditionType.GRAPPLED not in target.conditions
                    or ConditionType.GRAPPLED in target.suppressedConditions):
                raise ActionServiceError(409, "Check current holds")
            other = size(target, declared)
            gap = mover.value - other.value
            if other == CreatureSize.TINY or gap >= 2:
                reason = "size exemption"
            elif wrestler and gap >= 0:
                reason = "Fast Wrestler"
            else:
                reason = "+1 ft per foot"
                charges += 1
            labels.append(f"{target.name} ({other.name.title()}, {reason})")
        return Transport(f"{mover.name.title()} moving " + ", ".join(labels), charges, mover.name)
