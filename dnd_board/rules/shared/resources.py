from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, replace
from enum import Enum
from typing import Mapping, Sequence

from dnd_board.rules.shared.tool_types import ToolType


class ResourceKind(Enum):
    SPELL_SLOT = "Spell Slot"
    HIT_DIE = "Hit Die"
    FEATURE_USE = "Feature Use"
    ITEM_CHARGE = "Item Charge"
    AMMUNITION = "Ammunition"
    ACTION = "Action"
    BONUS_ACTION = "Bonus Action"
    REACTION = "Reaction"
    INSPIRATION = "Inspiration"


class ResourceId(Enum):
    HEROIC_INSPIRATION = "Heroic Inspiration"
    SPELL_SLOT = "Selected Spell Slot"
    SORCERY_POINTS = "Sorcery Points"
    HIT_DIE_D6 = "Hit Die d6"
    HIT_DIE_D8 = "Hit Die d8"
    HIT_DIE_D10 = "Hit Die d10"
    HIT_DIE_D12 = "Hit Die d12"
    JUMP_SPELL = "Jump spell"
    SPRINGING_BOOTS = "Boots of Striding and Springing"
    ELDRITCH_SMITE = "Eldritch Smite"
    PACT_MAGIC_SLOTS = "Pact Magic Slots"
    FIRST_LEVEL_SPELL_SLOTS = "First Level Spell Slots"
    SECOND_LEVEL_SPELL_SLOTS = "Second Level Spell Slots"
    THIRD_LEVEL_SPELL_SLOTS = "Third Level Spell Slots"
    FOURTH_LEVEL_SPELL_SLOTS = "Fourth Level Spell Slots"
    FIFTH_LEVEL_SPELL_SLOTS = "Fifth Level Spell Slots"
    SIXTH_LEVEL_SPELL_SLOTS = "Sixth Level Spell Slots"
    SEVENTH_LEVEL_SPELL_SLOTS = "Seventh Level Spell Slots"
    EIGHTH_LEVEL_SPELL_SLOTS = "Eighth Level Spell Slots"
    NINTH_LEVEL_SPELL_SLOTS = "Ninth Level Spell Slots"
    PERSISTENT_RAGE = "Persistent Rage"
    UNCANNY_METABOLISM = "Uncanny Metabolism"
    RAGE = "Rage"
    FOCUS_POINTS = "Focus Points"
    BARDIC_INSPIRATION = "Bardic Inspiration"
    WILD_SHAPE = "Wild Shape"
    SECOND_WIND = "Second Wind"
    ACTION_SURGE = "Action Surge"
    INDOMITABLE = "Indomitable"
    ARCANE_RECOVERY = "Arcane Recovery"
    SUPERIORITY_DICE = "Superiority Dice"
    PSI_WARRIOR_PSIONIC_ENERGY_DICE = "Psi Warrior Psionic Energy Dice"
    SOULKNIFE_PSIONIC_ENERGY_DICE = "Soulknife Psionic Energy Dice"
    STROKE_OF_LUCK = "Stroke of Luck"
    LUCK_POINTS = "Luck Points"
    MAGE_SLAYER = "Mage Slayer"
    SAVAGE_ATTACKER = "Savage Attacker"
    PIERCER_PUNCTURE = "Piercer: Puncture"
    SLASHER_HAMSTRING = "Slasher: Hamstring"
    CHARGER = "Charger"
    TAVERN_BRAWLER_PUSH = "Tavern Brawler: Push"
    SHIELD_MASTER_BASH = "Shield Master: Bash"
    BOON_OF_COMBAT_PROWESS = "Boon of Combat Prowess"
    BOON_OF_DIMENSIONAL_TRAVEL = "Boon of Dimensional Travel"
    BOON_OF_FATE = "Boon of Fate"
    BOON_OF_RECOVERY = "Boon of Recovery"
    RECOVER_VITALITY = "Recover Vitality"
    FAVORED_ENEMY = "Favored Enemy"
    PALADINS_SMITE = "Paladin’s Smite"
    MAGIC_INITIATE_FREE_CAST = "Magic Initiate Free Cast"
    GROUP_RECOVERY = "Group Recovery"
    KNOW_YOUR_ENEMY = "Know Your Enemy"
    ARCANE_SHOT = "Arcane Shot"
    UNWAVERING_MARK = "Unwavering Mark"
    WARDING_MANEUVER = "Warding Maneuver"
    FIGHTING_SPIRIT = "Fighting Spirit"
    STRENGTH_BEFORE_DEATH = "Strength Before Death"
    STEADY_AIM = "Steady Aim"
    PROTECTION_FROM_EVIL_AND_GOOD = "Protection from Evil and Good"
    GIANTS_MIGHT = "Giant's Might"
    RUNIC_SHIELD = "Runic Shield"
    CLOUD_RUNE = "Cloud Rune"
    FIRE_RUNE = "Fire Rune"
    FROST_RUNE = "Frost Rune"
    STONE_RUNE = "Stone Rune"
    HILL_RUNE = "Hill Rune"
    STORM_RUNE = "Storm Rune"
    UNLEASH_INCARNATION = "Unleash Incarnation"
    SHADOW_MARTYR = "Shadow Martyr"
    RECLAIM_POTENTIAL = "Reclaim Potential"
    PSIONIC_ENERGY_RECOVERY = "Psionic Energy Recovery"
    TELEKINETIC_MOVEMENT = "Telekinetic Movement"
    PSI_POWERED_LEAP = "Psi-Powered Leap"
    BULWARK_OF_FORCE = "Bulwark of Force"
    TELEKINETIC_MASTER = "Telekinetic Master"
    SPELL_THIEF = "Spell Thief"
    WAILS_FROM_THE_GRAVE = "Wails from the Grave"
    SOUL_TRINKETS = "Soul Trinkets"
    VOICE_OF_DEATH = "Voice of Death"
    GHOST_WALK = "Ghost Walk"
    BLOODTHIRST = "Bloodthirst"
    PSYCHIC_VEIL = "Psychic Veil"
    REND_MIND = "Rend Mind"
    ARCANE_WARD = "Arcane Ward"
    PORTENT = "Portent"
    GREATER_PORTENT = "Greater Portent"
    BLADESONG = "Bladesong"
    ILLUSORY_SELF = "Illusory Self"
    ARROWS = "Arrows"
    BOLTS = "Bolts"
    ACTION = "Action"
    BONUS_ACTION = "Bonus Action"
    REACTION = "Reaction"


