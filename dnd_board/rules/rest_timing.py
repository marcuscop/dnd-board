"""SRD pp. 185, 187. One DM-confirmed stretch of uninterrupted rest at a time."""
from dataclasses import dataclass, field, replace
from enum import StrEnum

from dnd_board.character_sheet import RestType


LONG_REST_INTERVAL = 16 * 60 * 60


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
    waitSeconds: dict[str, int] = field(default_factory=dict)

    def advance(self, seconds: int, revision: str) -> "RestProgress":
        waits = {key: left - seconds for key, left in self.waitSeconds.items() if left > seconds}
        return replace(self, revision=revision, waitSeconds=waits)

    def set_interval(self, participants: tuple[str, ...], elapsed: int, revision: str) -> "RestProgress":
        if not 0 <= elapsed <= LONG_REST_INTERVAL // 60:
            raise ValueError("Enter 0 to 960 whole minutes since the previous Long Rest")
        waits = self.waitSeconds.copy()
        for key in participants:
            if elapsed * 60 == LONG_REST_INTERVAL:
                waits.pop(key, None)
            else:
                waits[key] = LONG_REST_INTERVAL - elapsed * 60
        return replace(self, revision=revision, waitSeconds=waits)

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
    if long and not current.interruptions and any(current.waitSeconds.get(key) for key in participants):
        raise ValueError("Wait 16 hours after the last Long Rest or correct the elapsed time first")
    reset = RestProgress(revision, waitSeconds=current.waitSeconds)
    if abandon:
        if not current.interruptions or cause or minutes is not None or resume:
            raise ValueError("Choose a resumed Long Rest to end")
        return RestPlan(None, 0, reset, "Long Rest ended without further recovery")
    remaining = current.remaining if long else 60
    if not cause:
        if minutes is not None or resume:
            raise ValueError("Select the interruption")
        reset = reset.advance(remaining * 60, revision)
        if long:
            reset = reset.set_interval(participants, 0, revision)
        return RestPlan(kind, remaining, reset)
    if not long and (resume or cause == Interruption.EXERTION):
        raise ValueError("Only Long Rests allow resumption or the exertion trigger")
    if minutes is None or not 0 <= minutes < remaining:
        raise ValueError(f"Enter 0 to {remaining - 1} completed minutes before the interruption")
    # A previous segment already received its benefits. Count only fresh minutes.
    benefit = RestType.SHORT_REST if long and minutes >= 60 else None
    note = f"{'Long' if long else 'Short'} Rest interrupted · {CAUSES[cause]} · {minutes} min rested"
    if resume:
        reset = replace(reset, minutes=current.minutes + minutes, interruptions=current.interruptions + 1,
                        participants=participants)
        note += f" · Resumed immediately · {reset.remaining} min remaining"
    return RestPlan(benefit, minutes, reset.advance(minutes * 60, revision), note)
