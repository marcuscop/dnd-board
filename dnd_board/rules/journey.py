"""Travel outside initiative. SRD 5.2.1 pp. 12, 100–101, 192."""
from dataclasses import dataclass
from enum import StrEnum

from dnd_board.character_sheet import AbilityType, CircumstanceMode, SkillType
from dnd_board.rules.draft import Draft
from dnd_board.rules.vessels import Voyage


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
    WATERBORNE = "Waterborne"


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
    Terrain.WATERBORNE: TravelTerrain(6, 6, 15, 10, 15),
}


class Unit(StrEnum):
    MINUTE = "minute"
    HOUR = "hour"
    DAY = "day"


# Published columns differ from linear conversions, especially at Fast and Slow.
RATES = {Pace.SLOW: (200, 2, 18), Pace.NORMAL: (300, 3, 24), Pace.FAST: (400, 4, 30)}
UNITS = {Unit.MINUTE: (1, 59, "ft"), Unit.HOUR: (60, 8, "mi"), Unit.DAY: (480, 1, "mi")}


@dataclass(frozen=True)
class SustainedTravel:
    participants: tuple[str, ...]
    speed: int
    pace: Pace
    minutes: int = 0

    @property
    def mph(self) -> int:
        return self.speed // 10

    def miles(self, additional: int = 0) -> int:
        # Apply each rounding step to the total. An intervening march save
        # must not turn eight hours at Fast pace into eight rounded hours.
        normal = self.mph * (self.minutes + additional) // 60
        return normal * {Pace.SLOW: 2, Pace.NORMAL: 3, Pace.FAST: 4}[self.pace] // 3


