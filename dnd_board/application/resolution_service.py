from __future__ import annotations

import random
from collections.abc import Awaitable, Callable, Generator
from dataclasses import dataclass, replace
from time import time_ns
from typing import Any, TypeVar

from dnd_board.application import assistance, defenses
from dnd_board.application.action_service import (
    ActionOperations,
    _declare_spell,
    append_roll_log_entry,
    ability_check_modifier,
    consume_check_help, consume_footwear,
    consume_circumstance,
    damage_save_can_succeed,
    finish_test,
    log_blocked_roll,
    log_roll_note,
    log_roll_payload,
    offer_spell_interrupt,
    resolve_slot_preservation,
    resolve_damage_save_for_roll,
    response_ability_roll,
    skill_modifier,
    finalize_test,
)
from dnd_board.application.character_state_service import (
    CharacterStatePersistence,
    apply_roll_result_flow,
)
from dnd_board.application.resolution_interactions import (
    automatic_interaction_effects_for_event,
    interaction_blocker,
    resolution_prompt_for_effect_event,
)
from dnd_board.application.resource_service import SpellSlotLimitError, spend_sheet_resources
from dnd_board.application.history import public_subject
from dnd_board.application.marks import mark_damage
from dnd_board.application.hit_spells import hit_spell_choices, hit_spell_damage, hit_spell_declaration, hit_spell_prompt, weapon_hit_benefit
from dnd_board.application.save_choice import SaveRequest, choose_failure, offer_save, voluntary_save
from dnd_board.application.inspiration import offer_inspiration, single_die
from dnd_board.application.encounter_service import authorize_action, commit_action_authorization
from dnd_board.application.room_state import CharacterRuntimeSnapshot, InteractionEventKey, PendingCharacterResolution, Player, Room
from dnd_board.character_sheet import (
    Cover, cover_from_origin, with_cover,
    AbilityType,
    AttackAction,
    CharacterSheet,
    ClassType,
    DamageType,
    DamageComponentKind,
    DiceType,
    D20TestType,
    RollDamageComponent,
    RollLogEntry,
    RollLogEntryType,
    RollPayload,
    RollSource,
    RollModifierBreakdown,
    reapply_damage_minimum,
    RollResolution,
    RollResolutionMode,
    SheetSectionType,
    ResolutionInterceptorPrompt,
    ResolutionInterceptorTrigger,
    ResolutionInterceptorType,
    EffectChoicePromptOption,
    ResolutionPromptContinuation,
    RollModifierEffectTarget,
    SpellSaveOutcome,
    attack_roll_with_critical_damage,
    attack_roll_with_target_condition_modifiers,
    ability_modifier,
    build_attack_roll_payload,
    build_saving_throw_roll_payload,
    effect_saving_throw_dc,
    enum_key,
    enum_label,
    resolution_interceptor_prompt_to_dict,
    roll_log_entry_to_dict,
    roll_resolution_to_dict,
    sanitize_identifier,
    spell_casting_ability,
    spell_for_cast,
)
from dnd_board.rules.shared.character_effects import (
    CharacterEffectExecutionContext,
    PendingDamage,
    ResolvedCharacterEffect,
    advance_character_effect_execution,
    first_contested_check_effect,
    increased_damage_effect_node,
    reduced_damage_effect_node,
    attack_scores_critical,
    attack_hits,
    start_character_effect_execution,
)
from dnd_board.rules.shared.effects import (
    DropHeldEffect,
    AbilityCheck,
    AmountCalculation,
    ApplyEffect,
    ApplyEffectOperation,
    AddPendingWeaponDamageDice,
    AttackRoll,
    AttackRollEffect,
    AttackRollType,
    BoundEffect,
    ChoiceEffect,
    CalculatedAmount,
    CancelPendingAction,
    CombinedAmount,
    DiceAmount,
    DifficultyClassType,
    EffectAmountInput,
    EffectNodeId,
    EffectResolutionInputs,
    EffectParticipantBindings,
    EffectRollInput,
    FixedAmount,
    InteractionEffectRecipient,
    ModifyRoll,
    ModifyPendingDamage,
    PendingDamageModificationType,
    PendingDamageRerollSelection,
    ResolutionEventType,
    ResolutionEvent,
    ResolutionEventResponse,
    RollOutcome,
    RollModificationType,
    RerollSavingThrow,
    RerollPendingDamage,
    SavingThrowEffect,
    SequenceEffect,
    ResolutionId,
    apply_interaction_operations,
    dispatch_scheduled_effects,
    recurring_effects_for_event,
)
from dnd_board.rules.shared.resources import InsufficientResourceError, ResourceCost, ResourceId, ResourceUpdate, spell_slot_resource_id
from dnd_board.rules.encounter import (
    record_spell_cast,
    interaction_usage_allowed,
    record_interaction_usage,
)


@dataclass(frozen=True)
class NestedCheck:
    owner: CharacterSheet
    roll: RollPayload
    operations: ActionOperations


ResolutionResult = RollResolution | ResolutionInterceptorPrompt
NestedRoll = tuple[CharacterSheet, RollPayload]
ResolutionFlow = Generator[NestedRoll | NestedCheck | SaveRequest, RollPayload | bool, ResolutionResult]
AppliedInterceptorResult = tuple[RollPayload, list[str], list[RollPayload], RollResolution | None]


@dataclass(frozen=True)
class ResolutionOperations:
    source_sheet: Callable[[Room, RollPayload], CharacterSheet | None]
    all_sheets: Callable[[Room], list[CharacterSheet]]
    state_persistence: CharacterStatePersistence
    action_operations: ActionOperations
    save: Callable[[Room], None]
    broadcast: Callable[[Room, dict[str, Any]], Awaitable[None]]
    broadcast_room: Callable[[Room], Awaitable[None]]
    history_limit: int


class ResolutionServiceError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class StaleResolutionError(ResolutionServiceError):
    """The stale execution and its prompt were deliberately removed."""


async def resolve_turn_boundary_event(
    room: Room,
    participant: CharacterSheet,
    event_type: ResolutionEventType,
    operations: ResolutionOperations,
) -> dict[str, Any]:
    if event_type not in {ResolutionEventType.TURN_STARTED, ResolutionEventType.TURN_ENDED}:
        raise ValueError("Turn boundary resolution requires a turn event")
    created_at = time_ns()
    roll = RollPayload(
        id=f"turn-event-{created_at}",
        sheetId=participant.id,
        tokenId=participant.tokenId,
        roller="dm",
        source=RollSource(
            section=SheetSectionType.FEATURES,
            sourceId=enum_key(event_type),
            actionId=enum_key(event_type),
        ),
        sourceLabel=enum_label(event_type),
        resolution=RollResolutionMode.NONE,
        label=enum_label(event_type),
        iconUrl=None,
        dice=[],
        diceType=DiceType.D20,
        die="",
        modifier=0,
        modifierBreakdown=[],
        total=0,
        createdAt=created_at,
        pendingEffect=SequenceEffect([]),
    )
    return await resolve_pending_roll(
        room,
        roll,
        participant,
        False,
        operations,
        declaration_event_type=event_type,
    )


_Outcome = TypeVar("_Outcome")


async def run_resolution(
    room: Room,
    flow: Generator[NestedRoll | NestedCheck | SaveRequest, RollPayload | bool, _Outcome],
    publish: Callable[[_Outcome], Awaitable[dict[str, Any]]],
) -> dict[str, Any]:
    # A nested roll pauses the interpreter at its precise effect node. Sending the
    # chosen roll back continues that frame without replaying dice or payments.
    async def resume(updated: RollPayload | bool | None = None) -> dict[str, Any]:
        while True:
            try:
                step = next(flow) if updated is None else flow.send(updated)
            except StopIteration as finished:
                return await publish(finished.value)
            if isinstance(step, SaveRequest):
                return offer_save(room, step, resume)
            if isinstance(step, NestedCheck):
                return await finish_test(room, step.owner, step.roll, step.operations, continuation=resume)
            owner, original = step
            prompt = await offer_inspiration(room, owner, original, resume)
            if prompt is not None:
                return prompt
            updated = original

    return await resume()


async def resolve_pending_roll(
    room: Room,
    roll: RollPayload,
    target: CharacterSheet,
    preserve_roll: bool,
    operations: ResolutionOperations,
    declaration_event_type: ResolutionEventType | None = None,
) -> dict[str, Any]:
    if roll.containsAttack and target.id != roll.sheetId and cover_from_origin(target, roll.cover) == Cover.TOTAL:
        raise ResolutionServiceError(409, "Total Cover blocks this attack")
    if roll.casterOnly and target.id != roll.sheetId:
        raise ResolutionServiceError(409, "This effect only protects the caster")
    flow = resolve_roll_or_prompt(
        room,
        roll,
        target,
        operations,
        declaration_event_type=declaration_event_type,
    )
    return await run_resolution(
        room, flow, lambda result: _publish_resolution(room, roll, preserve_roll, result, operations),
    )


async def _publish_result(room, resolution, message, operations):
    await operations.broadcast(room, message)
    # Slot overrides and conjured weapon revisions need fresh sheet projections.
    if any(isinstance(result.effect, DropHeldEffect)
           for update in resolution.sheetUpdates or [] for result in update.appliedEffects or []):
        await operations.action_operations.broadcast_sheets(room)


async def _publish_resolution(
    room: Room,
    roll: RollPayload,
    preserve_roll: bool,
    resolution_or_prompt: ResolutionResult,
    operations: ResolutionOperations,
) -> dict[str, Any]:
    if isinstance(resolution_or_prompt, ResolutionInterceptorPrompt):
        if not preserve_roll:
            room.pending_rolls.pop(roll_queue_key(roll), None)
        room.pending_resolution_prompts[resolution_or_prompt.id] = resolution_or_prompt
        prompt_data = resolution_interceptor_prompt_to_dict(resolution_or_prompt)
        await operations.broadcast(room, {"type": "resolution_prompt_created", "prompt": prompt_data})
        return {"roomId": room.id, "prompt": prompt_data}

    if resolution_or_prompt.concentrationUpdates:
        operations.save(room)
    if not preserve_roll:
        room.pending_rolls.pop(roll_queue_key(roll), None)
    response, message = _record_resolution(
        room,
        roll,
        resolution_or_prompt,
        operations,
        preserve_roll=preserve_roll,
    )
    await _publish_result(room, resolution_or_prompt, message, operations)
    return response


async def _respond_to_interrupt(
    room: Room, prompt: ResolutionInterceptorPrompt, player: Player, caster: CharacterSheet,
    use: bool, choice: str | None, operations: ResolutionOperations,
) -> dict[str, Any]:
    cast = room.pending_cast
    selected = next((slot for slot in prompt.interruptSlots if use and slot.id == choice), None)
    if use and selected is None:
        raise ResolutionServiceError(400, "Choose an available spell slot")
    await _claim_prompt(room, prompt, player, caster, use, operations)
    await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": prompt.id})
    if not use:
        return await cast.resume(False)

    cast.unavailable.add(prompt.ownerSheetId)
    responder = next(s for s in operations.all_sheets(room) if s.id == prompt.ownerSheetId)
    spell = cast.response_spell
    room.encounter = record_spell_cast(room.encounter, responder.id, spell.level, False)
    now = time_ns()
    declaration = RollPayload(
        id=f"reaction-{now}", sheetId=responder.id, tokenId=responder.tokenId, roller=responder.owner,
        source=RollSource(SheetSectionType.SPELLS, enum_key(spell.id), "reaction"),
        sourceLabel=prompt.label, label=prompt.useLabel, resolution=RollResolutionMode.NONE,
        iconUrl=None, dice=[], diceType=DiceType.D20, die=enum_key(DiceType.D20),
        modifier=0, modifierBreakdown=[], total=0, createdAt=now,
    )
    ignored: set[str] = set()

    payment = (ResourceCost(ResourceId.PACT_MAGIC_SLOTS if selected.pact else spell_slot_resource_id(selected.level)),)

    async def declare_response(costs: tuple[ResourceCost, ...]) -> dict[str, Any]:
        nonlocal payment
        payment = costs
        return await resolve_response(False)

    async def resolve_response(interrupted: bool) -> dict[str, Any]:
        if interrupted:
            # This response never takes effect. Continue the preceding declaration.
            return await cast.resume(False)
        if spell.components and await offer_spell_interrupt(
            room, responder, declaration, ignored, cast.unavailable, resolve_response, operations.action_operations,
        ):
            return {"roomId": room.id, "awaitingReaction": True}
        updates = spend_sheet_resources(room, responder, payment, casting_spell=True)
        await _publish_resource_updates(room, responder, player, prompt, updates, operations)
        # A checkpoint retry must be able to answer the same decision again.
        # A generator would already be exhausted after the first answer.
        if caster.askBeforeSave:
            return offer_save(room, SaveRequest(caster, ability, dc, prompt.label), resist)
        return await resist(False)

    ability = next(op.saveAbility for op in prompt.interaction.operations if isinstance(op, CancelPendingAction))
    dc = selected.dc

    async def resist(fail):
        if fail:
            return await finish(voluntary_save(caster, ability, dc, prompt.label))
        # The same caster may already have saved against a later interruption.
        caster.circumstance = room.circumstances.get(caster.id)
        save = build_saving_throw_roll_payload(caster, caster.owner, ability)
        save.testDifficultyClass = dc
        consume_circumstance(room, caster, save)
        return await offer_inspiration(room, caster, save, finish) or await finish(save)

    async def finish(save):
        success = not save.voluntarySaveFailure and not save.automaticSaveFailure and save.total >= dc
        result = "voluntary failure" if save.voluntarySaveFailure else str(save.total)
        summary = f"{caster.name} {enum_label(ability)} save {result} against DC {dc}"
        save.label = f"{prompt.label} · {summary} {'succeeds' if success else 'fails'}"
        await log_roll_payload(room, save, operations.action_operations)
        if success:
            return await cast.resume(False)
        resolution = RollResolution(
            id=f"resolution-{time_ns()}", roll=prompt.sourceRoll, targetSheetId=caster.id,
            targetTokenId=caster.tokenId, targetName=caster.name, targetArmorClass=caster.armorClass,
            targetHp=caster.hp, targetConditions=caster.conditions, createdAt=time_ns(),
            outcome=f"{summary} fails. {prompt.ownerName} counters {prompt.sourceRoll.sourceLabel}",
        )
        response, message = _record_resolution(room, prompt.sourceRoll, resolution, operations)
        await operations.broadcast(room, message)
        resumed = await cast.resume(True)
        return response if resumed.get("interrupted") else resumed

    return await resolve_slot_preservation(room, responder, payment, operations.action_operations, declare_response)


