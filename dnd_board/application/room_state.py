from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import TYPE_CHECKING, Awaitable, Callable, Any

if TYPE_CHECKING:
    from .declarations import Proposal, Selection
    from .initiative import InitiativeDraft
    from .save_choice import PendingSave
    from .action_service import PendingCast
    from .inspiration import InspirationAward, PendingInspiration, Resume

from fastapi import WebSocket

from dnd_board.rules.rest_timing import HOUR_SECONDS, RestPlan
from .campaign_state import CampaignRuntime, ConditionRemovalSave

from dnd_board.character_sheet import (
    AbilityType,
    PartyManifest,
    CharacterSheet,
    PrintedInitiative, HeldSpell, MovementSpell, TurnProtection, SustainedArea, ConjuredWeapon, RepeatedAttack,
    D20Circumstance,
    ConditionDuration,
    ConditionType,
    DamageType,
    EquipmentSlot,
    HitPoints,
    RollLogEntry,
    RollPayload,
    RollSource,
    ResolutionInterceptorPrompt,
    RestType,
    SpellId,
    TokenKind,
)
from dnd_board.rules.shared.character_effects import CharacterEffectExecution
from dnd_board.rules.encounter import EncounterState
from dnd_board.rules.rest import HitDieSpend
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.shared.effects import (
    ActiveOngoingEffect,
    ActiveScheduledEffect,
    BoundEffect,
    EffectNodeId,
    ResolutionEventType,
)


@dataclass
class Token:
    id: str
    kind: TokenKind
    name: str
    owner: str
    color: str
    x: float
    y: float
    radius: float
    inScene: bool
    avatarUrl: str | None = None
    lockedBy: str | None = None
    tradeOpen: bool | None = None
    challengeRating: str | None = None
    armorPreference: str | None = None
    npcStatSeed: str | None = None
    printedInitiative: PrintedInitiative | None = None


@dataclass
class Player:
    id: str
    name: str
    player_key: str
    websocket: WebSocket | None
    room_id: str | None = None


@dataclass
class RevealedArea:
    x: float
    y: float
    radius: float


@dataclass
class FogState:
    hideMode: bool
    brushSize: float
    revealedAreas: list[RevealedArea]


@dataclass
class Board:
    id: str
    name: str
    url: str | None
    width: int
    height: int


@dataclass
class Asset:
    id: str
    kind: TokenKind
    name: str
    avatarUrl: str


@dataclass
class Campaign:
    id: str
    name: str
    path: Path


@dataclass
class ActiveConditionSource:
    targetSheetId: str
    condition: ConditionType
    spellId: SpellId
    casterSheetId: str
    wasAlreadyActive: bool = False


@dataclass
class ActiveConcentration:
    casterSheetId: str
    spellId: SpellId
    spellName: str
    conditionSources: list[ActiveConditionSource]
    markedTargetId: str | None = None
    markHours: int | None = None
    canMoveMark: bool = False
    ritualActionsLeft: int | None = None
    ritualTurn: str | None = None
    protection: TurnProtection | None = None
    area: SustainedArea | None = None
    held: HeldSpell | None = None
    conjuredWeapon: ConjuredWeapon | None = None
    repeatedAttack: RepeatedAttack | None = None

    # Preserve whole-hour save compatibility and carry the partial hour across moves.
    markSpentSeconds: int = 0
    movementSpell: MovementSpell | None = None

    @property
    def mark_seconds(self) -> int | None:
        return self.markHours * HOUR_SECONDS - self.markSpentSeconds if self.markHours else None

    @property
    def timed(self) -> TurnProtection | SustainedArea | HeldSpell | ConjuredWeapon | RepeatedAttack | MovementSpell | None:
        return self.protection or self.area or self.held or self.conjuredWeapon or self.repeatedAttack or self.movementSpell


@dataclass
class ActiveMaxHitPointReduction:
    amount: int
    source: RollSource
    sourceName: str
    reset: RestType


@dataclass
class ActiveMaxHitPointIncrease:
    amount: int
    source: RollSource
    sourceName: str


class DamageDefenseType(Enum):
    RESISTANCE = "resistance"
    VULNERABILITY = "vulnerability"
    IMMUNITY = "immunity"


