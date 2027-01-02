from __future__ import annotations

from dataclasses import dataclass, replace
from enum import Enum
from typing import Iterable

from dnd_board.character_sheet import ActivationTiming, ConditionType, MovementRate, ReadiedAction, SkillType, TimeEconomy
from dnd_board.rules.shared.tool_types import ToolType
from dnd_board.rules.shared.resources import (
    RESOURCE_DEFINITIONS,
    ResourceId,
    ResourceRecoveryTrigger,
    ResourceState,
    recover_resources,
)


class EncounterStatus(Enum):
    ACTIVE = "active"
    TRANSITIONING = "transitioning"


class TurnBoundary(Enum):
    START = "start"
    END = "end"


class EncounterTransitionPhase(Enum):
    END_EFFECTS = "endEffects"
    END_HAZARDS = "endHazards"
    ADVANCE = "advance"
    START_EFFECTS = "startEffects"
    START_TRIGGERS = "startTriggers"
    START_ICE = "startIce"
    START_HAZARDS = "startHazards"
    COMPLETE = "complete"


class TurnParticipantReference(Enum):
    SOURCE = "source"
    OWNER = "owner"
    TARGET = "target"


class TurnOccurrence(Enum):
    THIS = "this"
    NEXT = "next"
    AFTER_COUNT = "afterCount"


class UsageScope(Enum):
    ONCE_ON_OWN_TURN = "onceOnOwnTurn"
    ONCE_ON_ANY_TURN = "onceOnAnyTurn"
    ONCE_PER_ROUND = "oncePerRound"
    UNTIL_NEXT_TURN = "untilNextTurn"


class ActionCategory(Enum):
    MOUNT = "mount"
    ATTACK = "attack"
    MAGIC = "magic"
    FEATURE = "feature"
    ITEM = "item"
    OTHER = "other"


class ActivationKind(Enum):
    ATTACK_ACTION = "attackAction"
    STRIKE_SEQUENCE = "strikeSequence"
    SPELL = "spell"
    FEATURE = "feature"
    ITEM = "item"


@dataclass(frozen=True)
class ActivationKey:
    kind: ActivationKind
    sourceId: str
    optionId: str = ""
    pactSlot: bool = False


class AllowanceExpiration(Enum):
    TURN_START = "turnStart"
    TURN_END = "turnEnd"
    ROUND_END = "roundEnd"
    ENCOUNTER_END = "encounterEnd"


@dataclass(frozen=True)
class TurnTiming:
    participant: TurnParticipantReference
    boundary: TurnBoundary
    occurrence: TurnOccurrence = TurnOccurrence.NEXT
    count: int = 1

    def __post_init__(self) -> None:
        if self.count < 1:
            raise ValueError("Turn timing count must be positive")


@dataclass(frozen=True)
class AllowanceSource:
    resource: ResourceId
    grantIndex: int = 0


@dataclass(frozen=True)
class ActionAllowance:
    resource: ResourceId
    amount: int
    source: AllowanceSource
    allowedCategories: tuple[ActionCategory, ...] = ()
    expires: AllowanceExpiration = AllowanceExpiration.TURN_END

    def __post_init__(self) -> None:
        if self.amount < 1:
            raise ValueError("An action allowance must grant at least one use")


@dataclass(frozen=True)
class ActiveActionActivation:
    key: ActivationKey
    category: ActionCategory
    remainingPartIds: tuple[int, ...]
    firedWeapons: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        if not self.remainingPartIds:
            raise ValueError("An active action must have a remaining part")

    @property
    def remainingParts(self) -> int:
        return len(self.remainingPartIds)


@dataclass(frozen=True)
class InteractionUsage:
    resource: ResourceId
    scope: UsageScope
    turnId: str
    round: int


@dataclass(frozen=True)
class EncounterParticipant:
    participantId: str
    initiative: int


@dataclass(frozen=True)
class AttackHelp:
    id: str
    target: str
    allies: tuple[str, ...]
    startedAt: int


@dataclass(frozen=True)
class CheckHelp:
    id: str
    target: str
    skill: SkillType | None
    tool: ToolType | None
    label: str


@dataclass(frozen=True)
class Kindling:
    id: str
    item: str
    location: str
    turns: int = 10