async def respond_to_prompt(
    room: Room,
    prompt: ResolutionInterceptorPrompt,
    player: Player,
    target: CharacterSheet,
    use: bool,
    operations: ResolutionOperations,
    choice: str | None = None,
) -> dict[str, Any]:
    if room.pending_cast is not None:
        if prompt.id != room.pending_cast.prompt_id:
            raise ResolutionServiceError(409, "Finish the spell interruption first")
        return await _respond_to_interrupt(room, prompt, player, target, use, choice, operations)
    if prompt.interceptorType == ResolutionInterceptorType.HIT_DEFENSE:
        return await _respond_to_defense(room, prompt, player, target, choice, operations)
    if prompt.interceptorType == ResolutionInterceptorType.HIT_SPELL:
        return await _respond_to_hit_spell(room, prompt, player, target, choice, operations)
    if prompt.choiceOptions is not None:
        return await _respond_to_effect_choice(room, prompt, target, choice, operations)
    die_index = None
    if (use and prompt.interceptorType == ResolutionInterceptorType.REROLL_SAVING_THROW
            and len(prompt.pendingRoll.dice) == 2):
        if choice not in ("0", "1"):
            raise ResolutionServiceError(400, "Choose one of the two saving throw dice")
        die_index = int(choice)
    if prompt.effectExecutionId is not None:
        resolution_or_prompt = await _respond_to_effect_prompt(
            room,
            prompt,
            player,
            target,
            use,
            operations,
            die_index,
        )
        return await _publish_prompt_result(room, prompt, resolution_or_prompt, operations)

    if prompt.continuation == ResolutionPromptContinuation.STORE_ROLL:
        return await _respond_to_d20_test_prompt(room, prompt, player, target, use, operations)

    await _claim_prompt(room, prompt, player, target, use, operations)
    return await _publish_prompt_result(room, prompt, _resume_prompt(room, prompt, target, use, operations, die_index), operations)


def _resume_prompt(room, prompt, target, use, operations, die_index) -> ResolutionFlow:
    response_rolls = list(prompt.responseRolls or [])
    outcome_prefixes = [_decision_summary(prompt, use)]
    next_roll = prompt.pendingRoll
    ignored = [*prompt.ignoredInterceptors, resolution_interceptor_key(prompt)]
    if use:
        owner = _sheet_by_id(operations.all_sheets(room), prompt.ownerSheetId) or target
        used_roll, used_outcomes, used_response_rolls, canceled_resolution = yield from apply_resolution_interceptor(
            prompt,
            target,
            owner,
            roller=_sheet_by_id(operations.all_sheets(room), prompt.pendingRoll.sheetId),
            die_index=die_index,
        )
        outcome_prefixes.extend(used_outcomes)
        response_rolls.extend(used_response_rolls)
        if canceled_resolution is not None:
            resolution = attach_resolution_context(canceled_resolution, outcome_prefixes, response_rolls)
            return resolution
        next_roll = used_roll

    return (yield from resolve_roll_or_prompt(
        room,
        next_roll,
        target,
        operations,
        ignored,
        response_rolls,
        outcome_prefixes,
    ))


async def _respond_to_effect_choice(
    room: Room,
    prompt: ResolutionInterceptorPrompt,
    target: CharacterSheet,
    choice: str | None,
    operations: ResolutionOperations,
) -> dict[str, Any]:
    if room.pending_resolution_prompts.get(prompt.id) is not prompt:
        raise ResolutionServiceError(409, "Effect choice has already been answered")
    pending = room.pending_effect_executions.get(prompt.effectExecutionId)
    if pending is None:
        raise ResolutionServiceError(409, "Effect execution is no longer active")
    if pending_execution_conflicts(pending, operations.all_sheets(room)):
        room.pending_effect_executions.pop(prompt.effectExecutionId, None)
        room.pending_resolution_prompts.pop(prompt.id, None)
        await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": prompt.id})
        raise StaleResolutionError(409, "Effect execution canceled because participant state changed. Roll again.")
    event = pending.active.execution.waitingFor
    effect = event.pendingEffect if event is not None else None
    if event is None or event.eventType != ResolutionEventType.CHOICE_PENDING or not isinstance(effect, ChoiceEffect):
        raise ResolutionServiceError(409, "Effect is no longer waiting for a choice")
    if not effect.minimum <= 1 <= effect.maximum:
        raise ResolutionServiceError(400, "This effect cannot be answered with a single choice")
    selected = next((option.option for option in effect.choices if enum_key(option.option) == choice), None)
    if selected is None:
        raise ResolutionServiceError(400, "Choose an available effect option")
    room.pending_resolution_prompts.pop(prompt.id)
    pending.outcomePrefixes.append(f"{prompt.ownerName} chooses {enum_label(selected)}")
    result = continue_effect_resolution(
        room,
        pending,
        target,
        operations,
        ResolutionEventResponse(selectedChoices=(selected,)),
    )
    return await _publish_prompt_result(room, prompt, result, operations)


async def _respond_to_d20_test_prompt(
    room: Room,
    prompt: ResolutionInterceptorPrompt,
    player: Player,
    owner: CharacterSheet,
    use: bool,
    operations: ResolutionOperations,
) -> dict[str, Any]:
    await _claim_prompt(room, prompt, player, owner, use, operations)
    continuation = room.nested_checks.pop(prompt.id, None)

    async def publish(roll: RollPayload):
        ignored = {*prompt.ignoredInterceptors, resolution_interceptor_key(prompt)}
        await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": prompt.id})
        return await finalize_test(room, owner, roll, operations.action_operations,
                                   continuation=continuation, ignored=ignored)

    if not use:
        return await publish(prompt.pendingRoll)

    async def applied(result: AppliedInterceptorResult):
        roll, _, _, canceled = result
        if canceled is not None:
            raise ResolutionServiceError(409, "A D20 Test interaction cannot cancel the roll")
        return await publish(roll)

    return await run_resolution(room, apply_resolution_interceptor(prompt, owner, owner), applied)


def _offer_runtime_damage(
    pending: PendingCharacterResolution, owner: CharacterSheet, damage: PendingDamage,
) -> Generator[NestedRoll, RollPayload, None]:
    # A damage event can be revisited by several interceptors. Consume only the
    # newly rolled dice once, leaving prepared amounts and prior choices intact.
    context = pending.active.context
    runtime_dice = context.runtimeDamageDice.pop(damage.nodeId, None)
    if not runtime_dice:
        return
    components = [
        RollDamageComponent(damage.effect.damageType, [value], DiceType(sides), f"d{sides}", 0, [], value)
        for sides, value in runtime_dice
    ]
    first = components[0]
    created = time_ns()
    roll = RollPayload(
        id=f"damage-{created}", sheetId=owner.id, tokenId=owner.tokenId,
        roller=owner.owner, source=pending.roll.source, sourceLabel=pending.roll.sourceLabel,
        label=f"{pending.roll.label} damage", iconUrl=None, resolution=RollResolutionMode.NONE,
        dice=first.dice, diceType=first.diceType, die=first.die, modifier=0, modifierBreakdown=[],
        total=sum(part.total for part in components), createdAt=created, damageComponents=components,
    )
    updated = yield owner, roll
    if not updated.dieReplacements:
        return
    change = updated.dieReplacements[-1]
    from dnd_board.character_sheet import spell_damage_trait
    trait = spell_damage_trait(owner, damage.effect.damageType) if context.source_spell() else None
    minimum = trait.minimumDieResult if trait else 1
    difference = max(minimum, change.replacement) - max(minimum, change.original)
    damage.currentAmount += difference
    damage.rolledAmount += difference
    context.amountInputs[damage.nodeId] = damage.currentAmount
    pending.roll = replace(
        pending.roll,
        resourcesSpent=[*(pending.roll.resourcesSpent or []), *(updated.resourcesSpent or [])],
        dieReplacements=[*(pending.roll.dieReplacements or []), change],
    )
    context.roll = pending.roll
    pending.outcomePrefixes.append(f"{owner.name} rerolls damage die {change.original} to {change.replacement}")


