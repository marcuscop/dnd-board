"""SRD pp. 185, 187. One DM-confirmed stretch of uninterrupted rest at a time."""
from dataclasses import dataclass, field, replace
from enum import StrEnum

from dnd_board.character_sheet import RestType
from dnd_board.rules.journey import Stage, SustainedTravel


ROUND_SECONDS = 6
MINUTE_SECONDS = 60
HOUR_SECONDS = 60 * MINUTE_SECONDS
LONG_REST_INTERVAL = 16 * HOUR_SECONDS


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
    lightMinutes: dict[str, int] = field(default_factory=dict)
    meditationMinutes: int | None = None
    trackedSeconds: int = 0
    stage: Stage | None = None
    mountMinutes: int = 60
    waterMinutes: int = 0
    travelMinutes: dict[str, int] = field(default_factory=dict)
    marchSaves: tuple[str, ...] = ()
    sustainedTravel: SustainedTravel | None = None

    @property
    def march_dc(self) -> int:
        return 10 + self.travelMinutes[self.marchSaves[0]] // 60 - 8

    def advance(self, seconds: int, revision: str) -> "RestProgress":
        waits = {key: left - seconds for key, left in self.waitSeconds.items() if left > seconds}
        return replace(self, revision=revision, waitSeconds=waits, trackedSeconds=self.trackedSeconds + seconds)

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
        return (self.meditationMinutes or 480) + 60 * self.interruptions - self.minutes


@dataclass(frozen=True)
class RestPlan:
    benefit: RestType | None
    elapsed: int
    progress: RestProgress
    note: str = ""


def plan(current: RestProgress, kind: RestType, revision: str, participants: tuple[str, ...],
         cause: Interruption | None, minutes: int | None, resume: bool, abandon: bool,
         *, knockout_seconds: int = 0, meditation: int | None = None, light: dict[str, int] | None = None) -> RestPlan:
    if current.stage:
        raise ValueError("Finish or cancel travel before resting")
    long = kind == RestType.LONG_REST
    if knockout_seconds and (long or cause or abandon or not 0 < knockout_seconds <= HOUR_SECONDS):
        raise ValueError("Count knockout time only for a completed Short Rest")
    if (not long or abandon) and (light is not None or meditation):
        raise ValueError("Sleep and light activity require a Long Rest stretch")
    if current.interruptions and not long:
        raise ValueError("Complete or end the resumed Long Rest first")
    if long and not current.interruptions and any(current.waitSeconds.get(key) for key in participants):
        raise ValueError("Wait 16 hours after the last Long Rest or correct the elapsed time first")
    reset = RestProgress(revision, waitSeconds=current.waitSeconds, trackedSeconds=current.trackedSeconds,
                         mountMinutes=current.mountMinutes, travelMinutes=current.travelMinutes,
                         sustainedTravel=current.sustainedTravel, waterMinutes=current.waterMinutes)
    if abandon:
        if not current.interruptions or cause or minutes is not None or resume:
            raise ValueError("Choose a resumed Long Rest to end")
        return RestPlan(None, 0, reset, "Long Rest ended without further recovery")
    if current.interruptions and meditation != current.meditationMinutes:
        raise ValueError("Keep the same rest method when resuming")
    if meditation and light is not None:
        raise ValueError("Confirm uninterrupted meditation separately from light activity")
    remaining = replace(current, meditationMinutes=meditation).remaining if long else 60
    if not cause:
        if minutes is not None or resume:
            raise ValueError("Select the interruption")
        added = remaining * MINUTE_SECONDS - knockout_seconds
        reset = reset.advance(added, revision)
        if knockout_seconds:
            note = f"Knockout Short Rest · {knockout_seconds} s previously recorded · {added} s added"
            return RestPlan(kind, remaining, reset, note)
        if long:
            reset = reset.set_interval(participants, 0, revision)
        result = RestPlan(kind, remaining, reset)
        return account_activity(current, result, participants, light, meditation) if long else result
    if not long and (resume or cause == Interruption.EXERTION):
        raise ValueError("Only Long Rests allow resumption or the exertion trigger")
    if minutes is None or not 0 <= minutes < remaining:
        raise ValueError(f"Enter 0 to {remaining - 1} completed minutes before the interruption")
    # A previous segment already received its benefits. Count only fresh minutes.
    benefit = RestType.SHORT_REST if long and minutes >= 60 else None
    note = f"{'Long' if long else 'Short'} Rest interrupted · {CAUSES[cause]} · {minutes} min rested"
    if resume:
        reset = replace(reset, minutes=current.minutes + minutes, interruptions=current.interruptions + 1,
                        participants=participants, meditationMinutes=meditation)
        note += f" · Resumed immediately · {reset.remaining} min remaining"
    result = RestPlan(benefit, minutes, reset.advance(minutes * MINUTE_SECONDS, revision), note)
    return account_activity(current, result, participants, light, meditation) if long else result


def account_activity(current: RestProgress, result: RestPlan, participants: tuple[str, ...],
                     light: dict[str, int] | None, meditation: int | None) -> RestPlan:
    """Check totals across resumed stretches. Only the new minutes can add activity."""
    total = current.minutes + result.elapsed
    if meditation:
        note = f"{total} min conscious meditation"
        return replace(result, note=" · ".join(filter(None, [result.note, note])))
    if light is None:
        # Older callers confirm ordinary rest and add no new watch time.
        light = {key: current.lightMinutes.get(key, 0) for key in participants}
    if set(light) != set(participants):
        raise ValueError("Report light activity for every selected character only")
    for key, active in light.items():
        previous = current.lightMinutes.get(key, 0)
        # Older saves have no breakdown. Allow classification of their earlier minutes.
        available = result.elapsed if key in current.lightMinutes else total
        if not previous <= active <= previous + available:
            raise ValueError("Check light activity against the time rested this stretch")
        if (result.progress.interruptions or result.benefit == RestType.LONG_REST) and active > 120:
            raise ValueError("A Long Rest allows at most two hours of light activity including watch")
        if result.benefit == RestType.LONG_REST and total - active < 360:
            raise ValueError("A Long Rest requires at least six hours asleep")
    if result.progress.interruptions:
        return replace(result, progress=replace(result.progress, lightMinutes=light))
    return result
