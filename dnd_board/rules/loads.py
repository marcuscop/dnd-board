"""Optional load reports, SRD 5.2.1 pp. 5, 12, 86, 96, 178, 188."""
from dataclasses import dataclass, replace

from dnd_board.character_sheet import (
    CharacterSheet, CreatureSize, LoadMode, LoadState, TokenKind, enum_key, enum_label, enum_value,
)
from dnd_board.rules.species import SpeciesType, species_definition


# Use the integral drag/lift/push column first so Tiny odd Strength retains the last pound.
MULTIPLIER = {
    CreatureSize.TINY: 15, CreatureSize.SMALL: 30, CreatureSize.MEDIUM: 30,
    CreatureSize.LARGE: 60, CreatureSize.HUGE: 120, CreatureSize.GARGANTUAN: 240,
}


@dataclass(frozen=True)
class Capacity:
    effective: CreatureSize
    carry: int
    maximum: int

    def limit(self, mode: LoadMode) -> int:
        return self.carry if mode == LoadMode.CARRY else self.maximum


def capacity(sheet: CharacterSheet, size: CreatureSize) -> Capacity:
    species = enum_value(SpeciesType, sheet.race)
    increase = max((t.capacitySizeIncrease for t in species_definition(species).traits), default=0) if species else 0
    sizes = list(CreatureSize)
    effective = sizes[min(sizes.index(size) + increase, len(sizes) - 1)]
    maximum = sheet.abilityScores.strength * MULTIPLIER[effective]
    return Capacity(effective, maximum // 2, maximum)


def options(sheet: CharacterSheet):
    sizes = [sheet.creatureSize] if sheet.creatureSize else list(CreatureSize)
    result = {}
    for size in sizes:
        cap = capacity(sheet, size)
        result[enum_key(size)] = dict(effective=enum_key(cap.effective), carry=cap.carry,
                                      maximum=cap.maximum, hoist=4 * cap.maximum)
    return result


def plan(sheet: CharacterSheet, mode: LoadMode | None, size_key: str | None, pounds: float | None):
    current = sheet.load or LoadState()
    if mode is None:
        if not current.mode or size_key is not None or pounds is not None:
            raise ValueError("Choose a current load to release")
        return LoadState(), f"Release {current.mode.value} load · {current.pounds} lb"
    size = enum_value(CreatureSize, size_key)
    if not size or (sheet.creatureSize and sheet.creatureSize != size):
        raise ValueError("Confirm the creature's current size")
    cap = capacity(sheet, size)
    if pounds is None or not 0 < pounds <= cap.limit(mode):
        raise ValueError(f"{mode.value.capitalize()} up to {cap.limit(mode)} lb")
    state = LoadState(mode=mode, size=size, pounds=pounds)
    if state == replace(current, revision="initial"):
        raise ValueError("Load unchanged")
    label = f"{mode.value.capitalize()} {pounds} lb · {enum_label(size)} · carry {cap.carry} lb · maximum {cap.maximum} lb"
    if pounds > cap.carry:
        label += " · Speed capped at 5 ft"
    return state, label


def project(sheet: CharacterSheet, state: LoadState | None):
    if sheet.kind != TokenKind.CHARACTER:
        return
    sheet.load = state
    if not state or not state.mode:
        return
    cap = capacity(sheet, sheet.creatureSize or state.size)
    if state.pounds <= cap.carry:
        return
    # A later change of Strength or size may leave the declared load impossible.
    ceiling = 5 if state.pounds <= cap.limit(state.mode) else 0
    sheet.speed = min(sheet.speed, ceiling)
    sheet.specialSpeeds = [replace(rate, feet=min(rate.feet, ceiling)) for rate in sheet.specialSpeeds]