def continue_effect_resolution(
    room: Room,
    pending: PendingCharacterResolution,
    target: CharacterSheet,
    operations: ResolutionOperations,
    response: ResolutionEventResponse | None = None,
) -> ResolutionFlow:
    while True:
        advanced = advance_character_effect_execution(pending.active, response)
        response = None
        if isinstance(advanced, ResolvedCharacterEffect):
            room.pending_effect_executions.pop(pending.active.execution.resolutionId.value, None)
            scheduled_state_changed = bool(pending.touchedScheduledTargets)
            for sheet_id in pending.touchedScheduledTargets:
                remaining = pending.scheduledEffectStates.get(sheet_id, [])
                if remaining:
                    room.scheduled_effects[sheet_id] = remaining
                else:
                    room.scheduled_effects.pop(sheet_id, None)
            for response_roll in pending.responseRolls:
                room.pending_rolls[roll_queue_key(response_roll)] = response_roll
            # An attack can have damage on either branch (e.g. Ice Knife).
            # Keep the original dice intact and report only visited damage nodes.
            if pending.roll.attackHit is not None and pending.roll.damageComponents:
                visited = pending.active.context.pendingDamages
                pending.roll = replace(pending.roll, resolvedDamageIndices=[
                    i for i, component in enumerate(pending.roll.damageComponents)
                    if any(node in visited for node in component.effectNodeIds)
                    or (not component.effectNodeIds and pending.roll.attackHit)
                ])
            primary_target = pending.active.context.sheets[pending.targetSheetId]
            primary_target.circumstance = room.circumstances.get(primary_target.id)
            resolution = yield from apply_roll_result_flow(
                room,
                pending.roll,
                primary_target,
                operations.source_sheet(room, pending.roll),
                advanced,
                operations.all_sheets(room),
                operations.state_persistence,
            )
            if scheduled_state_changed:
                operations.save(room)
            return attach_resolution_context(resolution, pending.outcomePrefixes, pending.responseRolls)

        if advanced.eventType == ResolutionEventType.CHOICE_PENDING:
            effect = advanced.pendingEffect
            if not isinstance(effect, ChoiceEffect):
                raise ResolutionServiceError(500, "Choice event does not contain choices")
            owner_id = advanced.bindings.ownerSheetId if advanced.bindings is not None else pending.roll.sheetId
            owner = pending.active.context.sheets.get(owner_id)
            if owner is None:
                raise ResolutionServiceError(409, "Effect choice owner is unavailable")
            current_target = pending.active.context.current_target()
            prompt = ResolutionInterceptorPrompt(
                id=f"effect-choice-{time_ns()}",
                interceptorType=ResolutionInterceptorType.EFFECT_CHOICE,
                trigger=ResolutionInterceptorTrigger.BEFORE_EFFECT_CHOICE,
                sourceRoll=pending.roll,
                pendingRoll=pending.roll,
                targetSheetId=current_target.id,
                targetTokenId=current_target.tokenId,
                targetName=current_target.name,
                ownerSheetId=owner.id,
                ownerTokenId=owner.tokenId,
                ownerName=owner.name,
                ownerPlayerKey=owner.owner,
                label=effect.label or "Choose Effect",
                description="",
                useLabel="",
                declineLabel="",
                createdAt=time_ns(),
                interaction=None,
                effectExecutionId=pending.active.execution.resolutionId.value,
                choiceOptions=[EffectChoicePromptOption(enum_key(option.option), enum_label(option.option)) for option in effect.choices],
            )
            room.pending_effect_executions[pending.active.execution.resolutionId.value] = pending
            return prompt

        current_target = pending.active.context.current_target()
        current_source = pending.active.context.source or current_target
        # Effects use copies of the combatants. A previous node can already
        # have spent the ruling on a different projection of the same sheet.
        current_target.circumstance = room.circumstances.get(current_target.id)
        current_source.circumstance = room.circumstances.get(current_source.id)
        pending_damage = (
            pending.active.context.pendingDamages.get(advanced.effectNodeId)
            if advanced.effectNodeId is not None
            else None
        )
        if advanced.eventType == ResolutionEventType.DAMAGE_APPLIED and pending_damage is not None:
            from dnd_board.application.knockout import choose_at_damage
            yield from choose_at_damage(room, pending, pending_damage)
            current_target = pending.active.context.current_target()
        if advanced.eventType == ResolutionEventType.DAMAGE_PENDING and pending_damage is not None:
            yield from _offer_runtime_damage(pending, current_source, pending_damage)
        event_amount = (
            pending_damage.currentAmount
            if pending_damage is not None
            else pending.active.context.amountInputs.get(advanced.effectNodeId)
            if advanced.effectNodeId is not None
            else None
        )
        event_effect = (
            ApplyEffect(replace(pending_damage.effect, amount=FixedAmount(pending_damage.currentAmount), scaling=[]))
            if advanced.eventType == ResolutionEventType.DAMAGE_PENDING and pending_damage is not None
            else advanced.pendingEffect
        )
        if event_effect is not advanced.pendingEffect:
            advanced = replace(advanced, pendingEffect=event_effect)
            pending.active.execution.waitingFor = advanced
        if (
            advanced.eventType == ResolutionEventType.ATTACK_ROLLED
            and advanced.rollOutcome is None
            and advanced.effectNodeId is not None
            and isinstance(advanced.pendingEffect, AttackRollEffect)
        ):
            attack_roll = runtime_attack_roll_for_effect(
                pending.roll,
                current_source,
                current_target,
                advanced.effectNodeId,
                advanced.pendingEffect.attack, room=room,
                target_sight=(pending.roll.targetSight
                              if current_source.id == pending.roll.sheetId and current_target.id == pending.targetSheetId
                              else None),
                defender_sees_attacker=(pending.roll.defenderSeesAttacker
                                        if current_source.id == pending.roll.sheetId and current_target.id == pending.targetSheetId
                                        else None),
                within_five_feet=(pending.roll.withinFiveFeet and current_source.id == pending.roll.sheetId
                                  and current_target.id == pending.targetSheetId),
            )
            consume_circumstance(room, current_source, attack_roll)
            attack_roll = yield current_source, attack_roll
            from dnd_board.application.hiding import reveal_attack
            reveal_attack(room, current_source, attack_roll)
            if attack_roll.resourcesSpent:
                pending.roll = replace(
                    pending.roll, resourcesSpent=[*(pending.roll.resourcesSpent or []), *attack_roll.resourcesSpent],
                )
                pending.active.context.roll = pending.roll
            roll_outcome = RollOutcome.HIT if attack_hits(attack_roll, current_target.armorClass) else RollOutcome.MISS
            pending.active.context.attackRollPayloads[advanced.effectNodeId] = attack_roll
            pending.active.context.attackRollOutcomes[advanced.effectNodeId] = roll_outcome
            pending.responseRolls.append(attack_roll)
            advanced = replace(advanced, rollOutcome=roll_outcome)
            pending.active.execution.waitingFor = advanced
        if (
            advanced.eventType == ResolutionEventType.SAVE_ROLLED
            and advanced.rollOutcome is None
            and advanced.effectNodeId is not None
            and isinstance(advanced.pendingEffect, SavingThrowEffect)
        ):
            saving_throw = advanced.pendingEffect.savingThrow
            save_dc = (
                pending.roll.damageSaveDc
                if saving_throw.difficultyClass.calculation == DifficultyClassType.SOURCE_SPELL_SAVE_DC
                and pending.roll.damageSaveDc is not None
                else effect_saving_throw_dc(current_source, saving_throw)
            )
            configured = replace(
                pending.roll,
                damageSavingThrow=saving_throw.ability,
                damageSaveDc=save_dc,
                damageSaveOutcome=pending.roll.damageSaveOutcome or SpellSaveOutcome.PARTIAL,
                damageSaveSucceeded=None,
            )
            hide_source = not public_subject(room, configured.tokenId)
            can_save = damage_save_can_succeed(configured, current_target)
            voluntary = can_save and (yield from choose_failure(
                current_target, saving_throw.ability, save_dc, "Incoming effect" if hide_source else configured.label,
            ))
            save_outcome, save_roll, resolved_roll = resolve_damage_save_for_roll(
                configured, current_target, voluntary_failure=voluntary, hide_source=hide_source,
            )
            consume_circumstance(room, current_target, save_roll)
            if save_roll is not None:
                save_roll = replace(save_roll, d20TestType=D20TestType.SAVING_THROW,
                                    testDifficultyClass=save_dc, automaticSaveFailure=not can_save)
            if save_roll is not None and can_save and not voluntary:
                save_roll = yield current_target, save_roll
                if save_roll.dieReplacements:
                    succeeded = save_roll.total >= save_dc
                    # A successful NEGATES save strips damage components. Rebuild
                    # from the original amounts if a reroll reverses that result.
                    resolved_roll = replace(
                        configured,
                        damageSaveSucceeded=succeeded,
                        resourcesSpent=[*(configured.resourcesSpent or []), *(save_roll.resourcesSpent or [])],
                    )
                    if succeeded and configured.damageSaveOutcome == SpellSaveOutcome.NEGATES:
                        resolved_roll = replace(resolved_roll, total=0, damageComponents=None)
                    change = save_roll.dieReplacements[-1]
                    save_outcome = (
                        f"{current_target.name} {'passes' if succeeded else 'fails'} DC {save_dc} "
                        f"{enum_label(saving_throw.ability)} save after rerolling {change.original} to {change.replacement}"
                    )
            roll_outcome = RollOutcome.SUCCESS if resolved_roll.damageSaveSucceeded else RollOutcome.FAILURE
            inputs = resolved_roll.effectInputs or EffectResolutionInputs()
            pending.roll = replace(
                resolved_roll,
                effectInputs=replace(
                    inputs,
                    rolls=[*inputs.rolls, EffectRollInput(advanced.effectNodeId, roll_outcome)],
                ),
            )
            pending.active.context.roll = pending.roll
            pending.active.context.savingThrowOutcomes[advanced.effectNodeId] = roll_outcome
            if save_outcome:
                pending.outcomePrefixes.append(save_outcome)
            if save_roll is not None:
                pending.active.context.savingThrowRollPayloads[advanced.effectNodeId] = save_roll
                pending.responseRolls.append(save_roll)
            advanced = replace(advanced, rollOutcome=roll_outcome)
            pending.active.execution.waitingFor = advanced
        event_key = InteractionEventKey(advanced.eventType, advanced.effectNodeId)
        if pending.interactionEvent != event_key:
            pending.interactionEvent = event_key
            pending.defenseAnswered = False
            pending.hitSpellAnswered = False
            pending.weaponBenefitAnswered = False
            pending.ignoredInterceptors.clear()
        node_roll = pending.roll
        if advanced.effectNodeId is not None:
            if advanced.eventType == ResolutionEventType.ATTACK_ROLLED:
                node_roll = pending.active.context.attackRollPayloads.get(advanced.effectNodeId, pending.roll)
            elif advanced.eventType == ResolutionEventType.SAVE_ROLLED:
                node_roll = pending.active.context.savingThrowRollPayloads.get(advanced.effectNodeId, pending.roll)
                node_roll = replace(
                    node_roll,
                    source=pending.roll.source,
                    sourceLabel=pending.roll.sourceLabel,
                )
        event_damage_components = node_roll.damageComponents
        if advanced.eventType == ResolutionEventType.DAMAGE_PENDING and advanced.effectNodeId is not None:
            matching_components = [
                replace(component, effectNodeIds=[EffectNodeId(())])
                for component in (node_roll.damageComponents or [])
                if advanced.effectNodeId in component.effectNodeIds
            ]
            event_damage_components = matching_components or None
        event_roll = replace(
            node_roll,
            sheetId=current_source.id,
            tokenId=current_source.tokenId,
            pendingEffect=event_effect,
            damageComponents=event_damage_components,
            effectInputs=(
                EffectResolutionInputs(amounts=[EffectAmountInput(EffectNodeId(()), event_amount)])
                if event_amount is not None
                else pending.roll.effectInputs
            ),
        )
        if advanced.eventType == ResolutionEventType.SAVE_ROLLED and isinstance(advanced.pendingEffect, SavingThrowEffect):
            event_roll = replace(
                event_roll,
                damageSavingThrow=advanced.pendingEffect.savingThrow.ability,
                damageSaveDc=(
                    pending.roll.damageSaveDc
                    if pending.roll.damageSaveDc is not None
                    else effect_saving_throw_dc(current_source, advanced.pendingEffect.savingThrow)
                ),
                damageSaveSucceeded=advanced.rollOutcome == RollOutcome.SUCCESS,
            )
        prompt = None if node_roll.automaticMiss and advanced.eventType == ResolutionEventType.ATTACK_ROLLED else resolution_prompt_for_effect_event(
            pending.roll,
            event_roll,
            current_target,
            advanced,
            set(pending.ignoredInterceptors),
            pending.responseRolls,
            operations.all_sheets(room),
            operations.source_sheet(room, pending.roll),
            current_source,
            room.encounter,
        )
        if (prompt is None and advanced.eventType == ResolutionEventType.ATTACK_ROLLED
                and advanced.rollOutcome == RollOutcome.HIT and not pending.defenseAnswered):
            prompt = defenses.offer(current_target, node_roll, pending.roll, room.encounter)
        if (prompt is None and advanced.eventType == ResolutionEventType.ATTACK_ROLLED
                and advanced.rollOutcome == RollOutcome.HIT and not (pending.hitSpellAnswered and pending.weaponBenefitAnswered)):
            # Earlier choices on this hit may have spent the last eligible slot.
            payer = _sheet_by_id(operations.all_sheets(room), current_source.id) or current_source
            prompt = hit_spell_prompt(payer, current_target, node_roll, pending.roll,
                                      room.encounter, pending.active.execution.resolutionId.value,
                                      offer_benefit=not pending.weaponBenefitAnswered, offer_spell=not pending.hitSpellAnswered)
        if prompt is not None:
            execution_id = pending.active.execution.resolutionId.value
            room.pending_effect_executions[execution_id] = pending
            return replace(prompt, effectExecutionId=execution_id)

        if advanced.eventType == ResolutionEventType.ATTACK_ROLLED and advanced.effectNodeId is not None:
            if advanced.rollOutcome == RollOutcome.HIT:
                extra = mark_damage(room, current_source, current_target)
                if extra is not None:
                    pending.active.execution.stack[-1].hitAdditions.append(extra)
                    pending.outcomePrefixes.append("Hunter’s Mark")
            yield from finalize_attack_roll_event(pending, advanced.effectNodeId, current_source)
        response = default_effect_event_response(advanced)
        if pending.pendingBoundEffects:
            response = replace(response, boundEffects=list(pending.pendingBoundEffects))
            pending.pendingBoundEffects.clear()
        if event_key not in pending.dispatchedEvents:
            pending.dispatchedEvents.add(event_key)
            response = replace(
                response,
                boundEffects=[
                    *response.boundEffects,
                    *automatic_interaction_effects_for_event(
                        event_roll,
                        advanced,
                        current_target,
                        operations.all_sheets(room),
                        current_source,
                        room.encounter,
                    ),
                    *bound_effect_dispatches_for_event(room, pending, advanced, operations),
                ],
            )


