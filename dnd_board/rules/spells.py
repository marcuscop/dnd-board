from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, replace
from enum import Enum
from typing import Any

from dnd_board.character_sheet import (
    AbilityType,
    ClassType,
    ConditionDuration,
    ConditionType,
    CreatureType,
    DamageType,
    DiceType,
    SpellComponent,
    SpellAttackType,
    AttackRangeType,
    SpellCylinderArea,
    SpellDuration,
    SpellDurationUnit,
    SpellEffectTarget,
    SpellEffectTrigger,
    SpellEntry,
    TableSpellEffect,
    SpellId,
    SpellLineArea,
    SpellConeArea,
    SpellCubeArea,
    SpellRangeType,
    SpellRadiusArea,
    SpellSaveOutcome,
    SpellSavingThrow,
    SpellScaling,
    SpellScalingType,
    SpellSchool,
    SpellSource,
    SpellStatus,
    SpellTargeting, ReactionGroup,
    RestType,
    MovementAction, TimeEconomy,
    enum_key,
    enum_label,
    enum_value,
)
from dnd_board.rules.shared.effects import (
    AmountCalculation,
    AmountScaling,
    ActivatedEffect,
    ApplyEffect,
    AttackRoll,
    AttackRollEffect,
    HitRestriction,
    AttackRollType,
    CalculatedAmount,
    CancelPendingAction,
    CombinedAmount,
    ChoiceEffect,
    CollectionOperation,
    ConditionalEffect,
    ConditionChangeEffect,
    DropHeldEffect,
    ConditionOperation,
    DamageEffect,
    DamageDefenseEffect,
    DamageDefenseType,
    DiceAmount,
    DerivedAmount,
    DifficultyClass,
    DifficultyClassType,
    EffectTarget,
    EffectResultValue,
    EffectDuration,
    EffectDurationType,
    EndingCondition,
    EndingConditionType,
    EffectChoice,
    EffectNode,
    FeatureMechanics, TurnProtectionRule, SustainedAreaRule, ConjuredWeaponRule, RepeatedAttackRule,
    FixedAmount,
    HealingEffect,
    InstallOngoingEffect,
    InstanceScaling,
    Interaction,
    InteractionDecision,
    InteractionDecisionType,
    InteractionTiming,
    MaximumHitPointsEffect,
    MaximumHitPointsOperation,
    MovementEffect,
    MovementType,
    OngoingEffect,
    OngoingReplacementPolicy,
    PromptResponder,
    RepeatedEffect,
    RestEffect,
    ResolutionEventType,
    SavingThrow,
    SavingThrowEffect,
    ScalingBasis,
    SelectionId,
    SelectWeaponEffect,
    SequenceEffect,
    SourceIsSpellPredicate,
    TargetHasCreatureTypePredicate,
    TargetHasAnyCreatureTypePredicate,
    TemporaryHitPointsEffect,
    ThresholdDiceExpression,
    DiceThreshold,
    WeaponAbilityReference,
    WeaponAttackModification,
    WeaponAttackOption,
    WeaponAttackOptionId,
    WeaponDamageChoice,
    WeaponDamageTypeReference,
    WeaponEligibility,
)
from dnd_board.rules.equipment import EquipmentId
from dnd_board.rules.shared.resources import ResourceCost, ResourceId


class SpellListType(Enum):
    ARTIFICER = "Artificer"
    BARD = "Bard"
    CLERIC = "Cleric"
    DRUID = "Druid"
    PALADIN = "Paladin"
    RANGER = "Ranger"
    SORCERER = "Sorcerer"
    WARLOCK = "Warlock"
    WIZARD = "Wizard"


CLASS_SPELL_LISTS: dict[ClassType, SpellListType] = {
    ClassType.ARTIFICER: SpellListType.ARTIFICER,
    ClassType.BARD: SpellListType.BARD,
    ClassType.CLERIC: SpellListType.CLERIC,
    ClassType.DRUID: SpellListType.DRUID,
    ClassType.PALADIN: SpellListType.PALADIN,
    ClassType.RANGER: SpellListType.RANGER,
    ClassType.SORCERER: SpellListType.SORCERER,
    ClassType.WARLOCK: SpellListType.WARLOCK,
    ClassType.WIZARD: SpellListType.WIZARD,
}


CLASS_SPELL_LISTS: dict[ClassType, SpellListType] = {
    ClassType.ARTIFICER: SpellListType.ARTIFICER,
    ClassType.BARD: SpellListType.BARD,
    ClassType.CLERIC: SpellListType.CLERIC,
    ClassType.DRUID: SpellListType.DRUID,
    ClassType.PALADIN: SpellListType.PALADIN,
    ClassType.RANGER: SpellListType.RANGER,
    ClassType.SORCERER: SpellListType.SORCERER,
    ClassType.WARLOCK: SpellListType.WARLOCK,
    ClassType.WIZARD: SpellListType.WIZARD,
}


def class_spell_list(class_type: ClassType) -> SpellListType | None:
    return CLASS_SPELL_LISTS.get(class_type)


def spell_save(
    ability: AbilityType,
    outcome: SpellSaveOutcome = SpellSaveOutcome.NEGATES,
    *,
    repeat: SpellEffectTrigger | None = None,
    disadvantage_creature_types: tuple[CreatureType, ...] = (),
    forced_failure_creature_types: tuple[CreatureType, ...] = (),
) -> SpellSavingThrow:
    return SpellSavingThrow(
        ability=ability,
        outcome=outcome,
        repeat=repeat,
        disadvantageCreatureTypes=list(disadvantage_creature_types) or None,
        forcedFailureCreatureTypes=list(forced_failure_creature_types) or None,
    )


def spell_scaling(
    scaling_type: SpellScalingType,
    *,
    dice_count: int | None = None,
    dice_type: DiceType | None = None,
    static_bonus: int = 0,
    instances: int = 0,
    interval: int = 1,
    description: str = "",
) -> SpellScaling:
    additional_dice = None
    if dice_count is not None and dice_type is not None:
        additional_dice = DiceAmount(dice_count, dice_type)
    return SpellScaling(
        scalingType=scaling_type,
        additionalDice=additional_dice,
        additionalStaticBonus=static_bonus,
        additionalInstances=instances,
        interval=interval,
        description=description,
    )


def direct_effect_amount(
    dice_count: int,
    dice_type: DiceType,
    static_bonus: int = 0,
    bonus_ability: AbilityType | None = None,
    bonus_spellcasting_ability: bool = False,
) -> DiceAmount | CombinedAmount:
    amounts = [DiceAmount(dice_count, dice_type, staticBonus=static_bonus)]
    if bonus_ability is not None:
        amounts.append(CalculatedAmount(AmountCalculation.SOURCE_ABILITY_MODIFIER, ability=bonus_ability))
    if bonus_spellcasting_ability:
        amounts.append(CalculatedAmount(AmountCalculation.SOURCE_SPELLCASTING_MODIFIER))
    return amounts[0] if len(amounts) == 1 else CombinedAmount(amounts)


def direct_amount_scaling(scaling: list[SpellScaling] | None) -> list[AmountScaling]:
    converted: list[AmountScaling] = []
    for entry in scaling or []:
        if entry.scalingType not in {SpellScalingType.CANTRIP_LEVEL, SpellScalingType.SPELL_SLOT_LEVEL}:
            continue
        basis = ScalingBasis.CHARACTER_LEVEL if entry.scalingType == SpellScalingType.CANTRIP_LEVEL else ScalingBasis.SPELL_SLOT_LEVEL
        additional_dice = None
        if entry.additionalDice is not None:
            additional_dice = DiceAmount(
                entry.additionalDice.diceCount,
                entry.additionalDice.diceType,
                staticBonus=entry.additionalDice.staticBonus,
            )
        converted.append(
            AmountScaling(
                basis=basis,
                interval=entry.interval,
                additionalDice=additional_dice,
                additionalFixedAmount=entry.additionalStaticBonus,
                thresholds=[5, 11, 17] if entry.scalingType == SpellScalingType.CANTRIP_LEVEL else [],
            )
        )
    return converted


def direct_saving_throw(saving_throw: SpellSavingThrow) -> SavingThrow:
    return SavingThrow(
        ability=saving_throw.ability,
        difficultyClass=DifficultyClass(DifficultyClassType.SOURCE_SPELL_SAVE_DC),
        disadvantageCreatureTypes=list(saving_throw.disadvantageCreatureTypes or []),
        forcedFailureCreatureTypes=list(saving_throw.forcedFailureCreatureTypes or []),
    )


def direct_sequence(effects: list[EffectNode]) -> EffectNode:
    return effects[0] if len(effects) == 1 else SequenceEffect(effects)


def direct_condition_changes(
    conditions: tuple[EffectNode, ...] = (),
    removals: tuple[ConditionType, ...] = (),
) -> list[EffectNode]:
    return [
        *conditions,
        *[ApplyEffect(ConditionChangeEffect(condition, ConditionOperation.REMOVE)) for condition in removals],
    ]


def direct_condition_change(
    condition: ConditionType,
    *,
    duration: ConditionDuration = ConditionDuration.MANUAL,
    ending_saving_throw: AbilityType | None = None,
    ending_condition: EndingConditionType | None = None,
    removal_advantage: bool = False,
) -> EffectNode:
    effect_duration = {
        ConditionDuration.UNTIL_SHORT_REST: EffectDuration(EffectDurationType.UNTIL_SHORT_REST),
        ConditionDuration.UNTIL_LONG_REST: EffectDuration(EffectDurationType.UNTIL_LONG_REST),
    }.get(duration, EffectDuration(EffectDurationType.MANUAL))
    endings: list[EndingCondition] = []
    if ending_condition is not None and ending_saving_throw is not None:
        endings.append(EndingCondition(
            ending_condition,
            SavingThrow(ending_saving_throw, DifficultyClass(DifficultyClassType.SOURCE_SPELL_SAVE_DC)),
            advantage=removal_advantage,
        ))
    elif ending_saving_throw is not None:
        endings.append(EndingCondition(
            EndingConditionType.TARGET_SUCCEEDS_SAVE,
            SavingThrow(ending_saving_throw, DifficultyClass(DifficultyClassType.SOURCE_SPELL_SAVE_DC)),
        ))
    return ApplyEffect(ConditionChangeEffect(
        condition,
        ConditionOperation.ADD,
        duration=effect_duration,
        endingConditions=endings,
    ))


def failed_save_condition_change(
    condition: ConditionType,
    ability: AbilityType,
    *,
    save_ends: bool = False,
) -> EffectNode:
    return SavingThrowEffect(
        SavingThrow(ability, DifficultyClass(DifficultyClassType.SOURCE_SPELL_SAVE_DC)),
        onFailure=direct_condition_change(
            condition,
            ending_saving_throw=ability if save_ends else None,
        ),
    )


def wrap_direct_activation(
    effect: EffectNode,
    *,
    attack: SpellAttackType = SpellAttackType.NONE,
    saving_throw: SpellSavingThrow | None = None,
    target_creature_types: tuple[CreatureType, ...] = (),
    instances: int = 1,
    scaling: list[SpellScaling] | None = None,
    action_label: str = "",
    description: str = "",
) -> EffectNode:
    if saving_throw is not None:
        effect = SavingThrowEffect(direct_saving_throw(saving_throw), onFailure=effect)
    if attack != SpellAttackType.NONE:
        attack_range = (AttackRangeType.MELEE if attack == SpellAttackType.MELEE_SPELL_ATTACK
                        else AttackRangeType.RANGED)
        effect = AttackRollEffect(AttackRoll(AttackRollType.SPELL, attackRange=attack_range), onHit=effect)
    if target_creature_types:
        effect = ConditionalEffect([TargetHasAnyCreatureTypePredicate(list(target_creature_types))], effect)
    instance_scaling = next((entry for entry in scaling or [] if entry.additionalInstances), None)
    if instances > 1 or instance_scaling is not None:
        effect = RepeatedEffect(
            InstanceScaling(
                baseInstances=instances,
                basis=(ScalingBasis.SPELL_SLOT_LEVEL if instance_scaling and instance_scaling.scalingType == SpellScalingType.SPELL_SLOT_LEVEL else ScalingBasis.CHARACTER_LEVEL if instance_scaling else None),
                interval=instance_scaling.interval if instance_scaling else 1,
                additionalInstances=instance_scaling.additionalInstances if instance_scaling else 0,
                thresholds=[5, 11, 17] if instance_scaling and instance_scaling.scalingType == SpellScalingType.CANTRIP_LEVEL else [],
            ),
            effect,
        )
    return ActivatedEffect(effect, action_label, description) if action_label or description else effect


def spell_damage_effect(
    dice_count: int,
    dice_type: DiceType,
    damage_type: DamageType,
    *,
    static_bonus: int = 0,
    bonus_ability: AbilityType | None = None,
    bonus_spellcasting_ability: bool = False,
    trigger: SpellEffectTrigger = SpellEffectTrigger.ON_CAST,
    target: SpellEffectTarget = SpellEffectTarget.TARGET,
    attack: SpellAttackType = SpellAttackType.NONE,
    saving_throw: SpellSavingThrow | None = None,
    target_creature_types: tuple[CreatureType, ...] = (),
    max_hit_point_reduction_reset: RestType | None = None,
    consequences: tuple[EffectNode, ...] = (),
    scaling: list[SpellScaling] | None = None,
    instances: int = 1,
    instance_label: str = "",
    action_label: str = "",
    description: str = "",
) -> EffectNode:
    amount_scaling = direct_amount_scaling(scaling)

    def branch(multiplier_numerator: int = 1, multiplier_denominator: int = 1, apply_consequences: bool = True) -> EffectNode:
        nodes: list[EffectNode] = [ApplyEffect(DamageEffect(
            amount=direct_effect_amount(dice_count, dice_type, static_bonus, bonus_ability, bonus_spellcasting_ability),
            damageType=damage_type,
            target=EffectTarget.SOURCE if target == SpellEffectTarget.SELF else EffectTarget.TARGET,
            scaling=amount_scaling,
            multiplierNumerator=multiplier_numerator,
            multiplierDenominator=multiplier_denominator,
        ))]
        if apply_consequences:
            nodes.extend(consequences)
            if max_hit_point_reduction_reset is not None:
                nodes.append(ApplyEffect(MaximumHitPointsEffect(DerivedAmount(EffectResultValue.DAMAGE_APPLIED), MaximumHitPointsOperation.REDUCE, reset=max_hit_point_reduction_reset)))
        return direct_sequence(nodes)

    effect = branch()
    if saving_throw is not None:
        success = branch(1, 2, apply_consequences=False) if saving_throw.outcome == SpellSaveOutcome.HALF_DAMAGE else None
        effect = SavingThrowEffect(direct_saving_throw(saving_throw), onFailure=effect, onSuccess=success)
        saving_throw = None
    return wrap_direct_activation(
        effect,
        attack=attack,
        saving_throw=saving_throw,
        target_creature_types=target_creature_types,
        instances=instances,
        scaling=scaling,
        action_label=action_label or instance_label,
        description=description,
    )


def spell_multi_damage_effect(
    components: tuple[DamageEffect, ...],
    *,
    trigger: SpellEffectTrigger = SpellEffectTrigger.ON_CAST,
    target: SpellEffectTarget = SpellEffectTarget.TARGET,
    attack: SpellAttackType = SpellAttackType.NONE,
    saving_throw: SpellSavingThrow | None = None,
    target_creature_types: tuple[CreatureType, ...] = (),
    consequences: tuple[EffectNode, ...] = (),
    scaling: list[SpellScaling] | None = None,
    instances: int = 1,
    instance_label: str = "",
    action_label: str = "",
    description: str = "",
) -> EffectNode:
    if not components:
        raise ValueError("Spell damage components are required")
    def branch(numerator: int = 1, denominator: int = 1, apply_consequences: bool = True) -> EffectNode:
        nodes: list[EffectNode] = [
            ApplyEffect(replace(
                component,
                scaling=[*component.scaling, *direct_amount_scaling(scaling)],
                multiplierNumerator=numerator,
                multiplierDenominator=denominator,
            ))
            for component in components
        ]
        if apply_consequences:
            nodes.extend(consequences)
        return direct_sequence(nodes)

    effect = branch()
    if saving_throw is not None:
        success = branch(1, 2, apply_consequences=False) if saving_throw.outcome == SpellSaveOutcome.HALF_DAMAGE else None
        effect = SavingThrowEffect(direct_saving_throw(saving_throw), onFailure=effect, onSuccess=success)
        saving_throw = None
    return wrap_direct_activation(
        effect,
        attack=attack,
        saving_throw=saving_throw,
        target_creature_types=target_creature_types,
        instances=instances,
        scaling=scaling,
        action_label=action_label or instance_label,
        description=description,
    )


def spell_damage_type_choice_effects(
    dice_count: int,
    dice_type: DiceType,
    damage_types: tuple[DamageType, ...],
    *,
    action_prefix: str = "",
    **kwargs: Any,
) -> list[EffectNode]:
    return [
        spell_damage_effect(
            dice_count,
            dice_type,
            damage_type,
            action_label=f"{action_prefix} {enum_label(damage_type)}".strip(),
            **kwargs,
        )
        for damage_type in damage_types
    ]


def spell_healing_effect(
    dice_count: int,
    dice_type: DiceType,
    *,
    static_bonus: int = 0,
    bonus_ability: AbilityType | None = None,
    bonus_spellcasting_ability: bool = False,
    trigger: SpellEffectTrigger = SpellEffectTrigger.ON_CAST,
    target: SpellEffectTarget = SpellEffectTarget.TARGET,
    scaling: list[SpellScaling] | None = None,
    condition_removals: tuple[ConditionType, ...] = (),
    rest_type: RestType | None = None,
    action_label: str = "",
    description: str = "",
) -> EffectNode:
    effect_target = EffectTarget.SOURCE if target == SpellEffectTarget.SELF else EffectTarget.TARGET
    nodes: list[EffectNode] = []
    nodes.append(ApplyEffect(HealingEffect(
        direct_effect_amount(dice_count, dice_type, static_bonus, bonus_ability, bonus_spellcasting_ability),
        target=effect_target,
        scaling=direct_amount_scaling(scaling),
    )))
    nodes.extend(direct_condition_changes(removals=condition_removals))
    if rest_type is not None:
        nodes.append(ApplyEffect(RestEffect(rest_type, effect_target)))
    effect = direct_sequence(nodes)
    return ActivatedEffect(effect, action_label, description) if action_label or description else effect


def spell_temporary_hit_points_effect(
    dice_count: int,
    dice_type: DiceType,
    *,
    static_bonus: int = 0,
    bonus_ability: AbilityType | None = None,
    bonus_spellcasting_ability: bool = False,
    trigger: SpellEffectTrigger = SpellEffectTrigger.ON_CAST,
    target: SpellEffectTarget = SpellEffectTarget.TARGET,
    scaling: list[SpellScaling] | None = None,
    action_label: str = "",
    description: str = "",
) -> EffectNode:
    effect: EffectNode = ApplyEffect(TemporaryHitPointsEffect(
        direct_effect_amount(dice_count, dice_type, static_bonus, bonus_ability, bonus_spellcasting_ability),
        EffectTarget.SOURCE if target == SpellEffectTarget.SELF else EffectTarget.TARGET,
        direct_amount_scaling(scaling),
    ))
    return ActivatedEffect(effect, action_label, description) if action_label or description else effect


def spell_condition_effect(
    condition: ConditionType,
    *,
    drop_held: bool = False,
    duration: ConditionDuration = ConditionDuration.MANUAL,
    save_ends: bool = False,
    ending_condition: EndingConditionType | None = None,
    removal_advantage: bool = False,
    condition_removals: tuple[ConditionType, ...] = (),
    trigger: SpellEffectTrigger = SpellEffectTrigger.ON_FAILED_SAVE,
    target: SpellEffectTarget = SpellEffectTarget.TARGET,
    saving_throw: SpellSavingThrow | None = None,
    target_creature_types: tuple[CreatureType, ...] = (),
    scaling: list[SpellScaling] | None = None,
    action_label: str = "",
    description: str = "",
) -> EffectNode:
    changes = direct_condition_changes((direct_condition_change(
        condition,
        duration=duration,
        ending_saving_throw=saving_throw.ability if saving_throw is not None and (save_ends or ending_condition is not None) else None,
        ending_condition=ending_condition,
        removal_advantage=removal_advantage,
    ),), condition_removals)
    if drop_held:
        changes.insert(0, ApplyEffect(DropHeldEffect()))
    return wrap_direct_activation(direct_sequence(changes), saving_throw=saving_throw, target_creature_types=target_creature_types, scaling=scaling, action_label=action_label, description=description)