@dataclass(frozen=True)
class EncounterParticipantState:
    participantId: str
    resources: tuple[ResourceState, ...]
    allowances: tuple[ActionAllowance, ...] = ()
    activeActions: tuple[ActiveActionActivation, ...] = ()
    interactionUsages: tuple[InteractionUsage, ...] = ()
    levelledCastTurn: str | None = None
    quickenedTurn: str | None = None
    dodging: bool = False
    hitDefense: ConditionType | None = None
    opportunityBlocked: bool = False
    # Target IDs live on the source so each caster's next turn is independent.
    healingBlockedNextTurn: tuple[str, ...] = ()
    healingBlockedThisTurn: tuple[str, ...] = ()
    dashes: tuple[MovementRate, ...] = ()
    disengaged: bool = False
    jumpMultiplier: int = 1
    passengerId: str | None = None
    attackHelp: tuple[AttackHelp, ...] = ()
    checkHelp: tuple[CheckHelp, ...] = ()
    readied: tuple[ReadiedAction, ...] = ()
    movementSpent: int = 0
    traveled: bool = False
    mountId: str | None = None
    controlling: bool = False
    directedRound: int | None = None
    kindling: Kindling | None = None
    directedTurn: str | None = None


@dataclass(frozen=True)
class OpeningTurn:
    participantId: str
    penalty: int
    # Number of regular slots before this turn, including the holder's first.
    after: int
    spent: bool = False


@dataclass(frozen=True)
class EncounterState:
    encounterId: str
    participants: tuple[EncounterParticipant, ...]
    currentIndex: int
    round: int
    turnId: str
    status: EncounterStatus = EncounterStatus.ACTIVE
    participantStates: tuple[EncounterParticipantState, ...] = ()
    transitionBoundary: TurnBoundary | None = None
    transitionPhase: EncounterTransitionPhase | None = None
    pendingOrder: tuple[EncounterParticipant, ...] | None = None
    boundaryMount: str | None = None
    openingTurns: tuple[OpeningTurn, ...] = ()
    extraTurn: bool = False

    def turn_slots(self) -> list[tuple[str, bool]]:
        slots = []
        for index, participant in enumerate(self.participants, 1):
            slots.append((participant.participantId, False))
            slots.extend((turn.participantId, True) for turn in self.openingTurns if turn.after == index)
        return slots

    def controlled_mount(self, rider: str) -> str | None:
        return next((s.mountId for s in self.participantStates if s.participantId == rider and s.controlling), None)

    @property
    def boundaryActor(self) -> str:
        return self.boundaryMount or self.currentParticipantId

    def __post_init__(self) -> None:
        if not self.participants:
            raise ValueError("An encounter requires at least one participant")
        ids = [participant.participantId for participant in self.participants]
        if len(ids) != len(set(ids)):
            raise ValueError("Encounter participants must be unique")
        if self.currentIndex < 0 or self.currentIndex >= len(self.participants):
            raise ValueError("Encounter current participant is out of range")
        holders = set()
        for turn in self.openingTurns:
            if (self.round != 1 or turn.participantId in holders or turn.participantId not in ids
                    or not ids.index(turn.participantId) < turn.after <= len(ids) or turn.penalty <= 0):
                raise ValueError("Invalid opening turn")
            holders.add(turn.participantId)
        if self.extraTurn and self.currentParticipantId not in holders:
            raise ValueError("Missing active opening turn")
        if self.round < 1:
            raise ValueError("Encounter round must be positive")

    @property
    def currentParticipantId(self) -> str:
        return self.participants[self.currentIndex].participantId


@dataclass(frozen=True)
class ActivationAuthorization:
    allowed: bool
    reason: str | None = None
    resource: ResourceId | None = None
    allowance: ActionAllowance | None = None
    activeAction: ActiveActionActivation | None = None
    category: ActionCategory | None = None
    partId: int | None = None
    firedWeapon: str | None = None


def action_resource(activation: TimeEconomy | None) -> ResourceId | None:
    return {
        TimeEconomy.ACTION: ResourceId.ACTION,
        TimeEconomy.BONUS_ACTION: ResourceId.BONUS_ACTION,
        TimeEconomy.REACTION: ResourceId.REACTION,
    }.get(activation)


