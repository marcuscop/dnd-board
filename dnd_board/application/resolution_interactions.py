from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from time import time_ns

from dnd_board.character_sheet import (
    ActivationTiming,
    AbilityType,
    CharacterSheet,
    ConditionType,
    InterruptSlot,
    D20TestType,
    ResolutionInterceptorPrompt,
    ResolutionInterceptorTrigger,
    ResolutionInterceptorType,
    ResolutionPromptContinuation,
    RollPayload,
    RollResolutionMode,
    SpellEntry,
    spell_save_dc,
    enum_key,
    enum_label,
    sanitize_identifier,
    untrained_worn_armor,
)
from dnd_board.rules.shared.character_effects import (
    CharacterEffectExecutionContext,
    added_condition_types,
    first_damage_effect,
)
from dnd_board.rules.shared.condition_effects import activation_blocking_condition, condition_ongoing_effects
from dnd_board.rules.shared.effects import (
    ApplyEffectOperation,
    AddPendingWeaponDamageDice,
    BoundEffect,
    CancelPendingAction,
    EffectNodeId,
    EffectParticipantBindings,
    EffectSelectionBinding,
    EquipmentInstanceId,
    Interaction,
    InteractionDecisionType,
    InteractionEffectRecipient,
    InteractionTiming,
    ModifyAction,
    ModifyPendingDamage,
    ModifyRoll,
    PreventCondition,
    ReplaceRollOutcome,
    ResolutionEvent,
    ResolutionEventType,
    RerollPendingDamage,
    RerollSavingThrow,
    RollOutcome,
    ScheduleEffectOperation,
    SourceIsOwnerPredicate,
)
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.shared.weapon_effects import light_weapon_property_mechanics
from dnd_board.rules.encounter import spell_timing_blocker, EncounterState, UsageScope, action_resource, authorize_activation, interaction_usage_allowed


@dataclass(frozen=True)
class SheetInteractionSource:
    label: str
    interaction: Interaction
    spell: SpellEntry | None = None


def resolution_prompt_for_d20_test(
    roll: RollPayload,
    owner: CharacterSheet,
    ignored: set[str] | None = None,
    *,
    encounter: EncounterState | None = None,
) -> ResolutionInterceptorPrompt | None:
    event_type = {
        D20TestType.ABILITY_CHECK: ResolutionEventType.CHECK_ROLLED,
        D20TestType.SAVING_THROW: ResolutionEventType.SAVE_ROLLED,
    }.get(roll.d20TestType)
    if event_type is None:
        return None
    ignored_keys = ignored or set()
    for interaction_source in matching_sheet_interactions(
        owner,
        event_type,
        roll,
        encounter=encounter,
        source_sheet=owner,
        target=owner,
    ):
        interceptor_type = interceptor_type_for_interaction(interaction_source.interaction)
        if interceptor_type != ResolutionInterceptorType.MODIFY_ROLL:
            continue
        key = resolution_interceptor_key_for(interceptor_type, owner.id, interaction_source.label)
        if key in ignored_keys:
            continue
        return _prompt(
            interceptor_type=interceptor_type,
            trigger=ResolutionInterceptorTrigger.BEFORE_D20_TEST_FINALIZES,
            source_roll=roll,
            pending_roll=roll,
            target=owner,
            owner=owner,
            interaction_source=interaction_source,
            description=f"{owner.name} rolled {roll.label}.",
            ignored=ignored_keys,
            response_rolls=[],
            continuation=ResolutionPromptContinuation.STORE_ROLL,
        )
    return None


