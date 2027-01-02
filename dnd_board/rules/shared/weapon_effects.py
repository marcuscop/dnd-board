from __future__ import annotations

from dataclasses import replace

from dnd_board.character_sheet import (
    ActivationTiming,
    AttackAction,
    AttackActionType,
    AttackDamageAbilityModifierMode,
    AttackKind,
    CharacterSheet,
    DamageComponentKind,
    DiceType,
    EquipmentItem,
    RollDamageComponent,
    RollPayload,
    RollResolutionMode,
    RollSource,
    SheetSectionType,
    SpellEntry,
    TimeEconomy,
    WeaponProperty,
    attack_action_with_default_mechanics,
    attack_equipment_item,
    build_attack_roll_payload,
    build_damage_roll_payload,
    dice_formula,
    enum_key,
    enum_label,
    enum_value,
    spell_casting_ability,
    spell_cast_key,
)
from dnd_board.rules.equipment import EquipmentId
from dnd_board.rules.shared.effects import (
    ActiveOngoingEffect,
    ActivatedEffect,
    ApplyEffect,
    ApplyEffectOperation,
    AttackRollEffect,
    AttackRoll,
    AttackRollType,
    ChoiceEffect,
    ConditionalEffect,
    ContestedCheckEffect,
    DamageEffect,
    DiceAmount,
    EffectAmountInput,
    EffectNode,
    EffectNodeId,
    EffectResolutionInputs,
    EffectSelectionInput,
    EffectSelectionBinding,
    EffectSelectionExclusion,
    EffectDuration,
    EffectDurationType,
    EquipmentInstanceId,
    FeatureMechanics,
    GrantedAction,
    GrantedActionId,
    InstallOngoingEffect,
    Interaction,
    InteractionDecision,
    InteractionDecisionType,
    InteractionEffectRecipient,
    InteractionTiming,
    OngoingEffect,
    OngoingReplacementPolicy,
    ResolutionEventType,
    SelectionId,
    SelectWeaponEffect,
    SavingThrowEffect,
    RepeatedEffect,
    SequenceEffect,
    SourceIsAttackPredicate,
    SourceIsOwnerPredicate,
    SourceUsesTimeEconomyPredicate,
    ThresholdDiceExpression,
    WeaponAbilityReference,
    WeaponAttackModification,
    WeaponAttackOptionId,
    WeaponDamageTypeReference,
    WeaponEligibility,
    WeaponHasPropertyPredicate,
)
from dnd_board.rules.encounter import TurnBoundary, TurnOccurrence, TurnParticipantReference, TurnTiming


def light_weapon_property_mechanics() -> FeatureMechanics:
    follow_up = FeatureMechanics(activatedEffects=[ActivatedEffect(
        label="Light Weapon Attack",
        effect=SelectWeaponEffect(
            SelectionId.WEAPON,
            WeaponEligibility(properties=(WeaponProperty.LIGHT,)),
            AttackRollEffect(
                AttackRoll(AttackRollType.WEAPON),
                weaponSelection=SelectionId.WEAPON,
                weaponModification=WeaponAttackModification(
                    attackKind=AttackKind.TWO_WEAPON_FIGHTING,
                    damageAbilityModifier=AttackDamageAbilityModifierMode.NEGATIVE_ONLY,
                ),
            ),
        ),
    )])
    grant = InstallOngoingEffect(OngoingEffect(
        duration=EffectDuration(
            EffectDurationType.UNTIL_END_OF_TURN,
            timing=TurnTiming(
                TurnParticipantReference.OWNER,
                TurnBoundary.END,
                TurnOccurrence.THIS,
            ),
        ),
        label="Light Weapon Attack",
        grantedActions=(GrantedAction(
            GrantedActionId.LIGHT_WEAPON_ATTACK,
            "Light Weapon Attack",
            TimeEconomy.BONUS_ACTION,
            "After attacking with a Light weapon, attack with a different wielded Light weapon.",
            follow_up,
            selectionExclusions=(EffectSelectionExclusion(SelectionId.WEAPON, SelectionId.TRIGGER_WEAPON),),
        ),),
        replacement=OngoingReplacementPolicy.SAME_SOURCE,
    ))
    return FeatureMechanics(interactions=[Interaction(
        trigger=ResolutionEventType.ATTACK_ROLLED,
        timing=InteractionTiming.AFTER_EVENT,
        decision=InteractionDecision(InteractionDecisionType.AUTOMATIC),
        predicates=[
            SourceIsOwnerPredicate(),
            SourceIsAttackPredicate(),
            SourceUsesTimeEconomyPredicate(TimeEconomy.ACTION),
            WeaponHasPropertyPredicate(WeaponProperty.LIGHT),
        ],
        operations=[ApplyEffectOperation(
            grant,
            InteractionEffectRecipient.OWNER,
            bindSourceAttackTo=SelectionId.TRIGGER_WEAPON,
        )],
        activation=TimeEconomy.SPECIAL,
        activationTiming=ActivationTiming.OWN_TURN,
    )])