class ResourceRecoveryTrigger(Enum):
    INITIATIVE = "Initiative"
    SHORT_REST = "Short Rest"
    LONG_REST = "Long Rest"
    TURN_STARTED = "Turn Started"
    TURN_ENDED = "Turn Ended"


class RestGrantRecipient(Enum):
    SELF = "Self"
    ALLY = "Ally"


class RestGrantCount(Enum):
    ONE = "One"
    PROFICIENCY_BONUS = "Proficiency Bonus"


@dataclass(frozen=True)
class ToolProficiencyRequirement:
    anyOf: tuple[ToolType, ...]


@dataclass(frozen=True)
class RestResourceGrant:
    resource: ResourceId
    triggers: tuple[ResourceRecoveryTrigger, ...]
    recipient: RestGrantRecipient
    maximumTargets: RestGrantCount
    requirements: tuple[ToolProficiencyRequirement, ...] = ()
    requiresHearing: bool = False
    instructions: str | None = None


def rest_grant_requirements_met(grant: RestResourceGrant, proficiencies: Sequence[str]) -> bool:
    known_tools = {tool for tool in ToolType if tool.value in proficiencies}
    return all(any(tool in known_tools for tool in requirement.anyOf) for requirement in grant.requirements)


class ResourcePaymentScope(Enum):
    ACTIVATION = "Activation"
    PART = "Part"