def resolve_roll_or_prompt(
    room: Room,
    roll: RollPayload,
    target: CharacterSheet,
    operations: ResolutionOperations,
    ignored_interceptors: list[str] | None = None,
    response_rolls: list[RollPayload] | None = None,
    outcome_prefixes: list[str] | None = None,
    declaration_event_type: ResolutionEventType | None = None,
    defense_checked: bool = False,
) -> ResolutionFlow:
    ignored = set(ignored_interceptors or [])
    prefixes = list(outcome_prefixes or [])
    target = with_cover(target, roll.cover)
    pre_response_rolls = list(response_rolls or [])

    source = operations.source_sheet(room, roll)
    if roll.blockedByDefense:
        if defenses.blocked(target, roll):
            return RollResolution(
                id=f"resolution-{time_ns()}", roll=roll, targetSheetId=target.id,
                targetTokenId=target.tokenId, targetName=target.name, targetArmorClass=target.armorClass,
                targetHp=target.hp, targetConditions=target.conditions, createdAt=time_ns(),
                outcome=f"{enum_label(roll.blockedByDefense)} · No damage",
            )
        if not defense_checked and not (room.selection and target.id in room.selection.defenseChecked):
            if prompt := defenses.offer(target, roll, roll, room.encounter):
                return prompt
    if roll.automaticMiss:
        # Resolve the miss branch and attack-triggered effects (including Light)
        # without drawing modifier dice or consuming a pending Help benefit.
        working_roll = roll
    else:
        roll = assistance.apply_attack(room, roll, source, target)
        working_roll = attack_roll_with_target_condition_modifiers(roll, target, source)
    if source and working_roll.inspirationAtTarget:
        working_roll = yield source, replace(working_roll, inspirationAtTarget=False)
    elif source and working_roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS:
        added_die = len(working_roll.dice) > len(roll.dice)
        modifiers = working_roll.modifierBreakdown[len(roll.modifierBreakdown):]
        if added_die or modifiers:
            # The target may introduce a new d20 pair or new rolled modifiers.
            # Previously rolled damage and modifiers have already had a choice.
            offered = replace(
                working_roll, damageComponents=None, modifierBreakdown=modifiers,
                dice=working_roll.dice if added_die else [],
            )
            chosen = yield source, offered
            if chosen is not offered:
                working_roll = replace(
                    chosen, damageComponents=working_roll.damageComponents,
                    dice=chosen.dice if added_die else working_roll.dice,
                    modifierBreakdown=[*roll.modifierBreakdown, *chosen.modifierBreakdown],
                )
    working_roll, contest_outcome, contest_rolls = yield from resolve_contested_check_for_roll(
        room, working_roll, target, source, operations.action_operations,
    )
    if contest_outcome is not None:
        prefixes.append(contest_outcome)
        pre_response_rolls.extend(contest_rolls)

    if working_roll.pendingEffect is not None:
        active = PendingCharacterResolution(
            active=start_character_effect_execution(
                working_roll,
                target,
                source,
                declaration_event_type,
            ),
            roll=working_roll,
            targetSheetId=target.id,
            responseRolls=pre_response_rolls,
            outcomePrefixes=prefixes,
            ignoredInterceptors=list(ignored),
            participantSnapshots={
                sheet.id: character_runtime_snapshot(sheet)
                for sheet in (target, source)
                if sheet is not None
            },
        )
        return (yield from continue_effect_resolution(room, active, target, operations))

    for response_roll in pre_response_rolls:
        room.pending_rolls[roll_queue_key(response_roll)] = response_roll
    if (working_roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS
            and attack_hits(working_roll, target.armorClass)):
        if prompt := defenses.offer(target, working_roll, roll, room.encounter):
            return replace(prompt, responseRolls=pre_response_rolls)
    resolution = yield from apply_roll_result_flow(
        room,
        working_roll,
        target,
        source,
        None,
        operations.all_sheets(room),
        operations.state_persistence,
        # The target already contributed its modifiers before the Inspiration offer.
        target_modifiers_applied=True,
    )
    return attach_resolution_context(resolution, prefixes, pre_response_rolls)


def resolve_contested_check_for_roll(
    room: Room,
    roll: RollPayload,
    target: CharacterSheet,
    source: CharacterSheet | None,
    operations: ActionOperations,
) -> Generator[NestedCheck, RollPayload, tuple[RollPayload, str | None, list[RollPayload]]]:
    found = first_contested_check_effect(roll.pendingEffect)
    if found is None:
        return roll, None, []
    node_id, effect = found
    existing_inputs = roll.effectInputs or EffectResolutionInputs()
    if any(entry.effectNodeId == node_id for entry in existing_inputs.rolls) or source is None:
        return roll, None, []

    source_label, source_modifier = _ability_check_spec(source, effect.contest.sourceCheck)
    target_options = [
        (*_ability_check_spec(target, check), check)
        for check in effect.contest.targetChecks
    ]
    target_label, target_modifier, target_check = max(target_options, key=lambda option: option[1])
    source_help = consume_check_help(room, source, effect.contest.sourceCheck.skill)
    source_shoes = consume_footwear(room, source, effect.contest.sourceCheck.ability, effect.contest.sourceCheck.skill)
    source_response = response_ability_roll(
        sheet=source,
        advantage=source_help or source_shoes,
        ability=effect.contest.sourceCheck.ability,
        action_id="contest",
        label=source_label + (" · Help" if source_help else "") + (" · Modified footwear" if source_shoes else ""),
        source_label=roll.label,
        modifier=source_modifier + max(0, roll.total),
        saving_throw_conditions=False,
        modifier_target=RollModifierEffectTarget.ABILITY_CHECK,
    )
    source_response.usedFootwear = source_shoes
    source_response.d20TestType = D20TestType.ABILITY_CHECK
    source_response.checkSkill = effect.contest.sourceCheck.skill
    source_response = yield NestedCheck(source, source_response, operations)
    target_help = consume_check_help(room, target, target_check.skill)
    target_shoes = consume_footwear(room, target, target_check.ability, target_check.skill)
    target_response = response_ability_roll(
        sheet=target,
        advantage=target_help or target_shoes,
        ability=target_check.ability,
        action_id="contest",
        label=target_label + (" · Help" if target_help else "") + (" · Modified footwear" if target_shoes else ""),
        source_label=roll.label,
        modifier=target_modifier,
        saving_throw_conditions=False,
        modifier_target=RollModifierEffectTarget.ABILITY_CHECK,
    )
    target_response.usedFootwear = target_shoes
    target_response.d20TestType = D20TestType.ABILITY_CHECK
    target_response.checkSkill = target_check.skill
    target_response = yield NestedCheck(target, target_response, operations)
    if source_response.resourcesSpent or target_response.resourcesSpent:
        roll = replace(roll, resourcesSpent=[
            *(roll.resourcesSpent or []), *(source_response.resourcesSpent or []), *(target_response.resourcesSpent or []),
        ])
    source_won = source_response.total > target_response.total
    outcome = RollOutcome.SUCCESS if source_won else RollOutcome.FAILURE
    verb = "wins" if source_won else "fails"
    description = (
        f"{source.name} {verb} {source_label} {source_response.total} vs "
        f"{target.name} {target_label} {target_response.total}"
    )
    return (
        replace(
            roll,
            effectInputs=replace(
                existing_inputs,
                rolls=[*existing_inputs.rolls, EffectRollInput(node_id, outcome)],
            ),
        ),
        description,
        [source_response, target_response],
    )


def _ability_check_spec(sheet: CharacterSheet, check: AbilityCheck) -> tuple[str, int]:
    if check.skill is not None:
        return (
            f"{enum_label(check.ability)} ({enum_label(check.skill)})",
            skill_modifier(sheet, enum_key(check.skill), check.ability),
        )
    return f"{enum_label(check.ability)} Check", ability_check_modifier(sheet, check.ability)


def character_runtime_snapshot(sheet: CharacterSheet) -> CharacterRuntimeSnapshot:
    return CharacterRuntimeSnapshot(
        underwater=sheet.underwater,
        hitPoints=sheet.hp,
        conditions=tuple(sheet.conditions),
        suppressedConditions=tuple(sheet.suppressedConditions),
        damageResistances=tuple(sheet.damageResistances),
        damageVulnerabilities=tuple(sheet.damageVulnerabilities),
        damageImmunities=tuple(sheet.damageImmunities),
        ongoingEffects=tuple(sheet.ongoingEffects),
    )


def runtime_attack_roll_for_effect(
    parent_roll: RollPayload,
    source: CharacterSheet,
    target: CharacterSheet,
    node_id: EffectNodeId,
    attack: AttackRoll,
    *, room: Room | None = None, within_five_feet: bool = False, defender_sees_attacker: bool | None = None,
    target_sight: str | None = None,
) -> RollPayload:
    ability = attack.ability
    if ability is None and attack.attackType == AttackRollType.SPELL:
        source_spell = spell_for_cast(source, parent_roll.source.sourceId)
        if source_spell is not None:
            ability = spell_casting_ability(source, source_spell)
    ability = ability or AbilityType.STRENGTH
    action = AttackAction(
        id=f"effect-attack-{'-'.join(str(part) for part in node_id.path)}",
        name="Triggered Attack",
        ability=ability,
        damageDiceCount=0,
        damageDiceType=DiceType.D4,
        damageType=parent_roll.damageType or DamageType.FORCE,
    )
    attack_roll = build_attack_roll_payload(source, parent_roll.roller, action)
    attack_roll = replace(
        attack_roll,
        source=parent_roll.source,
        sourceLabel=parent_roll.sourceLabel,
        attackRange=attack.attackRange or attack_roll.attackRange,
        nearbyEnemy=parent_roll.nearbyEnemy and source.id == parent_roll.sheetId,
        label="Spell Attack" if attack.attackType == AttackRollType.SPELL else "Attack Roll",
        withinFiveFeet=within_five_feet, defenderSeesAttacker=defender_sees_attacker, targetSight=target_sight,
        criticalMinimum=20 if attack.attackType == AttackRollType.SPELL else attack_roll.criticalMinimum,
    )
    if room is not None:
        attack_roll = assistance.apply_attack(room, attack_roll, source, target)
    return attack_roll_with_target_condition_modifiers(attack_roll, target, source)


def _offer_critical_damage(
    owner: CharacterSheet, before: RollPayload, critical: RollPayload,
) -> Generator[NestedRoll, RollPayload, RollPayload]:
    # Critical damage appends one die per original damage die to each component.
    # Only these new dice are eligible. Preserve the original modifiers and node
    # bindings so the replacement feeds both displayed and applied damage.
    originals = before.damageComponents or []
    extras = [
        replace(part, dice=part.dice[len(base.dice):],
                modifierBreakdown=[
                    entry if i >= len(base.modifierBreakdown) else replace(entry, dice=None)
                    for i, entry in enumerate(part.modifierBreakdown)
                ])
        for base, part in zip(originals, critical.damageComponents or [], strict=True)
    ]
    if not any(part.dice or any(mod.dice for mod in part.modifierBreakdown) for part in extras):
        return critical
    choice = replace(
        critical, resolution=RollResolutionMode.NONE, label=f"{critical.label} critical damage",
        dice=extras[0].dice, diceType=extras[0].diceType, modifierBreakdown=[], damageComponents=extras,
    )
    selected = yield owner, choice
    if selected is choice:
        return critical
    return replace(
        critical,
        damageComponents=[
            replace(part, dice=[*base.dice, *extra.dice], total=extra.total, modifier=extra.modifier,
                    modifierBreakdown=[
                        replace(mod, dice=base.modifierBreakdown[i].dice) if i < len(base.modifierBreakdown) else mod
                        for i, mod in enumerate(extra.modifierBreakdown)
                    ])
            for base, part, extra in zip(originals, critical.damageComponents, selected.damageComponents, strict=True)
        ],
        effectInputs=selected.effectInputs,
        dieReplacements=selected.dieReplacements,
        resourcesSpent=selected.resourcesSpent,
    )


def finalize_attack_roll_event(
    pending: PendingCharacterResolution, node_id: EffectNodeId, owner: CharacterSheet,
) -> Generator[NestedRoll, RollPayload, None]:
    attack_roll = pending.active.context.attackRollPayloads.get(node_id)
    if attack_roll is None:
        return
    hit = pending.active.context.attackRollOutcomes.get(node_id) == RollOutcome.HIT
    finalized = attack_roll_with_critical_damage(attack_roll, hit=hit)
    if attack_scores_critical(finalized, hit=hit):
        if finalized is not attack_roll:
            finalized = yield from _offer_critical_damage(owner, attack_roll, finalized)
        finalized = replace(finalized, criticalHit=True)
        pending.active.context.criticalAttackNodes.add(node_id)
        pending.active.context.criticalDamagePreparedNodes.update(
            effect_node_id
            for component in finalized.damageComponents or []
            for effect_node_id in component.effectNodeIds or []
        )
    else:
        finalized = replace(finalized, criticalHit=False)
        pending.active.context.criticalAttackNodes.discard(node_id)
    finalized = replace(finalized, attackHit=hit)
    pending.active.context.attackRollPayloads[node_id] = finalized
    # Nested attacks are reported separately from the roll that triggered them.
    pending.responseRolls = [finalized if r.id == finalized.id else r for r in pending.responseRolls]
    if finalized.id == pending.roll.id:
        pending.roll = finalized
        pending.active.context.roll = finalized
        if finalized.effectInputs is not None:
            pending.active.context.amountInputs.update(
                {entry.effectNodeId: entry.amount for entry in finalized.effectInputs.amounts}
            )