def eligible_weapon_attacks(
    sheet: CharacterSheet,
    eligibility: WeaponEligibility,
) -> tuple[AttackAction, ...]:
    return tuple(
        attack
        for attack in sheet.attacks
        if weapon_is_eligible(sheet, attack, eligibility)
    )


def weapon_is_eligible(
    sheet: CharacterSheet,
    attack: AttackAction,
    eligibility: WeaponEligibility,
) -> bool:
    if eligibility.alternatives and not any(
        weapon_is_eligible(sheet, attack, alternative)
        for alternative in eligibility.alternatives
    ):
        return False
    item = attack_equipment_item(sheet, attack)
    if eligibility.wielded and item is None:
        return False
    if eligibility.proficient and not attack.proficient:
        return False
    if eligibility.attackKinds and attack.attackKind not in eligibility.attackKinds:
        return False
    if eligibility.attackRanges and attack.attackRange not in eligibility.attackRanges:
        return False
    if eligibility.equipmentInstanceIds and attack.id not in {
        equipment_id.value for equipment_id in eligibility.equipmentInstanceIds
    }:
        return False
    if eligibility.properties and not set(eligibility.properties).issubset(attack.properties or []):
        return False
    if eligibility.excludedProperties and set(eligibility.excludedProperties).intersection(attack.properties or []):
        return False
    if eligibility.equipmentIds:
        if item is None or equipment_definition_id(item) not in eligibility.equipmentIds:
            return False
    if attack.id in {equipment_id.value for equipment_id in eligibility.excludedEquipmentInstanceIds}:
        return False
    return attack.damageDiceCount > 0


def mechanics_bound_to_selections(
    mechanics: FeatureMechanics,
    bindings: tuple[EffectSelectionBinding, ...],
    exclusions: tuple[EffectSelectionExclusion, ...] = (),
) -> FeatureMechanics:
    selected = {binding.selection: binding.equipmentInstanceId for binding in bindings}
    excluded = {
        exclusion.selection: selected[exclusion.boundSelection]
        for exclusion in exclusions
        if exclusion.boundSelection in selected
    }
    return replace(
        mechanics,
        activatedEffects=[_effect_bound_to_selections(effect, selected, excluded) for effect in mechanics.activatedEffects],
    )