@dataclass(frozen=True)
class ResourceKey:
    id: ResourceId
    kind: ResourceKind


@dataclass(frozen=True)
class ResourceRecovery:
    trigger: ResourceRecoveryTrigger
    amount: int | None = None
    restoreTo: int | None = None

    def __post_init__(self) -> None:
        if self.restoreTo is not None and (
            self.amount is not None or type(self.restoreTo) is not int or self.restoreTo < 1
        ):
            raise ValueError("Recovery requires a positive target without an additive amount")


class ProactiveRerollTrigger(Enum):
    FAILED_D20_TEST = "Failed D20 Test"
    MINIMUM_DAMAGE_DIE = "Minimum Damage Die"


@dataclass(frozen=True)
class ProactiveRerollPolicy:
    triggers: tuple[ProactiveRerollTrigger, ...]
    description: str


@dataclass(frozen=True)
class ResourceDefinition:
    key: ResourceKey
    label: str
    recoveries: tuple[ResourceRecovery, ...] = ()
    proactiveReroll: ProactiveRerollPolicy | None = None
    transferableOverflow: bool = False
    allowsSpellSlotInstead: bool = False


@dataclass(frozen=True)
class ResourceState:
    resource: ResourceId
    current: int
    maximum: int


@dataclass(frozen=True)
class ResourceCost:
    resource: ResourceId
    amount: int = 1
    paymentScope: ResourcePaymentScope = ResourcePaymentScope.ACTIVATION


@dataclass(frozen=True)
class ResourceUpdate:
    resource: ResourceId
    label: str
    current: int
    maximum: int
    ownerSheetId: str | None = None


class InsufficientResourceError(ValueError):
    def __init__(self, resource: ResourceId, required: int, available: int) -> None:
        super().__init__(f"{resource.value} requires {required}, but only {available} remain")
        self.resource = resource
        self.required = required
        self.available = available


SPELL_SLOT_RESOURCE_IDS: tuple[ResourceId, ...] = (
    ResourceId.FIRST_LEVEL_SPELL_SLOTS,
    ResourceId.SECOND_LEVEL_SPELL_SLOTS,
    ResourceId.THIRD_LEVEL_SPELL_SLOTS,
    ResourceId.FOURTH_LEVEL_SPELL_SLOTS,
    ResourceId.FIFTH_LEVEL_SPELL_SLOTS,
    ResourceId.SIXTH_LEVEL_SPELL_SLOTS,
    ResourceId.SEVENTH_LEVEL_SPELL_SLOTS,
    ResourceId.EIGHTH_LEVEL_SPELL_SLOTS,
    ResourceId.NINTH_LEVEL_SPELL_SLOTS,
)


CASTING_SLOT_IDS = (*SPELL_SLOT_RESOURCE_IDS, ResourceId.PACT_MAGIC_SLOTS)


def spell_slot_resource_id(level: int) -> ResourceId:
    if level < 1 or level > len(SPELL_SLOT_RESOURCE_IDS):
        raise ValueError(f"Invalid spell slot level: {level}")
    return SPELL_SLOT_RESOURCE_IDS[level - 1]


def spell_slot_level(resource: ResourceId) -> int | None:
    try:
        return SPELL_SLOT_RESOURCE_IDS.index(resource) + 1
    except ValueError:
        return None


def full_recovery(trigger: ResourceRecoveryTrigger) -> ResourceRecovery:
    return ResourceRecovery(trigger)


