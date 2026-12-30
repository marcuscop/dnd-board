"""Ordinary overland travel outside initiative. SRD 5.2.1 pp. 13, 192."""
from dataclasses import dataclass
from enum import StrEnum

from dnd_board.character_sheet import AbilityType, CircumstanceMode, SkillType


class Pace(StrEnum):
    SLOW = "Slow"
    NORMAL = "Normal"
    FAST = "Fast"


class Terrain(StrEnum):
    ARCTIC = "Arctic"
    COASTAL = "Coastal"
    DESERT = "Desert"
    FOREST = "Forest"
    GRASSLAND = "Grassland"
    HILL = "Hill"
    MOUNTAIN = "Mountain"
    SWAMP = "Swamp"
    UNDERDARK = "Underdark"
    URBAN = "Urban"


class Unit(StrEnum):
    MINUTE = "minute"
    HOUR = "hour"
    DAY = "day"


# Published columns differ from linear conversions, especially at Fast and Slow.
RATES = {Pace.SLOW: (200, 2, 18), Pace.NORMAL: (300, 3, 24), Pace.FAST: (400, 4, 30)}
UNITS = {Unit.MINUTE: (1, 59, "ft"), Unit.HOUR: (60, 8, "mi"), Unit.DAY: (480, 1, "mi")}


@dataclass(frozen=True)
class Stage:
    participants: tuple[str, ...]
    terrain: Terrain
    pace: Pace
    road: bool = False
    equipped: bool = False
    halfSpeed: bool = False
    bypass: bool = False
    mounted: bool = False

    def maximum(self) -> Pace:
        if self.halfSpeed:
            return Pace.SLOW
        if self.bypass:
            return Pace.FAST
        if self.terrain == Terrain.ARCTIC:
            return Pace.FAST if self.equipped else Pace.NORMAL
        if self.terrain in (Terrain.MOUNTAIN, Terrain.SWAMP):
            return Pace.NORMAL if self.road else Pace.SLOW
        return Pace.FAST if self.road or self.terrain == Terrain.GRASSLAND else Pace.NORMAL

    def validate(self, mount_minutes: int) -> None:
        if list(Pace).index(self.pace) > list(Pace).index(self.maximum()):
            raise ValueError(f"Maximum pace for this group and route is {self.maximum()}")
        if self.mounted and not mount_minutes:
            raise ValueError("The mounts need a Short or Long Rest first")

    def rates(self, mount_minutes: int):
        for unit, distance in zip(Unit, RATES[self.pace], strict=True):
            minutes, limit, label = UNITS[unit]
            if self.mounted:
                limit = min(limit, mount_minutes // minutes)
            if limit:
                yield dict(unit=unit, minutes=minutes, limit=limit, label=label,
                           distance=distance * (2 if self.mounted else 1))

    def measure(self, unit: Unit, count: int, mount_minutes: int) -> tuple[int, str]:
        rate = next((r for r in self.rates(mount_minutes) if r["unit"] == unit), None)
        if not rate or not 1 <= count <= rate["limit"]:
            raise ValueError("Check the duration and remaining mounted travel allowance")
        return count * rate["minutes"], f'{count * rate["distance"]} {rate["label"]}'

    def check(self, traveler: str, ability: AbilityType, skill: SkillType | None) -> CircumstanceMode | None:
        if traveler not in self.participants:
            return None
        if ability == AbilityType.WISDOM and skill in (SkillType.PERCEPTION, SkillType.SURVIVAL):
            if self.pace == Pace.SLOW:
                return CircumstanceMode.ADVANTAGE
            if self.pace == Pace.FAST:
                return CircumstanceMode.DISADVANTAGE
        if ability == AbilityType.DEXTERITY and skill == SkillType.STEALTH and self.pace != Pace.SLOW:
            return CircumstanceMode.DISADVANTAGE
        return None