def _effect_bound_to_selections(
    effect: EffectNode,
    selected: dict[SelectionId, EquipmentInstanceId],
    excluded: dict[SelectionId, EquipmentInstanceId],
) -> EffectNode:
    if isinstance(effect, ActivatedEffect):
        return replace(effect, effect=_effect_bound_to_selections(effect.effect, selected, excluded))
    if isinstance(effect, SelectWeaponEffect):
        equipment = selected.get(effect.selection)
        excluded_equipment = excluded.get(effect.selection)
        eligibility = (
            replace(effect.eligibility, equipmentInstanceIds=(equipment,))
            if equipment is not None
            else effect.eligibility
        )
        if excluded_equipment is not None:
            eligibility = replace(
                eligibility,
                excludedEquipmentInstanceIds=(excluded_equipment,),
            )
        return replace(
            effect,
            eligibility=eligibility,
            effect=_effect_bound_to_selections(effect.effect, selected, excluded),
        )
    if isinstance(effect, SequenceEffect):
        return replace(effect, effects=[_effect_bound_to_selections(child, selected, excluded) for child in effect.effects])
    if isinstance(effect, AttackRollEffect):
        return replace(
            effect,
            onHit=_effect_bound_to_selections(effect.onHit, selected, excluded) if effect.onHit is not None else None,
            onMiss=_effect_bound_to_selections(effect.onMiss, selected, excluded) if effect.onMiss is not None else None,
        )
    if isinstance(effect, SavingThrowEffect):
        return replace(
            effect,
            onFailure=_effect_bound_to_selections(effect.onFailure, selected, excluded) if effect.onFailure is not None else None,
            onSuccess=_effect_bound_to_selections(effect.onSuccess, selected, excluded) if effect.onSuccess is not None else None,
        )
    if isinstance(effect, ConditionalEffect):
        return replace(
            effect,
            whenTrue=_effect_bound_to_selections(effect.whenTrue, selected, excluded),
            whenFalse=_effect_bound_to_selections(effect.whenFalse, selected, excluded) if effect.whenFalse is not None else None,
        )
    if isinstance(effect, ContestedCheckEffect):
        return replace(
            effect,
            onSourceWin=_effect_bound_to_selections(effect.onSourceWin, selected, excluded) if effect.onSourceWin is not None else None,
            onTargetWin=_effect_bound_to_selections(effect.onTargetWin, selected, excluded) if effect.onTargetWin is not None else None,
        )
    if isinstance(effect, RepeatedEffect):
        return replace(effect, effect=_effect_bound_to_selections(effect.effect, selected, excluded))
    if isinstance(effect, ChoiceEffect):
        return replace(
            effect,
            choices=[replace(choice, effect=_effect_bound_to_selections(choice.effect, selected, excluded)) for choice in effect.choices],
        )
    return effect


def equipment_definition_id(item: EquipmentItem) -> EquipmentId | None:
    if item.definitionId is not None:
        return item.definitionId
    return enum_value(EquipmentId, item.id) or enum_value(EquipmentId, item.name)


def selected_weapon_attack(
    sheet: CharacterSheet,
    equipment_instance_id: str,
    eligibility: WeaponEligibility,
) -> AttackAction | None:
    return next(
        (
            attack
            for attack in eligible_weapon_attacks(sheet, eligibility)
            if attack.id == equipment_instance_id
        ),
        None,
    )


def selection_binding(
    active: ActiveOngoingEffect,
    selection: SelectionId,
) -> str | None:
    return next(
        (
            binding.equipmentInstanceId.value
            for binding in active.bindings
            if binding.selection == selection
        ),
        None,
    )


def apply_weapon_attack_modification(
    sheet: CharacterSheet,
    attack: AttackAction,
    modification: WeaponAttackModification,
    source_spell: SpellEntry | None = None,
) -> AttackAction:
    ability = modification.fixedAbility or attack.ability
    if modification.ability == WeaponAbilityReference.SOURCE_SPELLCASTING:
        if source_spell is None:
            raise ValueError("Spellcasting weapon modification requires its source spell")
        ability = spell_casting_ability(sheet, source_spell)

    damage_count = attack.damageDiceCount
    damage_type = attack.damageDiceType
    if modification.attackType == AttackActionType.THROWN_WEAPON and WeaponProperty.VERSATILE in (attack.properties or []):
        from dnd_board.rules.equipment import equipment_definition
        item = attack_equipment_item(sheet, attack)
        definition = equipment_definition(item.definitionId) if item and item.definitionId else None
        if definition:
            damage_type = definition.damageDiceType
    if modification.damageDice is not None:
        replacement = threshold_dice(sheet, modification.damageDice)
        damage_count = replacement.diceCount
        damage_type = replacement.diceType

    attack_damage_type = attack.damageType
    if modification.damageType == WeaponDamageTypeReference.FIXED:
        assert modification.fixedDamageType is not None
        attack_damage_type = modification.fixedDamageType

    return attack_action_with_default_mechanics(replace(
        attack,
        ability=ability,
        damageDiceCount=damage_count,
        # A standard Unarmed Strike stores its base 1 in the flat bonus.
        damageBonus=attack.damageBonus - int(bool(damage_count) and not attack.damageDiceCount
                                             and attack.attackType == AttackActionType.UNARMED_STRIKE
                                             and attack.damageBonus > 0),
        damageDiceType=damage_type,
        damageType=attack_damage_type,
        attackKind=modification.attackKind or attack.attackKind,
        attackRange=modification.attackRange or attack.attackRange,
        attackType=modification.attackType or attack.attackType,
        damageAbilityModifier=modification.damageAbilityModifier or attack.damageAbilityModifier,
        mechanics=None,
    ))