@dataclass(frozen=True)
class Stage:
    participants: tuple[str, ...]
    terrain: Terrain
    pace: Pace | None
    road: bool = False
    equipped: bool = False
    halfSpeed: bool = False
    bypass: bool = False
    mounted: bool = False

    altitude: int = 0
    acclimated: tuple[str, ...] = ()
    natives: tuple[str, ...] = ()

    sustainedSpeed: int | None = None
    sustainedMinutes: int | None = None
    voyage: Voyage | None = None
    draft: Draft | None = None

    def sustained(self, previous: SustainedTravel | None) -> SustainedTravel | None:
        if self.sustainedSpeed is None:
            return None
        travelers = tuple(sorted(self.participants))
        if (previous and previous.participants == travelers and previous.speed == self.sustainedSpeed
                and previous.pace == self.pace):
            return previous
        return SustainedTravel(travelers, self.sustainedSpeed, self.pace)

    def multiplier(self, key: str) -> int:
        return 2 if self.altitude >= 10000 and key not in self.acclimated else 1

    def next_stop(self, travel: dict[str, int]) -> int:
        # Stop at the first whole minute completing an additional effective hour.
        def remaining(key):
            elapsed = travel.get(key, 0)
            threshold = max(9, elapsed // 60 + 1) * 60
            factor = self.multiplier(key)
            return (threshold - elapsed + factor - 1) // factor
        stop = min(map(remaining, self.participants))
        return min(stop, self.sustainedMinutes) if self.sustainedMinutes is not None else stop

    def advance(self, travel: dict[str, int], minutes: int) -> tuple[dict[str, int], tuple[str, ...]]:
        totals = travel.copy()
        due = []
        for key in self.participants:
            before = totals.get(key, 0)
            totals[key] = before + minutes * self.multiplier(key)
            if totals[key] // 60 > max(8, before // 60):
                due.append(key)
        return totals, tuple(due)

    def maximum(self) -> Pace | None:
        if self.terrain == Terrain.WATERBORNE:
            return None
        if self.halfSpeed:
            return Pace.SLOW
        if self.bypass:
            return Pace.FAST
        if self.terrain == Terrain.ARCTIC:
            return Pace.FAST if self.equipped else Pace.NORMAL
        if self.terrain in (Terrain.MOUNTAIN, Terrain.SWAMP):
            return Pace.NORMAL if self.road else Pace.SLOW
        return Pace.FAST if self.road or self.terrain == Terrain.GRASSLAND else Pace.NORMAL

    def validate(self, mount_minutes: int, water_minutes: int = 0) -> None:
        if self.terrain == Terrain.WATERBORNE:
            if (not self.voyage or self.pace or self.road or self.equipped or self.halfSpeed or self.bypass
                    or self.mounted or self.sustainedSpeed is not None or self.sustainedMinutes is not None):
                raise ValueError("Choose a vessel without overland pace or movement options")
            self.voyage.validate(len(self.participants), water_minutes)
        elif self.voyage or not self.pace:
            raise ValueError("Select an overland pace without a vessel")
        if self.draft:
            if self.voyage or self.mounted or self.sustainedSpeed is not None or self.sustainedMinutes is not None:
                raise ValueError("Use ordinary overland pace for a drawn vehicle")
            self.draft.validate()
        if self.sustainedSpeed is not None or self.sustainedMinutes is not None:
            if self.mounted:
                raise ValueError("Use mounted doubling only with ordinary travel")
            if not self.sustainedSpeed or self.sustainedSpeed < 10 or not self.sustainedMinutes or self.sustainedMinutes < 1:
                raise ValueError("Confirm a sustained group Speed of at least 1 mph and available minutes")
        if self.altitude < 0 or (self.altitude < 10000 and (self.acclimated or self.natives)):
            raise ValueError("Confirm the high altitude in feet")
        for group in (self.acclimated, self.natives):
            if len(group) != len(set(group)) or not set(group).issubset(self.participants):
                raise ValueError("Only mark selected travelers once")
        if self.altitude > 20000 and not set(self.acclimated).issubset(self.natives):
            raise ValueError("Above 20,000 ft only natives can acclimate")
        if self.pace and list(Pace).index(self.pace) > list(Pace).index(self.maximum()):
            raise ValueError(f"Maximum pace for this group and route is {self.maximum()}")
        if self.mounted and not mount_minutes:
            raise ValueError("The mounts need a Short or Long Rest first")

    def rates(self, mount_minutes: int, travel: dict[str, int], previous: SustainedTravel | None = None,
              water_minutes: int = 0):
        stop = self.next_stop(travel)
        if self.voyage:
            stop = min(stop, self.voyage.remaining(water_minutes))
            feet = self.voyage.feet_per_minute
            yield dict(unit=Unit.MINUTE, minutes=1, limit=stop, label="ft", distance=feet)
            if stop >= 60:
                yield dict(unit=Unit.HOUR, minutes=60, limit=stop // 60, label="mi", distance=feet / 88)
            return
        run = self.sustained(previous)
        for unit, distance in zip(Unit, RATES[self.pace], strict=True):
            minutes, limit, label = UNITS[unit]
            if run and unit == Unit.MINUTE:
                limit = UNITS[Unit.DAY][0]
            limit = min(limit, stop // minutes)
            if self.mounted:
                limit = min(limit, mount_minutes // minutes)
            if limit and run:
                already = run.miles()
                totals = [run.miles(n * minutes) - already for n in range(1, limit + 1)]
                yield dict(unit=unit, minutes=minutes, limit=limit, label="mi", totals=totals,
                           distance=totals[0])
            elif limit:
                yield dict(unit=unit, minutes=minutes, limit=limit, label=label,
                           distance=distance * (2 if self.mounted else 1))

    def measure(self, unit: Unit, count: int, mount_minutes: int, travel: dict[str, int],
                previous: SustainedTravel | None = None, water_minutes: int = 0) -> tuple[int, str]:
        rate = next((r for r in self.rates(mount_minutes, travel, previous, water_minutes) if r["unit"] == unit), None)
        if not rate or not 1 <= count <= rate["limit"]:
            raise ValueError("Check duration, next travel save and remaining mounted allowance")
        distance = rate["totals"][count - 1] if "totals" in rate else count * rate["distance"]
        if isinstance(distance, float) and distance.is_integer():
            distance = int(distance)
        return count * rate["minutes"], f'{distance} {rate["label"]}'

    def check(self, traveler: str, ability: AbilityType, skill: SkillType | None) -> CircumstanceMode | None:
        if self.pace is None or traveler not in self.participants:
            return None
        if ability == AbilityType.WISDOM and skill in (SkillType.PERCEPTION, SkillType.SURVIVAL):
            if self.pace == Pace.SLOW:
                return CircumstanceMode.ADVANTAGE
            if self.pace == Pace.FAST:
                return CircumstanceMode.DISADVANTAGE
        if ability == AbilityType.DEXTERITY and skill == SkillType.STEALTH and self.pace != Pace.SLOW:
            return CircumstanceMode.DISADVANTAGE
        return None