def resolution_prompt_for_effect_event(
    source_roll: RollPayload,
    event_roll: RollPayload,
    target: CharacterSheet,
    event: ResolutionEvent,
    ignored: set[str],
    response_rolls: list[RollPayload],
    sheets: list[CharacterSheet],
    action_source: CharacterSheet | None,
    event_source: CharacterSheet | None,
    encounter: EncounterState | None = None,
) -> ResolutionInterceptorPrompt | None:
    if event.eventType == ResolutionEventType.CONDITION_PENDING:
        return _condition_prompt(
            source_roll,
            event_roll,
            target,
            ignored,
            response_rolls,
            event_source,
            encounter,
        )
    if event.eventType == ResolutionEventType.DAMAGE_PENDING:
        return _damage_prompt(
            source_roll,
            event_roll,
            target,
            ignored,
            response_rolls,
            sheets,
            event_source,
            encounter,
        )
    if event.eventType == ResolutionEventType.SAVE_ROLLED and event.rollOutcome == RollOutcome.FAILURE:
        return _failed_save_prompt(
            source_roll,
            event_roll,
            target,
            ignored,
            response_rolls,
            event_source,
            encounter,
        )
    if event.eventType == ResolutionEventType.ATTACK_ROLLED:
        return _attack_prompt(
            source_roll,
            event_roll,
            target,
            ignored,
            response_rolls,
            sheets,
            event_source,
            event.rollOutcome,
            encounter,
        )
    if event.eventType in {ResolutionEventType.TURN_STARTED, ResolutionEventType.TURN_ENDED}:
        return _turn_boundary_prompt(
            source_roll,
            event_roll,
            target,
            event.eventType,
            ignored,
            response_rolls,
            sheets,
            event_source,
            encounter,
        )
    return None


def _turn_boundary_prompt(
    source_roll: RollPayload,
    pending_roll: RollPayload,
    target: CharacterSheet,
    event_type: ResolutionEventType,
    ignored: set[str],
    response_rolls: list[RollPayload],
    sheets: list[CharacterSheet],
    source: CharacterSheet | None,
    encounter: EncounterState | None,
) -> ResolutionInterceptorPrompt | None:
    for owner in sheets:
        for interaction_source in matching_sheet_interactions(
            owner,
            event_type,
            pending_roll,
            encounter=encounter,
            source_sheet=source,
            target=target,
        ):
            interceptor_type = interceptor_type_for_interaction(interaction_source.interaction)
            if interceptor_type is None:
                continue
            key = resolution_interceptor_key_for(interceptor_type, owner.id, interaction_source.label)
            if key in ignored:
                continue
            return _prompt(
                interceptor_type=interceptor_type,
                trigger=ResolutionInterceptorTrigger.BEFORE_TURN_BOUNDARY,
                source_roll=source_roll,
                pending_roll=pending_roll,
                target=target,
                owner=owner,
                interaction_source=interaction_source,
                description=f"{enum_label(event_type)} is resolving for {target.name}.",
                ignored=ignored,
                response_rolls=response_rolls,
            )
    return None