def spell_conditions_effect(
    conditions: tuple[ConditionType, ...],
    *,
    duration: ConditionDuration = ConditionDuration.MANUAL,
    save_ends: bool = False,
    ending_condition: EndingConditionType | None = None,
    removal_advantage: bool = False,
    trigger: SpellEffectTrigger = SpellEffectTrigger.ON_FAILED_SAVE,
    target: SpellEffectTarget = SpellEffectTarget.TARGET,
    saving_throw: SpellSavingThrow | None = None,
    scaling: list[SpellScaling] | None = None,
    action_label: str = "",
    description: str = "",
) -> EffectNode:
    changes = tuple(direct_condition_change(
        condition,
        duration=duration,
        ending_saving_throw=saving_throw.ability if saving_throw is not None and (save_ends or ending_condition is not None) else None,
        ending_condition=ending_condition,
        removal_advantage=removal_advantage,
    ) for condition in conditions)
    return wrap_direct_activation(
        direct_sequence(direct_condition_changes(changes)),
        saving_throw=saving_throw,
        scaling=scaling,
        action_label=action_label,
        description=description,
    )


def spell_roll_modifier_effect(
    condition: ConditionType,
    *,
    saving_throw: SpellSavingThrow | None = None,
    scaling: list[SpellScaling] | None = None,
    action_label: str = "",
    description: str = "",
) -> EffectNode:
    return wrap_direct_activation(
        ApplyEffect(ConditionChangeEffect(condition, ConditionOperation.ADD)),
        saving_throw=saving_throw,
        scaling=scaling,
        action_label=action_label,
        description=description,
    )


DAMAGE_RESISTANCE_SPELL_CONDITIONS: tuple[tuple[DamageType, ConditionType], ...] = (
    (DamageType.ACID, ConditionType.RESISTANCE_ACID),
    (DamageType.BLUDGEONING, ConditionType.RESISTANCE_BLUDGEONING),
    (DamageType.COLD, ConditionType.RESISTANCE_COLD),
    (DamageType.FIRE, ConditionType.RESISTANCE_FIRE),
    (DamageType.FORCE, ConditionType.RESISTANCE_FORCE),
    (DamageType.LIGHTNING, ConditionType.RESISTANCE_LIGHTNING),
    (DamageType.NECROTIC, ConditionType.RESISTANCE_NECROTIC),
    (DamageType.PIERCING, ConditionType.RESISTANCE_PIERCING),
    (DamageType.POISON, ConditionType.RESISTANCE_POISON),
    (DamageType.PSYCHIC, ConditionType.RESISTANCE_PSYCHIC),
    (DamageType.RADIANT, ConditionType.RESISTANCE_RADIANT),
    (DamageType.SLASHING, ConditionType.RESISTANCE_SLASHING),
    (DamageType.THUNDER, ConditionType.RESISTANCE_THUNDER),
)


def spell_damage_resistance_effects() -> list[EffectNode]:
    return [
        spell_condition_effect(
            condition,
            action_label=enum_label(damage_type),
            description=f"While active, reduce {enum_label(damage_type)} damage dealt to the target by 1d4. Remove manually when the spell ends.",
        )
        for damage_type, condition in DAMAGE_RESISTANCE_SPELL_CONDITIONS
    ]


@dataclass(frozen=True)
class SpellCatalogMetadata:
    spellId: SpellId
    spellLists: tuple[SpellListType, ...]
    url: str
    castingDuration: SpellDuration | None = None
    triggered: bool = False
    material: bool = False
    materialCost: bool = False
    materialConsumed: bool = False


def spell_catalog() -> dict[SpellId, SpellEntry]:
    return {spell_id: clone_spell_entry(spell) for spell_id, spell in SPELL_CATALOG.items()}


def spell_entry(value: str | SpellId) -> SpellEntry | None:
    spell_id = value if isinstance(value, SpellId) else enum_value(SpellId, value)
    spell = SPELL_CATALOG.get(spell_id)
    return clone_spell_entry(spell) if spell is not None else None


def spell_metadata(value: str | SpellId) -> SpellCatalogMetadata | None:
    spell_id = value if isinstance(value, SpellId) else enum_value(SpellId, value)
    return SPELL_METADATA.get(spell_id)


def spell_metadata_for_list(
    spell_list: SpellListType,
    *,
    maximum_level: int | None = None,
    exact_level: int | None = None,
    schools: set[SpellSchool] | None = None,
) -> list[SpellCatalogMetadata]:
    return [
        metadata
        for metadata in _SPELLS_BY_LIST.get(spell_list, ())
        if (maximum_level is None or SPELL_CATALOG[metadata.spellId].level <= maximum_level)
        and (exact_level is None or SPELL_CATALOG[metadata.spellId].level == exact_level)
        and (schools is None or SPELL_CATALOG[metadata.spellId].school in schools)
    ]


def spell_entries_for_list(
    spell_list: SpellListType,
    *,
    maximum_level: int | None = None,
    exact_level: int | None = None,
    schools: set[SpellSchool] | None = None,
    source: SpellSource = SpellSource.WIZARD,
    casting_ability: AbilityType = AbilityType.INTELLIGENCE,
) -> list[SpellEntry]:
    return [
        normalized_spell_entry(SPELL_CATALOG[metadata.spellId], source=source, casting_ability=casting_ability)
        for metadata in spell_metadata_for_list(
            spell_list,
            maximum_level=maximum_level,
            exact_level=exact_level,
            schools=schools,
        )
    ]


def class_spell_entries(
    character_class: ClassType,
    *,
    source: SpellSource,
    casting_ability: AbilityType,
    maximum_level: int | None = None,
) -> list[SpellEntry]:
    spell_list = CLASS_SPELL_LISTS.get(character_class)
    if spell_list is None:
        return []
    return spell_entries_for_list(
        spell_list,
        maximum_level=maximum_level,
        source=source,
        casting_ability=casting_ability,
    )


def spell_entry_for_list(
    value: str | SpellId,
    spell_list: SpellListType,
    *,
    source: SpellSource = SpellSource.WIZARD,
    casting_ability: AbilityType = AbilityType.INTELLIGENCE,
) -> SpellEntry | None:
    spell = spell_entry(value)
    metadata = spell_metadata(value)
    if spell is None or metadata is None or spell_list not in metadata.spellLists:
        return None
    return normalized_spell_entry(spell, source=source, casting_ability=casting_ability)


def artificer_spell_entry(value: str | SpellId, *, casting_ability: AbilityType = AbilityType.INTELLIGENCE) -> SpellEntry | None:
    return spell_entry_for_list(value, SpellListType.ARTIFICER, source=SpellSource.ARTIFICER, casting_ability=casting_ability)


def artificer_spell_entries(*, maximum_level: int | None = None, exact_level: int | None = None, schools: set[SpellSchool] | None = None, casting_ability: AbilityType = AbilityType.INTELLIGENCE) -> list[SpellEntry]:
    return spell_entries_for_list(SpellListType.ARTIFICER, maximum_level=maximum_level, exact_level=exact_level, schools=schools, source=SpellSource.ARTIFICER, casting_ability=casting_ability)


def bard_spell_entry(value: str | SpellId, *, casting_ability: AbilityType = AbilityType.CHARISMA) -> SpellEntry | None:
    return spell_entry_for_list(value, SpellListType.BARD, source=SpellSource.BARD, casting_ability=casting_ability)


def bard_spell_entries(*, maximum_level: int | None = None, exact_level: int | None = None, schools: set[SpellSchool] | None = None, casting_ability: AbilityType = AbilityType.CHARISMA) -> list[SpellEntry]:
    return spell_entries_for_list(SpellListType.BARD, maximum_level=maximum_level, exact_level=exact_level, schools=schools, source=SpellSource.BARD, casting_ability=casting_ability)


def cleric_spell_entry(value: str | SpellId, *, casting_ability: AbilityType = AbilityType.WISDOM) -> SpellEntry | None:
    return spell_entry_for_list(value, SpellListType.CLERIC, source=SpellSource.CLERIC, casting_ability=casting_ability)


def cleric_spell_entries(*, maximum_level: int | None = None, exact_level: int | None = None, schools: set[SpellSchool] | None = None, casting_ability: AbilityType = AbilityType.WISDOM) -> list[SpellEntry]:
    return spell_entries_for_list(SpellListType.CLERIC, maximum_level=maximum_level, exact_level=exact_level, schools=schools, source=SpellSource.CLERIC, casting_ability=casting_ability)


def druid_spell_entry(value: str | SpellId, *, casting_ability: AbilityType = AbilityType.WISDOM) -> SpellEntry | None:
    return spell_entry_for_list(value, SpellListType.DRUID, source=SpellSource.DRUID, casting_ability=casting_ability)


def druid_spell_entries(*, maximum_level: int | None = None, exact_level: int | None = None, schools: set[SpellSchool] | None = None, casting_ability: AbilityType = AbilityType.WISDOM) -> list[SpellEntry]:
    return spell_entries_for_list(SpellListType.DRUID, maximum_level=maximum_level, exact_level=exact_level, schools=schools, source=SpellSource.DRUID, casting_ability=casting_ability)


def paladin_spell_entry(value: str | SpellId, *, casting_ability: AbilityType = AbilityType.CHARISMA) -> SpellEntry | None:
    return spell_entry_for_list(value, SpellListType.PALADIN, source=SpellSource.PALADIN, casting_ability=casting_ability)


def paladin_spell_entries(*, maximum_level: int | None = None, exact_level: int | None = None, schools: set[SpellSchool] | None = None, casting_ability: AbilityType = AbilityType.CHARISMA) -> list[SpellEntry]:
    return spell_entries_for_list(SpellListType.PALADIN, maximum_level=maximum_level, exact_level=exact_level, schools=schools, source=SpellSource.PALADIN, casting_ability=casting_ability)


def ranger_spell_entry(value: str | SpellId, *, casting_ability: AbilityType = AbilityType.WISDOM) -> SpellEntry | None:
    return spell_entry_for_list(value, SpellListType.RANGER, source=SpellSource.RANGER, casting_ability=casting_ability)


def ranger_spell_entries(*, maximum_level: int | None = None, exact_level: int | None = None, schools: set[SpellSchool] | None = None, casting_ability: AbilityType = AbilityType.WISDOM) -> list[SpellEntry]:
    return spell_entries_for_list(SpellListType.RANGER, maximum_level=maximum_level, exact_level=exact_level, schools=schools, source=SpellSource.RANGER, casting_ability=casting_ability)


def sorcerer_spell_entry(value: str | SpellId, *, casting_ability: AbilityType = AbilityType.CHARISMA) -> SpellEntry | None:
    return spell_entry_for_list(value, SpellListType.SORCERER, source=SpellSource.SORCERER, casting_ability=casting_ability)


def sorcerer_spell_entries(*, maximum_level: int | None = None, exact_level: int | None = None, schools: set[SpellSchool] | None = None, casting_ability: AbilityType = AbilityType.CHARISMA) -> list[SpellEntry]:
    return spell_entries_for_list(SpellListType.SORCERER, maximum_level=maximum_level, exact_level=exact_level, schools=schools, source=SpellSource.SORCERER, casting_ability=casting_ability)


def warlock_spell_entry(value: str | SpellId, *, casting_ability: AbilityType = AbilityType.CHARISMA) -> SpellEntry | None:
    return spell_entry_for_list(value, SpellListType.WARLOCK, source=SpellSource.WARLOCK, casting_ability=casting_ability)


def warlock_spell_entries(*, maximum_level: int | None = None, exact_level: int | None = None, schools: set[SpellSchool] | None = None, casting_ability: AbilityType = AbilityType.CHARISMA) -> list[SpellEntry]:
    return spell_entries_for_list(SpellListType.WARLOCK, maximum_level=maximum_level, exact_level=exact_level, schools=schools, source=SpellSource.WARLOCK, casting_ability=casting_ability)


def normalized_spell_entry(
    spell: SpellEntry,
    *,
    source: SpellSource,
    casting_ability: AbilityType,
) -> SpellEntry:
    status = SpellStatus(
        source=source,
        castingAbility=casting_ability,
        resourceId=spell.resourceId,
        reset=spell.reset,
    )
    return replace(
        spell,
        status=status,
        components=list(spell.components),
        resourceCosts=spell_resource_costs(replace(spell, status=status)),
        mechanics=deepcopy(spell.mechanics),
    )


def direct_repeated_spell(spell: SpellEntry) -> bool:
    effects = spell.mechanics.activatedEffects if spell.mechanics else []
    if len(effects) != 1:
        return False
    root = effects[0].effect if isinstance(effects[0], ActivatedEffect) else effects[0]
    return isinstance(root, RepeatedEffect)


def spell_resource_costs(spell: SpellEntry) -> tuple[ResourceCost, ...]:
    if spell.mechanics and (spell.mechanics.repeatedAttack or spell.mechanics.bonusMovementActions):
        return (ResourceCost(spell.resourceId or ResourceId.SPELL_SLOT),)
    if spell.mechanics and (spell.mechanics.turnProtection or spell.mechanics.sustainedArea or spell.mechanics.conjuredWeapon) and not spell.resourceId:
        return (ResourceCost(ResourceId.SPELL_SLOT),)
    if spell.level == 0 or spell.resourceId is not None or spell.source is None:
        return ()
    # One direct repeated damage action shares a payment across its indexed parts.
    # Multiple independent controls and nested repetitions still require a shared cast.
    activated = spell.mechanics.activatedEffects if spell.mechanics is not None else []
    if spell.mechanics and spell.mechanics.meleeHitSpell:
        return (ResourceCost(ResourceId.SPELL_SLOT),)
    if len(activated) != 1:
        return ()
    if not direct_repeated_spell(spell) and contains_repeated_effect(activated[0]):
        return ()
    return (ResourceCost(ResourceId.SPELL_SLOT),)


def contains_repeated_effect(effect: EffectNode | None) -> bool:
    if isinstance(effect, RepeatedEffect):
        return True
    if isinstance(effect, ActivatedEffect):
        return contains_repeated_effect(effect.effect)
    if isinstance(effect, SequenceEffect):
        return any(contains_repeated_effect(child) for child in effect.effects)
    if isinstance(effect, SavingThrowEffect):
        return contains_repeated_effect(effect.onFailure) or contains_repeated_effect(effect.onSuccess)
    if isinstance(effect, AttackRollEffect):
        return contains_repeated_effect(effect.onHit) or contains_repeated_effect(effect.onMiss)
    if isinstance(effect, ConditionalEffect):
        return contains_repeated_effect(effect.whenTrue) or contains_repeated_effect(effect.whenFalse)
    if isinstance(effect, ChoiceEffect):
        return any(contains_repeated_effect(choice.effect) for choice in effect.choices)
    return False


def clone_spell_entry(spell: SpellEntry) -> SpellEntry:
    return replace(
        spell,
        components=list(spell.components),
        status=replace(spell.status),
        mechanics=deepcopy(spell.mechanics),
    )


def spell_description(metadata: SpellCatalogMetadata, spell: SpellEntry) -> str:
    casting_label = metadata.castingDuration.summary if metadata.castingDuration is not None else enum_label(spell.castingTime)
    range_label = spell.targeting.summary
    components_label = ", ".join(enum_label(component) for component in spell.components) if spell.components else "None"
    duration_label = spell.duration.summary
    details = [
        f"Spell lists: {', '.join(spell_list.value for spell_list in metadata.spellLists)}.",
        f"Casting time: {casting_label}.",
        f"Range: {range_label}.",
        f"Components: {components_label}.",
        f"Duration: {duration_label}.",
    ]
    if metadata.triggered:
        details.append("Casting has a special trigger.")
    if metadata.materialCost:
        details.append("Material component has a listed cost.")
    if metadata.materialConsumed:
        details.append("Material component is consumed.")
    return " ".join(details)



@dataclass(frozen=True)
class SpellCatalogRecord:
    entry: SpellEntry
    spellLists: tuple[SpellListType, ...]
    url: str
    triggered: bool = False
    material: bool = False
    materialCost: bool = False
    materialConsumed: bool = False


def spell_metadata_from_record(record: SpellCatalogRecord) -> SpellCatalogMetadata:
    return SpellCatalogMetadata(
        spellId=record.entry.id,
        spellLists=record.spellLists,
        url=record.url,
        castingDuration=record.entry.castingDuration,
        triggered=record.triggered,
        material=record.material,
        materialCost=record.materialCost,
        materialConsumed=record.materialConsumed,
    )


def spell_entry_from_record(record: SpellCatalogRecord) -> SpellEntry:
    metadata = spell_metadata_from_record(record)
    spell = clone_spell_entry(record.entry)
    return replace(spell, description=spell_description(metadata, spell))


def build_spell_catalog(records: tuple[SpellCatalogRecord, ...]) -> dict[SpellId, SpellEntry]:
    return {record.entry.id: spell_entry_from_record(record) for record in records}


def build_spell_metadata(records: tuple[SpellCatalogRecord, ...]) -> dict[SpellId, SpellCatalogMetadata]:
    return {record.entry.id: spell_metadata_from_record(record) for record in records}


def saving_throw_damage_mechanics(
    dice_count: int,
    dice_type: DiceType,
    damage_type: DamageType,
    saving_throw: AbilityType,
) -> FeatureMechanics:
    scaling = [AmountScaling(
        basis=ScalingBasis.SPELL_SLOT_LEVEL,
        interval=1,
        additionalDice=DiceAmount(1, dice_type),
    )]
    return FeatureMechanics(activatedEffects=[
        SavingThrowEffect(
            savingThrow=SavingThrow(
                saving_throw,
                DifficultyClass(DifficultyClassType.SOURCE_SPELL_SAVE_DC),
            ),
            onFailure=ApplyEffect(DamageEffect(
                amount=DiceAmount(dice_count, dice_type),
                damageType=damage_type,
                scaling=scaling,
            )),
            onSuccess=ApplyEffect(DamageEffect(
                amount=DiceAmount(dice_count, dice_type),
                damageType=damage_type,
                scaling=scaling,
                multiplierNumerator=1,
                multiplierDenominator=2,
            )),
        )
    ])


def spellcasting_healing_mechanics(dice_count: int, dice_type: DiceType) -> FeatureMechanics:
    return FeatureMechanics(activatedEffects=[
        ApplyEffect(HealingEffect(
            amount=CombinedAmount([
                DiceAmount(dice_count, dice_type),
                CalculatedAmount(AmountCalculation.SOURCE_SPELLCASTING_MODIFIER),
            ]),
            scaling=[AmountScaling(
                basis=ScalingBasis.SPELL_SLOT_LEVEL,
                interval=1,
                additionalDice=DiceAmount(dice_count, dice_type),
            )],
        ))
    ])


def cantrip_damage_scaling(dice_type: DiceType, dice_count: int = 1) -> list[AmountScaling]:
    return [AmountScaling(
        basis=ScalingBasis.CHARACTER_LEVEL,
        interval=1,
        additionalDice=DiceAmount(dice_count, dice_type),
        thresholds=[5, 11, 17],
    )]


def spell_attack_damage_mechanics(
    dice_count: int,
    dice_type: DiceType,
    damage_type: DamageType,
    *,
    scaling: list[AmountScaling] | None = None,
    attack_range: AttackRangeType | None = None,
    restriction: HitRestriction | None = None,
    ready_melee: bool = False,
    repeated_attack: RepeatedAttackRule | None = None,
    additional_on_hit: list[EffectNode] | None = None,
    bonus_spellcasting_ability: bool = False,
) -> FeatureMechanics:
    amount = DiceAmount(dice_count, dice_type)
    effect_amount = CombinedAmount([amount, CalculatedAmount(AmountCalculation.SOURCE_SPELLCASTING_MODIFIER)]) if bonus_spellcasting_ability else amount
    damage = ApplyEffect(DamageEffect(
        amount=effect_amount,
        damageType=damage_type,
        scaling=scaling or [],
    ))
    on_hit: EffectNode = damage
    if additional_on_hit:
        on_hit = SequenceEffect([damage, *additional_on_hit])
    return FeatureMechanics(readyMeleeAttack=ready_melee, repeatedAttack=repeated_attack, activatedEffects=[
        AttackRollEffect(
            attack=AttackRoll(AttackRollType.SPELL, attackRange=attack_range, restriction=restriction),
            onHit=on_hit,
        )
    ])


def spell_attack_damage_choice_mechanics(
    dice_count: int,
    dice_type: DiceType,
    damage_types: tuple[DamageType, ...],
    *,
    attack_range: AttackRangeType | None = None,
    scaling: list[AmountScaling] | None = None,
) -> FeatureMechanics:
    return FeatureMechanics(activatedEffects=[ChoiceEffect(choices=[
        EffectChoice(
            option=damage_type,
            effect=spell_attack_damage_mechanics(
                dice_count,
                dice_type,
                damage_type,
                attack_range=attack_range,
                scaling=scaling,
            ).activatedEffects[0],
        )
        for damage_type in damage_types
    ])])


def repeated_spell_attack_damage_mechanics(
    dice_count: int,
    dice_type: DiceType,
    damage_type: DamageType,
    instances: InstanceScaling,
    *, attack_range: AttackRangeType | None = None,
) -> FeatureMechanics:
    attack = spell_attack_damage_mechanics(dice_count, dice_type, damage_type, attack_range=attack_range).activatedEffects[0]
    return FeatureMechanics(activatedEffects=[RepeatedEffect(instances=instances, effect=attack)])