RESOURCE_DEFINITIONS: Mapping[ResourceId, ResourceDefinition] = {
    # The encounter tracks these uses by turn ID, separately from any slot balance.
    ResourceId.JUMP_SPELL: ResourceDefinition(
        ResourceKey(ResourceId.JUMP_SPELL, ResourceKind.FEATURE_USE), ResourceId.JUMP_SPELL.value,
    ),
    ResourceId.SPRINGING_BOOTS: ResourceDefinition(
        ResourceKey(ResourceId.SPRINGING_BOOTS, ResourceKind.FEATURE_USE), ResourceId.SPRINGING_BOOTS.value,
    ),
    ResourceId.ELDRITCH_SMITE: ResourceDefinition(
        ResourceKey(ResourceId.ELDRITCH_SMITE, ResourceKind.FEATURE_USE),
        ResourceId.ELDRITCH_SMITE.value,
    ),
    ResourceId.PACT_MAGIC_SLOTS: ResourceDefinition(
        ResourceKey(ResourceId.PACT_MAGIC_SLOTS, ResourceKind.SPELL_SLOT),
        ResourceId.PACT_MAGIC_SLOTS.value,
        (full_recovery(ResourceRecoveryTrigger.SHORT_REST), full_recovery(ResourceRecoveryTrigger.LONG_REST)),
    ),
    ResourceId.SORCERY_POINTS: ResourceDefinition(
        ResourceKey(ResourceId.SORCERY_POINTS, ResourceKind.FEATURE_USE),
        ResourceId.SORCERY_POINTS.value,
        (full_recovery(ResourceRecoveryTrigger.LONG_REST),),
    ),
    ResourceId.FAVORED_ENEMY: ResourceDefinition(
        ResourceKey(ResourceId.FAVORED_ENEMY, ResourceKind.FEATURE_USE),
        ResourceId.FAVORED_ENEMY.value,
        (full_recovery(ResourceRecoveryTrigger.LONG_REST),),
        allowsSpellSlotInstead=True,
    ),
    ResourceId.PALADINS_SMITE: ResourceDefinition(
        ResourceKey(ResourceId.PALADINS_SMITE, ResourceKind.FEATURE_USE),
        ResourceId.PALADINS_SMITE.value,
        (full_recovery(ResourceRecoveryTrigger.LONG_REST),),
        allowsSpellSlotInstead=True,
    ),
    ResourceId.MAGIC_INITIATE_FREE_CAST: ResourceDefinition(
        ResourceKey(ResourceId.MAGIC_INITIATE_FREE_CAST, ResourceKind.FEATURE_USE),
        ResourceId.MAGIC_INITIATE_FREE_CAST.value,
        (full_recovery(ResourceRecoveryTrigger.LONG_REST),),
        allowsSpellSlotInstead=True,
    ),
    ResourceId.HEROIC_INSPIRATION: ResourceDefinition(
        ResourceKey(ResourceId.HEROIC_INSPIRATION, ResourceKind.INSPIRATION),
        ResourceId.HEROIC_INSPIRATION.value,
        transferableOverflow=True,
    ),
    **{
        resource: ResourceDefinition(
            ResourceKey(resource, ResourceKind.HIT_DIE),
            resource.value,
            (full_recovery(ResourceRecoveryTrigger.LONG_REST),),
        )
        for resource in (
            ResourceId.HIT_DIE_D6,
            ResourceId.HIT_DIE_D8,
            ResourceId.HIT_DIE_D10,
            ResourceId.HIT_DIE_D12,
        )
    },
    **{
        resource: ResourceDefinition(
            ResourceKey(resource, ResourceKind.SPELL_SLOT),
            resource.value,
            (full_recovery(ResourceRecoveryTrigger.LONG_REST),),
        )
        for resource in SPELL_SLOT_RESOURCE_IDS
    },
    **{
        resource: ResourceDefinition(
            ResourceKey(resource, ResourceKind.FEATURE_USE), resource.value,
            (full_recovery(ResourceRecoveryTrigger.LONG_REST),),
        )
        for resource in (ResourceId.PERSISTENT_RAGE, ResourceId.UNCANNY_METABOLISM)
    },
    ResourceId.RAGE: ResourceDefinition(
        ResourceKey(ResourceId.RAGE, ResourceKind.FEATURE_USE),
        ResourceId.RAGE.value,
        (
            ResourceRecovery(ResourceRecoveryTrigger.SHORT_REST, amount=1),
            full_recovery(ResourceRecoveryTrigger.LONG_REST),
        ),
    ),
    ResourceId.FOCUS_POINTS: ResourceDefinition(
        ResourceKey(ResourceId.FOCUS_POINTS, ResourceKind.FEATURE_USE),
        ResourceId.FOCUS_POINTS.value,
        (full_recovery(ResourceRecoveryTrigger.SHORT_REST), full_recovery(ResourceRecoveryTrigger.LONG_REST)),
    ),
    ResourceId.BARDIC_INSPIRATION: ResourceDefinition(
        ResourceKey(ResourceId.BARDIC_INSPIRATION, ResourceKind.FEATURE_USE),
        ResourceId.BARDIC_INSPIRATION.value,
        (full_recovery(ResourceRecoveryTrigger.LONG_REST),),
    ),
    ResourceId.WILD_SHAPE: ResourceDefinition(
        ResourceKey(ResourceId.WILD_SHAPE, ResourceKind.FEATURE_USE),
        ResourceId.WILD_SHAPE.value,
        (
            ResourceRecovery(ResourceRecoveryTrigger.SHORT_REST, amount=1),
            full_recovery(ResourceRecoveryTrigger.LONG_REST),
        ),
    ),
    ResourceId.SECOND_WIND: ResourceDefinition(
        ResourceKey(ResourceId.SECOND_WIND, ResourceKind.FEATURE_USE),
        ResourceId.SECOND_WIND.value,
        (
            ResourceRecovery(ResourceRecoveryTrigger.SHORT_REST, amount=1),
            full_recovery(ResourceRecoveryTrigger.LONG_REST),
        ),
    ),
    ResourceId.INDOMITABLE: ResourceDefinition(
        ResourceKey(ResourceId.INDOMITABLE, ResourceKind.FEATURE_USE),
        ResourceId.INDOMITABLE.value,
        (full_recovery(ResourceRecoveryTrigger.LONG_REST),),
    ),
    ResourceId.SAVAGE_ATTACKER: ResourceDefinition(
        ResourceKey(ResourceId.SAVAGE_ATTACKER, ResourceKind.FEATURE_USE),
        ResourceId.SAVAGE_ATTACKER.value,
    ),
    ResourceId.PIERCER_PUNCTURE: ResourceDefinition(
        ResourceKey(ResourceId.PIERCER_PUNCTURE, ResourceKind.FEATURE_USE),
        ResourceId.PIERCER_PUNCTURE.value,
    ),
    ResourceId.SLASHER_HAMSTRING: ResourceDefinition(
        ResourceKey(ResourceId.SLASHER_HAMSTRING, ResourceKind.FEATURE_USE),
        ResourceId.SLASHER_HAMSTRING.value,
    ),
    ResourceId.CHARGER: ResourceDefinition(
        ResourceKey(ResourceId.CHARGER, ResourceKind.FEATURE_USE),
        ResourceId.CHARGER.value,
        (full_recovery(ResourceRecoveryTrigger.TURN_STARTED),),
    ),
    ResourceId.TAVERN_BRAWLER_PUSH: ResourceDefinition(
        ResourceKey(ResourceId.TAVERN_BRAWLER_PUSH, ResourceKind.FEATURE_USE),
        ResourceId.TAVERN_BRAWLER_PUSH.value,
        (full_recovery(ResourceRecoveryTrigger.TURN_STARTED),),
    ),
    ResourceId.SHIELD_MASTER_BASH: ResourceDefinition(
        ResourceKey(ResourceId.SHIELD_MASTER_BASH, ResourceKind.FEATURE_USE),
        ResourceId.SHIELD_MASTER_BASH.value,
        (full_recovery(ResourceRecoveryTrigger.TURN_STARTED),),
    ),
    ResourceId.ARROWS: ResourceDefinition(ResourceKey(ResourceId.ARROWS, ResourceKind.AMMUNITION), ResourceId.ARROWS.value),
    ResourceId.BOLTS: ResourceDefinition(ResourceKey(ResourceId.BOLTS, ResourceKind.AMMUNITION), ResourceId.BOLTS.value),
    ResourceId.ACTION: ResourceDefinition(
        ResourceKey(ResourceId.ACTION, ResourceKind.ACTION),
        ResourceId.ACTION.value,
        (full_recovery(ResourceRecoveryTrigger.TURN_STARTED),),
    ),
    ResourceId.BONUS_ACTION: ResourceDefinition(
        ResourceKey(ResourceId.BONUS_ACTION, ResourceKind.BONUS_ACTION),
        ResourceId.BONUS_ACTION.value,
        (full_recovery(ResourceRecoveryTrigger.TURN_STARTED),),
    ),
    ResourceId.REACTION: ResourceDefinition(
        ResourceKey(ResourceId.REACTION, ResourceKind.REACTION),
        ResourceId.REACTION.value,
        (full_recovery(ResourceRecoveryTrigger.TURN_STARTED),),
    ),
}