def spell_interrupt_prompt(
    source_roll: RollPayload,
    source: CharacterSheet,
    ignored: set[str],
    sheets: list[CharacterSheet],
    encounter: EncounterState | None,
) -> tuple[ResolutionInterceptorPrompt, SpellEntry] | None:
    for sheet in sheets:
        if sheet.id == source.id or sheet.id in ignored:
            continue
        for interaction_source in matching_sheet_interactions(
            sheet,
            ResolutionEventType.SPELL_DECLARED,
            source_roll,
            encounter=encounter,
            source_sheet=source,
            target=source,
        ):
            spell = interaction_source.spell
            if spell not in sheet.spells or not interaction_usage_allowed(
                encounter, sheet.id, ResourceId.SPELL_SLOT, UsageScope.ONCE_ON_ANY_TURN,
            ):
                continue
            if spell_timing_blocker(encounter, sheet.id, spell.level, False):
                continue
            slots = sorted({(r.spellSlotLevel, r.resource == ResourceId.PACT_MAGIC_SLOTS) for r in sheet.resources
                            if r.spellSlotLevel and r.spellSlotLevel >= spell.level and r.currentUses > 0})
            if not slots:
                continue
            if not any(isinstance(op, CancelPendingAction) and op.saveAbility is not None
                       for op in interaction_source.interaction.operations):
                continue
            options = []
            for prepared in sheet.spells:
                if prepared.id != spell.id or prepared.mechanics != spell.mechanics:
                    continue
                try:
                    dc = spell_save_dc(sheet, prepared)
                except ValueError:
                    continue
                for level, pact in slots:
                    prefix = "pact-" if pact else ""
                    option = InterruptSlot(f"{prefix}{level}-{dc}", level, dc, pact or None)
                    if option not in options:
                        options.append(option)
            if not options:
                continue
            interceptor_type = interceptor_type_for_interaction(interaction_source.interaction)
            if interceptor_type != ResolutionInterceptorType.CANCEL_ACTION:
                continue
            prompt = _prompt(
                interceptor_type=interceptor_type,
                trigger=ResolutionInterceptorTrigger.BEFORE_SPELL_RESOLVES,
                source_roll=source_roll,
                pending_roll=source_roll,
                target=source,
                owner=sheet,
                interaction_source=interaction_source,
                description=(f"{source.name} is casting a spell. Confirm you can see the caster within "
                             f"{spell.targeting.distanceFeet} feet, have a clear path and a free hand."),
                ignored=ignored,
                response_rolls=[],
            )
            prompt.interruptSlots = options
            return prompt, spell
    return None


def _condition_prompt(
    source_roll: RollPayload,
    pending_roll: RollPayload,
    target: CharacterSheet,
    ignored: set[str],
    response_rolls: list[RollPayload],
    source: CharacterSheet | None,
    encounter: EncounterState | None,
) -> ResolutionInterceptorPrompt | None:
    if not added_condition_types(pending_roll.pendingEffect):
        return None
    interaction_source = next(
        (
            candidate
            for candidate in matching_sheet_interactions(
                target,
                ResolutionEventType.CONDITION_PENDING,
                pending_roll,
                encounter=encounter,
                source_sheet=source,
                target=target,
            )
            if candidate.interaction.decision.decisionType == InteractionDecisionType.PROMPT
            and interceptor_type_for_interaction(candidate.interaction) is not None
            and resolution_interceptor_key_for(
                interceptor_type_for_interaction(candidate.interaction),
                target.id,
                candidate.label,
            )
            not in ignored
        ),
        None,
    )
    if interaction_source is None:
        return None
    interceptor_type = interceptor_type_for_interaction(interaction_source.interaction)
    assert interceptor_type is not None
    return _prompt(
        interceptor_type=interceptor_type,
        trigger=ResolutionInterceptorTrigger.BEFORE_CONDITION_APPLIED,
        source_roll=source_roll,
        pending_roll=pending_roll,
        target=target,
        owner=target,
        interaction_source=interaction_source,
        description=f"{source_roll.sourceLabel} is about to apply a condition to {target.name}.",
        ignored=ignored,
        response_rolls=response_rolls,
    )


def _failed_save_prompt(
    source_roll: RollPayload,
    pending_roll: RollPayload,
    target: CharacterSheet,
    ignored: set[str],
    response_rolls: list[RollPayload],
    source: CharacterSheet | None,
    encounter: EncounterState | None,
) -> ResolutionInterceptorPrompt | None:
    if pending_roll.voluntarySaveFailure:
        return None  # No die was rolled for a reroll or replacement.
    saving_throw = _failed_save_ability(pending_roll)
    save_dc = _failed_save_dc(pending_roll)
    if saving_throw is None or save_dc is None:
        return None
    for interaction_source in matching_sheet_interactions(
        target,
        ResolutionEventType.SAVE_ROLLED,
        pending_roll,
        encounter=encounter,
        source_sheet=source,
        target=target,
    ):
        interceptor_type = interceptor_type_for_interaction(interaction_source.interaction)
        if pending_roll.automaticSaveFailure and interceptor_type in (
            ResolutionInterceptorType.REROLL_SAVING_THROW, ResolutionInterceptorType.MODIFY_ROLL,
        ):
            continue
        if interceptor_type is None:
            continue
        key = resolution_interceptor_key_for(interceptor_type, target.id, interaction_source.label)
        if key in ignored:
            continue
        return _prompt(
            interceptor_type=interceptor_type,
            trigger=ResolutionInterceptorTrigger.BEFORE_FAILED_SAVE_FINALIZES,
            source_roll=source_roll,
            pending_roll=pending_roll,
            target=target,
            owner=target,
            interaction_source=interaction_source,
            description=f"{target.name} failed a DC {save_dc} {enum_label(saving_throw)} save.",
            ignored=ignored,
            response_rolls=response_rolls,
            use_label=_failed_save_use_label(interceptor_type),
        )
    return None