def saving_throw_damage_node(
    dice_count: int,
    dice_type: DiceType,
    damage_type: DamageType,
    saving_throw: AbilityType,
    *,
    half_damage_on_success: bool = False,
    scaling: list[AmountScaling] | None = None,
    additional_on_failure: list[EffectNode] | None = None,
) -> SavingThrowEffect:
    damage = DamageEffect(
        amount=DiceAmount(dice_count, dice_type),
        damageType=damage_type,
        scaling=scaling or [],
    )
    failure: EffectNode = ApplyEffect(damage)
    if additional_on_failure:
        failure = SequenceEffect([failure, *additional_on_failure])
    success = None
    if half_damage_on_success:
        success = ApplyEffect(replace(damage, multiplierNumerator=1, multiplierDenominator=2))
    return SavingThrowEffect(
        savingThrow=SavingThrow(
            saving_throw,
            DifficultyClass(DifficultyClassType.SOURCE_SPELL_SAVE_DC),
        ),
        onFailure=failure,
        onSuccess=success,
    )


def spell_attack_with_followup_mechanics(
    dice_count: int,
    dice_type: DiceType,
    damage_type: DamageType,
    followup: EffectNode,
    *,
    attack_range: AttackRangeType | None = None,
    scaling: list[AmountScaling] | None = None,
) -> FeatureMechanics:
    hit_damage = ApplyEffect(DamageEffect(
        amount=DiceAmount(dice_count, dice_type),
        damageType=damage_type,
        scaling=scaling or [],
    ))
    return FeatureMechanics(activatedEffects=[AttackRollEffect(
        attack=AttackRoll(AttackRollType.SPELL, attackRange=attack_range),
        onHit=SequenceEffect([hit_damage, followup]),
        onMiss=followup,
    )])


def saving_throw_condition_mechanics(
    conditions: tuple[ConditionType, ...],
    saving_throw: AbilityType,
) -> FeatureMechanics:
    condition_effects = [ApplyEffect(ConditionChangeEffect(condition, ConditionOperation.ADD)) for condition in conditions]
    on_failure: EffectNode = condition_effects[0] if len(condition_effects) == 1 else SequenceEffect(condition_effects)
    return FeatureMechanics(activatedEffects=[SavingThrowEffect(
        savingThrow=SavingThrow(saving_throw, DifficultyClass(DifficultyClassType.SOURCE_SPELL_SAVE_DC)),
        onFailure=on_failure,
    )])


def true_strike_mechanics() -> FeatureMechanics:
    radiant_bonus = ApplyEffect(DamageEffect(
        DiceAmount(0, DiceType.D6),
        DamageType.RADIANT,
        scaling=[AmountScaling(
            ScalingBasis.CHARACTER_LEVEL,
            interval=1,
            additionalDice=DiceAmount(1, DiceType.D6),
            thresholds=[5, 11, 17],
        )],
    ))
    return FeatureMechanics(activatedEffects=[ActivatedEffect(
        label="Cast",
        effect=SelectWeaponEffect(
            SelectionId.WEAPON,
            WeaponEligibility(),
            ChoiceEffect(choices=[
                EffectChoice(
                    WeaponDamageChoice.NORMAL,
                    AttackRollEffect(
                        AttackRoll(AttackRollType.WEAPON),
                        onHit=radiant_bonus,
                        weaponSelection=SelectionId.WEAPON,
                        weaponModification=WeaponAttackModification(
                            ability=WeaponAbilityReference.SOURCE_SPELLCASTING,
                        ),
                    ),
                ),
                EffectChoice(
                    WeaponDamageChoice.RADIANT,
                    AttackRollEffect(
                        AttackRoll(AttackRollType.WEAPON),
                        onHit=radiant_bonus,
                        weaponSelection=SelectionId.WEAPON,
                        weaponModification=WeaponAttackModification(
                            ability=WeaponAbilityReference.SOURCE_SPELLCASTING,
                            damageType=WeaponDamageTypeReference.FIXED,
                            fixedDamageType=DamageType.RADIANT,
                        ),
                    ),
                ),
            ]),
        ),
    )])


def shillelagh_mechanics() -> FeatureMechanics:
    source_ability = WeaponAttackModification(
        ability=WeaponAbilityReference.SOURCE_SPELLCASTING,
    )
    force_damage = WeaponAttackModification(
        damageType=WeaponDamageTypeReference.FIXED,
        fixedDamageType=DamageType.FORCE,
    )
    source_ability_force_damage = WeaponAttackModification(
        ability=WeaponAbilityReference.SOURCE_SPELLCASTING,
        damageType=WeaponDamageTypeReference.FIXED,
        fixedDamageType=DamageType.FORCE,
    )
    return FeatureMechanics(activatedEffects=[ActivatedEffect(
        label="Imbue",
        effect=SelectWeaponEffect(
            SelectionId.WEAPON,
            WeaponEligibility(equipmentIds=(EquipmentId.CLUB, EquipmentId.QUARTERSTAFF)),
            InstallOngoingEffect(OngoingEffect(
                duration=EffectDuration(EffectDurationType.MANUAL),
                endingConditions=(
                    EndingCondition(EndingConditionType.MANUAL),
                    EndingCondition(EndingConditionType.SOURCE_UNEQUIPPED),
                    EndingCondition(EndingConditionType.REST_COMPLETED),
                ),
                weaponAttackModifications=(WeaponAttackModification(
                    damageDice=ThresholdDiceExpression((
                        DiceThreshold(1, DiceAmount(1, DiceType.D8)),
                        DiceThreshold(5, DiceAmount(1, DiceType.D10)),
                        DiceThreshold(11, DiceAmount(1, DiceType.D12)),
                        DiceThreshold(17, DiceAmount(2, DiceType.D6)),
                    )),
                ),),
                weaponAttackOptions=(
                    WeaponAttackOption(
                        WeaponAttackOptionId.ORIGINAL,
                        "Normal ability / normal damage",
                        WeaponAttackModification(),
                    ),
                    WeaponAttackOption(
                        WeaponAttackOptionId.SPELLCASTING_ABILITY,
                        "Spellcasting ability / normal damage",
                        source_ability,
                    ),
                    WeaponAttackOption(
                        WeaponAttackOptionId.ALTERNATE_DAMAGE_TYPE,
                        "Normal ability / Force damage",
                        force_damage,
                    ),
                    WeaponAttackOption(
                        WeaponAttackOptionId.SPELLCASTING_ABILITY_AND_ALTERNATE_DAMAGE_TYPE,
                        "Spellcasting ability / Force damage",
                        source_ability_force_damage,
                    ),
                ),
                replacement=OngoingReplacementPolicy.SAME_SOURCE,
            )),
        ),
    )])