@dataclass(frozen=True)
class CharacterRuntimeSnapshot:
    underwater: bool
    hitPoints: HitPoints
    conditions: tuple[ConditionType, ...]
    suppressedConditions: tuple[ConditionType, ...]
    damageResistances: tuple[DamageType, ...]
    damageVulnerabilities: tuple[DamageType, ...]
    damageImmunities: tuple[DamageType, ...]
    ongoingEffects: tuple[ActiveOngoingEffect, ...]


@dataclass(frozen=True)
class InteractionEventKey:
    eventType: ResolutionEventType
    effectNodeId: EffectNodeId | None


@dataclass
class PendingCharacterResolution:
    active: CharacterEffectExecution
    roll: RollPayload
    targetSheetId: str
    responseRolls: list[RollPayload]
    outcomePrefixes: list[str]
    ignoredInterceptors: list[str]
    participantSnapshots: dict[str, CharacterRuntimeSnapshot]
    interactionEvent: InteractionEventKey | None = None
    defenseAnswered: bool = False
    hitSpellAnswered: bool = False
    weaponBenefitAnswered: bool = False
    dispatchedEvents: set[InteractionEventKey] = field(default_factory=set)
    scheduledEffectStates: dict[str, list[ActiveScheduledEffect]] = field(default_factory=dict)
    touchedScheduledTargets: set[str] = field(default_factory=set)
    pendingBoundEffects: list[BoundEffect] = field(default_factory=list)


@dataclass(frozen=True)
class RestGrantTarget:
    sheetId: str
    name: str


@dataclass(frozen=True)
class RestGrantPrompt:
    id: str
    sourceSheetId: str
    sourceName: str
    ownerPlayerKey: str
    label: str
    resource: ResourceId
    maximumTargets: int
    targets: tuple[RestGrantTarget, ...]
    instructions: str | None = None


@dataclass
class PendingRest:
    id: str
    restType: RestType
    initiatorPlayerKey: str
    hitDiceBySheet: dict[str, list[HitDieSpend]]
    prompts: dict[str, RestGrantPrompt]
    choices: dict[str, tuple[str, ...] | None]
    timing: RestPlan | None = None
    participants: tuple[str, ...] | None = None
    committing: bool = False
    diceQueue: list[str] = field(default_factory=list)
    diceChoice: str | None = None
    diceResults: dict[str, list[tuple[ResourceId, RollPayload]]] = field(default_factory=dict)


@dataclass
class Room(CampaignRuntime):
    id: str
    tokens: dict[str, Token]
    players: dict[str, Player]
    fog: FogState
    board_id: str
    pending_rolls: dict[tuple[str, str, str, str], RollPayload]
    pending_resolution_prompts: dict[str, ResolutionInterceptorPrompt]
    roll_history: list[RollLogEntry]
    max_hit_point_increases: dict[str, list[ActiveMaxHitPointIncrease]]
    max_hit_point_reductions: dict[str, list[ActiveMaxHitPointReduction]]
    exhaustion_levels: dict[str, int]
    suppressed_conditions: dict[str, list[ConditionType]]
    active_concentrations: dict[str, ActiveConcentration]
    resource_uses: dict[str, dict[str, int]]
    ongoing_effects: dict[str, list[ActiveOngoingEffect]]
    scheduled_effects: dict[str, list[ActiveScheduledEffect]]
    pending_effect_executions: dict[int, PendingCharacterResolution]
    circumstances: dict[str, D20Circumstance] = field(default_factory=dict)
    pending_rest: PendingRest | None = None
    inspiration_awards: dict[str, InspirationAward] = field(default_factory=dict)
    pending_save: PendingSave | None = None
    protection_choice: tuple[str, int] | None = None
    protection_turn: tuple[str, str] | None = None
    area_hits: dict[str, tuple[str, set[str]]] = field(default_factory=dict)
    pending_cast: PendingCast | None = None
    last_review: dict[str, str] = field(default_factory=dict)
    initiative_draft: InitiativeDraft | None = None
    proposals: dict[str, Proposal] = field(default_factory=dict)
    selection: Selection | None = None
    retry_decision: Callable[..., Awaitable[dict[str, Any]]] | None = None
    casting_notifications: list[Callable[[], Awaitable[None]]] | None = None
    pending_inspiration: PendingInspiration | None = None
    # Only live while an optional check response suspends its parent action.
    nested_checks: dict[str, Resume] = field(default_factory=dict)
    prepared_proactive_resources: dict[str, ResourceId] = field(default_factory=dict)
    party: PartyManifest | None = None