def bound_effect_dispatches_for_event(
    room: Room,
    pending: PendingCharacterResolution,
    event: ResolutionEvent,
    operations: ResolutionOperations,
) -> list[BoundEffect]:
    if event.eventType not in {
        ResolutionEventType.DAMAGE_APPLIED,
        ResolutionEventType.CONDITION_APPLIED,
        ResolutionEventType.EFFECT_COMMITTED,
        ResolutionEventType.TURN_STARTED,
        ResolutionEventType.TURN_ENDED,
        ResolutionEventType.REST_COMPLETED,
    } or event.bindings is None:
        return []

    target_id = event.bindings.targetSheetId
    persisted_state = pending.scheduledEffectStates.setdefault(
        target_id,
        list(room.scheduled_effects.get(target_id, [])),
    )
    excluded_sources = {event.dispatchSource} if event.dispatchSource is not None else set()
    persisted = dispatch_scheduled_effects(persisted_state, event.eventType, excluded_sources)
    pending.scheduledEffectStates[target_id] = persisted.remaining
    pending.touchedScheduledTargets.add(target_id)

    local_scheduled = [
        active for active in pending.active.context.scheduledEffects
        if active.targetSheetId == target_id
    ]
    local = dispatch_scheduled_effects(local_scheduled, event.eventType, excluded_sources)
    local_ids = {active.id for active in local_scheduled}
    pending.active.context.scheduledEffects = [
        active for active in pending.active.context.scheduledEffects
        if active.id not in local_ids
    ] + local.remaining

    target_state = pending.active.context.participants.get(target_id)
    recurring = recurring_effects_for_event(
        target_state.ongoingEffects if target_state is not None else [],
        event.eventType,
    )
    dispatches = [*persisted.dispatched, *local.dispatched, *recurring]
    sheets = {sheet.id: sheet for sheet in operations.all_sheets(room)}
    bound: list[BoundEffect] = []
    for dispatch in dispatches:
        if dispatch.source == event.dispatchSource:
            continue
        source = sheets.get(dispatch.sourceSheetId)
        target = sheets.get(dispatch.targetSheetId)
        if source is None or target is None:
            continue
        pending.active.context.register_participant(source)
        pending.active.context.register_participant(target)
        pending.participantSnapshots.setdefault(source.id, character_runtime_snapshot(source))
        pending.participantSnapshots.setdefault(target.id, character_runtime_snapshot(target))
        bound.append(BoundEffect(
            effect=dispatch.effect,
            bindings=EffectParticipantBindings(
                sourceSheetId=source.id,
                targetSheetId=target.id,
                ownerSheetId=source.id,
            ),
            dispatchSource=dispatch.source,
        ))
    return bound


def default_effect_event_response(event: ResolutionEvent) -> ResolutionEventResponse:
    if event.eventType in {
        ResolutionEventType.ATTACK_ROLLED,
        ResolutionEventType.SAVE_ROLLED,
        ResolutionEventType.CHECK_ROLLED,
    }:
        return ResolutionEventResponse(rollOutcome=event.rollOutcome)
    if event.eventType in {
        ResolutionEventType.DAMAGE_APPLIED,
        ResolutionEventType.CONDITION_APPLIED,
        ResolutionEventType.EFFECT_COMMITTED,
        ResolutionEventType.REST_COMPLETED,
    }:
        return ResolutionEventResponse()
    return ResolutionEventResponse(pendingEffect=event.pendingEffect)


async def offer_volley_defense(room, sheets, operations):
    """Ask once per assigned creature before resolving the first simultaneous dart."""
    selection = room.selection
    for actor, roll in selection.projectiles:
        if not roll.blockedByDefense or actor in selection.defenseChecked:
            continue
        target = sheets.get(actor)
        if target is None:
            raise ResolutionServiceError(409, "A selected participant is no longer available")
        selection.defenseChecked.add(actor)
        if not defenses.blocked(target, roll) and (prompt := defenses.offer(target, roll, roll, room.encounter)):
            await _publish_resolution(room, roll, True, prompt, operations)
            return True
    return False


async def _respond_to_defense(
    room: Room, prompt: ResolutionInterceptorPrompt, player: Player, target: CharacterSheet,
    choice: str | None, operations: ResolutionOperations,
) -> dict[str, Any]:
    pending = room.pending_effect_executions.get(prompt.effectExecutionId)
    if prompt.effectExecutionId is not None and (
        pending is None or pending_execution_conflicts(pending, operations.all_sheets(room))
    ):
        room.pending_effect_executions.pop(prompt.effectExecutionId, None)
        room.pending_resolution_prompts.pop(prompt.id)
        await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": prompt.id})
        raise ResolutionServiceError(409, "Participants changed. Roll again.")
    selected = next(((spell, slot) for option, spell, slot in hit_spell_choices(target, room.encounter, defense=True)
                     if option.id == choice), None)
    if choice != "skip" and (selected is None or not any(o.id == choice for o in prompt.choiceOptions)):
        raise ResolutionServiceError(409, "Choose an available casting payment")
    room.pending_resolution_prompts.pop(prompt.id)
    await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": prompt.id})

    async def finish(interrupted: bool):
        owner = _sheet_by_id(operations.all_sheets(room), target.id)
        if selected and not interrupted:
            defenses.set_defense(room, player, owner, selected[0].mechanics.hitDefense)
            owner = _sheet_by_id(operations.all_sheets(room), target.id)
            await operations.action_operations.broadcast_room(room)
            await operations.action_operations.broadcast_sheets(room)
        roll = prompt.pendingRoll
        if prompt.effectExecutionId is not None:
            # Reacquire the execution in case a failed interruption checkpoint restored a copy.
            pending = room.pending_effect_executions[prompt.effectExecutionId]
            if pending.targetSheetId == owner.id:
                owner = with_cover(owner, pending.roll.cover)
            pending.defenseAnswered = True
            context = pending.active.context
            if selected:
                # Casting can end Invisibility. Carry those removals into the working
                # state without replacing changes from earlier nodes of this attack.
                state = context.participants[owner.id]
                before = pending.participantSnapshots[owner.id]
                for field in ("conditions", "suppressedConditions", "ongoingEffects"):
                    removed = [v for v in getattr(before, field) if v not in getattr(owner, field)]
                    if removed:
                        setattr(state, field, [v for v in getattr(state, field) if v not in removed])
                pending.participantSnapshots[owner.id] = character_runtime_snapshot(owner)
                context.sheets[owner.id] = owner
            event = pending.active.execution.waitingFor
            outcome = RollOutcome.HIT if attack_hits(roll, owner.armorClass) else RollOutcome.MISS
            pending.active.execution.waitingFor = replace(event, rollOutcome=outcome)
            pending.active.context.attackRollOutcomes[event.effectNodeId] = outcome
            if selected and not interrupted:
                pending.outcomePrefixes.append(f"{owner.name} casts {prompt.label} · AC {owner.armorClass}")
            flow = continue_effect_resolution(room, pending, owner, operations)
        elif roll.blockedByDefense:
            if room.selection and owner.id in room.selection.defenseChecked:
                # The checkpoint loop resumes the bound volley after the final decision.
                return {"roomId": room.id}
            flow = resolve_roll_or_prompt(room, roll, owner, operations, defense_checked=True)
        else:
            flow = apply_roll_result_flow(
                room, roll, with_cover(owner, roll.cover), operations.source_sheet(room, roll), None, operations.all_sheets(room),
                operations.state_persistence, target_modifiers_applied=True,
            )
        return await _publish_prompt_result(room, prompt, flow, operations)

    if not selected:
        return await finish(False)
    spell, slot = selected
    return await _declare_spell(
        room, target, player, spell, hit_spell_declaration(target, spell, "defense"), slot,
        operations.action_operations, room.encounter.turnId, after_cast=finish,
    )


async def _respond_to_hit_spell(
    room: Room, prompt: ResolutionInterceptorPrompt, player: Player, target: CharacterSheet,
    choice: str | None, operations: ResolutionOperations,
) -> dict[str, Any]:
    pending = room.pending_effect_executions.get(prompt.effectExecutionId)
    if room.pending_resolution_prompts.get(prompt.id) is not prompt:
        raise ResolutionServiceError(409, "The hit is no longer pending")
    sheets = operations.all_sheets(room)
    owner = _sheet_by_id(sheets, prompt.ownerSheetId)
    if pending is None or not owner or pending_execution_conflicts(pending, sheets):
        room.pending_effect_executions.pop(prompt.effectExecutionId, None)
        room.pending_resolution_prompts.pop(prompt.id)
        await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": prompt.id})
        raise ResolutionServiceError(409, "The hit was canceled because participants changed. Roll again.")
    if prompt.weaponBenefit:
        from dnd_board.rules.shared.effects import ApplyEffect, ConditionChangeEffect, ConditionOperation
        benefit = weapon_hit_benefit(owner, target, prompt.pendingRoll, room.encounter)
        if not benefit or not any(o.id == choice for o in prompt.choiceOptions):
            raise ResolutionServiceError(409, "Choose an available weapon benefit")
        feature, rule, pool, can_apply = benefit
        if choice == "spell-first":
            next_prompt = hit_spell_prompt(owner, target, prompt.pendingRoll, prompt.sourceRoll, room.encounter,
                                           prompt.effectExecutionId, offer_benefit=False)
            if not next_prompt or pending.hitSpellAnswered:
                raise ResolutionServiceError(409, "Hit spell no longer available")
            room.pending_resolution_prompts.pop(prompt.id)
            await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": prompt.id})
            return await _publish_prompt_result(room, prompt, next_prompt, operations)
        if choice == "condition" and not can_apply:
            raise ResolutionServiceError(409, "Target cannot receive this condition")
        if choice != "skip":
            spend_sheet_resources(room, owner, (rule.cost,))
            if room.encounter:
                room.encounter = record_interaction_usage(room.encounter, owner.id, rule.usage, rule.scope)
            additions = pending.active.execution.stack[-1].hitAdditions
            additions.append(ApplyEffect(rule.damage))
            if choice == "condition":
                additions.append(ApplyEffect(ConditionChangeEffect(rule.optionalCondition, ConditionOperation.ADD)))
            pending.outcomePrefixes.append(f"{owner.name} uses {feature.name} ({pool.name})")
        pending.weaponBenefitAnswered = True
        room.pending_resolution_prompts.pop(prompt.id)
        await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": prompt.id})
        return await _publish_prompt_result(
            room, prompt, continue_effect_resolution(room, pending, target, operations), operations,
        )

    selected = next(((spell, slot) for option, spell, slot in hit_spell_choices(owner, room.encounter)
                     if option.id == choice), None)
    if choice != "skip" and (selected is None or not any(o.id == choice for o in prompt.choiceOptions)):
        raise ResolutionServiceError(409, "Choose an available casting payment")

    pending.hitSpellAnswered = True
    room.pending_resolution_prompts.pop(prompt.id)
    await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": prompt.id})

    async def finish(interrupted: bool):
        # A failed checkpoint may have restored a fresh copy of this execution.
        pending = room.pending_effect_executions[prompt.effectExecutionId]
        if selected is not None and not interrupted:
            spell, slot = selected
            pending.active.execution.stack[-1].hitAdditions.append(hit_spell_damage(owner, target, spell, slot))
            pending.outcomePrefixes.append(f"{owner.name} casts {prompt.label} ({'level ' + str(slot) if slot else 'free'})")
        return await _publish_prompt_result(
            room, prompt, continue_effect_resolution(room, pending, target, operations), operations,
        )

    if selected is None:
        return await finish(False)
    spell, slot = selected
    return await _declare_spell(
        room, owner, player, spell, hit_spell_declaration(owner, spell), slot, operations.action_operations,
        room.encounter.turnId if room.encounter else None, after_cast=finish,
    )