SPELL_CATALOG_RECORDS: tuple[SpellCatalogRecord, ...] = (
    SpellCatalogRecord(
        entry=SpellEntry(
            id=SpellId.ACID_SPLASH,
            name=SpellId.ACID_SPLASH,
            level=0,
            school=SpellSchool.EVOCATION,
            castingTime=TimeEconomy.ACTION,
            targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, area=SpellRadiusArea(radiusFeet=5)),
            duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS),
            components=[SpellComponent.VERBAL, SpellComponent.SOMATIC],
            description="",
            mechanics=FeatureMechanics(activatedEffects=[saving_throw_damage_node(1, DiceType.D6, DamageType.ACID, AbilityType.DEXTERITY, scaling=cantrip_damage_scaling(DiceType.D6))]),
        ),
        spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD),
        url='http://dnd2024.wikidot.com/spell:acid-splash',
    ),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BLADE_WARD, name=SpellId.BLADE_WARD, level=0, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.BLADE_WARD, trigger=SpellEffectTrigger.ON_CAST, target=SpellEffectTarget.SELF, action_label="Ward", description="Until the spell ends, attackers subtract 1d4 from attack rolls against you.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:blade-ward'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CHILL_TOUCH, name=SpellId.CHILL_TOUCH, level=0, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH, attackNote="Attack a target within reach. On a hit, prevent healing until the end of your next turn. Track outside initiative at the table."), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=spell_attack_damage_mechanics(1, DiceType.D10, DamageType.NECROTIC, attack_range=AttackRangeType.MELEE, ready_melee=True, restriction=HitRestriction.NO_HEALING_UNTIL_SOURCE_TURN_END, scaling=cantrip_damage_scaling(DiceType.D10))), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:chill-touch'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DANCING_LIGHTS, name=SpellId.DANCING_LIGHTS, level=0, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:dancing-lights', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DRUIDCRAFT, name=SpellId.DRUIDCRAFT, level=0, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:druidcraft'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ELDRITCH_BLAST, name=SpellId.ELDRITCH_BLAST, level=0, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=repeated_spell_attack_damage_mechanics(1, DiceType.D10, DamageType.FORCE, InstanceScaling(baseInstances=1, basis=ScalingBasis.CHARACTER_LEVEL, additionalInstances=1, thresholds=[5, 11, 17]), attack_range=AttackRangeType.RANGED)), spellLists=(SpellListType.WARLOCK,), url='http://dnd2024.wikidot.com/spell:eldritch-blast'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ELEMENTALISM, name=SpellId.ELEMENTALISM, level=0, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:elementalism'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FIRE_BOLT, name=SpellId.FIRE_BOLT, level=0, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=replace(spell_attack_damage_mechanics(1, DiceType.D10, DamageType.FIRE, attack_range=AttackRangeType.RANGED, scaling=cantrip_damage_scaling(DiceType.D10)), readyRangedAttack=True)), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:fire-bolt'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FRIENDS, name=SpellId.FRIENDS, level=0, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.CHARMED, saving_throw=spell_save(AbilityType.WISDOM), target_creature_types=(CreatureType.HUMANOID,), action_label="Charm", description="The target succeeds automatically if it isn't a Humanoid, if you are fighting it, or if you cast this spell on it within the past 24 hours. The spell ends early if the target takes damage or if you make an attack roll, deal damage, or force a saving throw.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:friends', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GUIDANCE, name=SpellId.GUIDANCE, level=0, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_roll_modifier_effect(ConditionType.GUIDANCE, action_label="Guidance", description="While active, add 1d4 to ability checks. Remove manually after the spell is used or ends.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:guidance'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LIGHT, name=SpellId.LIGHT, level=0, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.CLERIC, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:light', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MAGE_HAND, name=SpellId.MAGE_HAND, level=0, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mage-hand'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MENDING, name=SpellId.MENDING, level=0, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mending', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MESSAGE, name=SpellId.MESSAGE, level=0, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.ROUND, amount=1), components=[SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:message', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MIND_SLIVER, name=SpellId.MIND_SLIVER, level=0, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.ROUND, amount=1), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(1, DiceType.D6, DamageType.PSYCHIC, saving_throw=spell_save(AbilityType.INTELLIGENCE), scaling=[spell_scaling(SpellScalingType.CANTRIP_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Damage increases at character levels 5, 11, and 17.")], description="On a failed save, subtract 1d4 from the target's next saving throw before the end of your next turn.")])), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mind-sliver'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MINOR_ILLUSION, name=SpellId.MINOR_ILLUSION, level=0, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:minor-illusion', material=True),
    SpellCatalogRecord(
        entry=SpellEntry(
            id=SpellId.POISON_SPRAY,
            name=SpellId.POISON_SPRAY,
            level=0,
            school=SpellSchool.NECROMANCY,
            castingTime=TimeEconomy.ACTION,
            targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30),
            duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS),
            components=[SpellComponent.VERBAL, SpellComponent.SOMATIC],
            description="",
            mechanics=spell_attack_damage_mechanics(1, DiceType.D12, DamageType.POISON, attack_range=AttackRangeType.RANGED, scaling=cantrip_damage_scaling(DiceType.D12)),
        ),
        spellLists=(SpellListType.ARTIFICER, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD),
        url='http://dnd2024.wikidot.com/spell:poison-spray',
    ),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PRESTIDIGITATION, name=SpellId.PRESTIDIGITATION, level=0, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:prestidigitation'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PRODUCE_FLAME, name=SpellId.PRODUCE_FLAME, level=0, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=spell_attack_damage_mechanics(1, DiceType.D8, DamageType.FIRE, attack_range=AttackRangeType.RANGED, scaling=cantrip_damage_scaling(DiceType.D8))), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:produce-flame'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.RAY_OF_FROST, name=SpellId.RAY_OF_FROST, level=0, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=spell_attack_damage_mechanics(1, DiceType.D8, DamageType.COLD, attack_range=AttackRangeType.RANGED, scaling=cantrip_damage_scaling(DiceType.D8))), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:ray-of-frost'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.RESISTANCE, name=SpellId.RESISTANCE, level=0, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=spell_damage_resistance_effects())), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:resistance'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SACRED_FLAME, name=SpellId.SACRED_FLAME, level=0, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(ignoresSaveCover=True, activatedEffects=[saving_throw_damage_node(1, DiceType.D8, DamageType.RADIANT, AbilityType.DEXTERITY, scaling=cantrip_damage_scaling(DiceType.D8))])), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:sacred-flame'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SHILLELAGH, name=SpellId.SHILLELAGH, level=0, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="Imbue one wielded Club or Quarterstaff. Recasting replaces your previous Shillelagh effect.", mechanics=shillelagh_mechanics()), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:shillelagh', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SHOCKING_GRASP, name=SpellId.SHOCKING_GRASP, level=0, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH, attackNote="Touch a creature within reach. On a hit, it cannot make Opportunity Attacks until its next turn starts. Track outside initiative at the table."), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=spell_attack_damage_mechanics(1, DiceType.D8, DamageType.LIGHTNING, attack_range=AttackRangeType.MELEE, ready_melee=True, restriction=HitRestriction.NO_OPPORTUNITY_UNTIL_TARGET_TURN_START, scaling=cantrip_damage_scaling(DiceType.D8))), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:shocking-grasp'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SORCEROUS_BURST, name=SpellId.SORCEROUS_BURST, level=0, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[*spell_damage_type_choice_effects(1, DiceType.D8, (DamageType.ACID, DamageType.COLD, DamageType.FIRE, DamageType.LIGHTNING, DamageType.POISON, DamageType.PSYCHIC, DamageType.THUNDER), trigger=SpellEffectTrigger.ON_HIT, attack=SpellAttackType.RANGED_SPELL_ATTACK, scaling=[spell_scaling(SpellScalingType.CANTRIP_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases at character levels 5, 11, and 17.")], description="If any d8 rolls an 8, use the matching bonus damage button manually. Extra dice are limited by your spellcasting ability modifier."), *spell_damage_type_choice_effects(1, DiceType.D8, (DamageType.ACID, DamageType.COLD, DamageType.FIRE, DamageType.LIGHTNING, DamageType.POISON, DamageType.PSYCHIC, DamageType.THUNDER), action_prefix="Bonus", trigger=SpellEffectTrigger.SPECIAL, description="Manual bonus die for Sorcerous Burst when a matching damage die rolls an 8.")])), spellLists=(SpellListType.SORCERER,), url='http://dnd2024.wikidot.com/spell:sorcerous-burst'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SPARE_THE_DYING, name=SpellId.SPARE_THE_DYING, level=0, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=15), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.STABLE, trigger=SpellEffectTrigger.ON_CAST, scaling=[spell_scaling(SpellScalingType.CANTRIP_LEVEL, description="Range doubles at character levels 5, 11, and 17; update range manually when needed.")], action_label="Stabilize", description="Choose a creature within range that has 0 Hit Points and isn't dead. The creature becomes Stable.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:spare-the-dying'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.STARRY_WISP, name=SpellId.STARRY_WISP, level=0, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=spell_attack_damage_mechanics(1, DiceType.D8, DamageType.RADIANT, attack_range=AttackRangeType.RANGED, scaling=cantrip_damage_scaling(DiceType.D8))), spellLists=(SpellListType.BARD, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:starry-wisp'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.THAUMATURGY, name=SpellId.THAUMATURGY, level=0, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:thaumaturgy'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.THORN_WHIP, name=SpellId.THORN_WHIP, level=0, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=spell_attack_damage_mechanics(1, DiceType.D6, DamageType.PIERCING, scaling=cantrip_damage_scaling(DiceType.D6))), spellLists=(SpellListType.ARTIFICER, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:thorn-whip', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.THUNDERCLAP, name=SpellId.THUNDERCLAP, level=0, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellRadiusArea(radiusFeet=5)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[saving_throw_damage_node(1, DiceType.D6, DamageType.THUNDER, AbilityType.CONSTITUTION, scaling=cantrip_damage_scaling(DiceType.D6))])), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:thunderclap'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TOLL_THE_DEAD, name=SpellId.TOLL_THE_DEAD, level=0, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(1, DiceType.D8, DamageType.NECROTIC, saving_throw=spell_save(AbilityType.WISDOM), scaling=[spell_scaling(SpellScalingType.CANTRIP_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases at character levels 5, 11, and 17.")], action_label="Healthy", description="Use this damage if the target is missing no Hit Points."), spell_damage_effect(1, DiceType.D12, DamageType.NECROTIC, saving_throw=spell_save(AbilityType.WISDOM), scaling=[spell_scaling(SpellScalingType.CANTRIP_LEVEL, dice_count=1, dice_type=DiceType.D12, description="Damage increases at character levels 5, 11, and 17.")], action_label="Wounded", description="Use this damage if the target is missing any Hit Points.")])), spellLists=(SpellListType.CLERIC, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:toll-the-dead'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TRUE_STRIKE, name=SpellId.TRUE_STRIKE, level=0, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="Select a wielded proficient weapon, use your spellcasting ability, and choose its normal damage type or Radiant.", mechanics=true_strike_mechanics()), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:true-strike', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.VICIOUS_MOCKERY, name=SpellId.VICIOUS_MOCKERY, level=0, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(1, DiceType.D6, DamageType.PSYCHIC, saving_throw=spell_save(AbilityType.WISDOM), scaling=[spell_scaling(SpellScalingType.CANTRIP_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Damage increases at character levels 5, 11, and 17.")], description="On a failed save, the target has Disadvantage on the next attack roll it makes before the end of its next turn.")])), spellLists=(SpellListType.BARD,), url='http://dnd2024.wikidot.com/spell:vicious-mockery'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WORD_OF_RADIANCE, name=SpellId.WORD_OF_RADIANCE, level=0, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellRadiusArea(radiusFeet=5)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[saving_throw_damage_node(1, DiceType.D6, DamageType.RADIANT, AbilityType.CONSTITUTION, scaling=cantrip_damage_scaling(DiceType.D6))])), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:word-of-radiance', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ALARM, name=SpellId.ALARM, level=1, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.ARTIFICER, SpellListType.RANGER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:alarm', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ANIMAL_FRIENDSHIP, name=SpellId.ANIMAL_FRIENDSHIP, level=1, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.CHARMED, saving_throw=spell_save(AbilityType.WISDOM), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Target one additional Beast for each spell slot level above 1.")], description="Only targets Beasts. The spell ends if you or an ally deals damage to the target.")])), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:animal-friendship', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ARMOR_OF_AGATHYS, name=SpellId.ARMOR_OF_AGATHYS, level=1, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_temporary_hit_points_effect(0, DiceType.D4, static_bonus=5, target=SpellEffectTarget.SELF, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, static_bonus=5, description="Temporary Hit Points and retaliatory Cold damage increase by 5 for each spell slot level above 1.")]), spell_damage_effect(0, DiceType.D4, DamageType.COLD, static_bonus=5, trigger=SpellEffectTrigger.SPECIAL, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, static_bonus=5, description="Retaliatory Cold damage increases by 5 for each spell slot level above 1.")], description="A creature that hits you with a melee attack roll takes this Cold damage while the spell's Temporary Hit Points remain.")])), spellLists=(SpellListType.WARLOCK,), url='http://dnd2024.wikidot.com/spell:armor-of-agathys', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ARMS_OF_HADAR, name=SpellId.ARMS_OF_HADAR, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellRadiusArea(radiusFeet=10)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(2, DiceType.D6, DamageType.NECROTIC, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.STRENGTH, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Damage increases by 1d6 for each spell slot level above 1.")], description="On a failed save, a target can't take Reactions until the start of its next turn.")])), spellLists=(SpellListType.WARLOCK,), url='http://dnd2024.wikidot.com/spell:arms-of-hadar'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BANE, name=SpellId.BANE, level=1, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_roll_modifier_effect(ConditionType.BANE, saving_throw=spell_save(AbilityType.CHARISMA), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Target one additional creature for each spell slot level above 1.")], action_label="Bane", description="On a failed Charisma save, mark the target. While active, subtract 1d4 from attack rolls and saving throws.")])), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.WARLOCK), url='http://dnd2024.wikidot.com/spell:bane', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BLESS, name=SpellId.BLESS, level=1, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_roll_modifier_effect(ConditionType.BLESSED, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Target one additional creature for each spell slot level above 1.")], action_label="Bless", description="While active, add 1d4 to attack rolls and saving throws. Remove manually when the spell ends.")])), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:bless', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(
        id=SpellId.BURNING_HANDS,
        name=SpellId.BURNING_HANDS,
        level=1,
        school=SpellSchool.EVOCATION,
        castingTime=TimeEconomy.ACTION,
        targeting=SpellTargeting(SpellRangeType.SELF, area=SpellConeArea(15)),
        duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS),
        components=[SpellComponent.VERBAL, SpellComponent.SOMATIC],
        description="",
        mechanics=FeatureMechanics(activatedEffects=[
            SavingThrowEffect(
                savingThrow=SavingThrow(
                    AbilityType.DEXTERITY,
                    DifficultyClass(DifficultyClassType.SOURCE_SPELL_SAVE_DC),
                ),
                onFailure=ApplyEffect(DamageEffect(
                    amount=DiceAmount(3, DiceType.D6),
                    damageType=DamageType.FIRE,
                    scaling=[AmountScaling(
                        basis=ScalingBasis.SPELL_SLOT_LEVEL,
                        interval=1,
                        additionalDice=DiceAmount(1, DiceType.D6),
                    )],
                )),
                onSuccess=ApplyEffect(DamageEffect(
                    amount=DiceAmount(3, DiceType.D6),
                    damageType=DamageType.FIRE,
                    scaling=[AmountScaling(
                        basis=ScalingBasis.SPELL_SLOT_LEVEL,
                        interval=1,
                        additionalDice=DiceAmount(1, DiceType.D6),
                    )],
                    multiplierNumerator=1,
                    multiplierDenominator=2,
                )),
            )
        ]),
    ), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:burning-hands'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BUZZING_BEE, name=SpellId.BUZZING_BEE, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:buzzing-bee', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CHARM_PERSON, name=SpellId.CHARM_PERSON, level=1, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.CHARMED, saving_throw=spell_save(AbilityType.WISDOM), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Target one additional creature for each spell slot level above 1.")], description="The target has Advantage on the save if you or your allies are fighting it.")])), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:charm-person'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CHROMATIC_ORB, name=SpellId.CHROMATIC_ORB, level=1, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=spell_attack_damage_choice_mechanics(3, DiceType.D8, (DamageType.ACID, DamageType.COLD, DamageType.FIRE, DamageType.LIGHTNING, DamageType.POISON, DamageType.THUNDER), attack_range=AttackRangeType.RANGED, scaling=[AmountScaling(basis=ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(1, DiceType.D8))])), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:chromatic-orb', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(
        id=SpellId.COLOR_SPRAY,
        name=SpellId.COLOR_SPRAY,
        level=1,
        school=SpellSchool.ILLUSION,
        castingTime=TimeEconomy.ACTION,
        targeting=SpellTargeting(SpellRangeType.SELF, area=SpellConeArea(15)),
        duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS),
        components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL],
        description="Affected creatures are Blinded until the end of your next turn.",
        mechanics=FeatureMechanics(activatedEffects=[
            SavingThrowEffect(
                savingThrow=SavingThrow(
                    AbilityType.CONSTITUTION,
                    DifficultyClass(DifficultyClassType.SOURCE_SPELL_SAVE_DC),
                ),
                onFailure=ApplyEffect(ConditionChangeEffect(ConditionType.BLINDED, ConditionOperation.ADD)),
            )
        ]),
    ), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:color-spray', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.COMMAND, name=SpellId.COMMAND, level=1, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.COMMAND_APPROACH, saving_throw=spell_save(AbilityType.WISDOM), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Affect one additional creature for each spell slot level above 1.")], action_label="Approach", description="On a failed save, mark this target for the Approach command and resolve its movement manually on its next turn."), spell_condition_effect(ConditionType.COMMAND_DROP, saving_throw=spell_save(AbilityType.WISDOM), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Affect one additional creature for each spell slot level above 1.")], action_label="Drop", description="On a failed save, mark this target for the Drop command and resolve the dropped item manually on its next turn."), spell_condition_effect(ConditionType.COMMAND_FLEE, saving_throw=spell_save(AbilityType.WISDOM), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Affect one additional creature for each spell slot level above 1.")], action_label="Flee", description="On a failed save, mark this target for the Flee command and resolve its movement manually on its next turn."), spell_conditions_effect((ConditionType.COMMAND_GROVEL, ConditionType.PRONE), saving_throw=spell_save(AbilityType.WISDOM), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Affect one additional creature for each spell slot level above 1.")], action_label="Grovel", description="On a failed save, mark this target for the Grovel command and apply Prone. Remove the command marker manually after resolving its next turn."), spell_condition_effect(ConditionType.COMMAND_HALT, saving_throw=spell_save(AbilityType.WISDOM), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Affect one additional creature for each spell slot level above 1.")], action_label="Halt", description="On a failed save, mark this target for the Halt command and resolve its inaction manually on its next turn.")])), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:command'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.COMPELLED_DUEL, name=SpellId.COMPELLED_DUEL, level=1, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:compelled-duel'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.COMPREHEND_LANGUAGES,
        tableEffect=TableSpellEffect(
            "For 1 hour, understand the literal meaning of speech you hear and signing you see. "
            "Touch visible writing to read about a page per minute. Symbols and secret messages remain encoded.",
            material="a pinch of soot and salt",
        ),
        name=SpellId.COMPREHEND_LANGUAGES, level=1, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:comprehend-languages', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CREATE_OR_DESTROY_WATER, name=SpellId.CREATE_OR_DESTROY_WATER, level=1, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:create-or-destroy-water', material=True),
    SpellCatalogRecord(entry=SpellEntry(
        id=SpellId.CURE_WOUNDS,
        name=SpellId.CURE_WOUNDS,
        level=1,
        school=SpellSchool.ABJURATION,
        castingTime=TimeEconomy.ACTION,
        targeting=SpellTargeting(SpellRangeType.TOUCH),
        duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS),
        components=[SpellComponent.VERBAL, SpellComponent.SOMATIC],
        description="",
        mechanics=FeatureMechanics(activatedEffects=[
            ApplyEffect(HealingEffect(
                amount=CombinedAmount([
                    DiceAmount(2, DiceType.D8),
                    CalculatedAmount(AmountCalculation.SOURCE_SPELLCASTING_MODIFIER),
                ]),
                scaling=[AmountScaling(
                    basis=ScalingBasis.SPELL_SLOT_LEVEL,
                    interval=1,
                    additionalDice=DiceAmount(2, DiceType.D8),
                )],
            ))
        ]),
    ), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:cure-wounds'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DETECT_EVIL_AND_GOOD, name=SpellId.DETECT_EVIL_AND_GOOD, level=1, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:detect-evil-and-good'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DETECT_MAGIC, name=SpellId.DETECT_MAGIC, level=1, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, ritual=True), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:detect-magic'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DETECT_POISON_AND_DISEASE, name=SpellId.DETECT_POISON_AND_DISEASE, level=1, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, ritual=True), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:detect-poison-and-disease', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DISGUISE_SELF, name=SpellId.DISGUISE_SELF, level=1, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:disguise-self'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DISSONANT_WHISPERS, name=SpellId.DISSONANT_WHISPERS, level=1, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(3, DiceType.D6, DamageType.PSYCHIC, saving_throw=spell_save(AbilityType.WISDOM, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Damage increases by 1d6 for each spell slot level above 1.")], description="On a failed save, the target must immediately move as far as it can away from you using its Reaction, if available.")])), spellLists=(SpellListType.BARD,), url='http://dnd2024.wikidot.com/spell:dissonant-whispers'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DIVINE_FAVOR, name=SpellId.DIVINE_FAVOR, level=1, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(1, DiceType.D4, DamageType.RADIANT, trigger=SpellEffectTrigger.ON_HIT, action_label="Weapon Bonus", description="Roll manually when one of your weapon attacks hits before the spell ends.")])), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:divine-favor'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DIVINE_SMITE, name=SpellId.DIVINE_SMITE, level=1, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description="After a Melee weapon or Unarmed Strike hits, choose a Bonus Action to add Radiant damage to that hit.", mechanics=FeatureMechanics(meleeHitSpell=True, activatedEffects=[spell_damage_effect(2, DiceType.D8, DamageType.RADIANT, trigger=SpellEffectTrigger.ON_HIT, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases by 1d8 for each spell slot level above 1.")], action_label="Smite", description="Use immediately after hitting a target with a Melee weapon or Unarmed Strike."), spell_damage_effect(1, DiceType.D8, DamageType.RADIANT, trigger=SpellEffectTrigger.SPECIAL, target_creature_types=(CreatureType.FIEND, CreatureType.UNDEAD), action_label="Fiend/Undead Bonus", description="This extra Radiant damage applies only to a Fiend or an Undead target.")])), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:divine-smite', triggered=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ENSNARING_STRIKE, name=SpellId.ENSNARING_STRIKE, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.RESTRAINED, saving_throw=spell_save(AbilityType.STRENGTH), description="Cast immediately after hitting a creature with a weapon. Large or larger targets have Advantage on this save; escape checks are manual."), spell_damage_effect(1, DiceType.D6, DamageType.PIERCING, trigger=SpellEffectTrigger.START_OF_TURN, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Ongoing damage increases by 1d6 for each spell slot level above 1.")], action_label="Vines", description="Roll manually at the start of a Restrained target's turn.")])), spellLists=(SpellListType.RANGER,), url='http://dnd2024.wikidot.com/spell:ensnaring-strike', triggered=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ENTANGLE, name=SpellId.ENTANGLE, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90, area=SpellCubeArea(20)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=saving_throw_condition_mechanics((ConditionType.RESTRAINED,), AbilityType.STRENGTH)), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:entangle'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.EXPEDITIOUS_RETREAT, name=SpellId.EXPEDITIOUS_RETREAT, level=1, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(movementSummary="Dash immediately. While concentrating, you can Dash as a Bonus Action.", bonusMovementActions=(MovementAction.DASH,), movementOnCast=MovementAction.DASH)), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:expeditious-retreat'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FAERIE_FIRE, name=SpellId.FAERIE_FIRE, level=1, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, area=SpellCubeArea(20)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True, mechanics=saving_throw_condition_mechanics((ConditionType.FAERIE_FIRE,), AbilityType.DEXTERITY)), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:faerie-fire'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FALSE_LIFE, name=SpellId.FALSE_LIFE, level=1, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[ApplyEffect(TemporaryHitPointsEffect(amount=DiceAmount(2, DiceType.D4, staticBonus=4), target=EffectTarget.SOURCE, scaling=[AmountScaling(basis=ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalFixedAmount=5)]))])), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:false-life', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FEATHER_FALL, name=SpellId.FEATHER_FALL, level=1, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.REACTION, targeting=SpellTargeting(
        SpellRangeType.DISTANCE, distanceFeet=60, reactionGroup=ReactionGroup(
            maximum=5, trigger="Who just fell?", recipients="falling creatures",
            requirements="Confirm training if armored and speech at normal volume. Use a free hand for a feather, down or pouch, or hold a suitable focus.",
        )), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.FEATHER_FALL, trigger=SpellEffectTrigger.ON_CAST, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Choose up to five falling creatures; no additional scaling.")], action_label="Protect falling creatures", description="A falling creature's rate of descent slows to 60 feet per round. If it lands before the spell ends, it takes no falling damage and the spell ends for that creature.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:feather-fall', triggered=True, material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FIND_FAMILIAR, name=SpellId.FIND_FAMILIAR, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:find-familiar', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FOG_CLOUD, name=SpellId.FOG_CLOUD, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120, area=SpellRadiusArea(radiusFeet=20)), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.HEAVILY_OBSCURED, target=SpellEffectTarget.AREA, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="The fog radius increases by 20 feet for each spell slot level above 1.")], action_label="Fog", description="The Sphere is Heavily Obscured until the spell ends or a strong wind disperses it.")])), spellLists=(SpellListType.DRUID, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:fog-cloud'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GOODBERRY, name=SpellId.GOODBERRY, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_healing_effect(0, DiceType.D4, static_bonus=1, description="One berry restores 1 Hit Point when eaten as a Bonus Action. The spell creates ten berries; track remaining berries manually.")])), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:goodberry', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GREASE, name=SpellId.GREASE, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, area=SpellCubeArea(10)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=saving_throw_condition_mechanics((ConditionType.PRONE,), AbilityType.DEXTERITY)), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:grease', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GUIDING_BOLT, name=SpellId.GUIDING_BOLT, level=1, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.ROUND, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=spell_attack_damage_mechanics(4, DiceType.D6, DamageType.RADIANT, attack_range=AttackRangeType.RANGED, scaling=[AmountScaling(basis=ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(1, DiceType.D6))])), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:guiding-bolt'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HAIL_OF_THORNS, name=SpellId.HAIL_OF_THORNS, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellRadiusArea(radiusFeet=5)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(1, DiceType.D10, DamageType.PIERCING, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D10, description="Damage increases by 1d10 for each spell slot level above 1.")], description="Cast immediately after hitting a creature with a Ranged weapon; the target and each creature within 5 feet save against this damage.")])), spellLists=(SpellListType.RANGER,), url='http://dnd2024.wikidot.com/spell:hail-of-thorns', triggered=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HEALING_WORD, name=SpellId.HEALING_WORD, level=1, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description="", mechanics=spellcasting_healing_mechanics(2, DiceType.D4)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:healing-word'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HELLISH_REBUKE, name=SpellId.HELLISH_REBUKE, level=1, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.REACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(2, DiceType.D10, DamageType.FIRE, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D10, description="Damage increases by 1d10 for each spell slot level above 1.")])])), spellLists=(SpellListType.WARLOCK,), url='http://dnd2024.wikidot.com/spell:hellish-rebuke', triggered=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HEROISM, name=SpellId.HEROISM, level=1, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(turnProtection=TurnProtectionRule(
        immunity=ConditionType.FRIGHTENED, casterTurns=10, extraTargetsPerLevel=1,
    ))), spellLists=(SpellListType.BARD, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:heroism'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HEX, name=SpellId.HEX, level=1, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(1, DiceType.D6, DamageType.NECROTIC, trigger=SpellEffectTrigger.ON_HIT, action_label="Hex Bonus", description="Roll manually whenever you hit the marked target with an attack roll. Ability check disadvantage and moving the hex are tracked manually.")])), spellLists=(SpellListType.WARLOCK,), url='http://dnd2024.wikidot.com/spell:hex', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HUNTER_S_MARK, name=SpellId.HUNTER_S_MARK, level=1, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL], description="Mark a visible creature within 90 feet. Hits add Force damage. Use Advantage on Wisdom (Perception or Survival) checks to find it.", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(1, DiceType.D6, DamageType.FORCE, trigger=SpellEffectTrigger.ON_HIT, action_label="Mark Bonus", description="Applies on each attack roll hit against your marked creature.")])), spellLists=(SpellListType.RANGER,), url='http://dnd2024.wikidot.com/spell:hunter-s-mark'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ICE_KNIFE, name=SpellId.ICE_KNIFE, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, area=SpellRadiusArea(radiusFeet=5)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=spell_attack_with_followup_mechanics(1, DiceType.D10, DamageType.PIERCING, saving_throw_damage_node(2, DiceType.D6, DamageType.COLD, AbilityType.DEXTERITY, scaling=[AmountScaling(basis=ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(1, DiceType.D6))]), attack_range=AttackRangeType.RANGED)), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:ice-knife', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.IDENTIFY, name=SpellId.IDENTIFY, level=1, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:identify', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ILLUSORY_SCRIPT, name=SpellId.ILLUSORY_SCRIPT, level=1, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.DAY, amount=10), components=[SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.BARD, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:illusory-script', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.INFLICT_WOUNDS, name=SpellId.INFLICT_WOUNDS, level=1, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(2, DiceType.D10, DamageType.NECROTIC, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D10, description="Damage increases by 1d10 for each spell slot level above 1.")])])), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:inflict-wounds'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.INSIDIOUS_RHYTHM, name=SpellId.INSIDIOUS_RHYTHM, level=1, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD,), url='http://dnd2024.wikidot.com/spell:insidious-rhythm'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.JUMP, name=SpellId.JUMP, level=1, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH, willingTouchesPerLevel=1), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.JUMP, trigger=SpellEffectTrigger.ON_CAST, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Target one additional creature for each spell slot level above 1.")], action_label="Jump", description="Once on each of its turns, the target can jump up to 30 feet by spending 10 feet of movement.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.DRUID, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:jump', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LONGSTRIDER, name=SpellId.LONGSTRIDER, level=1, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.LONGSTRIDER, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Target one additional creature for each spell slot level above 1.")], action_label="Stride", description="Until the spell ends, the target's Speed increases by 10 feet.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.DRUID, SpellListType.RANGER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:longstrider', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MAGE_ARMOR, name=SpellId.MAGE_ARMOR, level=1, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.MAGE_ARMOR, action_label="Armor", description="If the target is not wearing armor, its base AC becomes 13 plus Dexterity modifier until the spell ends. The spell ends early if the target dons armor.")])), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mage-armor', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MAGIC_MISSILE, name=SpellId.MAGIC_MISSILE, level=1, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(readyDartsBlockedBy=ConditionType.SHIELDED, activatedEffects=[spell_damage_effect(1, DiceType.D4, DamageType.FORCE, static_bonus=1, instances=3, instance_label="Dart", scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, instances=1, description="Create one additional dart for each spell slot level above 1.")], description="The darts hit automatically; distribute them among creatures of your choice.")])), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:magic-missile'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PROTECTION_FROM_EVIL_AND_GOOD, name=SpellId.PROTECTION_FROM_EVIL_AND_GOOD, level=1, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:protection-from-evil-and-good', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PURIFY_FOOD_AND_DRINK, name=SpellId.PURIFY_FOOD_AND_DRINK, level=1, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", ritual=True), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:purify-food-and-drink'),
    SpellCatalogRecord(
        entry=SpellEntry(
            id=SpellId.RAY_OF_SICKNESS,
            name=SpellId.RAY_OF_SICKNESS,
            level=1,
            school=SpellSchool.NECROMANCY,
            castingTime=TimeEconomy.ACTION,
            targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60),
            duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS),
            components=[SpellComponent.VERBAL, SpellComponent.SOMATIC],
            description="",
            mechanics=spell_attack_damage_mechanics(
                2,
                DiceType.D8,
                DamageType.POISON,
                attack_range=AttackRangeType.RANGED,
                scaling=[AmountScaling(basis=ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(1, DiceType.D8))],
                additional_on_hit=[ApplyEffect(ConditionChangeEffect(ConditionType.POISONED, ConditionOperation.ADD))],
            ),
        ),
        spellLists=(SpellListType.SORCERER, SpellListType.WIZARD),
        url='http://dnd2024.wikidot.com/spell:ray-of-sickness',
    ),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SANCTUARY, name=SpellId.SANCTUARY, level=1, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC), url='http://dnd2024.wikidot.com/spell:sanctuary', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SEARING_SMITE, name=SpellId.SEARING_SMITE, level=1, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(1, DiceType.D6, DamageType.FIRE, trigger=SpellEffectTrigger.ON_HIT, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="All damage increases by 1d6 for each spell slot level above 1.")], action_label="Hit", description="Use immediately after hitting a target with a Melee weapon or Unarmed Strike."), spell_damage_effect(1, DiceType.D6, DamageType.FIRE, trigger=SpellEffectTrigger.START_OF_TURN, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="All damage increases by 1d6 for each spell slot level above 1.")], action_label="Burn", description="Roll at the start of the target's turn, then the target makes a Constitution save; on success, the spell ends.")])), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:searing-smite', triggered=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SHIELD, name=SpellId.SHIELD, level=1, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.REACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.ROUND, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="Gain +5 AC, including against the triggering attack, and take no damage from Magic Missile until the start of your next turn.", mechanics=FeatureMechanics(hitDefense=ConditionType.SHIELDED, activatedEffects=[spell_condition_effect(ConditionType.SHIELDED, trigger=SpellEffectTrigger.ON_CAST, action_label="Shield", description="Until the start of your next turn, gain +5 AC and block Magic Missile. Outside initiative, remove manually.")])), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:shield'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SHIELD_OF_FAITH, name=SpellId.SHIELD_OF_FAITH, level=1, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.SHIELD_OF_FAITH, action_label="Faith", description="Until the spell ends, the target gains a +2 bonus to AC.")])), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:shield-of-faith', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SILENT_IMAGE, name=SpellId.SILENT_IMAGE, level=1, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:silent-image', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SLEEP, name=SpellId.SLEEP, level=1, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, area=SpellRadiusArea(radiusFeet=5)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.INCAPACITATED, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.WISDOM, repeat=SpellEffectTrigger.END_OF_TURN), action_label="Drowsy", description="On the first failed save, apply Incapacitated until the end of the target's next turn. It then repeats the save manually; on a second failure, apply Unconscious."), spell_condition_effect(ConditionType.UNCONSCIOUS, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.WISDOM), action_label="Asleep", description="Use after the target fails Sleep's second Wisdom save. Remove manually if the spell ends, the target takes damage, or someone within 5 feet uses an action to shake it awake.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:sleep', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SPEAK_WITH_ANIMALS, name=SpellId.SPEAK_WITH_ANIMALS, level=1, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", ritual=True), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.RANGER, SpellListType.WARLOCK), url='http://dnd2024.wikidot.com/spell:speak-with-animals'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SPELLFIRE_FLARE, name=SpellId.SPELLFIRE_FLARE, level=1, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=repeated_spell_attack_damage_mechanics(2, DiceType.D10, DamageType.RADIANT, InstanceScaling(baseInstances=1, basis=ScalingBasis.SPELL_SLOT_LEVEL, additionalInstances=1))), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:spellfire-flare'),
    SpellCatalogRecord(
        entry=SpellEntry(
            id=SpellId.TASHA_S_HIDEOUS_LAUGHTER,
            name=SpellId.TASHA_S_HIDEOUS_LAUGHTER,
            level=1,
            school=SpellSchool.ENCHANTMENT,
            castingTime=TimeEconomy.ACTION,
            targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30),
            duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True),
            components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL],
            description="",
            concentration=True,
            mechanics=FeatureMechanics(activatedEffects=[
                spell_conditions_effect(
                    (ConditionType.PRONE, ConditionType.INCAPACITATED),
                    saving_throw=spell_save(AbilityType.WISDOM, repeat=SpellEffectTrigger.END_OF_TURN),
                    ending_condition=EndingConditionType.TARGET_TAKES_DAMAGE,
                    removal_advantage=True,
                    scaling=[
                        spell_scaling(
                            SpellScalingType.SPELL_SLOT_LEVEL,
                            interval=1,
                            description="Target one additional creature for each spell slot level above 1.",
                        )
                    ],
                    description="The target repeats the Wisdom save at the end of each turn and each time it takes damage; damage-triggered saves have Advantage.",
                )
            ]),
        ),
        spellLists=(SpellListType.BARD, SpellListType.WARLOCK, SpellListType.WIZARD),
        url='http://dnd2024.wikidot.com/spell:tasha-s-hideous-laughter',
        material=True,
    ),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TENSER_S_FLOATING_DISK, name=SpellId.TENSER_S_FLOATING_DISK, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:tenser-s-floating-disk', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.THUNDEROUS_SMITE, name=SpellId.THUNDEROUS_SMITE, level=1, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(2, DiceType.D6, DamageType.THUNDER, trigger=SpellEffectTrigger.ON_HIT, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Damage increases by 1d6 for each spell slot level above 1.")], action_label="Smite", description="Use immediately after hitting a target with a Melee weapon or Unarmed Strike."), spell_condition_effect(ConditionType.PRONE, saving_throw=spell_save(AbilityType.STRENGTH), action_label="Push/Prone", description="On a failed save, if the target is a creature, it is pushed 10 feet away from you and has the Prone condition.")])), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:thunderous-smite', triggered=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.THUNDERWAVE, name=SpellId.THUNDERWAVE, level=1, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellCubeArea(sizeFeet=15)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="On a failed Constitution save, the target is pushed 10 feet away from you.", mechanics=FeatureMechanics(activatedEffects=[SavingThrowEffect(savingThrow=SavingThrow(AbilityType.CONSTITUTION, DifficultyClass(DifficultyClassType.SOURCE_SPELL_SAVE_DC)), onFailure=SequenceEffect([ApplyEffect(DamageEffect(amount=DiceAmount(2, DiceType.D8), damageType=DamageType.THUNDER, scaling=[AmountScaling(ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(1, DiceType.D8))])), ApplyEffect(MovementEffect(MovementType.FORCED, distanceFeet=10))]), onSuccess=ApplyEffect(DamageEffect(amount=DiceAmount(2, DiceType.D8), damageType=DamageType.THUNDER, scaling=[AmountScaling(ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(1, DiceType.D8))], multiplierNumerator=1, multiplierDenominator=2)))])), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:thunderwave'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.UNSEEN_SERVANT, name=SpellId.UNSEEN_SERVANT, level=1, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.BARD, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:unseen-servant', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WARDAWAY, name=SpellId.WARDAWAY, level=1, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.PALADIN, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:wardaway', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WITCH_BOLT, name=SpellId.WITCH_BOLT, level=1, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(2, DiceType.D12, DamageType.LIGHTNING, trigger=SpellEffectTrigger.ON_HIT, attack=SpellAttackType.RANGED_SPELL_ATTACK, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D12, description="Initial damage increases by 1d12 for each spell slot level above 1.")], description="While concentrated, you can deal 1d12 Lightning damage to the target on later turns if it remains in range.")])), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:witch-bolt', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WRATHFUL_SMITE, name=SpellId.WRATHFUL_SMITE, level=1, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(1, DiceType.D6, DamageType.NECROTIC, trigger=SpellEffectTrigger.ON_HIT, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Damage increases by 1d6 for each spell slot level above 1.")], consequences=(failed_save_condition_change(ConditionType.FRIGHTENED, AbilityType.WISDOM, save_ends=True),), action_label="Smite", description="Use immediately after hitting a target with a Melee weapon or Unarmed Strike. On a failed Wisdom save, the target is Frightened until the spell ends; end-of-turn repeat saves are tracked manually.")])), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:wrathful-smite', triggered=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.AID, name=SpellId.AID, level=2, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="Increase the target's Hit Point maximum and current Hit Points by 5 for the duration. Apply once to each chosen target.", mechanics=FeatureMechanics(activatedEffects=[SequenceEffect([ApplyEffect(MaximumHitPointsEffect(amount=FixedAmount(5), operation=MaximumHitPointsOperation.INCREASE, scaling=[AmountScaling(ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalFixedAmount=5)])), ApplyEffect(HealingEffect(amount=FixedAmount(5), scaling=[AmountScaling(ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalFixedAmount=5)]))])])), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:aid', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ALTER_SELF, name=SpellId.ALTER_SELF, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:alter-self'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ANIMAL_MESSENGER, name=SpellId.ANIMAL_MESSENGER, level=2, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:animal-messenger', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ARCANE_LOCK, name=SpellId.ARCANE_LOCK, level=2, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:arcane-lock', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ARCANE_VIGOR, name=SpellId.ARCANE_VIGOR, level=2, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:arcane-vigor'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.AUGURY, name=SpellId.AUGURY, level=2, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:augury', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BARKSKIN, name=SpellId.BARKSKIN, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.BARKSKIN, trigger=SpellEffectTrigger.ON_CAST, action_label="Barkskin", description="Until the spell ends, the target's Armor Class is 17 if its AC would otherwise be lower.")])), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:barkskin', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BEAST_SENSE, name=SpellId.BEAST_SENSE, level=2, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.SOMATIC], description="", concentration=True, ritual=True), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:beast-sense'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BLINDNESS_DEAFNESS, name=SpellId.BLINDNESS_DEAFNESS, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.BLINDED, saving_throw=spell_save(AbilityType.CONSTITUTION, repeat=SpellEffectTrigger.END_OF_TURN), save_ends=True, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, interval=1, description="Target one additional creature for each spell slot level above 2.")], action_label="Blindness", description="Choose Blindness or Deafness when casting. The target repeats the Constitution save at the end of each turn."), spell_condition_effect(ConditionType.DEAFENED, saving_throw=spell_save(AbilityType.CONSTITUTION, repeat=SpellEffectTrigger.END_OF_TURN), save_ends=True, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, interval=1, description="Target one additional creature for each spell slot level above 2.")], action_label="Deafness", description="Choose Blindness or Deafness when casting. The target repeats the Constitution save at the end of each turn.")])), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:blindness-deafness'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BLUR, name=SpellId.BLUR, level=2, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.BLURRED, trigger=SpellEffectTrigger.ON_CAST, target=SpellEffectTarget.SELF, action_label="Blur", description="Until the spell ends, attack rolls against you have Disadvantage. Blindsight and Truesight exceptions are tracked manually.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:blur'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CALM_EMOTIONS, name=SpellId.CALM_EMOTIONS, level=2, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, area=SpellRadiusArea(radiusFeet=20)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.CALM_EMOTIONS_IMMUNITY, saving_throw=spell_save(AbilityType.CHARISMA), target=SpellEffectTarget.AREA, action_label="Protect", description="On a failed Charisma save, the target is immune to Charmed and Frightened while the spell lasts. Existing Charmed/Frightened conditions remain present but their mechanics are suppressed."), spell_condition_effect(ConditionType.CALM_EMOTIONS_INDIFFERENT, saving_throw=spell_save(AbilityType.CHARISMA), target=SpellEffectTarget.AREA, action_label="Indifferent", description="On a failed Charisma save, the target becomes Indifferent toward chosen hostile creatures. Remove manually if it takes damage or witnesses its allies taking damage.")])), spellLists=(SpellListType.BARD, SpellListType.CLERIC), url='http://dnd2024.wikidot.com/spell:calm-emotions'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CLOUD_OF_DAGGERS, name=SpellId.CLOUD_OF_DAGGERS, level=2, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(4, DiceType.D4, DamageType.SLASHING, target=SpellEffectTarget.AREA, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=2, dice_type=DiceType.D4, description="Damage increases by 2d4 for each spell slot level above 2.")], description="Roll manually when a creature enters the cube, ends its turn there, or when the spell's area moves onto it.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:cloud-of-daggers', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONTINUAL_FLAME, name=SpellId.CONTINUAL_FLAME, level=2, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:continual-flame', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CORDON_OF_ARROWS, name=SpellId.CORDON_OF_ARROWS, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.RANGER,), url='http://dnd2024.wikidot.com/spell:cordon-of-arrows', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CROWN_OF_MADNESS, name=SpellId.CROWN_OF_MADNESS, level=2, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:crown-of-madness'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DARKNESS, name=SpellId.DARKNESS, level=2, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.HEAVILY_OBSCURED, trigger=SpellEffectTrigger.ON_CAST, target=SpellEffectTarget.AREA, action_label="Darkness", description="Apply to creatures in the magical Darkness. Darkvision cannot see through it; light-spell dispelling and covered-object handling are tracked manually.")])), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:darkness', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DARKVISION, name=SpellId.DARKVISION, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.DARKVISION, trigger=SpellEffectTrigger.ON_CAST, action_label="Darkvision", description="Until the spell ends, the target has Darkvision out to 150 feet.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.DRUID, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:darkvision', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DEATH_ARMOR, name=SpellId.DEATH_ARMOR, level=2, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:death-armor', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DERYAN_S_HELPFUL_HOMUNCULI, name=SpellId.DERYAN_S_HELPFUL_HOMUNCULI, level=2, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.CLERIC, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:deryan-s-helpful-homunculi', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DETECT_THOUGHTS, name=SpellId.DETECT_THOUGHTS, level=2, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:detect-thoughts', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DRAGON_S_BREATH, name=SpellId.DRAGON_S_BREATH, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=spell_damage_type_choice_effects(3, DiceType.D6, (DamageType.ACID, DamageType.COLD, DamageType.FIRE, DamageType.LIGHTNING, DamageType.POISON), target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Breath damage increases by 1d6 for each spell slot level above 2.")], description="A willing target can use a Magic action to exhale a 15-foot Cone of the chosen damage type while the spell lasts."))), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:dragon-s-breath', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ELMINSTER_S_ELUSION, name=SpellId.ELMINSTER_S_ELUSION, level=2, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:elminster-s-elusion'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ENHANCE_ABILITY, name=SpellId.ENHANCE_ABILITY, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.ENHANCE_ABILITY_STRENGTH, trigger=SpellEffectTrigger.ON_CAST, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, interval=1, description="Target one additional creature for each spell slot level above 2.")], action_label="Strength", description="The target has Advantage on Strength checks until the spell ends."), spell_condition_effect(ConditionType.ENHANCE_ABILITY_DEXTERITY, trigger=SpellEffectTrigger.ON_CAST, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, interval=1, description="Target one additional creature for each spell slot level above 2.")], action_label="Dexterity", description="The target has Advantage on Dexterity checks until the spell ends."), spell_condition_effect(ConditionType.ENHANCE_ABILITY_INTELLIGENCE, trigger=SpellEffectTrigger.ON_CAST, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, interval=1, description="Target one additional creature for each spell slot level above 2.")], action_label="Intelligence", description="The target has Advantage on Intelligence checks until the spell ends."), spell_condition_effect(ConditionType.ENHANCE_ABILITY_WISDOM, trigger=SpellEffectTrigger.ON_CAST, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, interval=1, description="Target one additional creature for each spell slot level above 2.")], action_label="Wisdom", description="The target has Advantage on Wisdom checks until the spell ends."), spell_condition_effect(ConditionType.ENHANCE_ABILITY_CHARISMA, trigger=SpellEffectTrigger.ON_CAST, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, interval=1, description="Target one additional creature for each spell slot level above 2.")], action_label="Charisma", description="The target has Advantage on Charisma checks until the spell ends.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:enhance-ability', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ENLARGE_REDUCE, name=SpellId.ENLARGE_REDUCE, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.ENLARGED, saving_throw=spell_save(AbilityType.CONSTITUTION), action_label="Enlarge", description="If the target is unwilling, it makes a Constitution save. While Enlarged, it has Advantage on Strength checks and saves, and weapon or Unarmed Strike damage rolls add 1d4."), spell_condition_effect(ConditionType.REDUCED, saving_throw=spell_save(AbilityType.CONSTITUTION), action_label="Reduce", description="If the target is unwilling, it makes a Constitution save. While Reduced, it has Disadvantage on Strength checks and saves, and weapon or Unarmed Strike damage rolls subtract 1d4, not below 1.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:enlarge-reduce', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ENTHRALL, name=SpellId.ENTHRALL, level=2, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.WARLOCK), url='http://dnd2024.wikidot.com/spell:enthrall'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FIND_STEED, name=SpellId.FIND_STEED, level=2, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:find-steed'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FIND_TRAPS, name=SpellId.FIND_TRAPS, level=2, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:find-traps'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FLAME_BLADE, name=SpellId.FLAME_BLADE, level=2, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=replace(
        spell_attack_damage_mechanics(3, DiceType.D6, DamageType.FIRE, attack_range=AttackRangeType.MELEE,
            scaling=[AmountScaling(basis=ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(1, DiceType.D6))],
            bonus_spellcasting_ability=True),
        conjuredWeapon=ConjuredWeaponRule(100, "Speech, gestures, a free hand and a sumac leaf, pouch or suitable focus.",
                                        "Bright light for 10 feet, then dim light for 10 more feet."),
    )), spellLists=(SpellListType.DRUID, SpellListType.SORCERER), url='http://dnd2024.wikidot.com/spell:flame-blade', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FLAMING_SPHERE, name=SpellId.FLAMING_SPHERE, level=2, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(2, DiceType.D6, DamageType.FIRE, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Damage increases by 1d6 for each spell slot level above 2.")], description="Roll manually when the sphere rams a creature or a creature ends its turn within 5 feet of it.")])), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:flaming-sphere', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GENTLE_REPOSE, name=SpellId.GENTLE_REPOSE, level=2, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.DAY, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:gentle-repose', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GUST_OF_WIND, name=SpellId.GUST_OF_WIND, level=2, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:gust-of-wind', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HEAT_METAL, name=SpellId.HEAT_METAL, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(2, DiceType.D8, DamageType.FIRE, target=SpellEffectTarget.TARGET, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases by 1d8 for each spell slot level above 2.")], description="Roll when the spell is cast and manually on later Bonus Actions while concentration continues. Dropping the object and attack/check disadvantage are tracked manually.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:heat-metal', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HOLD_PERSON, name=SpellId.HOLD_PERSON, level=2, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.PARALYZED, saving_throw=spell_save(AbilityType.WISDOM, repeat=SpellEffectTrigger.END_OF_TURN), save_ends=True, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, interval=1, description="Target one additional Humanoid for each spell slot level above 2.")])])), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:hold-person', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HOMUNCULUS_SERVANT, name=SpellId.HOMUNCULUS_SERVANT, level=2, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.ARTIFICER,), url='http://dnd2024.wikidot.com/spell:homunculus-servant', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.INVISIBILITY, name=SpellId.INVISIBILITY, level=2, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.INVISIBLE, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Target one additional creature for each spell slot level above 2.")], action_label="Invisible", description="The target has the Invisible condition until the spell ends. Remove manually immediately after it makes an attack roll, deals damage, or casts a spell.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:invisibility', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.KNOCK, name=SpellId.KNOCK, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:knock'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LESSER_RESTORATION, name=SpellId.LESSER_RESTORATION, level=2, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_healing_effect(0, DiceType.D4, condition_removals=(ConditionType.BLINDED,), action_label="Blinded", description="Remove the Blinded condition from the target."), spell_healing_effect(0, DiceType.D4, condition_removals=(ConditionType.DEAFENED,), action_label="Deafened", description="Remove the Deafened condition from the target."), spell_healing_effect(0, DiceType.D4, condition_removals=(ConditionType.PARALYZED,), action_label="Paralyzed", description="Remove the Paralyzed condition from the target."), spell_healing_effect(0, DiceType.D4, condition_removals=(ConditionType.POISONED,), action_label="Poisoned", description="Remove the Poisoned condition from the target.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:lesser-restoration'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LEVITATE, name=SpellId.LEVITATE, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.LEVITATING, saving_throw=spell_save(AbilityType.CONSTITUTION), action_label="Levitate", description="An unwilling creature makes a Constitution save. On a failed save, the target rises up to 20 feet and remains suspended; movement and altitude changes are tracked manually.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:levitate', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LOCATE_ANIMALS_OR_PLANTS, name=SpellId.LOCATE_ANIMALS_OR_PLANTS, level=2, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:locate-animals-or-plants', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LOCATE_OBJECT, name=SpellId.LOCATE_OBJECT, level=2, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:locate-object', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MAGIC_MOUTH, name=SpellId.MAGIC_MOUTH, level=2, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:magic-mouth', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MAGIC_WEAPON, name=SpellId.MAGIC_WEAPON, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.PALADIN, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:magic-weapon'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MELF_S_ACID_ARROW, name=SpellId.MELF_S_ACID_ARROW, level=2, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(4, DiceType.D4, DamageType.ACID, trigger=SpellEffectTrigger.ON_HIT, attack=SpellAttackType.RANGED_SPELL_ATTACK, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D4, description="Initial and later acid damage both increase by 1d4 for each spell slot level above 2.")], action_label="Hit", description="On a miss, apply half of this initial damage manually."), spell_damage_effect(2, DiceType.D4, DamageType.ACID, trigger=SpellEffectTrigger.END_OF_TURN, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D4, description="Later acid damage increases by 1d4 for each spell slot level above 2.")], action_label="Later", description="Roll manually at the end of the target's next turn.")])), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:melfs-acid-arrow', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MIND_SPIKE, name=SpellId.MIND_SPIKE, level=2, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(3, DiceType.D8, DamageType.PSYCHIC, saving_throw=spell_save(AbilityType.WISDOM, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases by 1d8 for each spell slot level above 2.")], description="On a failed save, you also know the target's location while the spell lasts; track that manually.")])), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mind-spike'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MIRROR_IMAGE, name=SpellId.MIRROR_IMAGE, level=2, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mirror-image'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MISTY_STEP, name=SpellId.MISTY_STEP, level=2, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:misty-step'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MOONBEAM, name=SpellId.MOONBEAM, level=2, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(2, DiceType.D10, DamageType.RADIANT, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D10, description="Damage increases by 1d10 for each spell slot level above 2.")], description="Roll manually when a creature enters the cylinder, starts its turn there, or when the beam moves onto it.")])), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:moonbeam', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.NYSTUL_S_MAGIC_AURA, name=SpellId.NYSTUL_S_MAGIC_AURA, level=2, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:nystul-s-magic-aura', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PASS_WITHOUT_TRACE, name=SpellId.PASS_WITHOUT_TRACE, level=2, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.PASS_WITHOUT_TRACE, trigger=SpellEffectTrigger.ON_CAST, target=SpellEffectTarget.CREATURES_CHOSEN, action_label="Conceal", description="Until the spell ends, chosen creatures have +10 to Dexterity (Stealth) checks and can't be tracked except by magical means. Apply the +10 manually until skill-specific modifiers are modeled.")])), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:pass-without-trace', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PHANTASMAL_FORCE, name=SpellId.PHANTASMAL_FORCE, level=2, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:phantasmal-force', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PRAYER_OF_HEALING, name=SpellId.PRAYER_OF_HEALING, level=2, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10), mechanics=FeatureMechanics(activatedEffects=[spell_healing_effect(2, DiceType.D8, bonus_spellcasting_ability=True, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Healing increases by 1d8 for each spell slot level above 2.")], rest_type=RestType.SHORT_REST, description="Roll once per healed creature; the target also gains the benefits of a Short Rest.")])), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:prayer-of-healing'),
    SpellCatalogRecord(entry=SpellEntry(
        id=SpellId.PROTECTION_FROM_POISON,
        name=SpellId.PROTECTION_FROM_POISON,
        level=2,
        school=SpellSchool.ABJURATION,
        castingTime=TimeEconomy.ACTION,
        targeting=SpellTargeting(SpellRangeType.TOUCH),
        duration=SpellDuration(SpellDurationUnit.HOUR, amount=1),
        components=[SpellComponent.VERBAL, SpellComponent.SOMATIC],
        description="While protected, the target has Advantage on Constitution saves to avoid the Poisoned condition.",
        mechanics=FeatureMechanics(activatedEffects=[SequenceEffect([
            ApplyEffect(ConditionChangeEffect(ConditionType.POISONED, ConditionOperation.REMOVE)),
            ApplyEffect(ConditionChangeEffect(ConditionType.PROTECTION_FROM_POISON, ConditionOperation.ADD)),
            ApplyEffect(DamageDefenseEffect(
                defense=DamageDefenseType.RESISTANCE,
                damageType=DamageType.POISON,
                operation=CollectionOperation.ADD,
            )),
        ])]),
    ), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:protection-from-poison'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.RAY_OF_ENFEEBLEMENT, name=SpellId.RAY_OF_ENFEEBLEMENT, level=2, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.RAY_OF_ENFEEBLEMENT, saving_throw=spell_save(AbilityType.CONSTITUTION, repeat=SpellEffectTrigger.END_OF_TURN), save_ends=True, action_label="Enfeeble", description="On a failed Constitution save, the target has Disadvantage on Strength-based D20 Tests and subtracts 1d8 from damage rolls. On a successful initial save, only its next attack roll has Disadvantage; track that manually.")])), spellLists=(SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:ray-of-enfeeblement'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ROPE_TRICK, name=SpellId.ROPE_TRICK, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:rope-trick', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SCORCHING_RAY, name=SpellId.SCORCHING_RAY, level=2, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=repeated_spell_attack_damage_mechanics(2, DiceType.D6, DamageType.FIRE, InstanceScaling(baseInstances=3, basis=ScalingBasis.SPELL_SLOT_LEVEL, additionalInstances=1), attack_range=AttackRangeType.RANGED)), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:scorching-ray'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SEARING_ORB, name=SpellId.SEARING_ORB, level=2, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, area=SpellRadiusArea(radiusFeet=10)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=spell_attack_with_followup_mechanics(3, DiceType.D4, DamageType.RADIANT, SavingThrowEffect(savingThrow=SavingThrow(AbilityType.CONSTITUTION, DifficultyClass(DifficultyClassType.SOURCE_SPELL_SAVE_DC)), onFailure=ApplyEffect(ConditionChangeEffect(ConditionType.BLINDED, ConditionOperation.ADD))), scaling=[AmountScaling(basis=ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(1, DiceType.D4))])), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:searing-orb', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SEE_INVISIBILITY, name=SpellId.SEE_INVISIBILITY, level=2, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.SEE_INVISIBILITY, trigger=SpellEffectTrigger.ON_CAST, target=SpellEffectTarget.SELF, action_label="Sight", description="Until the spell ends, you see Invisible creatures and objects as if they were visible, and you can see into the Ethereal Plane.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:see-invisibility', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SHATTER, name=SpellId.SHATTER, level=2, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(3, DiceType.D8, DamageType.THUNDER, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE, disadvantage_creature_types=(CreatureType.CONSTRUCT,)), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases by 1d8 for each spell slot level above 2.")], description="Constructs have Disadvantage on the save. Objects in the area that aren't being worn or carried also take the damage.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:shatter', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SHINING_SMITE, name=SpellId.SHINING_SMITE, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(2, DiceType.D6, DamageType.RADIANT, trigger=SpellEffectTrigger.ON_HIT, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Damage increases by 1d6 for each spell slot level above 2.")], consequences=(direct_condition_change(ConditionType.FAERIE_FIRE),), action_label="Smite", description="Use immediately after hitting a target with a Melee weapon or Unarmed Strike. The target sheds Bright Light, attack rolls against it have Advantage, and it can't benefit from Invisible.")])), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:shining-smite', triggered=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SILENCE, name=SpellId.SILENCE, level=2, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, ritual=True), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:silence'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SPIDER_CLIMB, name=SpellId.SPIDER_CLIMB, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:spider-climb', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SPIKE_GROWTH, name=SpellId.SPIKE_GROWTH, level=2, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(2, DiceType.D4, DamageType.PIERCING, target=SpellEffectTarget.AREA, action_label="5 ft", description="Roll manually for each 5 feet a creature moves through the area.")])), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:spike-growth', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SPIRITUAL_WEAPON, name=SpellId.SPIRITUAL_WEAPON, level=2, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, attackNote="Place the force within 60 feet. Choose a creature within 5 feet of the force. Track its location at the table. On later turns, move up to 20 feet and strike as a Bonus Action."), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=spell_attack_damage_mechanics(1, DiceType.D8, DamageType.FORCE, attack_range=AttackRangeType.MELEE, scaling=[AmountScaling(basis=ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(1, DiceType.D8))], bonus_spellcasting_ability=True, repeated_attack=RepeatedAttackRule(TimeEconomy.BONUS_ACTION, 10, moveFeet=20, laterTurnsOnly=True, optionalOpening=True))), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:spiritual-weapon'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUGGESTION, name=SpellId.SUGGESTION, level=2, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.CHARMED, saving_throw=spell_save(AbilityType.WISDOM), action_label="Suggest", description="On a failed save, the target is Charmed and follows the suggestion. Remove manually if the task completes, the spell ends, or you or your allies damage the target.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:suggestion', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUMMON_BEAST, name=SpellId.SUMMON_BEAST, level=2, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:summon-beast', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TORTOISE_SHELL, name=SpellId.TORTOISE_SHELL, level=2, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.ARTIFICER, SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:tortoise-shell'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WARDING_BOND, name=SpellId.WARDING_BOND, level=2, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.WARDING_BOND, trigger=SpellEffectTrigger.ON_CAST, action_label="Bond", description="Until the spell ends, the target has +1 AC, +1 to saving throws, and Resistance to all damage. Mirrored damage to the caster and ending conditions are tracked manually.")])), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:warding-bond', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WEB, name=SpellId.WEB, level=2, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, area=SpellCubeArea(20)), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.RESTRAINED, trigger=SpellEffectTrigger.ENTERS_AREA, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY), description="Also applies when a creature starts its turn in the webs."), spell_damage_effect(2, DiceType.D4, DamageType.FIRE, trigger=SpellEffectTrigger.START_OF_TURN, target=SpellEffectTarget.AREA, description="Only for burning web areas.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:web', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ZONE_OF_TRUTH, name=SpellId.ZONE_OF_TRUTH, level=2, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, area=SpellRadiusArea(radiusFeet=15)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.ZONE_OF_TRUTH, trigger=SpellEffectTrigger.ENTERS_AREA, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.CHARISMA), action_label="Truth", description="On a failed save, the target can't speak a deliberate lie while in the 15-foot-radius Sphere. Apply again manually when a creature enters or starts its turn there.")])), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:zone-of-truth'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ANIMATE_DEAD, name=SpellId.ANIMATE_DEAD, level=3, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.CLERIC, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:animate-dead', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ASTRAL_FLOOD, name=SpellId.ASTRAL_FLOOD, level=3, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:astral-flood', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.AURA_OF_VITALITY, name=SpellId.AURA_OF_VITALITY, level=3, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellRadiusArea(radiusFeet=30)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_healing_effect(2, DiceType.D6, action_label="Aura", description="Roll when you create the aura and manually at the start of later turns for one creature in the aura.")])), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:aura-of-vitality'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BEACON_OF_HOPE, name=SpellId.BEACON_OF_HOPE, level=3, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:beacon-of-hope'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BESTOW_CURSE, name=SpellId.BESTOW_CURSE, level=3, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:bestow-curse'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BLINDING_SMITE, name=SpellId.BLINDING_SMITE, level=3, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(3, DiceType.D8, DamageType.RADIANT, trigger=SpellEffectTrigger.ON_HIT, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Extra damage increases by 1d8 for each spell slot level above 3.")], action_label="Smite", description="Use immediately after hitting a creature with a Melee weapon or Unarmed Strike."), spell_condition_effect(ConditionType.BLINDED, saving_throw=spell_save(AbilityType.CONSTITUTION, repeat=SpellEffectTrigger.END_OF_TURN), save_ends=True, action_label="Blind", description="The hit target is Blinded until the spell ends. It repeats the Constitution save at the end of each turn.")])), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:blinding-smite', triggered=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BLINK, name=SpellId.BLINK, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:blink'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CACOPHONIC_SHIELD, name=SpellId.CACOPHONIC_SHIELD, level=3, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:cacophonic-shield'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CALL_LIGHTNING, name=SpellId.CALL_LIGHTNING, level=3, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120, area=SpellRadiusArea(radiusFeet=5)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(3, DiceType.D10, DamageType.LIGHTNING, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D10, description="Damage increases by 1d10 for each spell slot level above 3.")], action_label="Bolt")],
        sustainedArea=SustainedAreaRule(
            casterTurns=100, stormDice=1,
            placement="Confirm normal speech and a hand for gestures. Choose a visible point above you within 120 ft with a clear path for a cloud 60 ft in radius and 10 ft high.",
            strike="Choose a visible point under the cloud. Include every creature within 5 ft, with cover and clear paths adjudicated by the DM.",
        ))), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:call-lightning'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CLAIRVOYANCE, name=SpellId.CLAIRVOYANCE, level=3, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=5280), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:clairvoyance', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONJURE_ANIMALS, name=SpellId.CONJURE_ANIMALS, level=3, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:conjure-animals'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONJURE_BARRAGE, name=SpellId.CONJURE_BARRAGE, level=3, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellConeArea(60)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(5, DiceType.D8, DamageType.FORCE, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases by 1d8 for each spell slot level above 3.")])])), spellLists=(SpellListType.RANGER,), url='http://dnd2024.wikidot.com/spell:conjure-barrage', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONJURE_CONSTRUCTS, name=SpellId.CONJURE_CONSTRUCTS, level=3, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:conjure-constructs', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.COUNTERSPELL, name=SpellId.COUNTERSPELL, level=3, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.REACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(interactions=[Interaction(trigger=ResolutionEventType.SPELL_DECLARED, timing=InteractionTiming.BEFORE_EVENT, decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM), predicates=[SourceIsSpellPredicate()], operations=[CancelPendingAction(saveAbility=AbilityType.CONSTITUTION)], activation=TimeEconomy.REACTION)])), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:counterspell'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CREATE_FOOD_AND_WATER, name=SpellId.CREATE_FOOD_AND_WATER, level=3, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:create-food-and-water'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CRUSADER_S_MANTLE, name=SpellId.CRUSADER_S_MANTLE, level=3, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:crusader-s-mantle'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DAYLIGHT, name=SpellId.DAYLIGHT, level=3, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER, SpellListType.SORCERER), url='http://dnd2024.wikidot.com/spell:daylight'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DISPEL_MAGIC, name=SpellId.DISPEL_MAGIC, level=3, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:dispel-magic'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ELEMENTAL_WEAPON, name=SpellId.ELEMENTAL_WEAPON, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.ARTIFICER, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:elemental-weapon'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FEAR, name=SpellId.FEAR, level=3, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellConeArea(30)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(compulsoryDash=ConditionType.FRIGHTENED, repeatSaveWithoutSight=AbilityType.WISDOM, activatedEffects=[spell_condition_effect(ConditionType.FRIGHTENED, drop_held=True, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.WISDOM), action_label="Fear", description="On a failed Wisdom save, the target drops what it is holding and is Frightened. Dash and flee by the safest route unless trapped. Held gear moves to Carried even if immune to Frightened. The DM handles strapped shields and retrieval. Confirm line of sight at turn end for the repeat Wisdom save.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:fear', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FEIGN_DEATH, name=SpellId.FEIGN_DEATH, level=3, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:feign-death', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FIREBALL, name=SpellId.FIREBALL, level=3, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150, area=SpellRadiusArea(20)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=saving_throw_damage_mechanics(8, DiceType.D6, DamageType.FIRE, AbilityType.DEXTERITY)), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:fireball', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FLY, name=SpellId.FLY, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.FLYING, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Target one additional creature for each spell slot level above 3.")], action_label="Fly", description="The target gains a Fly Speed of 60 feet and can hover. Track this separately from walking Speed; remove manually when the spell ends.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:fly', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GASEOUS_FORM, name=SpellId.GASEOUS_FORM, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:gaseous-form', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GLYPH_OF_WARDING, name=SpellId.GLYPH_OF_WARDING, level=3, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.SPECIAL), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.CLERIC, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:glyph-of-warding', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HASTE, name=SpellId.HASTE, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.HASTED, action_label="Haste", description="Until the spell ends, Speed is doubled and AC increases by 2. Dexterity save Advantage, the extra action, and the end-of-spell lethargy are tracked manually.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:haste', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HUNGER_OF_HADAR, name=SpellId.HUNGER_OF_HADAR, level=3, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.WARLOCK,), url='http://dnd2024.wikidot.com/spell:hunger-of-hadar', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HYPNOTIC_PATTERN, name=SpellId.HYPNOTIC_PATTERN, level=3, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120, area=SpellCubeArea(30)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_conditions_effect((ConditionType.CHARMED, ConditionType.INCAPACITATED), target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.WISDOM), ending_condition=EndingConditionType.TARGET_TAKES_DAMAGE, action_label="Pattern", description="On a failed Wisdom save, the target is Charmed and Incapacitated with Speed 0. Remove manually if another creature shakes it awake.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:hypnotic-pattern', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LAERAL_S_SILVER_LANCE, name=SpellId.LAERAL_S_SILVER_LANCE, level=3, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.CLERIC, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:laeral-s-silver-lance', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LEOMUND_S_TINY_HUT, name=SpellId.LEOMUND_S_TINY_HUT, level=3, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:leomund-s-tiny-hut', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LIGHTNING_ARROW, name=SpellId.LIGHTNING_ARROW, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.RANGER,), url='http://dnd2024.wikidot.com/spell:lightning-arrow', triggered=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LIGHTNING_BOLT, name=SpellId.LIGHTNING_BOLT, level=3, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellLineArea(lengthFeet=100, widthFeet=5)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=saving_throw_damage_mechanics(8, DiceType.D6, DamageType.LIGHTNING, AbilityType.DEXTERITY)), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:lightning-bolt', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MAGIC_CIRCLE, name=SpellId.MAGIC_CIRCLE, level=3, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:magic-circle', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MAJOR_IMAGE, name=SpellId.MAJOR_IMAGE, level=3, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:major-image', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MASS_HEALING_WORD, name=SpellId.MASS_HEALING_WORD, level=3, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_healing_effect(2, DiceType.D4, bonus_spellcasting_ability=True, target=SpellEffectTarget.AREA, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D4, description="Healing increases by 1d4 for each spell slot level above 3.")], description="Roll once per healed creature, up to six creatures you can see within range.")])), spellLists=(SpellListType.BARD, SpellListType.CLERIC), url='http://dnd2024.wikidot.com/spell:mass-healing-word'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MELD_INTO_STONE, name=SpellId.MELD_INTO_STONE, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", ritual=True), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:meld-into-stone'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.NONDETECTION, name=SpellId.NONDETECTION, level=3, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.BARD, SpellListType.RANGER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:nondetection', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PHANTOM_STEED, name=SpellId.PHANTOM_STEED, level=3, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:phantom-steed'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PLANT_GROWTH, name=SpellId.PLANT_GROWTH, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", castingDuration=SpellDuration(SpellDurationUnit.SPECIAL)), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:plant-growth'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PROTECTION_FROM_ENERGY, name=SpellId.PROTECTION_FROM_ENERGY, level=3, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="Choose one listed damage type. The target has Resistance to that damage type until the spell ends.", concentration=True, mechanics=FeatureMechanics(activatedEffects=[ChoiceEffect(choices=[EffectChoice(damage_type, SequenceEffect([ApplyEffect(ConditionChangeEffect(condition, ConditionOperation.ADD)), ApplyEffect(DamageDefenseEffect(DamageDefenseType.RESISTANCE, damage_type, CollectionOperation.ADD))])) for damage_type, condition in ((DamageType.ACID, ConditionType.RESISTANT_ACID), (DamageType.COLD, ConditionType.RESISTANT_COLD), (DamageType.FIRE, ConditionType.RESISTANT_FIRE), (DamageType.LIGHTNING, ConditionType.RESISTANT_LIGHTNING), (DamageType.THUNDER, ConditionType.RESISTANT_THUNDER))])])), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:protection-from-energy'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.REMOVE_CURSE, name=SpellId.REMOVE_CURSE, level=3, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:remove-curse'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.REVIVIFY, name=SpellId.REVIVIFY, level=3, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:revivify', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SENDING, name=SpellId.SENDING, level=3, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.UNLIMITED), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:sending', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SLEET_STORM, name=SpellId.SLEET_STORM, level=3, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:sleet-storm', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SLOW, name=SpellId.SLOW, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120, area=SpellCubeArea(40)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=saving_throw_condition_mechanics((ConditionType.SLOWED,), AbilityType.WISDOM)), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:slow', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SPEAK_WITH_DEAD, name=SpellId.SPEAK_WITH_DEAD, level=3, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:speak-with-dead', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SPEAK_WITH_PLANTS, name=SpellId.SPEAK_WITH_PLANTS, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:speak-with-plants'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SPIRIT_GUARDIANS, name=SpellId.SPIRIT_GUARDIANS, level=3, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellRadiusArea(radiusFeet=15)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(3, DiceType.D8, DamageType.RADIANT, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.WISDOM, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases by 1d8 for each spell slot level above 3.")], action_label="Radiant", description="Use for good or neutral spirits. Roll when the emanation enters a creature's space, a creature enters it, or a creature ends its turn there. Speed reduction is tracked manually."), spell_damage_effect(3, DiceType.D8, DamageType.NECROTIC, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.WISDOM, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases by 1d8 for each spell slot level above 3.")], action_label="Necrotic", description="Use for evil spirits. Roll when the emanation enters a creature's space, a creature enters it, or a creature ends its turn there. Speed reduction is tracked manually.")])), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:spirit-guardians', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.STINKING_CLOUD, name=SpellId.STINKING_CLOUD, level=3, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90, area=SpellRadiusArea(radiusFeet=20)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.POISONED, trigger=SpellEffectTrigger.START_OF_TURN, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.CONSTITUTION), action_label="Nauseate", description="Roll manually for creatures that start their turn in the sphere. On a failed save, the creature is Poisoned until the end of the current turn and can't take an action or Bonus Action.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:stinking-cloud', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUMMON_FEY, name=SpellId.SUMMON_FEY, level=3, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.RANGER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:summon-fey', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUMMON_UNDEAD, name=SpellId.SUMMON_UNDEAD, level=3, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:summon-undead', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SYLUNE_S_VIPER, name=SpellId.SYLUNE_S_VIPER, level=3, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:sylune-s-viper', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TONGUES, name=SpellId.TONGUES, level=3, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:tongues', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.VAMPIRIC_TOUCH, name=SpellId.VAMPIRIC_TOUCH, level=3, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, attackNote="Choose a creature within reach. Regain HP equal to half the Necrotic damage dealt. While concentrating, repeat the attack as a Magic action."), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="On a hit, the target takes Necrotic damage, and you regain Hit Points equal to half the damage dealt.", concentration=True, mechanics=FeatureMechanics(repeatedAttack=RepeatedAttackRule(TimeEconomy.ACTION, 10), activatedEffects=[AttackRollEffect(attack=AttackRoll(AttackRollType.SPELL, attackRange=AttackRangeType.MELEE), onHit=SequenceEffect([ApplyEffect(DamageEffect(amount=DiceAmount(3, DiceType.D6), damageType=DamageType.NECROTIC, scaling=[AmountScaling(ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(1, DiceType.D6))])), ApplyEffect(HealingEffect(amount=DerivedAmount(EffectResultValue.DAMAGE_APPLIED, denominator=2), target=EffectTarget.SOURCE))]))])), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:vampiric-touch'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WATER_BREATHING, name=SpellId.WATER_BREATHING, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.ARTIFICER, SpellListType.DRUID, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:water-breathing', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WATER_WALK, name=SpellId.WATER_WALK, level=3, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.RANGER, SpellListType.SORCERER), url='http://dnd2024.wikidot.com/spell:water-walk', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WIND_WALL, name=SpellId.WIND_WALL, level=3, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120, area=SpellLineArea(lengthFeet=50, widthFeet=1)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(4, DiceType.D8, DamageType.BLUDGEONING, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.STRENGTH, SpellSaveOutcome.HALF_DAMAGE), description="Roll when the wall appears. Projectile, gas, and small flying creature interactions are tracked manually.")])), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:wind-wall', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ARCANE_EYE, name=SpellId.ARCANE_EYE, level=4, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.ARTIFICER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:arcane-eye', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.AURA_OF_LIFE, name=SpellId.AURA_OF_LIFE, level=4, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:aura-of-life'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.AURA_OF_PURITY, name=SpellId.AURA_OF_PURITY, level=4, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:aura-of-purity'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BACKLASH, name=SpellId.BACKLASH, level=4, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.REACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:backlash'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BANISHMENT, name=SpellId.BANISHMENT, level=4, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_conditions_effect((ConditionType.BANISHED, ConditionType.INCAPACITATED), saving_throw=spell_save(AbilityType.CHARISMA), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Target one additional creature for each spell slot level above 4.")], action_label="Banish", description="On a failed save, the target is transported to a harmless demiplane and Incapacitated. If the target is an Aberration, Celestial, Elemental, Fey, or Fiend and concentration lasts the full minute, its permanent transport is tracked manually.")])), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:banishment', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BLIGHT, name=SpellId.BLIGHT, level=4, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(8, DiceType.D8, DamageType.NECROTIC, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE, forced_failure_creature_types=(CreatureType.PLANT,)), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases by 1d8 for each spell slot level above 4.")], description="A Plant creature automatically fails this save.")])), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:blight'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CHARM_MONSTER, name=SpellId.CHARM_MONSTER, level=4, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.CHARMED, saving_throw=spell_save(AbilityType.WISDOM), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Target one additional creature for each spell slot level above 4.")], action_label="Charm", description="The target has Advantage on the save if you or your allies are fighting it. Remove manually if you or your allies damage it.")])), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:charm-monster'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.COMPULSION, name=SpellId.COMPULSION, level=4, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD,), url='http://dnd2024.wikidot.com/spell:compulsion'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONFUSION, name=SpellId.CONFUSION, level=4, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:confusion', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONJURE_MINOR_ELEMENTALS, name=SpellId.CONJURE_MINOR_ELEMENTALS, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:conjure-minor-elementals'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONJURE_WOODLAND_BEINGS, name=SpellId.CONJURE_WOODLAND_BEINGS, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(movementSummary="While concentrating, you can Disengage as a Bonus Action. Resolve the 10-foot Emanation, saves and damage at the table.", bonusMovementActions=(MovementAction.DISENGAGE,))), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:conjure-woodland-beings'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONTROL_WATER, name=SpellId.CONTROL_WATER, level=4, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=300), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:control-water', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DEATH_WARD, name=SpellId.DEATH_WARD, level=4, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:death-ward'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DIMENSION_DOOR, name=SpellId.DIMENSION_DOOR, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=500), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:dimension-door'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DIVINATION, name=SpellId.DIVINATION, level=4, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:divination', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DOMINATE_BEAST, name=SpellId.DOMINATE_BEAST, level=4, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.RANGER, SpellListType.SORCERER), url='http://dnd2024.wikidot.com/spell:dominate-beast'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DOOMTIDE, name=SpellId.DOOMTIDE, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.WARLOCK), url='http://dnd2024.wikidot.com/spell:doomtide', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.EVARD_S_BLACK_TENTACLES, name=SpellId.EVARD_S_BLACK_TENTACLES, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:evard-s-black-tentacles', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FABRICATE, name=SpellId.FABRICATE, level=4, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.ARTIFICER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:fabricate'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FIRE_SHIELD, name=SpellId.FIRE_SHIELD, level=4, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.RESISTANT_COLD, trigger=SpellEffectTrigger.ON_CAST, target=SpellEffectTarget.SELF, action_label="Warm Shield", description="Choose the warm shield to gain Cold Resistance until the spell ends."), spell_damage_effect(2, DiceType.D8, DamageType.FIRE, trigger=SpellEffectTrigger.SPECIAL, action_label="Warm Retaliation", description="Roll manually when a creature within 5 feet hits you with a melee attack roll while the warm shield lasts."), spell_condition_effect(ConditionType.RESISTANT_FIRE, trigger=SpellEffectTrigger.ON_CAST, target=SpellEffectTarget.SELF, action_label="Chill Shield", description="Choose the chill shield to gain Fire Resistance until the spell ends."), spell_damage_effect(2, DiceType.D8, DamageType.COLD, trigger=SpellEffectTrigger.SPECIAL, action_label="Chill Retaliation", description="Roll manually when a creature within 5 feet hits you with a melee attack roll while the chill shield lasts.")])), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:fire-shield', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FOUNT_OF_MOONLIGHT, name=SpellId.FOUNT_OF_MOONLIGHT, level=4, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:fount-of-moonlight'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FREEDOM_OF_MOVEMENT, name=SpellId.FREEDOM_OF_MOVEMENT, level=4, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:freedom-of-movement', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GIANT_INSECT, name=SpellId.GIANT_INSECT, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:giant-insect'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GRASPING_VINE, name=SpellId.GRASPING_VINE, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:grasping-vine'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GREATER_INVISIBILITY, name=SpellId.GREATER_INVISIBILITY, level=4, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.INVISIBLE, action_label="Invisible", description="The target has the Invisible condition until the spell ends.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:greater-invisibility'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GUARDIAN_OF_FAITH, name=SpellId.GUARDIAN_OF_FAITH, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:guardian-of-faith'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HALLUCINATORY_TERRAIN, name=SpellId.HALLUCINATORY_TERRAIN, level=4, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=300), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:hallucinatory-terrain', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ICE_STORM, name=SpellId.ICE_STORM, level=4, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=300, area=SpellCylinderArea(radiusFeet=20, heightFeet=40)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_multi_damage_effect((DamageEffect(DiceAmount(2, DiceType.D10), DamageType.BLUDGEONING, scaling=direct_amount_scaling([spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D10, description="Bludgeoning damage increases by 1d10 for each spell slot level above 4.")])), DamageEffect(DiceAmount(4, DiceType.D6), DamageType.COLD)), target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), action_label="Storm", description="The hailstones turn the Cylinder into Difficult Terrain until the end of your next turn.")])), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:ice-storm', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LEOMUND_S_SECRET_CHEST, name=SpellId.LEOMUND_S_SECRET_CHEST, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:leomunds-secret-chest', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LOCATE_CREATURE, name=SpellId.LOCATE_CREATURE, level=4, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:locate-creature', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MORDENKAINEN_S_FAITHFUL_HOUND, name=SpellId.MORDENKAINEN_S_FAITHFUL_HOUND, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mordenkainen-s-faithful-hound', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MORDENKAINEN_S_PRIVATE_SANCTUM, name=SpellId.MORDENKAINEN_S_PRIVATE_SANCTUM, level=4, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.ARTIFICER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mordenkainen-s-private-sanctum', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.OTILUKE_S_RESILIENT_SPHERE, name=SpellId.OTILUKE_S_RESILIENT_SPHERE, level=4, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.ARTIFICER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:otilukes-resilient-sphere', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PHANTASMAL_KILLER, name=SpellId.PHANTASMAL_KILLER, level=4, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(4, DiceType.D10, DamageType.PSYCHIC, saving_throw=spell_save(AbilityType.WISDOM, SpellSaveOutcome.HALF_DAMAGE, repeat=SpellEffectTrigger.END_OF_TURN), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D10, description="Damage increases by 1d10 for each spell slot level above 4.")], action_label="Fear Damage", description="Roll on cast and manually at the end of the target's turns while the spell lasts."), spell_condition_effect(ConditionType.PHANTASMAL_KILLER, saving_throw=spell_save(AbilityType.WISDOM), action_label="Phantasm", description="On a failed save, the target has Disadvantage on ability checks and attack rolls for the duration. Repeat saves and ending the spell are tracked manually.")])), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:phantasmal-killer'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.POLYMORPH, name=SpellId.POLYMORPH, level=4, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:polymorph', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SPELLFIRE_STORM, name=SpellId.SPELLFIRE_STORM, level=4, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:spellfire-storm'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.STAGGERING_SMITE, name=SpellId.STAGGERING_SMITE, level=4, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(4, DiceType.D6, DamageType.PSYCHIC, trigger=SpellEffectTrigger.ON_HIT, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Extra damage increases by 1d6 for each spell slot level above 4.")], action_label="Smite", description="Use immediately after hitting a creature with a Melee weapon or Unarmed Strike."), spell_condition_effect(ConditionType.STUNNED, saving_throw=spell_save(AbilityType.WISDOM), action_label="Stagger", description="On a failed Wisdom save, the target is Stunned until the end of your next turn.")])), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:staggering-smite', triggered=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.STICKS_TO_SNAKES, name=SpellId.STICKS_TO_SNAKES, level=4, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:sticks-to-snakes', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.STONE_SHAPE, name=SpellId.STONE_SHAPE, level=4, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:stone-shape', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.STONESKIN, name=SpellId.STONESKIN, level=4, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_conditions_effect((ConditionType.RESISTANT_BLUDGEONING, ConditionType.RESISTANT_PIERCING, ConditionType.RESISTANT_SLASHING), trigger=SpellEffectTrigger.ON_CAST, action_label="Stone", description="Until the spell ends, the target has Resistance to Bludgeoning, Piercing, and Slashing damage.")])), spellLists=(SpellListType.ARTIFICER, SpellListType.DRUID, SpellListType.RANGER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:stoneskin', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUMMON_ABERRATION, name=SpellId.SUMMON_ABERRATION, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:summon-aberration', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUMMON_CONSTRUCT, name=SpellId.SUMMON_CONSTRUCT, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.ARTIFICER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:summon-construct', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUMMON_ELEMENTAL, name=SpellId.SUMMON_ELEMENTAL, level=4, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.RANGER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:summon-elemental', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.VITRIOLIC_SPHERE, name=SpellId.VITRIOLIC_SPHERE, level=4, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150, area=SpellRadiusArea(radiusFeet=20)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(10, DiceType.D4, DamageType.ACID, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=2, dice_type=DiceType.D4, description="Initial damage increases by 2d4 for each spell slot level above 4.")], action_label="Initial", description="On a successful save, a creature takes half this initial damage only."), spell_damage_effect(5, DiceType.D4, DamageType.ACID, trigger=SpellEffectTrigger.END_OF_TURN, target=SpellEffectTarget.AREA, action_label="Later", description="Roll manually at the end of the next turn for a creature that failed the initial save.")])), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:vitriolic-sphere', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WALL_OF_FIRE, name=SpellId.WALL_OF_FIRE, level=4, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(5, DiceType.D8, DamageType.FIRE, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases by 1d8 for each spell slot level above 4.")], action_label="Appears", description="Roll when the wall appears for each creature in its area."), spell_damage_effect(5, DiceType.D8, DamageType.FIRE, trigger=SpellEffectTrigger.END_OF_TURN, target=SpellEffectTarget.AREA, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Damage increases by 1d8 for each spell slot level above 4.")], action_label="Hot Side", description="Roll manually when a creature enters the wall for the first time on a turn or ends its turn within the damaging side.")])), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:wall-of-fire', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ALUSTRIEL_S_MOONCLOAK, name=SpellId.ALUSTRIEL_S_MOONCLOAK, level=5, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.RANGER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:alustriel-s-mooncloak', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ANIMATE_OBJECTS, name=SpellId.ANIMATE_OBJECTS, level=5, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:animate-objects'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ANTILIFE_SHELL, name=SpellId.ANTILIFE_SHELL, level=5, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:antilife-shell'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.AWAKEN, name=SpellId.AWAKEN, level=5, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=8)), spellLists=(SpellListType.BARD, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:awaken', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BANISHING_SMITE, name=SpellId.BANISHING_SMITE, level=5, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:banishing-smite'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BIGBY_S_HAND, name=SpellId.BIGBY_S_HAND, level=5, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120, attackNote="Confirm eggshell and glove or a substitute. Place the Large hand in a visible unoccupied space within 120 feet, then move it up to 60 feet."), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True,
        mechanics=spell_attack_damage_mechanics(
            5, DiceType.D8, DamageType.FORCE, attack_range=AttackRangeType.MELEE,
            scaling=[AmountScaling(basis=ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(2, DiceType.D8))],
            repeated_attack=RepeatedAttackRule(TimeEconomy.BONUS_ACTION, 10, moveFeet=60, laterTurnsOnly=True,
                opening="Confirm eggshell and glove or a substitute. Place the Large hand in a visible unoccupied space within 120 feet, then move it up to 60 feet.", relocation="Move the hand up to 60 feet before choosing an effect."))),
        spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:bigby-s-hand', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CIRCLE_OF_POWER, name=SpellId.CIRCLE_OF_POWER, level=5, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True), spellLists=(SpellListType.ARTIFICER, SpellListType.CLERIC, SpellListType.PALADIN, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:circle-of-power'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CLOUDKILL, name=SpellId.CLOUDKILL, level=5, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:cloudkill'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.COMMUNE, name=SpellId.COMMUNE, level=5, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:commune', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.COMMUNE_WITH_NATURE, name=SpellId.COMMUNE_WITH_NATURE, level=5, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:commune-with-nature'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONE_OF_COLD, name=SpellId.CONE_OF_COLD, level=5, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellConeArea(60)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="Creatures killed by this spell becoming frozen statues is tracked manually.", mechanics=saving_throw_damage_mechanics(8, DiceType.D8, DamageType.COLD, AbilityType.CONSTITUTION)), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:cone-of-cold', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONJURE_ELEMENTAL, name=SpellId.CONJURE_ELEMENTAL, level=5, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:conjure-elemental'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONJURE_VOLLEY, name=SpellId.CONJURE_VOLLEY, level=5, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.RANGER,), url='http://dnd2024.wikidot.com/spell:conjure-volley', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONTACT_OTHER_PLANE, name=SpellId.CONTACT_OTHER_PLANE, level=5, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:contact-other-plane'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONTAGION, name=SpellId.CONTAGION, level=5, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.DAY, amount=7), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:contagion'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CREATION, name=SpellId.CREATION, level=5, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.SPECIAL), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.ARTIFICER, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:creation', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DESTRUCTIVE_WAVE, name=SpellId.DESTRUCTIVE_WAVE, level=5, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellRadiusArea(radiusFeet=30)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_multi_damage_effect((DamageEffect(DiceAmount(5, DiceType.D6), DamageType.THUNDER), DamageEffect(DiceAmount(5, DiceType.D6), DamageType.RADIANT)), target=SpellEffectTarget.CREATURES_CHOSEN, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE), consequences=(direct_condition_change(ConditionType.PRONE),), action_label="Radiant Wave", description="On a failed save, the target also has the Prone condition."), spell_multi_damage_effect((DamageEffect(DiceAmount(5, DiceType.D6), DamageType.THUNDER), DamageEffect(DiceAmount(5, DiceType.D6), DamageType.NECROTIC)), target=SpellEffectTarget.CREATURES_CHOSEN, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE), consequences=(direct_condition_change(ConditionType.PRONE),), action_label="Necrotic Wave", description="On a failed save, the target also has the Prone condition.")])), spellLists=(SpellListType.PALADIN,), url='http://dnd2024.wikidot.com/spell:destructive-wave'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DISPEL_EVIL_AND_GOOD, name=SpellId.DISPEL_EVIL_AND_GOOD, level=5, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:dispel-evil-and-good', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DOMINATE_PERSON, name=SpellId.DOMINATE_PERSON, level=5, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:dominate-person'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DREAM, name=SpellId.DREAM, level=5, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SPECIAL), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.BARD, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:dream', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FLAME_STRIKE, name=SpellId.FLAME_STRIKE, level=5, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, area=SpellCylinderArea(radiusFeet=10, heightFeet=40)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_multi_damage_effect((DamageEffect(DiceAmount(5, DiceType.D6), DamageType.FIRE), DamageEffect(DiceAmount(5, DiceType.D6), DamageType.RADIANT)), target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Fire damage and Radiant damage each increase by 1d6 for each spell slot level above 5.")])])), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:flame-strike', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GEAS, name=SpellId.GEAS, level=5, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.DAY, amount=30), components=[SpellComponent.VERBAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:geas'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GREATER_RESTORATION, name=SpellId.GREATER_RESTORATION, level=5, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.ARTIFICER, SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.PALADIN, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:greater-restoration', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HALLOW, name=SpellId.HALLOW, level=5, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=24)), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:hallow', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HOLD_MONSTER, name=SpellId.HOLD_MONSTER, level=5, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_condition_effect(ConditionType.PARALYZED, saving_throw=spell_save(AbilityType.WISDOM, repeat=SpellEffectTrigger.END_OF_TURN), save_ends=True, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, description="Target one additional creature for each spell slot level above 5.")], action_label="Paralyze", description="On a failed Wisdom save, the target is Paralyzed. Repeat saves at the end of turns are tracked manually.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:hold-monster', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.INSECT_PLAGUE, name=SpellId.INSECT_PLAGUE, level=5, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=300), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.SORCERER), url='http://dnd2024.wikidot.com/spell:insect-plague', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.JALLARZI_S_STORM_OF_RADIANCE, name=SpellId.JALLARZI_S_STORM_OF_RADIANCE, level=5, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:jallarzi-s-storm-of-radiance', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LEGEND_LORE, name=SpellId.LEGEND_LORE, level=5, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:legend-lore', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MASS_CURE_WOUNDS, name=SpellId.MASS_CURE_WOUNDS, level=5, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, area=SpellRadiusArea(radiusFeet=30)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_healing_effect(5, DiceType.D8, bonus_spellcasting_ability=True, target=SpellEffectTarget.CREATURES_CHOSEN, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Healing increases by 1d8 for each spell slot level above 5.")], description="Choose up to six creatures in the 30-foot-radius Sphere.")])), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:mass-cure-wounds'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MISLEAD, name=SpellId.MISLEAD, level=5, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mislead'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MODIFY_MEMORY, name=SpellId.MODIFY_MEMORY, level=5, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:modify-memory'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PASSWALL, name=SpellId.PASSWALL, level=5, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:passwall', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PLANAR_BINDING, name=SpellId.PLANAR_BINDING, level=5, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:planar-binding', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.RAISE_DEAD, name=SpellId.RAISE_DEAD, level=5, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:raise-dead', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.RARY_S_TELEPATHIC_BOND, name=SpellId.RARY_S_TELEPATHIC_BOND, level=5, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:rary-s-telepathic-bond', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.REINCARNATE, name=SpellId.REINCARNATE, level=5, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:reincarnate', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SCRYING, name=SpellId.SCRYING, level=5, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:scrying', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SEEMING, name=SpellId.SEEMING, level=5, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:seeming'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SONGAL_S_ELEMENTAL_SUFFUSION, name=SpellId.SONGAL_S_ELEMENTAL_SUFFUSION, level=5, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:songal-s-elemental-suffusion', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.STEEL_WIND_STRIKE, name=SpellId.STEEL_WIND_STRIKE, level=5, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=repeated_spell_attack_damage_mechanics(6, DiceType.D10, DamageType.FORCE, InstanceScaling(baseInstances=5))), spellLists=(SpellListType.RANGER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:steel-wind-strike', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUMMON_CELESTIAL, name=SpellId.SUMMON_CELESTIAL, level=5, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.PALADIN), url='http://dnd2024.wikidot.com/spell:summon-celestial', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUMMON_DRAGON, name=SpellId.SUMMON_DRAGON, level=5, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:summon-dragon', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SWIFT_QUIVER, name=SpellId.SWIFT_QUIVER, level=5, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.RANGER,), url='http://dnd2024.wikidot.com/spell:swift-quiver', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SYNAPTIC_STATIC, name=SpellId.SYNAPTIC_STATIC, level=5, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120, area=SpellRadiusArea(radiusFeet=20)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(8, DiceType.D6, DamageType.PSYCHIC, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.INTELLIGENCE, SpellSaveOutcome.HALF_DAMAGE), consequences=(direct_condition_change(ConditionType.SYNAPTIC_STATIC),), action_label="Static", description="On a failed save, the target also has muddled thoughts for 1 minute, subtracting 1d6 from attack rolls, ability checks, and concentration saves. Repeat saves at the end of turns are tracked manually.")])), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:synaptic-static'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TELEKINESIS, name=SpellId.TELEKINESIS, level=5, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:telekinesis'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TELEPORTATION_CIRCLE, name=SpellId.TELEPORTATION_CIRCLE, level=5, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.ROUND, amount=1), components=[SpellComponent.VERBAL, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:teleportation-circle', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TREE_STRIDE, name=SpellId.TREE_STRIDE, level=5, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.RANGER), url='http://dnd2024.wikidot.com/spell:tree-stride'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WALL_OF_FORCE, name=SpellId.WALL_OF_FORCE, level=5, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:wall-of-force', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WALL_OF_STONE, name=SpellId.WALL_OF_STONE, level=5, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.ARTIFICER, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:wall-of-stone', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.YOLANDE_S_REGAL_PRESENCE, name=SpellId.YOLANDE_S_REGAL_PRESENCE, level=5, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:yolande-s-regal-presence', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ARCANE_GATE, name=SpellId.ARCANE_GATE, level=6, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=500), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:arcane-gate'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BLADE_BARRIER, name=SpellId.BLADE_BARRIER, level=6, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90, area=SpellLineArea(100, 5)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(6, DiceType.D10, DamageType.FORCE, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), action_label="Blades", description="Roll when a creature is in the wall, enters it, or ends its turn there. The wall can also be ringed; placement is tracked manually.")])), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:blade-barrier'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CHAIN_LIGHTNING, name=SpellId.CHAIN_LIGHTNING, level=6, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(10, DiceType.D8, DamageType.LIGHTNING, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), instances=4, instance_label="Bolt", scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, instances=1, description="One additional bolt leaps from the first target for each spell slot level above 6.")], description="Apply one bolt per target; each target can be hit by only one bolt.")])), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:chain-lightning', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CIRCLE_OF_DEATH, name=SpellId.CIRCLE_OF_DEATH, level=6, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150, area=SpellRadiusArea(radiusFeet=60)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(8, DiceType.D8, DamageType.NECROTIC, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=2, dice_type=DiceType.D8, description="Damage increases by 2d8 for each spell slot level above 6.")])])), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:circle-of-death', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONJURE_FEY, name=SpellId.CONJURE_FEY, level=6, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60, attackNote="Place a Medium Fey of your chosen appearance in a visible unoccupied space within 60 feet. Target within 5 feet of the Fey. On a hit the creature is Frightened of you and the Fey until your next turn starts."), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True,
        mechanics=spell_attack_damage_mechanics(
        3, DiceType.D12, DamageType.PSYCHIC, restriction=HitRestriction.FEAR_OF_CASTER_AND_FEY,
        scaling=[AmountScaling(basis=ScalingBasis.SPELL_SLOT_LEVEL, interval=1, additionalDice=DiceAmount(1, DiceType.D12))],
        attack_range=AttackRangeType.MELEE, bonus_spellcasting_ability=True,
        repeated_attack=RepeatedAttackRule(TimeEconomy.BONUS_ACTION, 100, moveFeet=30,
            laterTurnsOnly=True, optionalOpening=True,
            opening="Place a Medium Fey of your chosen appearance in a visible unoccupied space within 60 feet.",
            relocation="Teleport the Fey to another visible unoccupied space within 30 feet of it."))), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:conjure-fey'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONTINGENCY, name=SpellId.CONTINGENCY, level=6, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.DAY, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:contingency', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CREATE_UNDEAD, name=SpellId.CREATE_UNDEAD, level=6, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.CLERIC, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:create-undead', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DIRGE, name=SpellId.DIRGE, level=6, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.CLERIC), url='http://dnd2024.wikidot.com/spell:dirge'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DISINTEGRATE, name=SpellId.DISINTEGRATE, level=6, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(10, DiceType.D6, DamageType.FORCE, static_bonus=40, saving_throw=spell_save(AbilityType.DEXTERITY), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=3, dice_type=DiceType.D6, description="Damage increases by 3d6 for each spell slot level above 6.")], description="If this damage reduces a creature to 0 Hit Points, the disintegration and revival restrictions are tracked manually.")])), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:disintegrate', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DRAWMIJ_S_INSTANT_SUMMONS, name=SpellId.DRAWMIJ_S_INSTANT_SUMMONS, level=6, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:drawmij-s-instant-summons', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ELMINSTER_S_EFFULGENT_SPHERES, name=SpellId.ELMINSTER_S_EFFULGENT_SPHERES, level=6, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:elminster-s-effulgent-spheres', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.EYEBITE, name=SpellId.EYEBITE, level=6, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:eyebite'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FIND_THE_PATH, name=SpellId.FIND_THE_PATH, level=6, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.DAY, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:find-the-path', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FLESH_TO_STONE, name=SpellId.FLESH_TO_STONE, level=6, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:flesh-to-stone', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FORBIDDANCE, name=SpellId.FORBIDDANCE, level=6, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.DAY, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", ritual=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:forbiddance', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GLOBE_OF_INVULNERABILITY, name=SpellId.GLOBE_OF_INVULNERABILITY, level=6, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:globe-of-invulnerability', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GUARDS_AND_WARDS, name=SpellId.GUARDS_AND_WARDS, level=6, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:guards-and-wards', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HARM, name=SpellId.HARM, level=6, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(14, DiceType.D6, DamageType.NECROTIC, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE), max_hit_point_reduction_reset=RestType.LONG_REST, description="On a failed save, the target's Hit Point maximum is reduced by the Necrotic damage it took until the target finishes a Long Rest.")])), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:harm'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HEAL, name=SpellId.HEAL, level=6, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_healing_effect(0, DiceType.D4, static_bonus=70, scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, static_bonus=10, description="Healing increases by 10 for each spell slot level above 6.")], condition_removals=(ConditionType.BLINDED, ConditionType.DEAFENED, ConditionType.POISONED), description="Also ends the Blinded, Deafened, and Poisoned conditions on the target.")])), spellLists=(SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:heal'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HEROES_FEAST, name=SpellId.HEROES_FEAST, level=6, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:heroes-feast', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.LEOMUND_S_LAMENTABLE_BELABORMENT, name=SpellId.LEOMUND_S_LAMENTABLE_BELABORMENT, level=6, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:leomund-s-lamentable-belaborment'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MAGIC_JAR, name=SpellId.MAGIC_JAR, level=6, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:magic-jar', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MASS_SUGGESTION, name=SpellId.MASS_SUGGESTION, level=6, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mass-suggestion', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MOVE_EARTH, name=SpellId.MOVE_EARTH, level=6, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.HOUR, amount=2, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:move-earth', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.OTILUKE_S_FREEZING_SPHERE, name=SpellId.OTILUKE_S_FREEZING_SPHERE, level=6, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=300, area=SpellRadiusArea(radiusFeet=60)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(10, DiceType.D6, DamageType.COLD, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D6, description="Damage increases by 1d6 for each spell slot level above 6.")], description="Water-freezing, trapped swimmers, and delayed globe handling are tracked manually.")])), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:otiluke-s-freezing-sphere', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.OTTO_S_IRRESISTIBLE_DANCE, name=SpellId.OTTO_S_IRRESISTIBLE_DANCE, level=6, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:otto-s-irresistible-dance'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PLANAR_ALLY, name=SpellId.PLANAR_ALLY, level=6, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:planar-ally'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PROGRAMMED_ILLUSION, name=SpellId.PROGRAMMED_ILLUSION, level=6, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:programmed-illusion', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUMMON_FIEND, name=SpellId.SUMMON_FIEND, level=6, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:summon-fiend', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUNBEAM, name=SpellId.SUNBEAM, level=6, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF, area=SpellLineArea(60, 5)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(6, DiceType.D8, DamageType.RADIANT, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE), consequences=(direct_condition_change(ConditionType.BLINDED),), action_label="Beam", description="On a failed save, the target is Blinded until the start of your next turn. Roll manually each time you create a new Line.")])), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:sunbeam', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TASHA_S_BUBBLING_CAULDRON, name=SpellId.TASHA_S_BUBBLING_CAULDRON, level=6, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=5), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:tasha-s-bubbling-cauldron', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TRANSPORT_VIA_PLANTS, name=SpellId.TRANSPORT_VIA_PLANTS, level=6, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:transport-via-plants'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TRUE_SEEING, name=SpellId.TRUE_SEEING, level=6, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:true-seeing', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WALL_OF_ICE, name=SpellId.WALL_OF_ICE, level=6, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:wall-of-ice', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WALL_OF_THORNS, name=SpellId.WALL_OF_THORNS, level=6, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120, area=SpellLineArea(60, 5)), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(7, DiceType.D8, DamageType.PIERCING, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Appearing wall damage increases by 1d8 for each spell slot level above 6.")], action_label="Appears", description="Roll when the wall appears for creatures in its area. The wall can also be circular; placement is tracked manually."), spell_damage_effect(7, DiceType.D8, DamageType.SLASHING, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), scaling=[spell_scaling(SpellScalingType.SPELL_SLOT_LEVEL, dice_count=1, dice_type=DiceType.D8, description="Movement damage increases by 1d8 for each spell slot level above 6.")], action_label="Through Wall", description="Roll manually when a creature enters the wall for the first time on a turn or ends its turn there.")])), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:wall-of-thorns', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WIND_WALK, name=SpellId.WIND_WALK, level=6, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:wind-walk', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WORD_OF_RECALL, name=SpellId.WORD_OF_RECALL, level=6, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=5), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:word-of-recall'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONJURE_CELESTIAL, name=SpellId.CONJURE_CELESTIAL, level=7, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:conjure-celestial'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DELAYED_BLAST_FIREBALL, name=SpellId.DELAYED_BLAST_FIREBALL, level=7, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:delayed-blast-fireball', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DIVINE_WORD, name=SpellId.DIVINE_WORD, level=7, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:divine-word'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ETHEREALNESS, name=SpellId.ETHEREALNESS, level=7, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:etherealness'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FINGER_OF_DEATH, name=SpellId.FINGER_OF_DEATH, level=7, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(7, DiceType.D8, DamageType.NECROTIC, static_bonus=30, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE), description="A Humanoid killed by this spell rises as a Zombie at the start of your next turn; track that manually.")])), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:finger-of-death'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FIRE_STORM, name=SpellId.FIRE_STORM, level=7, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150, area=SpellCubeArea(10)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(7, DiceType.D10, DamageType.FIRE, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), description="The area consists of up to ten contiguous 10-foot Cubes; apply manually to each creature in the arranged area.")])), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.SORCERER), url='http://dnd2024.wikidot.com/spell:fire-storm'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FORCECAGE, name=SpellId.FORCECAGE, level=7, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=100), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:forcecage', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MIRAGE_ARCANE, name=SpellId.MIRAGE_ARCANE, level=7, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SIGHT), duration=SpellDuration(SpellDurationUnit.DAY, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mirage-arcane'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MORDENKAINEN_S_MAGNIFICENT_MANSION, name=SpellId.MORDENKAINEN_S_MAGNIFICENT_MANSION, level=7, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=300), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mordenkainen-s-magnificent-mansion', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MORDENKAINEN_S_SWORD, name=SpellId.MORDENKAINEN_S_SWORD, level=7, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=90, attackNote="Confirm a reusable miniature sword worth at least 250 GP. Place the spectral sword within 90 feet. Target within 5 feet of the sword."), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True,
        mechanics=spell_attack_damage_mechanics(
        4, DiceType.D12, DamageType.FORCE,
        attack_range=AttackRangeType.MELEE, bonus_spellcasting_ability=True,
        repeated_attack=RepeatedAttackRule(TimeEconomy.BONUS_ACTION, 10, moveFeet=30,
            laterTurnsOnly=True, optionalOpening=False,
            opening="Confirm a reusable miniature sword worth at least 250 GP. Place the spectral sword within 90 feet.",
            relocation="Move the sword up to 30 feet to a visible spot."))), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mordenkainen-s-sword', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PLANE_SHIFT, name=SpellId.PLANE_SHIFT, level=7, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:plane-shift', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.POWER_WORD_FORTIFY, name=SpellId.POWER_WORD_FORTIFY, level=7, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.BARD, SpellListType.CLERIC), url='http://dnd2024.wikidot.com/spell:power-word-fortify'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PRISMATIC_SPRAY, name=SpellId.PRISMATIC_SPRAY, level=7, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:prismatic-spray'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PROJECT_IMAGE, name=SpellId.PROJECT_IMAGE, level=7, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=2640000), duration=SpellDuration(SpellDurationUnit.DAY, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:project-image', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.REGENERATE, name=SpellId.REGENERATE, level=7, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:regenerate', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.RESURRECTION, name=SpellId.RESURRECTION, level=7, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.BARD, SpellListType.CLERIC), url='http://dnd2024.wikidot.com/spell:resurrection', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.REVERSE_GRAVITY, name=SpellId.REVERSE_GRAVITY, level=7, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=100), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:reverse-gravity', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SEQUESTER, name=SpellId.SEQUESTER, level=7, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:sequester', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SIMBUL_S_SYNOSTODWEOMER, name=SpellId.SIMBUL_S_SYNOSTODWEOMER, level=7, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:simbul-s-synostodweomer'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SIMULACRUM, name=SpellId.SIMULACRUM, level=7, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=12)), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:simulacrum', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SYMBOL, name=SpellId.SYMBOL, level=7, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.SPECIAL), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.BARD, SpellListType.CLERIC, SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:symbol', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TELEPORT, name=SpellId.TELEPORT, level=7, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:teleport'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.VOID_STAR, name=SpellId.VOID_STAR, level=7, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:void-star', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ANIMAL_SHAPES, name=SpellId.ANIMAL_SHAPES, level=8, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:animal-shapes'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ANTIMAGIC_FIELD, name=SpellId.ANTIMAGIC_FIELD, level=8, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:antimagic-field', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ANTIPATHY_SYMPATHY, name=SpellId.ANTIPATHY_SYMPATHY, level=8, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.DAY, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:antipathy-sympathy', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BEFUDDLEMENT, name=SpellId.BEFUDDLEMENT, level=8, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:befuddlement', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CLONE, name=SpellId.CLONE, level=8, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:clone', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.CONTROL_WEATHER, name=SpellId.CONTROL_WEATHER, level=8, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=10)), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:control-weather', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DEMIPLANE, name=SpellId.DEMIPLANE, level=8, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:demiplane'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.DOMINATE_MONSTER, name=SpellId.DOMINATE_MONSTER, level=8, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:dominate-monster'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.EARTHQUAKE, name=SpellId.EARTHQUAKE, level=8, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=500), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.SORCERER), url='http://dnd2024.wikidot.com/spell:earthquake', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GLIBNESS, name=SpellId.GLIBNESS, level=8, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.BARD, SpellListType.WARLOCK), url='http://dnd2024.wikidot.com/spell:glibness'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HOLY_AURA, name=SpellId.HOLY_AURA, level=8, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:holy-aura', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.HOLY_STAR_OF_MYSTRA, name=SpellId.HOLY_STAR_OF_MYSTRA, level=8, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:holy-star-of-mystra'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.INCENDIARY_CLOUD, name=SpellId.INCENDIARY_CLOUD, level=8, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:incendiary-cloud'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MAZE, name=SpellId.MAZE, level=8, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:maze'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MIND_BLANK, name=SpellId.MIND_BLANK, level=8, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:mind-blank'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.POWER_WORD_STUN, name=SpellId.POWER_WORD_STUN, level=8, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:power-word-stun'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SUNBURST, name=SpellId.SUNBURST, level=8, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=150, area=SpellRadiusArea(radiusFeet=60)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", mechanics=FeatureMechanics(activatedEffects=[spell_damage_effect(12, DiceType.D6, DamageType.RADIANT, target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.CONSTITUTION, SpellSaveOutcome.HALF_DAMAGE), consequences=(direct_condition_change(ConditionType.BLINDED, ending_saving_throw=AbilityType.CONSTITUTION),), description="On a failed save, the target is Blinded for 1 minute. End-of-turn repeat saves and Darkness dispelling are tracked manually.")])), spellLists=(SpellListType.CLERIC, SpellListType.DRUID, SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:sunburst', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TELEPATHY, name=SpellId.TELEPATHY, level=8, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.UNLIMITED), duration=SpellDuration(SpellDurationUnit.HOUR, amount=24), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description=""), spellLists=(SpellListType.WIZARD,), url='http://dnd2024.wikidot.com/spell:telepathy', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TSUNAMI, name=SpellId.TSUNAMI, level=8, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=5280), duration=SpellDuration(SpellDurationUnit.ROUND, amount=6, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:tsunami'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.ASTRAL_PROJECTION, name=SpellId.ASTRAL_PROJECTION, level=9, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=10), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.CLERIC, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:astral-projection', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.BLADE_OF_DISASTER, name=SpellId.BLADE_OF_DISASTER, level=9, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.BONUS_ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:blade-of-disaster'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.FORESIGHT, name=SpellId.FORESIGHT, level=9, school=SpellSchool.DIVINATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.HOUR, amount=8), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.BARD, SpellListType.DRUID, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:foresight', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.GATE, name=SpellId.GATE, level=9, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.CLERIC, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:gate', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.IMPRISONMENT, name=SpellId.IMPRISONMENT, level=9, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.UNTIL_DISPELLED), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.MINUTE, amount=1)), spellLists=(SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:imprisonment', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.MASS_HEAL, name=SpellId.MASS_HEAL, level=9, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.CLERIC,), url='http://dnd2024.wikidot.com/spell:mass-heal'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.METEOR_SWARM, name=SpellId.METEOR_SWARM, level=9, school=SpellSchool.EVOCATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=5280, area=SpellRadiusArea(radiusFeet=40)), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", mechanics=FeatureMechanics(activatedEffects=[spell_multi_damage_effect((DamageEffect(DiceAmount(20, DiceType.D6), DamageType.FIRE), DamageEffect(DiceAmount(20, DiceType.D6), DamageType.BLUDGEONING)), target=SpellEffectTarget.AREA, saving_throw=spell_save(AbilityType.DEXTERITY, SpellSaveOutcome.HALF_DAMAGE), action_label="Meteors", description="Apply once per creature even if more than one fiery Sphere overlaps it.")])), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:meteor-swarm'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.POWER_WORD_HEAL, name=SpellId.POWER_WORD_HEAL, level=9, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.BARD, SpellListType.CLERIC), url='http://dnd2024.wikidot.com/spell:power-word-heal'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.POWER_WORD_KILL, name=SpellId.POWER_WORD_KILL, level=9, school=SpellSchool.ENCHANTMENT, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.BARD, SpellListType.SORCERER, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:power-word-kill'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.PRISMATIC_WALL, name=SpellId.PRISMATIC_WALL, level=9, school=SpellSchool.ABJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=60), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=10), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description=""), spellLists=(SpellListType.BARD, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:prismatic-wall'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.SHAPECHANGE, name=SpellId.SHAPECHANGE, level=9, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.DRUID, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:shapechange', material=True, materialCost=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.STORM_OF_VENGEANCE, name=SpellId.STORM_OF_VENGEANCE, level=9, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=5280), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.DRUID,), url='http://dnd2024.wikidot.com/spell:storm-of-vengeance'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TIME_STOP, name=SpellId.TIME_STOP, level=9, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:time-stop'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TRUE_POLYMORPH, name=SpellId.TRUE_POLYMORPH, level=9, school=SpellSchool.TRANSMUTATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=30), duration=SpellDuration(SpellDurationUnit.HOUR, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", concentration=True), spellLists=(SpellListType.BARD, SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:true-polymorph', material=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.TRUE_RESURRECTION, name=SpellId.TRUE_RESURRECTION, level=9, school=SpellSchool.NECROMANCY, castingTime=TimeEconomy.SPECIAL, targeting=SpellTargeting(SpellRangeType.TOUCH), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC, SpellComponent.MATERIAL], description="", castingDuration=SpellDuration(SpellDurationUnit.HOUR, amount=1)), spellLists=(SpellListType.CLERIC, SpellListType.DRUID), url='http://dnd2024.wikidot.com/spell:true-resurrection', material=True, materialCost=True, materialConsumed=True),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WEIRD, name=SpellId.WEIRD, level=9, school=SpellSchool.ILLUSION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.DISTANCE, distanceFeet=120), duration=SpellDuration(SpellDurationUnit.MINUTE, amount=1, maximum=True), components=[SpellComponent.VERBAL, SpellComponent.SOMATIC], description="", concentration=True), spellLists=(SpellListType.WARLOCK, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:weird'),
    SpellCatalogRecord(entry=SpellEntry(id=SpellId.WISH, name=SpellId.WISH, level=9, school=SpellSchool.CONJURATION, castingTime=TimeEconomy.ACTION, targeting=SpellTargeting(SpellRangeType.SELF), duration=SpellDuration(SpellDurationUnit.INSTANTANEOUS), components=[SpellComponent.VERBAL], description=""), spellLists=(SpellListType.SORCERER, SpellListType.WIZARD), url='http://dnd2024.wikidot.com/spell:wish'),
)


