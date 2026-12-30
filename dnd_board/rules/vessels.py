"""Waterborne travel outside initiative. SRD 5.2.1 pp. 12, 100–101, 192."""
from dataclasses import asdict, dataclass
from enum import StrEnum


class Vessel(StrEnum):
    GALLEY = "Galley"
    KEELBOAT = "Keelboat"
    LONGSHIP = "Longship"
    ROWBOAT = "Rowboat"
    SAILING_SHIP = "Sailing Ship"
    WARSHIP = "Warship"


class Propulsion(StrEnum):
    SAIL = "Sail"
    ROW = "Row"
    TOW = "Tow"


class Wind(StrEnum):
    ORDINARY = "Ordinary"
    HEADWIND = "Strong headwind"
    CALM = "Dead calm"


class Current(StrEnum):
    STILL = "No significant current"
    DOWN = "Downstream"
    UP = "Against significant current"


@dataclass(frozen=True)
class VesselStats:
    mph: float
    crew: int
    passengers: int
    tons: float
    river: bool = False
    sails: bool = True


SHIPS = {
    Vessel.GALLEY: VesselStats(4, 80, 0, 150),
    Vessel.KEELBOAT: VesselStats(1, 1, 6, 0.5, river=True),
    Vessel.LONGSHIP: VesselStats(3, 40, 150, 10),
    Vessel.ROWBOAT: VesselStats(1.5, 1, 3, 0, river=True, sails=False),
    Vessel.SAILING_SHIP: VesselStats(2, 20, 20, 100),
    Vessel.WARSHIP: VesselStats(2.5, 60, 60, 200),
}


def options():
    return [dict(name=name, private=ship.passengers // 5, **asdict(ship)) for name, ship in SHIPS.items()]


@dataclass(frozen=True)
class Voyage:
    vessel: Vessel
    propulsion: Propulsion
    wind: Wind
    current: Current
    crew: int
    passengers: int
    cargo: float
    private: bool
    dailyHours: int
    currentMph: float | None = None
    towMph: float | None = None

    def remaining(self, traveled: int) -> int:
        return self.dailyHours * 60 - traveled

    def validate(self, travelers: int, traveled: int) -> None:
        ship = SHIPS[self.vessel]
        if not 1 <= self.dailyHours <= 24 or self.remaining(traveled) <= 0:
            raise ValueError("Confirm the daily sailing limit and check hours already traveled by water")
        if self.crew < ship.crew or self.crew + self.passengers < travelers:
            raise ValueError("Meet minimum crew and count every traveler aboard")
        if not 0 <= self.passengers <= (ship.passengers // 5 if self.private else ship.passengers):
            raise ValueError("Check passenger capacity for these accommodations")
        if not 0 <= self.cargo <= ship.tons:
            raise ValueError("Check cargo capacity in tons")
        if self.propulsion == Propulsion.SAIL and (not ship.sails or self.wind == Wind.CALM):
            raise ValueError("Sailing unavailable. Confirm the ship can be rowed")
        if self.current != Current.STILL and not ship.river:
            raise ValueError("Use river currents only for a Keelboat or Rowboat")
        if self.current == Current.UP and self.propulsion == Propulsion.ROW:
            raise ValueError("Use draft animals on shore instead of rowing against significant current")
        if self.propulsion == Propulsion.TOW and self.current != Current.UP:
            raise ValueError("Confirm upstream towing by draft animals on shore")
        for required, rate in ((self.current == Current.DOWN, self.currentMph),
                               (self.propulsion == Propulsion.TOW, self.towMph)):
            if required != (rate is not None) or (rate is not None and (rate <= 0 or rate % 0.25)):
                raise ValueError("Supply only the applicable speed in positive quarter mph increments")

    @property
    def feet_per_minute(self) -> int:
        # 1 mph = 88 ft/min. Halve after conversion to preserve listed half mph rates.
        if self.towMph is not None:
            return int(self.towMph * 88)
        speed = int(SHIPS[self.vessel].mph * 88)
        if self.propulsion == Propulsion.SAIL and self.wind == Wind.HEADWIND:
            speed //= 2
        return speed + int((self.currentMph or 0) * 88)

    @property
    def label(self) -> str:
        return f"{self.vessel} · {self.propulsion} · {self.feet_per_minute / 88:g} mph"