async def _respond_to_effect_prompt(
    room: Room,
    prompt: ResolutionInterceptorPrompt,
    player: Player,
    target: CharacterSheet,
    use: bool,
    operations: ResolutionOperations,
    die_index: int | None,
) -> ResolutionResult | ResolutionFlow:
    execution_id = prompt.effectExecutionId
    assert execution_id is not None
    pending = room.pending_effect_executions.get(execution_id)
    if pending is None:
        raise ResolutionServiceError(409, "Effect execution is no longer active")
    conflicting_participants = pending_execution_conflicts(pending, operations.all_sheets(room))
    if conflicting_participants:
        room.pending_effect_executions.pop(execution_id, None)
        room.pending_resolution_prompts.pop(prompt.id, None)
        await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": prompt.id})
        names = ", ".join(conflicting_participants)
        raise StaleResolutionError(
            409,
            f"Effect execution canceled because participant state changed: {names}. Roll again.",
        )
    effect_event = pending.active.execution.waitingFor
    if effect_event is None:
        raise ResolutionServiceError(409, "Effect execution is not waiting for a response")

    await _claim_prompt(room, prompt, player, target, use, operations)
    pending.ignoredInterceptors.append(resolution_interceptor_key(prompt))
    pending.outcomePrefixes.append(_decision_summary(prompt, use))
    if not use:
        return continue_effect_resolution(room, pending, target, operations)

    return _resume_effect_prompt(room, pending, prompt, target, effect_event, operations, die_index)


def _resume_effect_prompt(
    room: Room, pending: PendingCharacterResolution, prompt: ResolutionInterceptorPrompt,
    target: CharacterSheet, effect_event: ResolutionEvent, operations: ResolutionOperations, die_index: int | None,
) -> ResolutionFlow:
    execution_id = prompt.effectExecutionId
    live_pending_damage = (
        pending.active.context.pendingDamages.get(effect_event.effectNodeId)
        if effect_event.eventType == ResolutionEventType.DAMAGE_PENDING
        and effect_event.effectNodeId is not None
        else None
    )
    owner = _sheet_by_id(operations.all_sheets(room), prompt.ownerSheetId) or target
    rerolls_pending_damage = any(
        isinstance(operation, RerollPendingDamage)
        for operation in prompt.interaction.operations
    )
    adds_weapon_damage_dice = any(
        isinstance(operation, AddPendingWeaponDamageDice)
        for operation in prompt.interaction.operations
    )
    used_roll, used_outcomes, used_response_rolls, canceled_resolution = yield from apply_resolution_interceptor(
        prompt,
        target,
        owner,
        roller=_sheet_by_id(operations.all_sheets(room), prompt.pendingRoll.sheetId),
        die_index=die_index,
        modify_damage_roll=live_pending_damage is None or rerolls_pending_damage or adds_weapon_damage_dice,
        append_applied_effects=False,
    )
    # Carry any newly paid reaction reroll through to the original attack log.
    if used_roll.id == pending.roll.id and used_roll.dieReplacements:
        pending.roll = replace(pending.roll, dieReplacements=used_roll.dieReplacements,
                               resourcesSpent=used_roll.resourcesSpent)
        pending.active.context.roll = pending.roll
    pending.outcomePrefixes.extend(used_outcomes)
    replaced_response_roll_ids = {roll.id for roll in used_response_rolls}
    if replaced_response_roll_ids:
        pending.responseRolls = [
            roll for roll in pending.responseRolls
            if roll.id not in replaced_response_roll_ids
        ]
    pending.responseRolls.extend(used_response_rolls)
    if canceled_resolution is not None:
        room.pending_effect_executions.pop(execution_id, None)
        return attach_resolution_context(canceled_resolution, pending.outcomePrefixes, pending.responseRolls)

    applied_effects = [
        operation
        for operation in prompt.interaction.operations
        if isinstance(operation, ApplyEffectOperation)
    ]
    if applied_effects:
        recipients = {
            owner.id: owner,
            target.id: target,
        }
        for recipient in recipients.values():
            pending.active.context.register_participant(recipient)
            pending.participantSnapshots.setdefault(recipient.id, character_runtime_snapshot(recipient))
        pending.pendingBoundEffects.extend(
            BoundEffect(
                effect=operation.effect,
                bindings=EffectParticipantBindings(
                    sourceSheetId=owner.id,
                    targetSheetId=(
                        owner.id
                        if operation.recipient == InteractionEffectRecipient.OWNER
                        else target.id
                    ),
                    ownerSheetId=owner.id,
                ),
            )
            for operation in applied_effects
        )

    pending_damage_modifications = [
        operation
        for operation in prompt.interaction.operations
        if isinstance(operation, ModifyPendingDamage)
    ]
    if (
        effect_event.eventType == ResolutionEventType.DAMAGE_PENDING
        and effect_event.effectNodeId is not None
        and pending_damage_modifications
    ):
        yield from apply_pending_damage_modifications(
            pending.roll, prompt.label,
            pending.active.context,
            effect_event.effectNodeId,
            pending_damage_modifications,
            owner,
        )
        current_damage = pending.active.context.pendingDamages.get(effect_event.effectNodeId)
        if current_damage is not None:
            used_roll = replace(
                used_roll,
                pendingEffect=ApplyEffect(current_damage.effect),
                effectInputs=EffectResolutionInputs(
                    amounts=[EffectAmountInput(EffectNodeId(()), current_damage.currentAmount)]
                ),
            )

    updated_amounts = {
        entry.effectNodeId: entry.amount
        for entry in (used_roll.effectInputs.amounts if used_roll.effectInputs is not None else [])
    }
    if effect_event.effectNodeId is not None and EffectNodeId(()) in updated_amounts:
        root_amount = updated_amounts.pop(EffectNodeId(()))
        updated_amounts.setdefault(effect_event.effectNodeId, root_amount)
    if effect_event.effectNodeId is not None:
        pending.active.context.update_pending_damage(
            effect_event.effectNodeId,
            used_roll.pendingEffect,
            updated_amounts.get(effect_event.effectNodeId),
        )
        if (rerolls_pending_damage or adds_weapon_damage_dice) and used_roll.damageComponents:
            modified_component = used_roll.damageComponents[0]
            pending.roll = replace(
                pending.roll,
                damageComponents=[
                    replace(
                        component,
                        dice=modified_component.dice,
                        die=modified_component.die,
                        total=modified_component.total,
                        modifierBreakdown=modified_component.modifierBreakdown,
                    )
                    if effect_event.effectNodeId in component.effectNodeIds
                    else component
                    for component in (pending.roll.damageComponents or [])
                ],
            )
            pending.active.context.roll = pending.roll
    pending.active.context.amountInputs.update(updated_amounts)
    if effect_event.effectNodeId is not None:
        pending_damage = pending.active.context.pendingDamages.get(effect_event.effectNodeId)
        if pending_damage is not None:
            pending.active.context.amountInputs[effect_event.effectNodeId] = pending_damage.currentAmount

    if effect_event.eventType == ResolutionEventType.SAVE_ROLLED:
        succeeded = used_roll.damageSaveSucceeded is True
        roll_outcome = RollOutcome.SUCCESS if succeeded else RollOutcome.FAILURE
        pending.roll = replace(pending.roll, damageSaveSucceeded=succeeded)
        pending.active.context.roll = pending.roll
        if effect_event.effectNodeId is not None:
            pending.active.context.savingThrowOutcomes[effect_event.effectNodeId] = roll_outcome
            pending.active.context.savingThrowRollPayloads[effect_event.effectNodeId] = used_roll
        pending.active.execution.waitingFor = replace(effect_event, rollOutcome=roll_outcome)
    elif effect_event.eventType == ResolutionEventType.ATTACK_ROLLED:
        hit = attack_hits(used_roll, target.armorClass)
        roll_outcome = RollOutcome.HIT if hit else RollOutcome.MISS
        if effect_event.effectNodeId is not None:
            pending.active.context.attackRollOutcomes[effect_event.effectNodeId] = roll_outcome
            pending.active.context.attackRollPayloads[effect_event.effectNodeId] = used_roll
        if used_roll.id == pending.roll.id:
            pending.roll = replace(
                pending.roll,
                dice=used_roll.dice,
                die=used_roll.die,
                modifier=used_roll.modifier,
                modifierBreakdown=used_roll.modifierBreakdown,
                total=used_roll.total,
                d20Advantage=used_roll.d20Advantage, d20Disadvantage=used_roll.d20Disadvantage,
                advantageConditions=used_roll.advantageConditions,
                disadvantageConditions=used_roll.disadvantageConditions,
                criticalHit=False,
            )
            pending.active.context.roll = pending.roll
        pending.active.execution.waitingFor = replace(effect_event, rollOutcome=roll_outcome)
    else:
        pending.active.execution.waitingFor = replace(effect_event, pendingEffect=used_roll.pendingEffect)
    return (yield from continue_effect_resolution(room, pending, target, operations))


async def _claim_prompt(
    room: Room,
    prompt: ResolutionInterceptorPrompt,
    player: Player,
    target: CharacterSheet,
    use: bool,
    operations: ResolutionOperations,
) -> None:
    if room.pending_resolution_prompts.get(prompt.id) is not prompt:
        raise ResolutionServiceError(409, "Resolution prompt has already been answered")

    owner = next((sheet for sheet in operations.all_sheets(room) if sheet.id == prompt.ownerSheetId), None)
    if use and (owner is None or interaction_blocker(owner, prompt.interaction) is not None):
        raise ResolutionServiceError(409, "This character can no longer use this response")
    owner = owner or target
    updates: list[ResourceUpdate] = []
    authorization = authorize_action(
        room,
        owner.id,
        prompt.interaction.activation if use else None,
        prompt.interaction.actionCategory,
        room.encounter.turnId if room.encounter is not None else None,
        timing=prompt.interaction.activationTiming,
        resolution_response=True,
        sheet=owner,
        participant_sheets=operations.all_sheets(room),
    )
    if use and not authorization.allowed:
        reason = authorization.reason or "Reaction is unavailable"
        await log_blocked_roll(
            room,
            owner,
            player,
            prompt.label,
            prompt.useLabel,
            reason,
            operations.action_operations,
        )
        raise ResolutionServiceError(409, reason)
    if use and not interaction_usage_allowed(
        room.encounter,
        owner.id,
        prompt.interaction.usageResource,
        prompt.interaction.usageScope,
    ):
        raise ResolutionServiceError(409, "This interaction has already been used for its current timing scope")
    costs = prompt.interaction.resourceCosts
    if use and costs:
        resource_payload = replace(
            prompt.pendingRoll,
            sourceLabel=prompt.label,
            label=prompt.useLabel,
            resourcesSpent=None,
        )
        try:
            updates = spend_sheet_resources(room, owner, costs)
        except (InsufficientResourceError, SpellSlotLimitError) as error:
            await log_blocked_roll(
                room,
                owner,
                player,
                resource_payload.sourceLabel,
                resource_payload.label,
                str(error),
                operations.action_operations,
            )
            raise ResolutionServiceError(409, str(error)) from error
        except ValueError as error:
            raise ResolutionServiceError(400, str(error)) from error

    if use:
        commit_action_authorization(room, owner.id, authorization)
        if (
            room.encounter is not None
            and prompt.interaction.usageResource is not None
            and prompt.interaction.usageScope is not None
        ):
            room.encounter = record_interaction_usage(
                room.encounter,
                owner.id,
                prompt.interaction.usageResource,
                prompt.interaction.usageScope,
            )
        if authorization.resource is not None and room.encounter is not None:
            participant = next(
                entry for entry in room.encounter.participantStates
                if entry.participantId == owner.id
            )
            state = next(entry for entry in participant.resources if entry.resource == authorization.resource)
            updates.append(ResourceUpdate(state.resource, state.resource.value, state.current, state.maximum))

    # Claim and commit payment before yielding to broadcasts. Failed payment leaves
    # the prompt available for another valid response.
    if room.pending_resolution_prompts.get(prompt.id) is not prompt:
        raise ResolutionServiceError(409, "Resolution prompt has already been answered")
    room.pending_resolution_prompts.pop(prompt.id)
    await _publish_resource_updates(room, owner, player, prompt, updates, operations)


async def _publish_resource_updates(
    room: Room, owner: CharacterSheet, player: Player, prompt: ResolutionInterceptorPrompt,
    updates: list[ResourceUpdate], operations: ResolutionOperations,
) -> None:
    if not updates:
        return
    operations.save(room)
    await operations.broadcast_room(room)
    summary = ", ".join(f"{update.label} {update.current}/{update.maximum}" for update in updates)
    await log_roll_note(
        room,
        owner,
        player,
        prompt.label,
        f"Resources spent: {summary}",
        DiceType.D20,
        [],
        operations.action_operations,
    )


