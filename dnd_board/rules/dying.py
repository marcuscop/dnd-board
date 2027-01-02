"""SRD 5.2.1 pp. 17–18. Resolve the final kept die after any rerolls."""
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Knockout:
    addedUnconscious: bool
    resting: bool = True
    restSeconds: int = 0


@dataclass(frozen=True)
class DeathSaves:
    successes: int = 0
    failures: int = 0
    stable: bool = False
    lastTurn: str | None = None
    addedUnconscious: bool = True


@dataclass(frozen=True)
class DyingResult:
    progress: DeathSaves | None
    dead: bool = False
    recovered: bool = False


def stabilize(state: DeathSaves) -> DeathSaves:
    return replace(state, successes=0, failures=0, stable=True)


def fail(state: DeathSaves, count: int) -> DyingResult:
    failures = state.failures + count
    if failures >= 3:
        return DyingResult(None, dead=True)
    return DyingResult(replace(state, stable=False, failures=failures))


def death_save(state: DeathSaves, die: int, total: int, turn: str | None, *, healing_blocked: bool = False) -> DyingResult:
    if state.stable or (turn and state.lastTurn == turn):
        raise ValueError("Death save is not due")
    state = replace(state, lastTurn=turn)
    if die == 20 and not healing_blocked:
        return DyingResult(None, recovered=True)
    if die == 1 or total < 10:
        return fail(state, 2 if die == 1 else 1)
    if state.successes == 2:
        return DyingResult(stabilize(state))
    return DyingResult(replace(state, successes=state.successes + 1))


def damage_at_zero(state: DeathSaves, damage: int, before: int, temporary: int,
                   maximum: int, critical: bool) -> DyingResult:
    if damage <= 0:
        return DyingResult(state)
    if damage - (before + temporary if before else 0) >= maximum:
        return DyingResult(None, dead=True)
    if before == 0:
        return fail(state, 2 if critical else 1)
    return DyingResult(state)