def _attack_prompt(
    source_roll: RollPayload,
    pending_roll: RollPayload,
    target: CharacterSheet,
    ignored: set[str],
    response_rolls: list[RollPayload],
    sheets: list[CharacterSheet],
    source: CharacterSheet | None,
    roll_outcome: RollOutcome | None,
    encounter: EncounterState | None,
) -> ResolutionInterceptorPrompt | None:
    if pending_roll.resolution != RollResolutionMode.ATTACK_VS_ARMOR_CLASS:
        return None
    for owner in sheets:
        for interaction_source in matching_sheet_interactions(
            owner,
            ResolutionEventType.ATTACK_ROLLED,
            pending_roll,
            encounter=encounter,
            source_sheet=source,
            target=target,
            roll_outcome=roll_outcome,
        ):
            if (
                source is not None
                and owner.id == source.id
                and not any(
                    isinstance(predicate, SourceIsOwnerPredicate) and predicate.expected
                    for predicate in interaction_source.interaction.predicates
                )
            ):
                continue
            interceptor_type = interceptor_type_for_interaction(interaction_source.interaction)
            if interceptor_type != ResolutionInterceptorType.MODIFY_ROLL:
                continue
            key = resolution_interceptor_key_for(interceptor_type, owner.id, interaction_source.label)
            if key in ignored:
                continue
            return _prompt(
                interceptor_type=interceptor_type,
                trigger=ResolutionInterceptorTrigger.BEFORE_ATTACK_RESOLVES,
                source_roll=source_roll,
                pending_roll=pending_roll,
                target=target,
                owner=owner,
                interaction_source=interaction_source,
                description=f"{source_roll.sourceLabel} is about to resolve against {target.name}.",
                ignored=ignored,
                response_rolls=response_rolls,
            )
    return None


def _damage_prompt(
    source_roll: RollPayload,
    pending_roll: RollPayload,
    target: CharacterSheet,
    ignored: set[str],
    response_rolls: list[RollPayload],
    sheets: list[CharacterSheet],
    source: CharacterSheet | None,
    encounter: EncounterState | None,
) -> ResolutionInterceptorPrompt | None:
    if not roll_can_apply_damage(pending_roll):
        return None
    match = next(
        (
            (owner, interaction_source)
            for owner in sheets
            for interaction_source in matching_sheet_interactions(
                owner,
                ResolutionEventType.DAMAGE_PENDING,
                pending_roll,
                encounter=encounter,
                source_sheet=source,
                target=target,
            )
            if interceptor_type_for_interaction(interaction_source.interaction)
            in {
                ResolutionInterceptorType.MODIFY_PENDING_DAMAGE,
                ResolutionInterceptorType.REROLL_PENDING_DAMAGE,
                ResolutionInterceptorType.APPLY_EFFECT,
            }
            and resolution_interceptor_key_for(
                interceptor_type_for_interaction(interaction_source.interaction),
                owner.id,
                interaction_source.label,
            )
            not in ignored
            and interaction_usage_allowed(
                encounter,
                owner.id,
                interaction_source.interaction.usageResource,
                interaction_source.interaction.usageScope,
            )
            and (
                interaction_source.interaction.activationTiming != ActivationTiming.OWN_TURN
                or encounter is None
                or encounter.currentParticipantId == owner.id
            )
        ),
        None,
    )
    if match is None:
        return None
    owner, interaction_source = match
    stable_amount = next(
        (
            entry.amount
            for entry in (
                pending_roll.effectInputs.amounts
                if pending_roll.effectInputs is not None
                else []
            )
            if entry.effectNodeId == EffectNodeId(())
        ),
        None,
    )
    if stable_amount is not None and stable_amount <= 0:
        return None
    return _prompt(
        interceptor_type=interceptor_type_for_interaction(interaction_source.interaction)
        or ResolutionInterceptorType.MODIFY_PENDING_DAMAGE,
        trigger=ResolutionInterceptorTrigger.BEFORE_DAMAGE_APPLIED,
        source_roll=source_roll,
        pending_roll=pending_roll,
        target=target,
        owner=owner,
        interaction_source=interaction_source,
        description=f"{target.name} is about to take damage.",
        ignored=ignored,
        response_rolls=response_rolls,
    )