def initial_participant_state(participant_id: str, *, current: bool) -> EncounterParticipantState:
    return EncounterParticipantState(
        participantId=participant_id,
        resources=(
            ResourceState(ResourceId.ACTION, 1 if current else 0, 1),
            ResourceState(ResourceId.BONUS_ACTION, 1 if current else 0, 1),
            ResourceState(ResourceId.REACTION, 1, 1),
        ),
    )


def start_encounter_state(
    encounter_id: str,
    turn_id: str,
    participants: Iterable[EncounterParticipant],
) -> EncounterState:
    ordered = tuple(participants)
    return EncounterState(
        encounterId=encounter_id,
        participants=ordered,
        currentIndex=0,
        round=1,
        turnId=turn_id,
        participantStates=tuple(
            initial_participant_state(participant.participantId, current=index == 0)
            for index, participant in enumerate(ordered)
        ),
    )


def authorize_activation(
    encounter: EncounterState | None,
    participant_id: str,
    activation: TimeEconomy | None,
    category: ActionCategory,
    *,
    timing: ActivationTiming = ActivationTiming.UNRESTRICTED,
    activation_key: ActivationKey | None = None,
    part_id: int | None = None,
    fired_weapon: str | None = None,
    resolution_response: bool = False,
) -> ActivationAuthorization:
    resource_id = action_resource(activation)
    if encounter is None:
        return ActivationAuthorization(True, category=category)
    if encounter.status != EncounterStatus.ACTIVE and not resolution_response:
        return ActivationAuthorization(False, "The encounter is changing turns")
    if participant_id not in {entry.participantId for entry in encounter.participants}:
        return ActivationAuthorization(False, "This character is not participating in the encounter")
    own_turn_required = timing == ActivationTiming.OWN_TURN or resource_id in {
        ResourceId.ACTION,
        ResourceId.BONUS_ACTION,
    }
    directed = (category == ActionCategory.MOUNT and activation == TimeEconomy.ACTION
                and encounter.controlled_mount(encounter.currentParticipantId) == participant_id)
    if own_turn_required and encounter.currentParticipantId != participant_id and not directed:
        return ActivationAuthorization(False, "It is not this character's turn")

    if resource_id is None:
        return ActivationAuthorization(True, category=category)

    participant = participant_state(encounter, participant_id)
    active_action = next(
        (
            entry for entry in participant.activeActions
            if (
                activation_key is not None
                and entry.key == activation_key
                and fired_weapon not in entry.firedWeapons
                and (part_id is None or part_id in entry.remainingPartIds)
            )
        ),
        None,
    )
    if active_action is not None and (
        resource_id == ResourceId.ACTION
        or (resource_id == ResourceId.BONUS_ACTION and active_action.key.kind in (ActivationKind.SPELL, ActivationKind.STRIKE_SEQUENCE))
    ):
        return ActivationAuthorization(
            True,
            activeAction=active_action,
            category=category,
            partId=part_id, firedWeapon=fired_weapon,
        )
    state = next((entry for entry in participant.resources if entry.resource == resource_id), None)
    # Spend the narrowest compatible turn allowance first so an unrestricted
    # action remains available for other categories later in the turn.
    allowance = min(
        (
            entry
            for entry in participant.allowances
            if entry.resource == resource_id
            and entry.amount > 0
            and (not entry.allowedCategories or category in entry.allowedCategories)
        ),
        key=lambda entry: (entry.expires != AllowanceExpiration.TURN_END,
                           len(entry.allowedCategories) or len(ActionCategory)),
        default=None,
    )
    if state is not None and state.current > 0 and (
        allowance is None or allowance.expires != AllowanceExpiration.TURN_END
    ):
        return ActivationAuthorization(True, resource=resource_id, category=category, firedWeapon=fired_weapon)
    if allowance is not None:
        return ActivationAuthorization(True, resource=resource_id, allowance=allowance, category=category, firedWeapon=fired_weapon)
    if resource_id == ResourceId.ACTION and any(
        a.key == activation_key and fired_weapon in a.firedWeapons for a in participant.activeActions
    ):
        return ActivationAuthorization(False, "Loading · already fired this weapon in this action. Choose another attack.")
    return ActivationAuthorization(False, f"No {resource_id.value} remains")