_SHORT_REST_RESOURCE_IDS = {
    ResourceId.ACTION_SURGE,
    ResourceId.SUPERIORITY_DICE,
    ResourceId.STROKE_OF_LUCK,
    ResourceId.MAGE_SLAYER,
    ResourceId.BOON_OF_DIMENSIONAL_TRAVEL,
    ResourceId.GROUP_RECOVERY,
    ResourceId.ARCANE_SHOT,
    ResourceId.STEADY_AIM,
    ResourceId.CLOUD_RUNE,
    ResourceId.FIRE_RUNE,
    ResourceId.FROST_RUNE,
    ResourceId.STONE_RUNE,
    ResourceId.HILL_RUNE,
    ResourceId.STORM_RUNE,
    ResourceId.SHADOW_MARTYR,
    ResourceId.PSIONIC_ENERGY_RECOVERY,
    ResourceId.TELEKINETIC_MOVEMENT,
    ResourceId.PSI_POWERED_LEAP,
    ResourceId.VOICE_OF_DEATH,
    ResourceId.ILLUSORY_SELF,
}

_LONG_REST_RESOURCE_IDS = {
    ResourceId.ARCANE_RECOVERY,
    ResourceId.PSI_WARRIOR_PSIONIC_ENERGY_DICE,
    ResourceId.SOULKNIFE_PSIONIC_ENERGY_DICE,
    ResourceId.LUCK_POINTS,
    ResourceId.BOON_OF_RECOVERY,
    ResourceId.RECOVER_VITALITY,
    ResourceId.KNOW_YOUR_ENEMY,
    ResourceId.UNWAVERING_MARK,
    ResourceId.WARDING_MANEUVER,
    ResourceId.FIGHTING_SPIRIT,
    ResourceId.STRENGTH_BEFORE_DEATH,
    ResourceId.PROTECTION_FROM_EVIL_AND_GOOD,
    ResourceId.GIANTS_MIGHT,
    ResourceId.RUNIC_SHIELD,
    ResourceId.UNLEASH_INCARNATION,
    ResourceId.RECLAIM_POTENTIAL,
    ResourceId.BULWARK_OF_FORCE,
    ResourceId.TELEKINETIC_MASTER,
    ResourceId.SPELL_THIEF,
    ResourceId.WAILS_FROM_THE_GRAVE,
    ResourceId.SOUL_TRINKETS,
    ResourceId.GHOST_WALK,
    ResourceId.BLOODTHIRST,
    ResourceId.PSYCHIC_VEIL,
    ResourceId.REND_MIND,
    ResourceId.ARCANE_WARD,
    ResourceId.PORTENT,
    ResourceId.GREATER_PORTENT,
    ResourceId.BLADESONG,
}