def _prompt(
    *,
    interceptor_type: ResolutionInterceptorType,
    trigger: ResolutionInterceptorTrigger,
    source_roll: RollPayload,
    pending_roll: RollPayload,
    target: CharacterSheet,
    owner: CharacterSheet,
    interaction_source: SheetInteractionSource,
    description: str,
    ignored: set[str],
    response_rolls: list[RollPayload],
    use_label: str | None = None,
    continuation: ResolutionPromptContinuation = ResolutionPromptContinuation.RESOLVE_AGAINST_TARGET,
) -> ResolutionInterceptorPrompt:
    return ResolutionInterceptorPrompt(
        id=f"prompt-{time_ns()}",
        interceptorType=interceptor_type,
        trigger=trigger,
        sourceRoll=source_roll,
        pendingRoll=pending_roll,
        targetSheetId=target.id,
        targetTokenId=target.tokenId,
        targetName=target.name,
        ownerSheetId=owner.id,
        ownerTokenId=owner.tokenId,
        ownerName=owner.name,
        ownerPlayerKey=owner.owner,
        label=interaction_source.label,
        description=description,
        useLabel=use_label or f"Use {interaction_source.label}",
        declineLabel="Decline",
        createdAt=time_ns(),
        interaction=interaction_source.interaction,
        ignoredInterceptors=list(ignored),
        responseRolls=response_rolls or None,
        continuation=continuation,
    )


def sheet_interaction_sources(sheet: CharacterSheet) -> list[SheetInteractionSource]:
    sources: list[SheetInteractionSource] = []

    def add_mechanics(label: str, mechanics, spell=None) -> None:
        if mechanics is not None:
            available = {
                resource.resource: resource.currentUses
                for resource in sheet.resources
            }
            sources.extend(
                SheetInteractionSource(label, interaction, spell)
                for interaction in mechanics.interactions
                if _interaction_resources_available(interaction, available)
            )

    add_mechanics("Light Weapon Property", light_weapon_property_mechanics())

    if untrained_worn_armor(sheet) is None:
        seen_spells: set[SpellId] = set()
        for spell in [*sheet.spells, *sheet.spellbook]:
            if spell.id in seen_spells:
                continue
            seen_spells.add(spell.id)
            add_mechanics(enum_label(spell.name), spell.mechanics, spell)
    for feature in sheet.features:
        add_mechanics(feature.name, feature.mechanics)
        for action in feature.rollActions or []:
            add_mechanics(enum_label(action.name), action.mechanics)
    for ability in sheet.abilities:
        add_mechanics(ability.name, ability.mechanics)
        for action in ability.rollActions or []:
            add_mechanics(enum_label(action.name), action.mechanics)
    for resource in sheet.resources:
        if resource.currentUses <= 0:
            continue
        add_mechanics(resource.name, resource.mechanics)
        for action in resource.rollActions or []:
            add_mechanics(enum_label(action.name), action.mechanics)
    for attack in sheet.attacks:
        add_mechanics(attack.name, attack.mechanics)
    for condition, ongoing_effect in condition_ongoing_effects(
        sheet.conditions,
        sheet.suppressedConditions,
    ):
        sources.extend(
            SheetInteractionSource(enum_label(condition), interaction)
            for interaction in ongoing_effect.interactions
        )
    for active in sheet.ongoingEffects:
        sources.extend(
            SheetInteractionSource(active.sourceLabel, interaction)
            for interaction in active.effect.interactions
        )
    return sources