async def _publish_prompt_result(
    room: Room,
    answered_prompt: ResolutionInterceptorPrompt,
    resolution_or_prompt: ResolutionResult | ResolutionFlow,
    operations: ResolutionOperations,
) -> dict[str, Any]:
    if isinstance(resolution_or_prompt, Generator):
        return await run_resolution(
            room, resolution_or_prompt, lambda result: _publish_prompt_result(room, answered_prompt, result, operations),
        )
    if isinstance(resolution_or_prompt, ResolutionInterceptorPrompt):
        room.pending_resolution_prompts[resolution_or_prompt.id] = resolution_or_prompt
        prompt_data = resolution_interceptor_prompt_to_dict(resolution_or_prompt)
        if answered_prompt.interceptorType not in (ResolutionInterceptorType.HIT_SPELL, ResolutionInterceptorType.HIT_DEFENSE):
            await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": answered_prompt.id})
        await operations.broadcast(room, {"type": "resolution_prompt_created", "prompt": prompt_data})
        return {"roomId": room.id, "prompt": prompt_data}

    if resolution_or_prompt.concentrationUpdates:
        operations.save(room)
    response, message = _record_resolution(
        room,
        answered_prompt.sourceRoll,
        resolution_or_prompt,
        operations,
    )
    if answered_prompt.interceptorType not in (ResolutionInterceptorType.HIT_SPELL, ResolutionInterceptorType.HIT_DEFENSE):
        await operations.broadcast(room, {"type": "resolution_prompt_resolved", "promptId": answered_prompt.id})
    await _publish_result(room, resolution_or_prompt, message, operations)
    return response