def spend_activation(
    encounter: EncounterState,
    participant_id: str,
    authorization: ActivationAuthorization,
    activation_instances: int = 1,
    activation_key: ActivationKey | None = None,
    part_id: int | None = None,
) -> EncounterState:
    if not authorization.allowed:
        return encounter
    participant = participant_state(encounter, participant_id)
    fired = (authorization.firedWeapon,) if authorization.firedWeapon else ()
    active_actions = participant.activeActions
    if authorization.activeAction is not None:
        consumed_part = (
            authorization.partId
            if authorization.partId is not None
            else authorization.activeAction.remainingPartIds[0]
        )
        # Overlapping Attack actions can be structurally identical. Consume just one.
        current = authorization.activeAction
        index = active_actions.index(current)
        parts = tuple(value for value in current.remainingPartIds if value != consumed_part)
        continuation = (replace(current, remainingPartIds=parts, firedWeapons=current.firedWeapons + fired),) if parts else ()
        active_actions = active_actions[:index] + continuation + active_actions[index + 1:]
        return replace_participant_state(encounter, replace(participant, activeActions=active_actions))
    if authorization.resource is None:
        return encounter
    if authorization.allowance is not None:
        allowances = tuple(
            replace(entry, amount=entry.amount - 1)
            for entry in participant.allowances
            if entry == authorization.allowance and entry.amount > 1
        ) + tuple(
            entry
            for entry in participant.allowances
            if entry != authorization.allowance
        )
        updated = replace(participant, allowances=allowances)
    else:
        updated = replace(
            participant,
            resources=tuple(
                replace(entry, current=entry.current - 1)
                if entry.resource == authorization.resource
                else entry
                for entry in participant.resources
            ),
        )
    if activation_instances > 1 and (
        authorization.resource == ResourceId.ACTION
        or (authorization.resource == ResourceId.BONUS_ACTION and activation_key is not None
            and activation_key.kind in (ActivationKind.SPELL, ActivationKind.STRIKE_SEQUENCE))
    ):
        if activation_key is None:
            raise ValueError("Multipart actions require an activation key")
        updated = replace(
            updated,
            activeActions=(*updated.activeActions, ActiveActionActivation(
                key=activation_key,
                category=authorization.category or ActionCategory.OTHER,
                firedWeapons=fired,
                remainingPartIds=tuple(
                    index
                    for index in range(activation_instances)
                    if index != (part_id if part_id is not None else 0)
                ),
            )),
        )
    return replace_participant_state(encounter, updated)


def transition_encounter(encounter: EncounterState, turn_id: str) -> EncounterState:
    outgoing_id = encounter.currentParticipantId
    # Keep the independent slots for restoration. A released mount has already
    # shared its rider's turn and must not take a second slot in that round.
    controlled = {s.mountId for s in encounter.participantStates if s.controlling}
    directed = {s.participantId for s in encounter.participantStates if s.directedRound == encounter.round}
    slots = encounter.turn_slots()
    cursor = slots.index((outgoing_id, encounter.extraTurn))
    spent = {turn.participantId for turn in encounter.openingTurns if turn.spent}
    regular = [p.participantId for p in encounter.participants]
    for incoming_id, extra in slots[cursor + 1:]:
        if encounter.pendingOrder and incoming_id == outgoing_id:
            continue
        if incoming_id in controlled or incoming_id in directed or (extra and incoming_id in spent):
            continue
        next_round = encounter.round
        break
    else:
        extra = False
        next_round = encounter.round + 1
        incoming_id = next((key for key in regular if key not in controlled
                            and not (encounter.pendingOrder and key == outgoing_id)), None)
        if incoming_id is None:
            raise ValueError("No independent initiative participant")
    next_index = regular.index(incoming_id)
    incoming_mount = encounter.controlled_mount(incoming_id)
    states: list[EncounterParticipantState] = []
    for participant in encounter.participantStates:
        ending = participant.participantId == outgoing_id or participant.directedTurn == encounter.turnId
        if ending:
            participant = participant_state_after_turn_end(
                participant,
                round_ended=next_round != encounter.round,
            )
        elif participant.dashes or participant.disengaged:
            # A readied Dash or Disengage can belong to someone other than the turn owner.
            participant = replace(participant, dashes=(), disengaged=False, jumpMultiplier=1, passengerId=None)
        if not ending and next_round != encounter.round:
            participant = replace(
                participant,
                allowances=tuple(
                    allowance
                    for allowance in participant.allowances
                    if allowance.expires != AllowanceExpiration.ROUND_END
                ),
            )
        if participant.participantId in (incoming_id, incoming_mount):
            participant = participant_state_after_turn_start(
                participant,
                round_number=next_round,
            )
            if participant.participantId == incoming_mount:
                participant = replace(participant, directedRound=next_round, directedTurn=turn_id)
        states.append(participant)
    return replace(
        encounter,
        currentIndex=next_index,
        extraTurn=extra,
        openingTurns=tuple(
            replace(turn, spent=True) if extra and turn.participantId == incoming_id else turn
            for turn in encounter.openingTurns
        ) if next_round == 1 else (),
        round=next_round,
        turnId=turn_id,
        status=EncounterStatus.TRANSITIONING,
        participantStates=tuple(states),
        transitionBoundary=TurnBoundary.START,
        transitionPhase=EncounterTransitionPhase.START_EFFECTS,
    )