def _interaction_resources_available(
    interaction: Interaction,
    available: dict[ResourceId, int],
) -> bool:
    required = Counter[ResourceId]()
    for cost in interaction.resourceCosts:
        required[cost.resource] += cost.amount
    return all(available.get(resource, 0) >= amount for resource, amount in required.items())


def interaction_blocker(sheet: CharacterSheet, interaction: Interaction) -> ConditionType | None:
    # A passive effect or a cost-free choice is not an action.
    if action_resource(interaction.activation) is None:
        return None
    return activation_blocking_condition(
        sheet.conditions, interaction.activation, explicit_suppressions=sheet.suppressedConditions,
    )


def _can_offer_interaction(
    sheet: CharacterSheet, interaction: Interaction, encounter: EncounterState | None,
) -> bool:
    if interaction.decision.decisionType != InteractionDecisionType.PROMPT:
        return True
    if interaction_blocker(sheet, interaction) is not None:
        return False
    return authorize_activation(
        encounter, sheet.id, interaction.activation, interaction.actionCategory,
        timing=interaction.activationTiming, resolution_response=True,
    ).allowed and interaction_usage_allowed(
        encounter, sheet.id, interaction.usageResource, interaction.usageScope,
    )


def matching_sheet_interactions(
    sheet: CharacterSheet,
    event_type: ResolutionEventType,
    roll: RollPayload,
    *,
    encounter: EncounterState | None = None,
    source_sheet: CharacterSheet | None = None,
    target: CharacterSheet | None = None,
    roll_outcome: RollOutcome | None = None,
) -> list[SheetInteractionSource]:
    return [
        interaction_source
        for interaction_source in sheet_interaction_sources(sheet)
        if interaction_source.interaction.trigger == event_type
        and _can_offer_interaction(sheet, interaction_source.interaction, encounter)
        and _interaction_predicates_match(
            interaction_source.interaction,
            sheet,
            roll,
            source=source_sheet,
            target=target,
            roll_outcome=roll_outcome,
        )
    ]


def automatic_interaction_effects_for_event(
    event_roll: RollPayload,
    event: ResolutionEvent,
    target: CharacterSheet,
    sheets: list[CharacterSheet],
    source: CharacterSheet | None,
    encounter: EncounterState | None = None,
) -> list[BoundEffect]:
    bound_effects: list[BoundEffect] = []
    for owner in sheets:
        context = CharacterEffectExecutionContext(event_roll, target, source, owner=owner)
        source_attack = context.source_attack()
        for interaction_source in matching_sheet_interactions(
            owner,
            event.eventType,
            event_roll,
            encounter=encounter,
            source_sheet=source,
            target=target,
            roll_outcome=event.rollOutcome,
        ):
            interaction = interaction_source.interaction
            if (
                interaction.decision.decisionType != InteractionDecisionType.AUTOMATIC
                or interaction.timing != InteractionTiming.AFTER_EVENT
                or (
                    interaction.activationTiming == ActivationTiming.OWN_TURN
                    and encounter is not None
                    and encounter.currentParticipantId != owner.id
                )
            ):
                continue
            for operation in interaction.operations:
                if not isinstance(operation, ApplyEffectOperation):
                    continue
                recipient = owner if operation.recipient == InteractionEffectRecipient.OWNER else target
                selections = ()
                if operation.bindSourceAttackTo is not None:
                    if source_attack is None:
                        continue
                    selections = (EffectSelectionBinding(
                        operation.bindSourceAttackTo,
                        EquipmentInstanceId(source_attack.id),
                    ),)
                bound_effects.append(BoundEffect(
                    effect=operation.effect,
                    bindings=EffectParticipantBindings(
                        sourceSheetId=owner.id,
                        targetSheetId=recipient.id,
                        ownerSheetId=owner.id,
                        selections=selections,
                    ),
                ))
    return bound_effects