SPELL_CATALOG = build_spell_catalog(SPELL_CATALOG_RECORDS)
SPELL_METADATA = build_spell_metadata(SPELL_CATALOG_RECORDS)
_SPELLS_BY_LIST = {
    spell_list: tuple(entry for entry in SPELL_METADATA.values() if spell_list in entry.spellLists)
    for spell_list in SpellListType
}


def wizard_spell_entry(value: str | SpellId, *, casting_ability: AbilityType = AbilityType.INTELLIGENCE) -> SpellEntry | None:
    return spell_entry_for_list(value, SpellListType.WIZARD, source=SpellSource.WIZARD, casting_ability=casting_ability)


def wizard_spell_entries(*, maximum_level: int | None = None, exact_level: int | None = None, schools: set[SpellSchool] | None = None, casting_ability: AbilityType = AbilityType.INTELLIGENCE) -> list[SpellEntry]:
    return spell_entries_for_list(SpellListType.WIZARD, maximum_level=maximum_level, exact_level=exact_level, schools=schools, source=SpellSource.WIZARD, casting_ability=casting_ability)


def selected_spell_entries(spells: list[SpellEntry], selected_spell_ids: list[str] | None) -> list[SpellEntry]:
    selected = set(selected_spell_ids or [])
    return [clone_spell_entry(spell) for spell in spells if enum_key(spell.id) in selected]