def participant_state_after_turn_end(
    participant: EncounterParticipantState,
    *,
    round_ended: bool,
) -> EncounterParticipantState:
    return replace(
        participant,
        dashes=(),
        disengaged=False,
        jumpMultiplier=1,
        passengerId=None,
        movementSpent=0,
        traveled=False,
        directedTurn=None,
        healingBlockedThisTurn=(),
        resources=tuple(
            replace(entry, current=0)
            if entry.resource in {ResourceId.ACTION, ResourceId.BONUS_ACTION}
            else entry
            for entry in participant.resources
        ),
        allowances=tuple(
            entry
            for entry in participant.allowances
            if entry.expires != AllowanceExpiration.TURN_END
            and not (round_ended and entry.expires == AllowanceExpiration.ROUND_END)
        ),
        activeActions=(),
    )


def participant_state_after_turn_start(
    participant: EncounterParticipantState,
    *,
    round_number: int,
) -> EncounterParticipantState:
    return replace(
        participant,
        dodging=False,
        hitDefense=None,
        opportunityBlocked=False,
        kindling=replace(participant.kindling, turns=participant.kindling.turns - 1)
        if participant.kindling and participant.kindling.turns else participant.kindling,
        healingBlockedThisTurn=participant.healingBlockedNextTurn,
        healingBlockedNextTurn=(),
        attackHelp=(),
        checkHelp=(),
        readied=(),
        resources=tuple(recover_resources(
            participant.resources,
            RESOURCE_DEFINITIONS,
            ResourceRecoveryTrigger.TURN_STARTED,
        )),
        allowances=tuple(
            entry
            for entry in participant.allowances
            if entry.expires != AllowanceExpiration.TURN_START
        ),
        activeActions=(),
        interactionUsages=tuple(
            usage
            for usage in participant.interactionUsages
            if usage.scope == UsageScope.ONCE_PER_ROUND and usage.round == round_number
        ),
    )


def participant_state_at_encounter_start(
    participant: EncounterParticipantState,
    *,
    current: bool,
) -> EncounterParticipantState:
    return replace(
        participant,
        resources=tuple(
            replace(
                resource,
                current=(
                    resource.maximum
                    if resource.resource == ResourceId.REACTION
                    or (
                        current
                        and resource.resource in {
                            ResourceId.ACTION,
                            ResourceId.BONUS_ACTION,
                        }
                    )
                    else 0
                ),
            )
            for resource in participant.resources
        ),
    )


def complete_encounter_transition(encounter: EncounterState) -> EncounterState:
    return replace(
        encounter,
        status=EncounterStatus.ACTIVE,
        transitionBoundary=None,
        transitionPhase=None,
    )


def grant_action_allowance(
    encounter: EncounterState,
    participant_id: str,
    allowance: ActionAllowance,
) -> EncounterState:
    participant = participant_state(encounter, participant_id)
    matching = next(
        (entry for entry in participant.allowances if entry.source == allowance.source),
        None,
    )
    allowances = tuple(entry for entry in participant.allowances if entry.source != allowance.source)
    granted = replace(
        allowance,
        amount=allowance.amount + (matching.amount if matching is not None else 0),
    )
    return replace_participant_state(encounter, replace(participant, allowances=(*allowances, granted)))


