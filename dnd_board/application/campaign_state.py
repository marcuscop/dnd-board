"""Durable gameplay data. The codec follows declared field types, never classes from a save."""
from __future__ import annotations

from dataclasses import dataclass, field, fields, is_dataclass
from enum import Enum, StrEnum
from functools import cache
from types import UnionType
from typing import get_args, get_origin, get_type_hints

from dnd_board.character_sheet import Hidden, AbilityType, DelayedImpact, Descent, TimedSource, BreathState, LoadState, DailyIntake, DamageCoating, IceState, TemperatureExposure, WeatherState, WaterExposure, ConditionDuration, ConditionType, DamageType, EquipmentSlot, Grapple
from dnd_board.rules.encounter import ActiveActionActivation, EncounterState
from dnd_board.rules.rest_timing import RestProgress
from dnd_board.rules.dying import DeathSaves, Knockout
from dnd_board.rules.shared.resources import ResourceId


@dataclass
class ConditionRemovalSave:
    savingThrow: AbilityType
    saveDc: int
    advantage: bool = False


@dataclass(frozen=True)
class CampaignEvent:
    id: str
    createdAt: int
    kind: str
    actor: str
    subjectId: str
    summary: str
    dmOnly: bool


class ActionPolicy(StrEnum):
    AUTOMATIC = "automatic"
    ADJUDICATION = "adjudication"
    APPROVAL = "approval"


@dataclass
class GroundPatch:
    revision: str
    location: str
    occupants: list[str] = field(default_factory=list)
    lit: bool = False
    anchor: str | None = None
    litTurn: str | None = None
    remaining: int = 2
    heavyRain: bool = False
    strongWind: bool = False

    @property
    def exposed(self):
        return self.heavyRain or self.strongWind


@dataclass(frozen=True)
class ThinSquare:
    dice: tuple[int, ...]
    occupants: dict[str, float] = field(default_factory=dict)
    other: float = 0.0
    broken: bool = False

    @property
    def tolerance(self):
        return sum(self.dice) * 10


@dataclass
class ThinIce:
    revision: str = "initial"
    squares: dict[str, ThinSquare] = field(default_factory=dict)


# Display target only. Completing further party rests remains possible.
MAX_SHORT_REST_TARGET = 8


@dataclass(frozen=True)
class FailedAppeal:
    actor: str
    target: str
    approach: str
    until: int


@dataclass(kw_only=True)
class CampaignRuntime:
    failed_appeals: list[FailedAppeal] = field(default_factory=list)
    ground_oil: dict[str, GroundPatch] = field(default_factory=dict)
    ground_hits: dict[str, str] = field(default_factory=dict)
    natural_sleep: dict[str, bool] = field(default_factory=dict)
    knockouts: dict[str, Knockout] = field(default_factory=dict)
    action_policy: ActionPolicy = ActionPolicy.AUTOMATIC
    rest_progress: RestProgress = field(default_factory=RestProgress)
    short_rests_taken: int = 0
    short_rest_target: int | None = None
    merchant_open: bool = False
    long_rest_capacity: dict[str, dict[ResourceId, int]] = field(default_factory=dict)
    hit_points: dict[str, int] = field(default_factory=dict)
    temporary_hit_points: dict[str, int] = field(default_factory=dict)
    condition_overrides: dict[str, list[ConditionType]] = field(default_factory=dict)
    condition_durations: dict[str, dict[ConditionType, ConditionDuration]] = field(default_factory=dict)
    condition_removals: dict[str, dict[ConditionType, ConditionRemovalSave]] = field(default_factory=dict)
    intake: dict[str, DailyIntake] = field(default_factory=dict)
    loads: dict[str, LoadState] = field(default_factory=dict)
    impacts: dict[str, DelayedImpact] = field(default_factory=dict)
    timed_conditions: dict[str, dict[ConditionType, tuple[TimedSource, ...]]] = field(default_factory=dict)
    descents: dict[str, Descent] = field(default_factory=dict)
    weather: dict[str, WeatherState] = field(default_factory=dict)
    thin_ice: ThinIce = field(default_factory=ThinIce)
    ice: dict[str, IceState] = field(default_factory=dict)
    temperatures: dict[str, TemperatureExposure] = field(default_factory=dict)
    exposures: dict[str, WaterExposure] = field(default_factory=dict)
    coatings: dict[str, DamageCoating] = field(default_factory=dict)
    burning: dict[str, str] = field(default_factory=dict)
    breathing: dict[str, BreathState] = field(default_factory=dict)
    footwear: dict[str, dict[str, str]] = field(default_factory=dict)
    # Holder -> revision -> public pair name. Only worn pairs affect checks.
    stowed_footwear: dict[str, dict[str, str]] = field(default_factory=dict)
    hiding: dict[str, Hidden] = field(default_factory=dict)
    voice_blocked: dict[str, bool] = field(default_factory=dict)
    underwater: dict[str, bool] = field(default_factory=dict)
    damage_resistances: dict[str, list[DamageType]] = field(default_factory=dict)
    damage_vulnerabilities: dict[str, list[DamageType]] = field(default_factory=dict)
    damage_immunities: dict[str, list[DamageType]] = field(default_factory=dict)
    equipment_slots: dict[str, dict[str, EquipmentSlot]] = field(default_factory=dict)
    encounter: EncounterState | None = None
    grapples: list[Grapple] = field(default_factory=list)
    active_casts: dict[str, list[ActiveActionActivation]] = field(default_factory=dict)
    events: list[CampaignEvent] = field(default_factory=list)
    next_token_number: int = 1
    death_saves: dict[str, DeathSaves] = field(default_factory=dict)


def encode(value):
    if isinstance(value, Enum):
        return value.name
    if is_dataclass(value):
        return {f.name: encode(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, dict):
        return {encode(k): encode(v) for k, v in value.items()}
    if isinstance(value, (tuple, list)):
        return [encode(v) for v in value]
    return value


@cache
def _hints(model):
    return get_type_hints(model)


def decode(value, model):
    origin, args = get_origin(model), get_args(model)
    if origin is UnionType and len(args) == 2 and args[1] is type(None):
        return None if value is None else decode(value, args[0])
    if origin is dict and isinstance(value, dict):
        return {decode(k, args[0]): decode(v, args[1]) for k, v in value.items()}
    if origin in (tuple, list) and isinstance(value, list):
        return origin(decode(v, args[0]) for v in value)
    if is_dataclass(model) and isinstance(value, dict):
        hints = _hints(model)
        return model(**{k: decode(v, hints[k]) for k, v in value.items()})
    if isinstance(model, type) and issubclass(model, Enum) and isinstance(value, str):
        return model[value]
    if type(value) is model:
        return value
    raise ValueError(f"Invalid saved value for {model}")
