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


@dataclass(frozen=True)
class TravelTerrain:
    count: int
    sides: int
    forage: int
    navigate: int
    search: int

    def checks(self):
        return {"Forage": self.forage, "Navigate": self.navigate, "Search": self.search}

    @property
    def distance(self):
        return f"{self.count}d{self.sides} × 10 ft"


# Overland rows only. Waterborne requires vehicle travel.
TERRAIN = {
    Terrain.ARCTIC: TravelTerrain(6, 6, 20, 10, 10),
    Terrain.COASTAL: TravelTerrain(2, 10, 10, 5, 15),
    Terrain.DESERT: TravelTerrain(6, 6, 20, 10, 10),
    Terrain.FOREST: TravelTerrain(2, 8, 10, 15, 15),
    Terrain.GRASSLAND: TravelTerrain(6, 6, 15, 5, 15),
    Terrain.HILL: TravelTerrain(2, 10, 15, 10, 15),
    Terrain.MOUNTAIN: TravelTerrain(4, 10, 20, 15, 20),
    Terrain.SWAMP: TravelTerrain(2, 8, 10, 15, 20),
    Terrain.UNDERDARK: TravelTerrain(2, 6, 20, 10, 20),
    Terrain.URBAN: TravelTerrain(2, 6, 20, 15, 15),
}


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

    altitude: int = 0
    acclimated: tuple[str, ...] = ()
    natives: tuple[str, ...] = ()

    def multiplier(self, key: str) -> int:
        return 2 if self.altitude >= 10000 and key not in self.acclimated else 1

    def next_stop(self, travel: dict[str, int]) -> int:
        # Stop at the first whole minute completing an additional effective hour.
        def remaining(key):
            elapsed = travel.get(key, 0)
            threshold = max(9, elapsed // 60 + 1) * 60
            factor = self.multiplier(key)
            return (threshold - elapsed + factor - 1) // factor
        return min(map(remaining, self.participants))

    def advance(self, travel: dict[str, int], minutes: int) -> tuple[dict[str, int], tuple[str, ...]]:
        totals = travel.copy()
        due = []
        for key in self.participants:
            before = totals.get(key, 0)
            totals[key] = before + minutes * self.multiplier(key)
            if totals[key] // 60 > max(8, before // 60):
                due.append(key)
        return totals, tuple(due)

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
        if self.altitude < 0 or (self.altitude < 10000 and (self.acclimated or self.natives)):
            raise ValueError("Confirm the high altitude in feet")
        for group in (self.acclimated, self.natives):
            if len(group) != len(set(group)) or not set(group).issubset(self.participants):
                raise ValueError("Only mark selected travelers once")
        if self.altitude > 20000 and not set(self.acclimated).issubset(self.natives):
            raise ValueError("Above 20,000 ft only natives can acclimate")
        if list(Pace).index(self.pace) > list(Pace).index(self.maximum()):
            raise ValueError(f"Maximum pace for this group and route is {self.maximum()}")
        if self.mounted and not mount_minutes:
            raise ValueError("The mounts need a Short or Long Rest first")

    def rates(self, mount_minutes: int, travel: dict[str, int]):
        stop = self.next_stop(travel)
        for unit, distance in zip(Unit, RATES[self.pace], strict=True):
            minutes, limit, label = UNITS[unit]
            limit = min(limit, stop // minutes)
            if self.mounted:
                limit = min(limit, mount_minutes // minutes)
            if limit:
                yield dict(unit=unit, minutes=minutes, limit=limit, label=label,
                           distance=distance * (2 if self.mounted else 1))

    def measure(self, unit: Unit, count: int, mount_minutes: int, travel: dict[str, int]) -> tuple[int, str]:
        rate = next((r for r in self.rates(mount_minutes, travel) if r["unit"] == unit), None)
        if not rate or not 1 <= count <= rate["limit"]:
            raise ValueError("Check duration, next travel save and remaining mounted allowance")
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