def participant_state(encounter: EncounterState, participant_id: str) -> EncounterParticipantState:
    participant = next(
        (entry for entry in encounter.participantStates if entry.participantId == participant_id),
        None,
    )
    if participant is None:
        raise ValueError("Encounter participant state is missing")
    return participant


def replace_participant_state(
    encounter: EncounterState,
    participant: EncounterParticipantState,
) -> EncounterState:
    return replace(
        encounter,
        participantStates=tuple(
            participant if entry.participantId == participant.participantId else entry
            for entry in encounter.participantStates
        ),
    )


def adjust_participant_resource(
    encounter: EncounterState,
    participant_id: str,
    resource_id: ResourceId,
    current: int,
) -> EncounterState:
    if resource_id not in {
        ResourceId.ACTION,
        ResourceId.BONUS_ACTION,
        ResourceId.REACTION,
    }:
        raise ValueError("Only encounter action resources can be adjusted")
    participant = participant_state(encounter, participant_id)
    resource = next(
        (entry for entry in participant.resources if entry.resource == resource_id),
        None,
    )
    if resource is None:
        raise ValueError("Encounter resource is missing")
    adjusted = replace(resource, current=max(0, min(current, resource.maximum)))
    return replace_participant_state(
        encounter,
        replace(
            participant,
            resources=tuple(
                adjusted if entry.resource == resource_id else entry
                for entry in participant.resources
            ),
        ),
    )


def synchronize_participant_capacities(
    encounter: EncounterState,
    participant_id: str,
    capacities: dict[ResourceId, int],
) -> EncounterState:
    participant = participant_state(encounter, participant_id)
    updated = participant_state_with_capacities(participant, capacities)
    return replace_participant_state(encounter, updated)


def participant_state_with_capacities(
    participant: EncounterParticipantState,
    capacities: dict[ResourceId, int],
) -> EncounterParticipantState:
    resources = tuple(
        replace(
            resource,
            current=min(resource.current, capacities.get(resource.resource, resource.maximum)),
            maximum=capacities.get(resource.resource, resource.maximum),
        )
        for resource in participant.resources
    )
    return replace(participant, resources=resources)


def spell_timing_blocker(encounter: EncounterState | None, actor: str, level: int, quickened: bool) -> str | None:
    if encounter is None:
        return None
    state = participant_state(encounter, actor)
    if quickened and state.levelledCastTurn == encounter.turnId:
        return "You already cast a level 1+ spell this turn"
    if level > 0 and state.quickenedTurn == encounter.turnId:
        return "Quickened Spell prevents another level 1+ spell this turn"
    return None


def record_spell_cast(encounter: EncounterState | None, actor: str, level: int, quickened: bool) -> EncounterState | None:
    if encounter is None or (level == 0 and not quickened):
        return encounter
    state = participant_state(encounter, actor)
    return replace_participant_state(encounter, replace(
        state,
        levelledCastTurn=encounter.turnId if level > 0 else state.levelledCastTurn,
        quickenedTurn=encounter.turnId if quickened else state.quickenedTurn,
    ))


def interaction_usage_allowed(
    encounter: EncounterState | None,
    participant_id: str,
    resource_id: ResourceId | None,
    scope: UsageScope | None,
) -> bool:
    if encounter is None or scope is None or resource_id is None:
        return True
    participant = participant_state(encounter, participant_id)
    matching = [entry for entry in participant.interactionUsages if entry.resource == resource_id]
    if scope == UsageScope.ONCE_ON_OWN_TURN and encounter.currentParticipantId != participant_id:
        return False
    if scope in {UsageScope.ONCE_ON_OWN_TURN, UsageScope.ONCE_ON_ANY_TURN}:
        return not any(entry.turnId == encounter.turnId for entry in matching)
    if scope == UsageScope.ONCE_PER_ROUND:
        return not any(entry.round == encounter.round for entry in matching)
    return not matching


def record_interaction_usage(
    encounter: EncounterState,
    participant_id: str,
    resource_id: ResourceId,
    scope: UsageScope,
) -> EncounterState:
    participant = participant_state(encounter, participant_id)
    usage = InteractionUsage(resource_id, scope, encounter.turnId, encounter.round)
    return replace_participant_state(
        encounter,
        replace(participant, interactionUsages=(*participant.interactionUsages, usage)),
    )
