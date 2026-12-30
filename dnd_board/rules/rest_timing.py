"""SRD pp. 185, 187. One DM-confirmed stretch of uninterrupted rest at a time."""
from dataclasses import dataclass
from enum import StrEnum

from dnd_board.character_sheet import RestType


class Interruption(StrEnum):
    INITIATIVE = "initiative"
    DAMAGE = "damage"
    SPELL = "spell"
    EXERTION = "exertion"


CAUSES = {
    Interruption.INITIATIVE: "Rolled Initiative",
    Interruption.DAMAGE: "Took damage",
    Interruption.SPELL: "Cast a non-cantrip",
    Interruption.EXERTION: "One hour of exertion",
}


@dataclass(frozen=True)
class RestProgress:
    revision: str = "initial"
    minutes: int = 0
    interruptions: int = 0
    participants: tuple[str, ...] = ()

    @property
    def remaining(self):
        return 480 + 60 * self.interruptions - self.minutes


@dataclass(frozen=True)
class RestPlan:
    benefit: RestType | None
    elapsed: int
    progress: RestProgress
    note: str = ""


def plan(current: RestProgress, kind: RestType, revision: str, participants: tuple[str, ...],
         cause: Interruption | None, minutes: int | None, resume: bool, abandon: bool) -> RestPlan:
    long = kind == RestType.LONG_REST
    if current.interruptions and not long:
        raise ValueError("Complete or end the resumed Long Rest first")
    reset = RestProgress(revision)
    if abandon:
        if not current.interruptions or cause or minutes is not None or resume:
            raise ValueError("Choose a resumed Long Rest to end")
        return RestPlan(None, 0, reset, "Long Rest ended without further recovery")
    remaining = current.remaining if long else 60
    if not cause:
        if minutes is not None or resume:
            raise ValueError("Select the interruption")
        return RestPlan(kind, remaining, reset)
    if not long and (resume or cause == Interruption.EXERTION):
        raise ValueError("Only Long Rests allow resumption or the exertion trigger")
    if minutes is None or not 0 <= minutes < remaining:
        raise ValueError(f"Enter 0 to {remaining - 1} completed minutes before the interruption")
    # A previous segment already received its benefits. Count only fresh minutes.
    benefit = RestType.SHORT_REST if long and minutes >= 60 else None
    note = f"{'Long' if long else 'Short'} Rest interrupted · {CAUSES[cause]} · {minutes} min rested"
    if resume:
        reset = RestProgress(revision, current.minutes + minutes, current.interruptions + 1, participants)
        note += f" · Resumed immediately · {reset.remaining} min remaining"
    return RestPlan(benefit, minutes, reset, note)