def ongoing_weapon_attack(
    sheet: CharacterSheet,
    attack: AttackAction,
    weapon_option: str | None = None,
) -> AttackAction:
    effective = attack
    option_id = enum_value(WeaponAttackOptionId, weapon_option)
    # Apply the weapon choice first. Spell options on the projected attack
    # require their bound source and are resolved in the loop below.
    for option in attack.weaponAttackOptions or []:
        if option.id == option_id and option.modification.fixedAbility is not None:
            effective = apply_weapon_attack_modification(sheet, attack, option.modification)
            break
    for active in sheet.ongoingEffects:
        bound_weapon = selection_binding(active, SelectionId.WEAPON)
        if bound_weapon != attack.id:
            continue
        source_spell = next(
            (
                spell
                for spell in [*sheet.spells, *sheet.spellbook]
                if active.sourceSpellId is not None and spell.id == active.sourceSpellId
            ),
            None,
        )
        if source_spell is not None and active.sourceSpellStatus is not None:
            source_spell = replace(source_spell, status=active.sourceSpellStatus)
        for modification in active.effect.weaponAttackModifications:
            effective = apply_weapon_attack_modification(sheet, effective, modification, source_spell)
        if active.effect.weaponAttackOptions:
            option = next(
                (
                    option
                    for option in active.effect.weaponAttackOptions
                    if option.id == option_id
                ),
                active.effect.weaponAttackOptions[0],
            )
            effective = apply_weapon_attack_modification(
                sheet,
                effective,
                option.modification,
                source_spell,
            )
    return effective


def projected_weapon_attack(sheet: CharacterSheet, attack: AttackAction) -> AttackAction:
    options = {option.id: option for option in attack.weaponAttackOptions or []}
    active_spells = list(attack.activeSpellConditions or [])
    for active in sheet.ongoingEffects:
        if selection_binding(active, SelectionId.WEAPON) != attack.id:
            continue
        options.update((option.id, option) for option in active.effect.weaponAttackOptions)
        if active.sourceSpellId is not None and active.sourceSpellId not in active_spells:
            active_spells.append(active.sourceSpellId)
    return replace(
        attack,
        weaponAttackOptions=list(options.values()) or None,
        activeSpellConditions=active_spells or None,
    )


def threshold_dice(
    sheet: CharacterSheet,
    expression: ThresholdDiceExpression,
) -> DiceAmount:
    level = sum(character_class.level for character_class in sheet.classes) or 1
    eligible = [
        threshold.dice
        for threshold in expression.thresholds
        if level >= threshold.minimumLevel
    ]
    if not eligible:
        raise ValueError("No weapon damage dice threshold applies")
    return eligible[-1]


def weapon_selection_effect(
    effect: EffectNode | None,
    node_id: EffectNodeId = EffectNodeId(()),
) -> tuple[EffectNodeId, SelectWeaponEffect] | None:
    if isinstance(effect, ActivatedEffect):
        return weapon_selection_effect(effect.effect, node_id.child(0))
    if isinstance(effect, SelectWeaponEffect):
        return node_id, effect
    return None


def selected_weapon_effect(
    root: EffectNode,
    choice_index: int | None,
) -> tuple[EffectNode, EffectNodeId, SelectWeaponEffect, EffectNode]:
    found = weapon_selection_effect(root)
    if found is None:
        raise ValueError("Spell has no weapon selection")
    node_id, selection = found
    selected: EffectNode = selection.effect
    if isinstance(selected, ChoiceEffect):
        index = choice_index if choice_index is not None else 0
        if index < 0 or index >= len(selected.choices):
            raise ValueError("Spell effect choice not found")
        selected = selected.choices[index].effect
    replacement = replace(selection, effect=selected)
    selected_root = replace(root, effect=replacement) if isinstance(root, ActivatedEffect) else replacement
    return selected_root, node_id, selection, selected