def interceptor_type_for_interaction(
    interaction: Interaction,
) -> ResolutionInterceptorType | None:
    operation_types = (
        (CancelPendingAction, ResolutionInterceptorType.CANCEL_ACTION),
        (RerollSavingThrow, ResolutionInterceptorType.REROLL_SAVING_THROW),
        (ReplaceRollOutcome, ResolutionInterceptorType.REPLACE_ROLL_OUTCOME),
        (ModifyPendingDamage, ResolutionInterceptorType.MODIFY_PENDING_DAMAGE),
        (RerollPendingDamage, ResolutionInterceptorType.REROLL_PENDING_DAMAGE),
        (AddPendingWeaponDamageDice, ResolutionInterceptorType.MODIFY_PENDING_DAMAGE),
        (ModifyRoll, ResolutionInterceptorType.MODIFY_ROLL),
        (PreventCondition, ResolutionInterceptorType.PREVENT_CONDITION),
        (ModifyAction, ResolutionInterceptorType.MODIFY_ACTION),
        (ApplyEffectOperation, ResolutionInterceptorType.APPLY_EFFECT),
        (ScheduleEffectOperation, ResolutionInterceptorType.SCHEDULE_EFFECT),
    )
    return next(
        (
            interceptor_type
            for operation_type, interceptor_type in operation_types
            if any(isinstance(operation, operation_type) for operation in interaction.operations)
        ),
        None,
    )


def resolution_interceptor_key_for(
    interceptor_type: ResolutionInterceptorType,
    owner_sheet_id: str,
    label: str,
) -> str:
    return f"{enum_key(interceptor_type)}:{owner_sheet_id}:{sanitize_identifier(label)}"


def roll_can_apply_damage(roll: RollPayload) -> bool:
    if roll.resolution == RollResolutionMode.APPLY_DAMAGE:
        return True
    return roll.pendingEffect is not None and first_damage_effect(roll.pendingEffect) is not None


def _interaction_predicates_match(
    interaction: Interaction,
    owner: CharacterSheet,
    roll: RollPayload,
    *,
    source: CharacterSheet | None,
    target: CharacterSheet | None,
    roll_outcome: RollOutcome | None,
) -> bool:
    # Honor the defender's sight at the hit, even after attacking ended concealment.
    sight = roll.defenderSeesAttacker if (target and target.id == owner.id and source and source.id == roll.sheetId) else None
    context = CharacterEffectExecutionContext(roll, target or owner, source, owner=owner, attacker_visible=sight)
    context.lastRollOutcome = roll_outcome
    return context.evaluate_predicates(EffectNodeId(()), interaction.predicates)


def _failed_save_use_label(interceptor_type: ResolutionInterceptorType) -> str:
    if interceptor_type == ResolutionInterceptorType.REROLL_SAVING_THROW:
        return "Reroll"
    if interceptor_type == ResolutionInterceptorType.REPLACE_ROLL_OUTCOME:
        return "Succeed Instead"
    return "Use"


def _failed_save_ability(roll: RollPayload) -> AbilityType | None:
    return roll.damageSavingThrow if roll.damageSaveSucceeded is False else None


def _failed_save_dc(roll: RollPayload) -> int | None:
    return roll.damageSaveDc if roll.damageSaveSucceeded is False else None