RESOURCE_DEFINITIONS = {
    **RESOURCE_DEFINITIONS,
    ResourceId.BOON_OF_COMBAT_PROWESS: ResourceDefinition(
        ResourceKey(ResourceId.BOON_OF_COMBAT_PROWESS, ResourceKind.FEATURE_USE),
        ResourceId.BOON_OF_COMBAT_PROWESS.value, (full_recovery(ResourceRecoveryTrigger.TURN_STARTED),),
    ),
    ResourceId.BOON_OF_FATE: ResourceDefinition(
        ResourceKey(ResourceId.BOON_OF_FATE, ResourceKind.FEATURE_USE),
        ResourceId.BOON_OF_FATE.value,
        tuple(full_recovery(t) for t in (ResourceRecoveryTrigger.SHORT_REST, ResourceRecoveryTrigger.LONG_REST,
                                         ResourceRecoveryTrigger.INITIATIVE)),
    ),
    **{
        resource: ResourceDefinition(
            ResourceKey(resource, ResourceKind.FEATURE_USE),
            resource.value,
            (
                full_recovery(ResourceRecoveryTrigger.SHORT_REST),
                full_recovery(ResourceRecoveryTrigger.LONG_REST),
            ),
        )
        for resource in _SHORT_REST_RESOURCE_IDS
    },
    **{
        resource: ResourceDefinition(
            ResourceKey(resource, ResourceKind.FEATURE_USE),
            resource.value,
            (full_recovery(ResourceRecoveryTrigger.LONG_REST),),
        )
        for resource in _LONG_REST_RESOURCE_IDS
    },
}