def _record_resolution(
    room: Room,
    source_roll: RollPayload,
    resolution: RollResolution,
    operations: ResolutionOperations,
    *,
    preserve_roll: bool | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    resolution_data = roll_resolution_to_dict(resolution)
    log_entry = RollLogEntry(
        id=f"log-{resolution.id}",
        entryType=RollLogEntryType.ROLL_RESOLVED,
        createdAt=resolution.createdAt,
        roll=source_roll,
        resolution=resolution,
    )
    append_roll_log_entry(room, log_entry, operations.history_limit)
    operations.save(room)
    message: dict[str, Any] = {
        "type": "roll_resolved",
        "rollId": source_roll.id,
        "tokenId": source_roll.tokenId,
        "resolution": resolution_data,
        "logEntry": roll_log_entry_to_dict(log_entry),
    }
    response: dict[str, Any] = {
        "roomId": room.id,
        "resolution": resolution_data,
        "logEntry": roll_log_entry_to_dict(log_entry),
    }
    if preserve_roll is not None:
        message["preserveRoll"] = preserve_roll
        response["preserveRoll"] = preserve_roll
    return response, message


def roll_queue_key(roll: RollPayload) -> tuple[str, str, str, str]:
    return roll.queue_key()


def _decision_summary(prompt: ResolutionInterceptorPrompt, use: bool) -> str:
    return f"{prompt.ownerName} {'uses' if use else 'declines'} {prompt.label}"


def pending_execution_conflicts(
    pending: PendingCharacterResolution,
    sheets: list[CharacterSheet],
) -> list[str]:
    sheets_by_id = {sheet.id: sheet for sheet in sheets}
    conflicts: list[str] = []
    for sheet_id, snapshot in pending.participantSnapshots.items():
        sheet = sheets_by_id.get(sheet_id)
        if sheet is None or character_runtime_snapshot(sheet) != snapshot:
            conflicts.append(sheet.name if sheet is not None else sheet_id)
    return conflicts


def resolution_interceptor_key(prompt: ResolutionInterceptorPrompt) -> str:
    return (
        f"{enum_key(prompt.interceptorType)}:{prompt.ownerSheetId}:"
        f"{sanitize_identifier(prompt.label)}"
    )


def attach_resolution_context(
    resolution: RollResolution,
    outcome_prefixes: list[str],
    response_rolls: list[RollPayload],
) -> RollResolution:
    if outcome_prefixes:
        resolution.outcome = f"{'; '.join(outcome_prefixes)}; {resolution.outcome}"
    if response_rolls:
        resolution.responseRolls = _dedupe_response_rolls(
            [*response_rolls, *(resolution.responseRolls or [])]
        )
    return resolution


def apply_resolution_interceptor(
    prompt: ResolutionInterceptorPrompt,
    target: CharacterSheet,
    owner: CharacterSheet,
    roller: CharacterSheet | None = None,
    modify_damage_roll: bool = True,
    append_applied_effects: bool = True,
    die_index: int | None = None,
) -> Generator[NestedRoll, RollPayload, AppliedInterceptorResult]:
    roll_outcome = RollOutcome.FAILURE if _failed_save_ability(prompt.pendingRoll) is not None else None
    operation_result = apply_interaction_operations(
        ResolutionEvent(
            resolutionId=ResolutionId(time_ns()),
            eventType=prompt.interaction.trigger,
            pendingEffect=prompt.pendingRoll.pendingEffect,
            rollOutcome=roll_outcome,
        ),
        prompt.interaction.operations,
    )
    modified_roll = yield from _roll_after_interaction_operations(
        prompt.pendingRoll,
        operation_result,
        owner,
        prompt.label,
        roller=roller or owner,
        modify_damage=modify_damage_roll,
        append_applied_effects=append_applied_effects,
    )
    if operation_result.rollModifications and _failed_save_ability(prompt.pendingRoll) is not None:
        save_dc = _failed_save_dc(prompt.pendingRoll)
        if save_dc is not None:
            modified_roll = _save_outcome_roll(modified_roll, modified_roll.total >= save_dc)
    if operation_result.cancelled:
        resolution = RollResolution(
            id=f"resolution-{time_ns()}",
            roll=prompt.sourceRoll,
            targetSheetId=target.id,
            targetTokenId=target.tokenId,
            targetName=target.name,
            targetArmorClass=target.armorClass,
            targetHp=target.hp,
            targetConditions=target.conditions,
            outcome=(
                f"{prompt.ownerName} counters {prompt.sourceRoll.sourceLabel}; "
                f"it has no effect on {target.name}"
            ),
            createdAt=time_ns(),
        )
        return modified_roll, [], [], resolution
    if operation_result.rollOutcome == RollOutcome.SUCCESS and roll_outcome == RollOutcome.FAILURE:
        return _save_outcome_roll(modified_roll, True), [f"{prompt.ownerName} turns the failed save into a success"], [], None
    if operation_result.rollModifications and _failed_save_ability(prompt.pendingRoll) is not None:
        succeeded = modified_roll.damageSaveSucceeded is True
        return (
            modified_roll,
            [f"{prompt.ownerName} uses {prompt.label} and {'passes' if succeeded else 'fails'} with {modified_roll.total}"],
            [modified_roll],
            None,
        )
    if operation_result.savingThrowRerolls:
        saving_throw = _failed_save_ability(prompt.pendingRoll) or AbilityType.STRENGTH
        save_dc = _failed_save_dc(prompt.pendingRoll)
        reroll_bonus = _interaction_reroll_bonus(target, operation_result.savingThrowRerolls[0])
        # Only the chosen d20 is new. Keep the other face and original modifier
        # dice, and only offer Inspiration on the new physical die.
        original = prompt.pendingRoll
        index = die_index if die_index is not None else 0
        fresh = single_die(target, prompt.label, 20, random.randint(1, 20))
        fresh = yield target, fresh
        dice = list(original.dice)
        dice[index] = fresh.dice[0]
        kept = min(dice) if original.die == "2d20kl1" else max(dice)
        bonus = original.modifier + reroll_bonus
        reroll = replace(
            fresh, dice=dice, die=original.die, total=kept + bonus, modifier=bonus,
            modifierBreakdown=[*original.modifierBreakdown, RollModifierBreakdown(prompt.label, reroll_bonus)],
            source=replace(fresh.source, sourceId=enum_key(saving_throw), actionId=enum_key(prompt.interceptorType)),
            d20TestType=D20TestType.SAVING_THROW, testDifficultyClass=save_dc, automaticSaveFailure=False,
            d20Advantage=original.d20Advantage, d20Disadvantage=original.d20Disadvantage,
        )
        succeeded = save_dc is not None and reroll.total >= save_dc
        outcome = (
            f"{target.name} rerolls with {prompt.label} and "
            f"{'passes' if succeeded else 'fails'} with {reroll.total}"
        )
        return _save_outcome_roll(modified_roll, succeeded), [outcome], [reroll], None
    if operation_result.pendingDamageModifications:
        modification = operation_result.pendingDamageModifications[0]
        action = (
            "increases"
            if modification.modification == PendingDamageModificationType.INCREASE
            else
            "halves"
            if modification.modification == PendingDamageModificationType.MULTIPLY
            and modification.numerator == 1
            and modification.denominator == 2
            else "modifies"
        )
        return modified_roll, [f"{prompt.ownerName} {action} the incoming damage"], [], None
    if operation_result.pendingDamageRerolls:
        return modified_roll, [f"{prompt.ownerName} rerolls the weapon damage"], [], None
    if operation_result.pendingWeaponDamageDice:
        return modified_roll, [f"{prompt.ownerName} adds a weapon damage die"], [], None
    return modified_roll, [], [], None


def apply_pending_damage_modifications(
    roll: RollPayload, source_label: str,
    context: CharacterEffectExecutionContext,
    node_id: EffectNodeId,
    modifications: list[ModifyPendingDamage],
    owner: CharacterSheet,
) -> Generator[NestedRoll, RollPayload, None]:
    pending = context.pendingDamages.get(node_id)
    if pending is None:
        return
    amount = pending.currentAmount
    for modification in modifications:
        if modification.modification == PendingDamageModificationType.INCREASE:
            amount += (yield from _interaction_amount(owner, modification.amount, roll, source_label))
        elif modification.modification == PendingDamageModificationType.PREVENT:
            amount = 0
        elif modification.modification == PendingDamageModificationType.MULTIPLY:
            if modification.denominator == 0:
                raise ValueError("Damage multiplier denominator cannot be zero")
            amount = max(0, amount * modification.numerator // modification.denominator)
        elif modification.modification == PendingDamageModificationType.REDUCE:
            amount = max(0, amount - (yield from _interaction_amount(owner, modification.amount, roll, source_label)))
    pending.currentAmount = amount
    pending.effect = replace(pending.effect, amount=FixedAmount(amount), scaling=[])
    context.amountInputs[node_id] = amount


def _roll_after_interaction_operations(
    roll: RollPayload,
    operation_result: Any,
    owner: CharacterSheet,
    source_label: str,
    roller: CharacterSheet,
    modify_damage: bool = True,
    append_applied_effects: bool = True,
) -> Generator[NestedRoll, RollPayload, RollPayload]:
    pending_effect = operation_result.pendingEffect
    appended_effects = [
        *(operation_result.additionalEffects if append_applied_effects else []),
        *operation_result.scheduledEffects,
    ]
    if appended_effects:
        pending_effect = SequenceEffect(
            [*([pending_effect] if pending_effect is not None else []), *appended_effects]
        )
    updated = replace(roll, pendingEffect=pending_effect)
    if modify_damage:
        for modification in operation_result.pendingDamageModifications:
            if modification.modification == PendingDamageModificationType.INCREASE:
                updated = _increased_damage_roll(
                    updated,
                    (yield from _interaction_amount(owner, modification.amount, updated, source_label)),
                    source_label,
                )
            elif modification.modification == PendingDamageModificationType.PREVENT:
                updated = _scaled_damage_roll(updated, 0, 1)
            elif modification.modification == PendingDamageModificationType.MULTIPLY:
                updated = _scaled_damage_roll(updated, modification.numerator, modification.denominator)
            elif modification.modification == PendingDamageModificationType.REDUCE:
                updated = _reduced_damage_roll(updated, (yield from _interaction_amount(owner, modification.amount, updated, source_label)))
        for reroll in operation_result.pendingDamageRerolls:
            updated = yield from _rerolled_pending_damage_roll(owner, updated, reroll, source_label)
        for addition in operation_result.pendingWeaponDamageDice:
            updated = yield from _added_weapon_damage_dice_roll(owner, updated, addition.count, source_label)
    for modification in operation_result.rollModifications:
        updated = yield from _modified_d20_roll(updated, modification, owner, source_label, roller)
    return updated


def _increased_damage_roll(
    roll: RollPayload,
    amount: int,
    source_label: str,
) -> RollPayload:
    increase = max(0, amount)
    pending_effect = (
        increased_damage_effect_node(roll.pendingEffect, increase)
        if roll.pendingEffect is not None
        else None
    )
    components = list(roll.damageComponents or [])
    amount_inputs = list(roll.effectInputs.amounts) if roll.effectInputs is not None else []
    if components:
        component = components[0]
        updated_total = component.total + increase
        components[0] = replace(
            component,
            total=updated_total,
            modifierBreakdown=[
                *component.modifierBreakdown,
                RollModifierBreakdown(source_label, increase, "Bonus damage"),
            ],
        )
        if component.effectNodeIds:
            amount_inputs = [
                entry for entry in amount_inputs
                if entry.effectNodeId not in component.effectNodeIds
            ]
            amount_inputs.extend(
                EffectAmountInput(node_id, updated_total)
                for node_id in component.effectNodeIds
            )
    return replace(
        roll,
        total=(
            roll.total
            if roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS
            else roll.total + increase
        ),
        damageComponents=components or None,
        pendingEffect=pending_effect,
        effectInputs=(
            replace(roll.effectInputs, amounts=amount_inputs)
            if roll.effectInputs is not None
            else None
        ),
    )


def _rerolled_pending_damage_roll(
    owner: CharacterSheet,
    roll: RollPayload,
    reroll: RerollPendingDamage,
    source_label: str,
) -> Generator[NestedRoll, RollPayload, RollPayload]:
    components = list(roll.damageComponents or [])
    if not components:
        return roll
    amount_inputs = list(roll.effectInputs.amounts) if roll.effectInputs is not None else []
    updated_components = []
    for component in components:
        if component.kind != DamageComponentKind.WEAPON_DICE or not component.dice:
            updated_components.append(component)
            continue
        reroll_count = min(reroll.count or len(component.dice), len(component.dice))
        rerolled_indexes = sorted(
            range(len(component.dice)),
            key=lambda index: component.dice[index],
        )[:reroll_count]
        rerolled_values = yield from _reaction_dice(owner, roll, source_label, component.diceType, len(rerolled_indexes))
        rerolled_dice = list(component.dice)
        for index, value in zip(rerolled_indexes, rerolled_values, strict=True):
            rerolled_dice[index] = value
        rerolled = reapply_damage_minimum(replace(
            component, dice=rerolled_dice, total=sum(rerolled_dice) + component.modifier,
        ))
        rerolled_total = rerolled.total
        if reroll.selection == PendingDamageRerollSelection.HIGHER:
            keep_reroll = rerolled_total > component.total
        elif reroll.selection == PendingDamageRerollSelection.LOWER:
            keep_reroll = rerolled_total < component.total
        else:
            keep_reroll = True
        kept = rerolled if keep_reroll else component
        description = (
            f"Original {component.dice}; rerolled {rerolled_values}; "
            f"kept {'reroll' if keep_reroll else 'original'}"
        )
        updated = replace(
            kept,
            modifierBreakdown=[
                *kept.modifierBreakdown,
                RollModifierBreakdown(source_label, 0, description),
            ],
        )
        updated_components.append(updated)
        if component.effectNodeIds:
            amount_inputs = [
                entry for entry in amount_inputs
                if entry.effectNodeId not in component.effectNodeIds
            ]
            amount_inputs.extend(
                EffectAmountInput(node_id, kept.total)
                for node_id in component.effectNodeIds
            )
    return replace(
        roll,
        total=(
            roll.total
            if roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS
            else sum(component.total for component in updated_components)
        ),
        damageComponents=updated_components,
        effectInputs=(
            replace(roll.effectInputs, amounts=amount_inputs)
            if roll.effectInputs is not None
            else None
        ),
    )


def _added_weapon_damage_dice_roll(
    owner: CharacterSheet,
    roll: RollPayload,
    count: int,
    source_label: str,
) -> Generator[NestedRoll, RollPayload, RollPayload]:
    components = list(roll.damageComponents or [])
    amount_inputs = list(roll.effectInputs.amounts) if roll.effectInputs is not None else []
    pending_effect = roll.pendingEffect
    added_total = 0
    updated_components = []
    added = False
    for component in components:
        if added or component.kind != DamageComponentKind.WEAPON_DICE:
            updated_components.append(component)
            continue
        added_dice = yield from _reaction_dice(owner, roll, source_label, component.diceType, count)
        added_total = sum(added_dice)
        updated_total = component.total + added_total
        updated_dice = [*component.dice, *added_dice]
        updated = replace(
            component,
            dice=updated_dice,
            die=f"{len(updated_dice)}d{component.diceType.value}",
            total=updated_total,
            modifierBreakdown=[
                *component.modifierBreakdown,
                RollModifierBreakdown(source_label, added_total, f"Additional weapon die {added_dice}"),
            ],
        )
        updated = reapply_damage_minimum(updated)
        updated_total = updated.total
        added_total = updated_total - component.total
        updated_components.append(updated)
        if component.effectNodeIds:
            amount_inputs = [
                entry for entry in amount_inputs
                if entry.effectNodeId not in component.effectNodeIds
            ]
            amount_inputs.extend(
                EffectAmountInput(node_id, updated_total)
                for node_id in component.effectNodeIds
            )
        added = True
    if added and pending_effect is not None:
        pending_effect = increased_damage_effect_node(pending_effect, added_total)
    return replace(
        roll,
        total=(
            roll.total
            if roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS
            else roll.total + added_total
        ),
        damageComponents=updated_components or None,
        pendingEffect=pending_effect,
        effectInputs=(
            replace(roll.effectInputs, amounts=amount_inputs)
            if roll.effectInputs is not None
            else None
        ),
    )


def _scaled_damage_roll(roll: RollPayload, numerator: int, denominator: int) -> RollPayload:
    if denominator == 0:
        raise ValueError("Damage multiplier denominator cannot be zero")
    if roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS:
        return roll
    if roll.damageComponents:
        components = [
            replace(component, total=max(0, component.total * numerator // denominator))
            for component in roll.damageComponents
        ]
        return replace(roll, total=sum(component.total for component in components), damageComponents=components)
    return replace(roll, total=max(0, roll.total * numerator // denominator))


def _reduced_damage_roll(roll: RollPayload, amount: int) -> RollPayload:
    remaining = max(0, amount)
    pending_effect = roll.pendingEffect
    if roll.damageComponents:
        components = []
        amount_inputs = list(roll.effectInputs.amounts) if roll.effectInputs is not None else []
        addressed_damage = False
        for component in roll.damageComponents:
            reduction = min(component.total, remaining)
            reduced_total = component.total - reduction
            components.append(replace(component, total=reduced_total))
            if component.effectNodeIds:
                addressed_damage = True
                amount_inputs = [
                    entry for entry in amount_inputs
                    if entry.effectNodeId not in component.effectNodeIds
                ]
                amount_inputs.extend(
                    EffectAmountInput(node_id, reduced_total)
                    for node_id in component.effectNodeIds
                )
            remaining -= reduction
        if pending_effect is not None and not addressed_damage:
            pending_effect = reduced_damage_effect_node(pending_effect, max(0, amount))
        return replace(
            roll,
            total=(
                roll.total
                if roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS
                else sum(component.total for component in components)
            ),
            damageComponents=components,
            pendingEffect=pending_effect,
            effectInputs=(
                replace(roll.effectInputs, amounts=amount_inputs)
                if roll.effectInputs is not None
                else None
            ),
        )
    total = max(0, roll.total - remaining)
    if pending_effect is not None:
        pending_effect = reduced_damage_effect_node(pending_effect, max(0, amount))
    return replace(
        roll,
        total=roll.total if roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS else total,
        pendingEffect=pending_effect,
    )


def _reaction_dice(owner, roll, label, die, count) -> Generator[NestedRoll, RollPayload, list[int]]:
    if count == 0:
        return []
    dice = [random.randint(1, die.value) for _ in range(count)]
    group = single_die(owner, label, die.value, dice[0])
    group.dice, group.total = dice, sum(dice)
    chosen = yield owner, group
    if chosen.dieReplacements:
        roll.dieReplacements = [*(roll.dieReplacements or []), *chosen.dieReplacements]
        roll.resourcesSpent = [*(roll.resourcesSpent or []), *(chosen.resourcesSpent or [])]
    return chosen.dice


def _interaction_amount(owner, amount, roll, label) -> Generator[NestedRoll, RollPayload, int]:
    if isinstance(amount, CombinedAmount):
        total = 0
        for part in amount.amounts:
            total += yield from _interaction_amount(owner, part, roll, label)
        return total
    if isinstance(amount, FixedAmount):
        return amount.value
    if isinstance(amount, DiceAmount):
        dice = yield from _reaction_dice(owner, roll, label, amount.diceType, amount.diceCount)
        return amount.staticBonus + sum(dice)
    if isinstance(amount, CalculatedAmount):
        if amount.calculation == AmountCalculation.SOURCE_CLASS_LEVEL and amount.characterClass is not None:
            value = _class_level(owner, amount.characterClass)
        elif amount.calculation == AmountCalculation.SOURCE_CHARACTER_LEVEL:
            value = sum(character_class.level for character_class in owner.classes)
        elif amount.calculation == AmountCalculation.SOURCE_PROFICIENCY_BONUS:
            value = owner.proficiencyBonus
        elif amount.calculation == AmountCalculation.SOURCE_ABILITY_MODIFIER and amount.ability is not None:
            value = ability_modifier(getattr(owner.abilityScores, enum_key(amount.ability)))
        else:
            value = 0
        value *= amount.multiplier
        return max(amount.minimum, value) if amount.minimum is not None else value
    return 0


def _modified_d20_roll(
    roll: RollPayload,
    modification: ModifyRoll,
    owner: CharacterSheet,
    source_label: str,
    roller: CharacterSheet,
) -> Generator[NestedRoll, RollPayload, RollPayload]:
    if modification.modification in {RollModificationType.ADD, RollModificationType.SUBTRACT}:
        amount = yield from _interaction_amount(owner, modification.amount, roll, source_label)
        value = amount if modification.modification == RollModificationType.ADD else -amount
        return replace(
            roll,
            modifier=roll.modifier + value,
            modifierBreakdown=[*roll.modifierBreakdown, RollModifierBreakdown(source_label, value)],
            total=roll.total + value,
        )
    if not roll.dice or roll.diceType != DiceType.D20:
        return roll
    from dnd_board.character_sheet import resolve_d20_dice

    positive = bool(roll.d20Advantage or roll.die == "2d20kh1" or modification.modification == RollModificationType.ADVANTAGE)
    negative = bool(roll.d20Disadvantage or roll.die == "2d20kl1" or modification.modification == RollModificationType.DISADVANTAGE)
    dice, selected, die = resolve_d20_dice(positive, negative, roll.dice)
    updated = replace(roll, dice=dice, die=die, total=selected + roll.modifier,
                      d20Advantage=positive, d20Disadvantage=negative)
    if len(dice) <= len(roll.dice):
        return updated
    pair = replace(updated, damageComponents=None, modifierBreakdown=[])
    # A defender may impose Disadvantage, but the attacker rolled the dice.
    chosen = yield roller, pair
    return replace(chosen, damageComponents=roll.damageComponents, modifierBreakdown=roll.modifierBreakdown)


def _interaction_reroll_bonus(sheet: CharacterSheet, reroll: RerollSavingThrow) -> int:
    if not isinstance(reroll.bonus, CalculatedAmount):
        return 0
    if reroll.bonus.calculation == AmountCalculation.SOURCE_CLASS_LEVEL and reroll.bonus.characterClass is not None:
        return _class_level(sheet, reroll.bonus.characterClass) * reroll.bonus.multiplier
    return 0


def _save_outcome_roll(roll: RollPayload, succeeded: bool) -> RollPayload:
    if roll.damageSavingThrow is not None:
        effect_inputs = roll.effectInputs
        if effect_inputs is not None and effect_inputs.rolls:
            latest = effect_inputs.rolls[-1]
            rolls = [
                *effect_inputs.rolls[:-1],
                replace(latest, outcome=RollOutcome.SUCCESS if succeeded else RollOutcome.FAILURE),
            ]
            return replace(
                roll,
                damageSaveSucceeded=succeeded,
                effectInputs=replace(effect_inputs, rolls=rolls),
            )
        return replace(roll, damageSaveSucceeded=succeeded)
    return roll


def _failed_save_ability(roll: RollPayload) -> AbilityType | None:
    return roll.damageSavingThrow if roll.damageSaveSucceeded is False else None


def _failed_save_dc(roll: RollPayload) -> int | None:
    return roll.damageSaveDc if roll.damageSaveSucceeded is False else None


def _class_level(sheet: CharacterSheet, class_type: ClassType) -> int:
    return sum(character_class.level for character_class in sheet.classes if character_class.name == class_type)


def _dedupe_response_rolls(response_rolls: list[RollPayload]) -> list[RollPayload]:
    deduped: list[RollPayload] = []
    seen: set[str] = set()
    for response_roll in response_rolls:
        if response_roll.id in seen:
            continue
        seen.add(response_roll.id)
        deduped.append(response_roll)
    return deduped


def _sheet_by_id(sheets: list[CharacterSheet], sheet_id: str) -> CharacterSheet | None:
    return next((sheet for sheet in sheets if sheet.id == sheet_id), None)