def build_bound_weapon_spell_attack_payload(
    sheet: CharacterSheet,
    roller: str,
    spell: SpellEntry,
    effect_index: int,
    equipment_instance_id: str,
    choice_index: int | None,
    *,
    automatic_miss: RollPayload | None = None,
    long_range: bool = False,
) -> RollPayload:
    if spell.mechanics is None:
        raise ValueError("Spell weapon effect not found")
    return build_bound_weapon_attack_payload(
        sheet,
        roller,
        spell.mechanics,
        effect_index,
        equipment_instance_id,
        choice_index,
        source=RollSource(SheetSectionType.SPELLS, spell_cast_key(sheet, spell), f"weapon-attack-{effect_index}"),
        source_label=f"{enum_label(spell.name)}",
        label=enum_label(spell.name),
        source_spell=spell,
        eligibility_label="spell",
        automatic_miss=automatic_miss, long_range=long_range,
    )


def blocked_opportunity(sheet: CharacterSheet, effect: EffectNode) -> bool:
    return bool(sheet.opportunityBlocked and isinstance(effect, AttackRollEffect)
                and effect.weaponModification and effect.weaponModification.attackKind == AttackKind.OPPORTUNITY)


def build_bound_weapon_attack_payload(
    sheet: CharacterSheet,
    roller: str,
    mechanics: FeatureMechanics,
    effect_index: int,
    equipment_instance_id: str,
    choice_index: int | None,
    *,
    source: RollSource,
    source_label: str,
    label: str,
    source_spell: SpellEntry | None = None,
    eligibility_label: str = "effect",
    weapon_option: str | None = None,
    bonded_attack: AttackAction | None = None,
    automatic_miss: RollPayload | None = None,
    long_range: bool = False,
) -> RollPayload:
    if effect_index < 0 or effect_index >= len(mechanics.activatedEffects):
        raise ValueError("Weapon effect not found")
    authored_root = mechanics.activatedEffects[effect_index]
    _selected_root, selection_node_id, selection, selected = selected_weapon_effect(authored_root, choice_index)
    if not isinstance(selected, AttackRollEffect) or selected.weaponSelection != selection.selection:
        raise ValueError("Selected effect is not a bound weapon attack")
    if blocked_opportunity(sheet, selected):
        raise ValueError("No Opportunity Attacks until the start of your next turn")
    selected_attack = selected_weapon_attack(sheet, equipment_instance_id, selection.eligibility)
    if selected_attack is None:
        raise ValueError(f"Selected weapon is not eligible for this {eligibility_label}")
    from dnd_board.character_sheet import effective_attack_action

    attack = effective_attack_action(sheet, bonded_attack or selected_attack, weapon_option)
    modified_attack = apply_weapon_attack_modification(
        sheet,
        attack,
        selected.weaponModification or WeaponAttackModification(),
        source_spell,
    )
    base_damage = ApplyEffect(DamageEffect(
        DiceAmount(modified_attack.damageDiceCount, modified_attack.damageDiceType),
        modified_attack.damageType,
    ))
    resolved_attack = replace(
        selected,
        onHit=base_damage if selected.onHit is None else SequenceEffect([base_damage, selected.onHit]),
    )
    resolved_selection = replace(selection, effect=resolved_attack)
    pending_effect: EffectNode = (
        replace(authored_root, effect=resolved_selection)
        if isinstance(authored_root, ActivatedEffect)
        else resolved_selection
    )
    from dnd_board.rules.shared.character_effects import resolved_inherited_damage_types

    pending_effect = resolved_inherited_damage_types(pending_effect, modified_attack.damageType)

    if automatic_miss:
        return replace(automatic_miss, source=source, sourceLabel=f"{source_label} · {attack.name}",
                       boundAttackId=attack.id, attackKind=modified_attack.attackKind,
                       attackAbility=modified_attack.ability, attackType=modified_attack.attackType,
                       pendingEffect=pending_effect, effectInputs=EffectResolutionInputs(selections=[
                           EffectSelectionInput(selection_node_id, selection.selection, EquipmentInstanceId(equipment_instance_id)),
                       ]))
    attack_roll = build_attack_roll_payload(sheet, roller, modified_attack, long_range=long_range)
    base_roll = build_damage_roll_payload(sheet, roller, modified_attack)
    from dnd_board.rules.shared.character_effects import damage_effect_nodes, roll_effect_amount

    damage_nodes = damage_effect_nodes(pending_effect)
    if not damage_nodes:
        raise ValueError("Bound weapon attack has no damage effect")
    components = [RollDamageComponent(
        damageType=base_roll.damageType or modified_attack.damageType,
        dice=base_roll.dice,
        diceType=base_roll.diceType,
        die=base_roll.die,
        modifier=base_roll.modifier,
        modifierBreakdown=base_roll.modifierBreakdown,
        total=base_roll.total,
        effectNodeIds=[damage_nodes[0][0]],
        kind=DamageComponentKind.WEAPON_DICE,
    )]
    amount_inputs = [EffectAmountInput(damage_nodes[0][0], base_roll.total)]
    for node_id, damage in damage_nodes[1:]:
        dice, dice_type, breakdown, total = roll_effect_amount(
            damage.amount,
            damage.scaling,
            sheet,
            source_spell,
            None,
        )
        amount_inputs.append(EffectAmountInput(node_id, total))
        if dice or total:
            components.append(RollDamageComponent(
                damageType=damage.damageType,
                dice=dice,
                diceType=dice_type,
                die=dice_formula(len(dice), dice_type),
                modifier=sum(part.value for part in breakdown),
                modifierBreakdown=breakdown,
                total=total,
                effectNodeIds=[node_id],
            ))
    return replace(
        attack_roll,
        source=source,
        sourceLabel=f"{source_label}: {attack.name}",
        label=label,
        damageType=components[0].damageType,
        damageComponents=components,
        boundAttackId=attack.id,
        pendingEffect=pending_effect,
        effectInputs=EffectResolutionInputs(
            amounts=amount_inputs,
            selections=[EffectSelectionInput(
                selection_node_id,
                selection.selection,
                EquipmentInstanceId(equipment_instance_id),
            )],
        ),
    )