def allows_slot_instead(resource: ResourceId | None) -> bool:
    definition = RESOURCE_DEFINITIONS.get(resource) if resource is not None else None
    return bool(definition and definition.allowsSpellSlotInstead)


def spend_resources(states: Sequence[ResourceState], costs: Sequence[ResourceCost]) -> list[ResourceState]:
    required = Counter[ResourceId]()
    for cost in costs:
        if cost.amount < 0:
            raise ValueError("Resource costs cannot be negative")
        required[cost.resource] += cost.amount

    by_id = {state.resource: state for state in states}
    for resource, amount in required.items():
        state = by_id.get(resource)
        available = state.current if state is not None else 0
        if available < amount:
            raise InsufficientResourceError(resource, amount, available)

    return [
        replace(state, current=state.current - required[state.resource])
        for state in states
    ]


def adjust_resource(state: ResourceState, current: int) -> ResourceState:
    return replace(state, current=max(0, min(int(current), state.maximum)))


def recover_resources(
    states: Sequence[ResourceState],
    definitions: Mapping[ResourceId, ResourceDefinition],
    trigger: ResourceRecoveryTrigger,
) -> list[ResourceState]:
    recovered: list[ResourceState] = []
    for state in states:
        definition = definitions.get(state.resource)
        recovery = next((entry for entry in definition.recoveries if entry.trigger == trigger), None) if definition else None
        if recovery is None:
            recovered.append(state)
            continue
        if recovery.restoreTo is not None:
            current = max(state.current, min(state.maximum, recovery.restoreTo))
        elif recovery.amount is not None:
            current = min(state.maximum, state.current + recovery.amount)
        else:
            current = state.maximum
        recovered.append(replace(state, current=current))
    return recovered


def resource_model_types() -> tuple[type, ...]:
    return (
        ResourceKind,
        ResourceId,
        ResourceRecoveryTrigger,
        ResourcePaymentScope,
        ResourceKey,
        ResourceRecovery,
        ResourceDefinition,
        ResourceState,
        ResourceCost,
        ResourceUpdate,
    )
