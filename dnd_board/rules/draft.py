"""Drawn land vehicles, SRD 5.2.1 pp. 5, 12, 100, 192."""
from dataclasses import dataclass
from enum import StrEnum


class Vehicle(StrEnum):
    CARRIAGE = "Carriage"
    CART = "Cart"
    CHARIOT = "Chariot"
    SLED = "Sled"
    WAGON = "Wagon"


class Animal(StrEnum):
    CAMEL = "Camel"
    ELEPHANT = "Elephant"
    DRAFT_HORSE = "Draft Horse"
    RIDING_HORSE = "Riding Horse"
    MASTIFF = "Mastiff"
    MULE = "Mule"
    PONY = "Pony"
    WARHORSE = "Warhorse"


WEIGHT = {Vehicle.CARRIAGE: 600, Vehicle.CART: 200, Vehicle.CHARIOT: 100, Vehicle.SLED: 300, Vehicle.WAGON: 400}

# Published carrying capacities already account for traits such as Beast of Burden.
CAPACITY = {
    Animal.CAMEL: 450, Animal.ELEPHANT: 1320, Animal.DRAFT_HORSE: 540, Animal.RIDING_HORSE: 480,
    Animal.MASTIFF: 195, Animal.MULE: 420, Animal.PONY: 225, Animal.WARHORSE: 540,
}
PULL = {animal: 5 * pounds for animal, pounds in CAPACITY.items()}


@dataclass(frozen=True)
class Draft:
    vehicle: Vehicle
    team: dict[Animal, int]
    payload: float

    @property
    def limit(self) -> int:
        return sum(PULL[animal] * count for animal, count in self.team.items()) - WEIGHT[self.vehicle]

    def validate(self) -> None:
        if not self.team or any(count < 1 for count in self.team.values()):
            raise ValueError("Choose animals pulling this vehicle")
        if self.limit > 2**53 - 1:
            raise ValueError("Team capacity exceeds browser precision")
        if not 0 <= self.payload <= self.limit:
            raise ValueError(f"{self.vehicle} · enter passengers and cargo up to {self.limit} lb")

    @property
    def label(self) -> str:
        animals = ", ".join(f"{count} × {animal}" for animal, count in self.team.items())
        pounds = int(self.payload) if self.payload == int(self.payload) else self.payload
        return f"{self.vehicle} · {animals} · {pounds}/{self.limit} lb payload"