def build_bound_weapon_spell_effect_payload(
    sheet: CharacterSheet,
    roller: str,
    spell: SpellEntry,
    effect_index: int,
    equipment_instance_id: str,
) -> RollPayload:
    if spell.mechanics is None or effect_index < 0 or effect_index >= len(spell.mechanics.activatedEffects):
        raise ValueError("Spell weapon effect not found")
    root = spell.mechanics.activatedEffects[effect_index]
    found = weapon_selection_effect(root)
    if found is None:
        raise ValueError("Spell has no weapon selection")
    node_id, selection = found
    if selected_weapon_attack(sheet, equipment_instance_id, selection.eligibility) is None:
        raise ValueError("Selected weapon is not eligible for this spell")
    from time import time_ns

    created_at = time_ns()
    return RollPayload(
        id=f"roll-{created_at}",
        sheetId=sheet.id,
        tokenId=sheet.tokenId,
        roller=roller,
        source=RollSource(SheetSectionType.SPELLS, spell_cast_key(sheet, spell), f"weapon-effect-{effect_index}"),
        sourceLabel=enum_label(spell.name),
        resolution=RollResolutionMode.NONE,
        label=enum_label(spell.name),
        iconUrl=None,
        dice=[],
        diceType=DiceType.D20,
        die="",
        modifier=0,
        modifierBreakdown=[],
        total=0,
        createdAt=created_at,
        boundAttackId=equipment_instance_id,
        pendingEffect=root,
        effectInputs=EffectResolutionInputs(selections=[EffectSelectionInput(
            node_id,
            selection.selection,
            EquipmentInstanceId(equipment_instance_id),
        )]),
    )
