from __future__ import annotations

from collections.abc import Callable, Generator
from dataclasses import dataclass, replace

from dnd_board.application.action_service import (
    consume_circumstance, clear_conditions_after_event,
    damage_save_can_succeed,
    resolve_damage_save_for_roll,
    resolve_damage_save_prompt_against_target,
    response_ability_roll,
    roll_advantage_log_label,
    save_modifier,
)
from dnd_board.application import hit_restrictions, knockout
from dnd_board.application.history import public_subject
from dnd_board.application.resource_service import reset_sheet_resources
from dnd_board.application.room_state import (
    ActiveConcentration,
    ActiveConditionSource,
    ActiveMaxHitPointIncrease,
    ActiveMaxHitPointReduction,
    ConditionRemovalSave,
    Room,
)
from dnd_board.character_sheet import (
    ActiveConcentrationStatus, CharacterStateUpdate,
    ActiveConcentrationUpdate,
    AbilityType, ClassType, D20TestType, SpellId,
    CharacterSheet,
    TokenKind,
    ConditionDuration,
    ConditionType,
    EquipmentItem,
    EquipmentSlot,
    EquipmentType,
    HitPoints,
    RollModifierEffectTarget,
    RollModifierBreakdown,
    RollPayload,
    RollResolution,
    RollResolutionMode,
    RestType,
    SheetSectionType,
    SpellEntry,
    spell_for_cast,
    SpellSaveOutcome,
    active_roll_modifier_breakdown, exhaustion_d20_modifier_breakdown,
    condition_saving_throw_forced_failure_conditions,
    enum_key,
    enum_label,
    resolve_roll_against_target as resolve_dnd_roll_against_target,
)
from dnd_board.rules.shared.character_effects import (
    ResolvedCharacterEffect,
    applicable_character_modifiers,
    condition_change_effects,
    first_damage_effect,
    ongoing_effects_after_ending,
)
from dnd_board.rules.shared.effects import (
    ActionAllowanceEffect,
    ConditionChangeEffect, EffectTarget,
    DropHeldEffect,
    ConditionOperation,
    EffectDurationType,
    EndingConditionType,
    MaximumHitPointsEffect,
    MaximumHitPointsOperation,
    OngoingEffectId,
    RestEffect,
    CalculationType,
    ModifierOperation,
    ModifierScope,
)
from dnd_board.rules.encounter import ActionAllowance, AllowanceSource, grant_action_allowance
from dnd_board.rules.shared.resources import ResourceUpdate
from dnd_board.rules.shared.condition_effects import breaks_concentration, normalize_conditions, suppressed_conditions
from dnd_board.rules.equipment import valid_equipment_slots
from dnd_board.rules.dying import DeathSaves, damage_at_zero


@dataclass(frozen=True)
class CharacterStatePersistence:
    save_room: Callable[[Room], None]
    load_conditions: Callable[[str, str], list[ConditionType]]
    persist_conditions: Callable[[str, str, list[ConditionType]], None]
    rebuild_sheet: Callable[[Room, str], CharacterSheet | None]


def apply_roll_result(
    room: Room,
    roll: RollPayload,
    target: CharacterSheet,
    source: CharacterSheet | None,
    effect_resolution: ResolvedCharacterEffect | None,
    sheets: list[CharacterSheet],
    persistence: CharacterStatePersistence,
) -> RollResolution:
    """Immediate self effects do not require any saving throw decision."""
    flow = apply_roll_result_flow(room, roll, target, source, effect_resolution, sheets, persistence)
    try:
        next(flow)
    except StopIteration as done:
        return done.value
    raise RuntimeError("A save decision requires resumable roll resolution")


def apply_roll_result_flow(
    room: Room,
    roll: RollPayload,
    target: CharacterSheet,
    source: CharacterSheet | None,
    effect_resolution: ResolvedCharacterEffect | None,
    sheets: list[CharacterSheet],
    persistence: CharacterStatePersistence,
    *, target_modifiers_applied: bool = False,
) -> Generator[object, bool | RollPayload, RollResolution]:
    from dnd_board.application.save_choice import choose_failure

    prompt_only = roll.resolution == RollResolutionMode.NONE and roll.pendingEffect is None
    hide_source = not public_subject(room, roll.tokenId)
    voluntary = False
    if (
        roll.damageSavingThrow is not None and roll.damageSaveDc is not None
        and roll.damageSaveSucceeded is None
        and (prompt_only or (
            (roll.resolution == RollResolutionMode.APPLY_DAMAGE or roll.pendingEffect is not None)
            and roll.damageSaveOutcome not in (None, SpellSaveOutcome.NONE)
        ))
        and damage_save_can_succeed(roll, target)
    ):
        label = "Incoming effect" if hide_source else (roll.sourceLabel if prompt_only else roll.label)
        voluntary = yield from choose_failure(target, roll.damageSavingThrow, roll.damageSaveDc, label)
    if prompt_only and roll.damageSavingThrow is not None and roll.damageSaveDc is not None:
        prompt = resolve_damage_save_prompt_against_target(
            roll, target, voluntary_failure=voluntary, hide_source=hide_source,
        )

        consume_circumstance(room, target, prompt.roll)
        return prompt

    damage_save_outcome, damage_save_roll, resolved_roll = resolve_damage_save_for_roll(
        roll, target, voluntary_failure=voluntary, hide_source=hide_source,
    )
    consume_circumstance(room, target, damage_save_roll)
    resolution = resolve_dnd_roll_against_target(
        resolved_roll, target, source, effect_resolution, target_modifiers_applied=target_modifiers_applied,
    )
    next_knockout = knockout.resolve(room, target, effect_resolution, resolution)
    damage_triggered_condition_outcomes = yield from _resolve_damage_triggered_condition_saves(
        room, roll, target, resolution,
    )
    # Stage the last choice before mutating HP, concentration, or the saved party.
    concentration_roll = None
    active = room.active_concentrations.get(target.id)
    damage_taken = _hit_point_damage_taken(target.hp, resolution.targetHp)
    if resolution.roll.attackHit is not None:
        resolution.hitPointsLost = damage_taken
    # Recovery later in the same sequence cannot restore lost Concentration.
    interrupted = {p.sheet.id for p in effect_resolution.participants
                   if p.state.interruptedConcentration} if effect_resolution else set()
    interrupted_concentration = (
        target.id in interrupted or resolution.targetHp.current <= 0
        or breaks_concentration(resolution.targetConditions, target.suppressedConditions, target.conditionImmunities)
    )
    concentration_damage = max(damage_taken, resolution.damageTaken)
    if (active and concentration_damage > 0 and not protected_mark(target, active)
            and not interrupted_concentration):
        from dnd_board.application.inspiration import available
        from dnd_board.application.save_choice import voluntary_save

        dc = _concentration_dc(concentration_damage)
        label = f"Concentration · {active.spellName}"
        if (yield from choose_failure(target, AbilityType.CONSTITUTION, dc, label)):
            concentration_roll = voluntary_save(target, AbilityType.CONSTITUTION, dc, label)
        else:
            concentration_roll = _concentration_save(room, target, source, roll, active, dc)
            if available(room, target):
                concentration_roll = yield target, concentration_roll
    # Secondary participants can recover too, e.g. the caster of Vampiric Touch.
    knockouts = {target.id: next_knockout}
    if effect_resolution:
        for participant in effect_resolution.participants:
            if participant.sheet.knockout != participant.state.knockout:
                knockouts[participant.sheet.id] = participant.state.knockout
    for sheet_id, state in knockouts.items():
        if state:
            room.knockouts[sheet_id] = state
        else:
            room.knockouts.pop(sheet_id, None)
    hit_restrictions.apply(room, source, target, effect_resolution, resolution)
    _apply_effect_sheet_updates(room, resolution, sheets, persistence)
    if effect_resolution:
        from dnd_board.application.held_gear import release_items
        for participant in effect_resolution.participants:
            if participant.state.lostGrip:
                release_items(room, participant.sheet.id, participant.sheet.equipment)
    concentration_update_sheet_ids: set[str] = set()
    response_rolls = _dedupe_response_rolls(
        [
            *([damage_save_roll] if damage_save_roll is not None else []),
            *(
                response_roll
                for _outcome, _conditions, response_roll in damage_triggered_condition_outcomes
            ),
        ]
    )
    if damage_save_outcome:
        resolution.outcome = f"{resolution.outcome}; {damage_save_outcome}"
    if damage_triggered_condition_outcomes:
        for _outcome, cleared_conditions, _response_roll in damage_triggered_condition_outcomes:
            resolution.targetConditions = [
                condition
                for condition in resolution.targetConditions
                if condition not in cleared_conditions
            ]
        outcomes = "; ".join(
            outcome for outcome, _conditions, _response_roll in damage_triggered_condition_outcomes
        )
        resolution.outcome = f"{resolution.outcome}; {outcomes}"
    if response_rolls:
        for response_roll in response_rolls:
            room.pending_rolls[_roll_queue_key(response_roll)] = response_roll
        resolution.responseRolls = response_rolls
    if roll.resolution in {
        RollResolutionMode.APPLY_DAMAGE,
        RollResolutionMode.HEAL_SELF,
        RollResolutionMode.APPLY_TEMPORARY_HIT_POINTS,
    }:
        room.hit_points[target.tokenId] = resolution.targetHp.current
        room.temporary_hit_points[target.tokenId] = resolution.targetHp.temporary
    if target.hp.current > 0 and resolution.targetHp.current == 0:
        for caster_id, concentration in room.active_concentrations.items():
            if concentration.markedTargetId == target.id:
                concentration.canMoveMark = True
                concentration_update_sheet_ids.add(caster_id)
    death_outcome = _apply_zero_hp_rules(room, target, resolution)
    if ConditionType.DEAD in resolution.targetConditions:
        room.knockouts.pop(target.id, None)
    if death_outcome:
        resolution.outcome = f"{resolution.outcome}; {death_outcome}"
    prior_conditions = set(room.condition_overrides.get(target.id, target.conditions))
    concentration_outcome = _settle_concentration(
        room, target, persistence, concentration_roll, interrupted_concentration,
    )
    # Losing a self-sourced effect such as Bless must survive the final condition write.
    if active and target.id not in room.active_concentrations:
        removed = prior_conditions.difference(room.condition_overrides.get(target.id, target.conditions))
        if removed:
            resolution.targetConditions = [c for c in resolution.targetConditions if c not in removed]
    if concentration_outcome:
        resolution.outcome = f"{resolution.outcome}; {concentration_outcome}"
        concentration_update_sheet_ids.add(target.id)
    if concentration_roll is not None:
        response_rolls = _dedupe_response_rolls([*response_rolls, concentration_roll])
        room.pending_rolls[_roll_queue_key(concentration_roll)] = concentration_roll
        resolution.responseRolls = response_rolls
    # Resolving a delayed card or healing after a self-hit cannot restart
    # Concentration broken by the caster's knockout.
    concentration_source = source
    if source and (
        source.knockout or source.hp.current <= 0
        or source.id in interrupted
        or breaks_concentration(source.conditions, source.suppressedConditions, source.conditionImmunities)
        or (source.id == target.id and interrupted_concentration)
    ):
        concentration_source = None
    # Route condition timing and ownership to the same participant as the change.
    changes = {}
    if effect_resolution is not None:
        for applied in effect_resolution.appliedEffects:
            effect = applied.effect
            if not isinstance(effect, ConditionChangeEffect):
                continue
            bindings = applied.bindings
            if effect.target == EffectTarget.SOURCE:
                key = bindings.sourceSheetId if bindings else roll.sheetId
            else:
                key = bindings.targetSheetId if bindings else target.id
            changes.setdefault(key, []).append(effect)
        for participant in effect_resolution.participants:
            actor = participant.sheet
            if actor.id != target.id and actor.id in changes:
                # The staged sheet update already ran. Settling the target's
                # Concentration may since have removed benefits from this actor.
                current = room.condition_overrides.get(actor.id, participant.state.conditions)
                _apply_resolved_conditions(
                    room, actor.id, actor.conditions, current, roll,
                    concentration_source, persistence, changes=changes[actor.id],
                    immunities=actor.conditionImmunities,
                )
    else:
        changes[target.id] = condition_change_effects(roll.pendingEffect)
    _apply_resolved_conditions(
        room,
        target.id,
        target.conditions,
        resolution.targetConditions,
        roll,
        concentration_source,
        persistence,
        changes=changes.get(target.id, []),
        applied=effect_resolution.appliedEffects if effect_resolution is not None else None,
        saved=resolved_roll.damageSaveSucceeded,
        immunities=target.conditionImmunities,
    )
    for key in sorted(interrupted - {target.id}):
        if active_secondary := room.active_concentrations.get(key):
            clear_active_concentration(room, key, persistence)
            concentration_update_sheet_ids.add(key)
            resolution.outcome += f"; {active_secondary.spellName} ends"
    if concentration_update_sheet_ids:
        # Reflect removal of linked conditions in the response and roll history.
        resolution.targetConditions = room.condition_overrides[target.id]
        for update in resolution.sheetUpdates or []:
            if update.conditions is not None and update.sheetId in room.condition_overrides:
                update.conditions = room.condition_overrides[update.sheetId]
    if roll.areaStrike and source and (damage_taken > 0 or resolution.damageTaken > 0):
        prior = set(room.active_concentrations)
        owner = persistence.rebuild_sheet(room, source.tokenId)
        if owner and clear_conditions_after_event(room, owner, persistence, deals_damage=True):
            concentration_update_sheet_ids.update(prior.difference(room.active_concentrations))
            current = persistence.rebuild_sheet(room, source.tokenId)
            if source.id == target.id:
                resolution.targetConditions = current.conditions
            updates = list(resolution.sheetUpdates or [])
            update = next((u for u in updates if u.sheetId == source.id), None)
            if not update:
                update = CharacterStateUpdate(source.id, source.tokenId)
                updates.append(update)
            update.conditions = current.conditions
            update.suppressedConditions = current.suppressedConditions
            update.ongoingEffects = current.ongoingEffects
            resolution.sheetUpdates = updates
    if concentration_spell_for_roll(source, roll) is not None and source is not None:
        concentration_update_sheet_ids.add(source.id)
    if concentration_update_sheet_ids:
        resolution.concentrationUpdates = [
            ActiveConcentrationUpdate(
                sheetId=sheet_id,
                activeConcentration=active_concentration_status(
                    room.active_concentrations.get(sheet_id)
                ),
            )
            for sheet_id in sorted(concentration_update_sheet_ids)
        ]
    return resolution


def active_concentration_status(
    active: ActiveConcentration | None,
) -> ActiveConcentrationStatus | None:
    if active is None:
        return None
    return ActiveConcentrationStatus(active.spellId, active.spellName, active.markedTargetId,
                                     active.markHours, active.canMoveMark if active.markedTargetId else None,
                                     active.ritualActionsLeft, active.ritualTurn, active.protection, active.area, active.conjuredWeapon, active.repeatedAttack, active.mark_seconds, active.movementSpell)


def protected_mark(sheet: CharacterSheet, active: ActiveConcentration) -> bool:
    return active.spellId == SpellId.HUNTER_S_MARK and any(
        c.name == ClassType.RANGER and c.level >= 13 for c in sheet.classes
    )


def clear_active_concentration(
    room: Room,
    caster_sheet_id: str,
    persistence: CharacterStatePersistence,
) -> list[str]:
    active = room.active_concentrations.pop(caster_sheet_id, None)
    if active and active.movementSpell and active.movementSpell.castId:
        for key, pending in list(room.pending_rolls.items()):
            if pending.id == active.movementSpell.castId:
                del room.pending_rolls[key]
    ongoing_changed = False
    for target_sheet_id, effects in list(room.ongoing_effects.items()):
        remaining = ongoing_effects_after_ending(
            effects,
            EndingConditionType.SOURCE_CONCENTRATION_ENDS,
            source_sheet_id=caster_sheet_id,
        )
        if remaining != effects:
            room.ongoing_effects[target_sheet_id] = remaining
            ongoing_changed = True
    if active is None:
        if ongoing_changed:
            persistence.save_room(room)
        return []

    removed: list[str] = []
    for condition_source in active.conditionSources:
        remaining_sources = [
            other_source
            for concentration in room.active_concentrations.values()
            for other_source in concentration.conditionSources
            if other_source.targetSheetId == condition_source.targetSheetId
            and other_source.condition == condition_source.condition
        ]
        if condition_source.wasAlreadyActive or remaining_sources:
            continue
        current_conditions = room.condition_overrides.get(
            condition_source.targetSheetId
        ) or persistence.load_conditions(condition_source.targetSheetId, room.id)
        next_conditions = [
            condition
            for condition in current_conditions
            if condition != condition_source.condition
        ]
        if next_conditions != current_conditions:
            room.condition_overrides[condition_source.targetSheetId] = next_conditions
            room.condition_durations.setdefault(condition_source.targetSheetId, {}).pop(
                condition_source.condition,
                None,
            )
            room.condition_removals.setdefault(condition_source.targetSheetId, {}).pop(
                condition_source.condition,
                None,
            )
            persistence.persist_conditions(room.id, condition_source.targetSheetId, next_conditions)
            removed.append(enum_label(condition_source.condition))
    if ongoing_changed:
        persistence.save_room(room)
    return removed


def remove_active_condition_sources(
    room: Room,
    target_sheet_id: str,
    condition: ConditionType,
) -> None:
    for caster_sheet_id, concentration in list(room.active_concentrations.items()):
        if not concentration.conditionSources:
            continue
        concentration.conditionSources = [
            source
            for source in concentration.conditionSources
            if source.targetSheetId != target_sheet_id or source.condition != condition
        ]
        if not (concentration.conditionSources or concentration.markedTargetId
                or concentration.ritualActionsLeft or concentration.timed):
            room.active_concentrations.pop(caster_sheet_id, None)


def _apply_effect_sheet_updates(
    room: Room,
    resolution: RollResolution,
    sheets: list[CharacterSheet],
    persistence: CharacterStatePersistence,
) -> None:
    persistent_effect_changed = False
    sheets_by_id = {sheet.id: sheet for sheet in sheets}
    for update in resolution.sheetUpdates or []:
        if update.dyingResult is not None:
            if update.dyingResult.progress is None:
                room.death_saves.pop(update.tokenId, None)
            else:
                room.death_saves[update.tokenId] = update.dyingResult.progress
        if update.hp is not None:
            if update.hp.current > 0 and update.tokenId != resolution.targetTokenId and update.tokenId in room.death_saves:
                previous = sheets_by_id[update.sheetId].conditions if update.conditions is None else update.conditions
                update.conditions = clear_death_saves(room, update.tokenId, previous)
            room.hit_points[update.tokenId] = update.hp.current
            room.temporary_hit_points[update.tokenId] = update.hp.temporary
        if update.conditions is not None:
            room.condition_overrides[update.tokenId] = update.conditions
            sheet = sheets_by_id.get(update.sheetId)
            prior_visible = sheet.suppressedConditions if sheet else []
            reported = update.suppressedConditions if update.suppressedConditions is not None else prior_visible
            # Only explicit suppressions survive independently of their source.
            # The sheet also displays temporary ones derived from active conditions.
            previous = room.suppressed_conditions.get(update.tokenId, [])
            # Keep a pre-existing posture suppression while Unconscious would
            # otherwise immediately put the creature on the ground again.
            hidden = update.tokenId in room.hiding
            explicit = [c for c in previous if c in update.conditions
                        or (c == ConditionType.INVISIBLE and hidden)
                        or (c == ConditionType.PRONE and ConditionType.UNCONSCIOUS in update.conditions)]
            for applied in update.appliedEffects or []:
                effect = applied.effect
                if not isinstance(effect, ConditionChangeEffect):
                    continue
                if effect.operation == ConditionOperation.REMOVE and effect.condition in explicit:
                    explicit.remove(effect.condition)
                if (effect.operation == ConditionOperation.SUPPRESS
                        and (effect.condition in update.conditions or (hidden and effect.condition == ConditionType.INVISIBLE))
                        and effect.condition in reported
                        and effect.condition not in explicit):
                    explicit.append(effect.condition)
            if explicit != previous:
                room.suppressed_conditions[update.tokenId] = explicit
                persistent_effect_changed = True
            derived = suppressed_conditions(update.conditions, explicit)
            if sheet:
                derived.update(sheet.conditionImmunities)
            visible = list(dict.fromkeys([*explicit, *(c for c in update.conditions if c in derived)]))
            if visible != prior_visible or update.suppressedConditions is not None:
                update.suppressedConditions = visible
        if update.damageResistances is not None:
            room.damage_resistances[update.tokenId] = update.damageResistances
        if update.damageVulnerabilities is not None:
            room.damage_vulnerabilities[update.tokenId] = update.damageVulnerabilities
        if update.damageImmunities is not None:
            room.damage_immunities[update.tokenId] = update.damageImmunities
        if update.ongoingEffects is not None:
            existing_ids = {
                active.id for active in room.ongoing_effects.get(update.tokenId, [])
            }
            room.ongoing_effects[update.tokenId] = [
                replace(
                    active,
                    installedTurnId=room.encounter.turnId,
                )
                if (
                    active.id not in existing_ids
                    and active.installedTurnId is None
                    and room.encounter is not None
                )
                else active
                for active in update.ongoingEffects
            ]
            persistent_effect_changed = True
        if update.scheduledEffects:
            scheduled = room.scheduled_effects.setdefault(update.tokenId, [])
            existing_ids = {active.id for active in scheduled}
            scheduled.extend(
                active for active in update.scheduledEffects if active.id not in existing_ids
            )
            persistent_effect_changed = True
        for applied in update.appliedEffects or []:
            effect = applied.effect
            if isinstance(effect, DropHeldEffect):
                from dnd_board.application.held_gear import drop_held
                drop_held(room, sheets_by_id[update.sheetId])
                persistent_effect_changed = True
                continue
            if isinstance(effect, ActionAllowanceEffect):
                if room.encounter is not None:
                    room.encounter = grant_action_allowance(
                        room.encounter,
                        update.sheetId,
                        ActionAllowance(
                            resource=effect.resource,
                            amount=effect.amount,
                            source=AllowanceSource(effect.sourceResource),
                            allowedCategories=effect.allowedCategories,
                            expires=effect.expires,
                        ),
                    )
                    persistent_effect_changed = True
                continue
            if isinstance(effect, RestEffect):
                effect_sheet = sheets_by_id.get(update.sheetId)
                if effect_sheet is None:
                    continue
                reset_character_for_rest(room, effect_sheet, effect.rest, persistence, completed=False)
                rested_conditions = list(
                    room.condition_overrides.get(update.tokenId, effect_sheet.conditions)
                )
                update.conditions = rested_conditions
                if resolution.targetSheetId == update.sheetId:
                    resolution.targetConditions = rested_conditions
                if effect.rest == RestType.LONG_REST:
                    rested_sheet = persistence.rebuild_sheet(room, effect_sheet.tokenId)
                    if rested_sheet is not None:
                        update.hp = rested_sheet.hp
                        if resolution.targetSheetId == update.sheetId:
                            resolution.targetHp = rested_sheet.hp
                persistent_effect_changed = True
                continue
            if not isinstance(effect, MaximumHitPointsEffect):
                continue
            amount = max(0, applied.amount or 0)
            if amount <= 0:
                continue
            if effect.operation == MaximumHitPointsOperation.REDUCE:
                room.max_hit_point_reductions.setdefault(update.tokenId, []).append(
                    ActiveMaxHitPointReduction(
                        amount=amount,
                        reset=effect.reset,
                        source=resolution.roll.source,
                        sourceName=resolution.roll.sourceLabel,
                    )
                )
                persistent_effect_changed = True
                continue
            existing = room.max_hit_point_increases.setdefault(update.tokenId, [])
            existing[:] = [
                active for active in existing if active.source != resolution.roll.source
            ]
            existing.append(
                ActiveMaxHitPointIncrease(
                    amount=amount,
                    source=resolution.roll.source,
                    sourceName=resolution.roll.sourceLabel,
                )
            )
            persistent_effect_changed = True
    if persistent_effect_changed:
        persistence.save_room(room)


def reset_sheet_conditions(
    room: Room,
    sheet: CharacterSheet,
    rest_type: RestType,
    persistence: CharacterStatePersistence,
) -> None:
    durations = room.condition_durations.get(sheet.tokenId, {})
    expired = {
        condition
        for condition, duration in durations.items()
        if condition_clears_on_rest(duration, rest_type)
    }
    if expired:
        current_conditions = room.condition_overrides.get(sheet.tokenId, sheet.conditions)
        next_conditions = [condition for condition in current_conditions if condition not in expired]
        room.condition_overrides[sheet.tokenId] = next_conditions
        for condition in expired:
            durations.pop(condition, None)
            room.condition_removals.setdefault(sheet.tokenId, {}).pop(condition, None)
        room.suppressed_conditions[sheet.tokenId] = [
            condition
            for condition in room.suppressed_conditions.get(sheet.tokenId, [])
            if condition not in expired
        ]
        persistence.persist_conditions(room.id, sheet.id, next_conditions)

    active_effects = room.ongoing_effects.get(sheet.tokenId, [])
    expiring_duration_types = {
        EffectDurationType.UNTIL_SHORT_REST,
        EffectDurationType.UNTIL_LONG_REST,
    }
    if rest_type == RestType.SHORT_REST:
        expiring_duration_types.remove(EffectDurationType.UNTIL_LONG_REST)
    remaining_effects = [
        active
        for active in active_effects
        if active.effect.duration.durationType not in expiring_duration_types
    ]
    if remaining_effects != active_effects:
        room.ongoing_effects[sheet.tokenId] = remaining_effects


def condition_clears_on_rest(
    condition_duration: ConditionDuration,
    rest_type: RestType,
) -> bool:
    if condition_duration == ConditionDuration.UNTIL_SHORT_REST:
        return rest_type in {RestType.SHORT_REST, RestType.LONG_REST}
    if condition_duration == ConditionDuration.UNTIL_LONG_REST:
        return rest_type == RestType.LONG_REST
    return False


def reset_character_for_rest(
    room: Room,
    sheet: CharacterSheet,
    rest_type: RestType,
    persistence: CharacterStatePersistence,
    *, completed: bool = True,
) -> list[ResourceUpdate]:
    recovered = reset_sheet_resources(room, sheet, rest_type)
    active = room.active_concentrations.get(sheet.id)
    # Benefits alone do not advance time (for example, Prayer of Healing).
    if rest_type == RestType.LONG_REST or (active and active.ritualActionsLeft):
        clear_active_concentration(room, sheet.id, persistence)
    remaining_ongoing = ongoing_effects_after_ending(
        room.ongoing_effects.get(sheet.tokenId, []),
        EndingConditionType.REST_COMPLETED,
    )
    if remaining_ongoing:
        room.ongoing_effects[sheet.tokenId] = remaining_ongoing
    else:
        room.ongoing_effects.pop(sheet.tokenId, None)
    reset_sheet_conditions(room, sheet, rest_type, persistence)
    if completed and sheet.knockoutResting:
        conditions = room.condition_overrides.get(sheet.id, sheet.conditions)
        room.condition_overrides[sheet.id] = knockout.recover(room, sheet.id, conditions)
        persistence.persist_conditions(room.id, sheet.id, room.condition_overrides[sheet.id])
    if rest_type == RestType.LONG_REST:
        room.temporary_hit_points.pop(sheet.tokenId, None)
        room.max_hit_point_increases.pop(sheet.tokenId, None)
        _reset_exhaustion(room, sheet, persistence)
    reductions = room.max_hit_point_reductions.get(sheet.tokenId, [])
    remaining = [entry for entry in reductions if not reset_applies_to_rest(entry.reset, rest_type)]
    if remaining:
        room.max_hit_point_reductions[sheet.tokenId] = remaining
    else:
        room.max_hit_point_reductions.pop(sheet.tokenId, None)
    if rest_type == RestType.LONG_REST:
        refreshed = persistence.rebuild_sheet(room, sheet.tokenId)
        if refreshed is not None and not sheet.healingBlocked:
            room.hit_points[sheet.tokenId] = refreshed.hp.max
            if refreshed.hp.max > sheet.hp.current and sheet.id in room.knockouts:
                conditions = knockout.recover(room, sheet.id, refreshed.conditions)
                room.condition_overrides[sheet.id] = conditions
                persistence.persist_conditions(room.id, sheet.id, conditions)
    return recovered


def reset_applies_to_rest(reset: RestType, rest_type: RestType) -> bool:
    if reset == RestType.NONE:
        return False
    if rest_type == RestType.LONG_REST:
        return reset in {RestType.SHORT_REST, RestType.LONG_REST}
    return reset == RestType.SHORT_REST


def set_equipment_slot(
    room: Room,
    sheet: CharacterSheet,
    item_id: str,
    slot: EquipmentSlot,
) -> None:
    token_slots = room.equipment_slots.setdefault(sheet.tokenId, {})
    if slot in {EquipmentSlot.ARMOR, EquipmentSlot.HEAD, EquipmentSlot.FEET}:
        conflicting = {slot}
    elif slot == EquipmentSlot.TWO_HANDS:
        conflicting = {EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND, EquipmentSlot.TWO_HANDS}
    elif slot in {EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND}:
        conflicting = {slot, EquipmentSlot.TWO_HANDS}
    else:
        conflicting = set()
    hands = {EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND}
    equipping_shield = slot in hands and any(
        item.id == item_id and item.itemType == EquipmentType.SHIELD for item in sheet.equipment
    )
    for item in sheet.equipment:
        if item.slot in conflicting or (equipping_shield and item.itemType == EquipmentType.SHIELD and item.slot in hands):
            token_slots[item.id] = EquipmentSlot.CARRIED
    token_slots[item_id] = slot
    wielded_slots = {
        EquipmentSlot.MAIN_HAND,
        EquipmentSlot.OFF_HAND,
        EquipmentSlot.TWO_HANDS,
    }
    for item in sheet.equipment:
        effective_slot = token_slots.get(item.id, item.slot)
        if effective_slot in wielded_slots:
            continue
        end_unequipped_effects(room, sheet.tokenId, item.id)


def end_unequipped_effects(room: Room, source: str, item_id: str) -> None:
    for target_sheet_id, active in list(room.ongoing_effects.items()):
        remaining = ongoing_effects_after_ending(
            active,
            EndingConditionType.SOURCE_UNEQUIPPED,
            source_sheet_id=source,
            equipment_instance_id=item_id,
        )
        if remaining:
            room.ongoing_effects[target_sheet_id] = remaining
        else:
            room.ongoing_effects.pop(target_sheet_id, None)


def remove_active_ongoing_effect(
    room: Room,
    sheet: CharacterSheet,
    effect_id: OngoingEffectId,
) -> bool:
    active = room.ongoing_effects.get(sheet.tokenId, [])
    removable = next(
        (
            effect
            for effect in active
            if effect.id == effect_id
            and any(
                ending.endingCondition == EndingConditionType.MANUAL
                for ending in effect.effect.endingConditions
            )
        ),
        None,
    )
    if removable is None:
        return False
    remaining = [effect for effect in active if effect.id != effect_id]
    if remaining:
        room.ongoing_effects[sheet.tokenId] = remaining
    else:
        room.ongoing_effects.pop(sheet.tokenId, None)
    return True


def updated_conditions(
    conditions: list[ConditionType],
    condition: ConditionType,
    active: bool,
) -> list[ConditionType]:
    if active and condition not in conditions:
        return normalize_conditions([*conditions, condition])
    if not active:
        return [candidate for candidate in conditions if candidate != condition]
    return normalize_conditions(list(conditions))


def update_condition_state(
    room: Room,
    sheet: CharacterSheet,
    condition: ConditionType,
    active: bool,
    persistence: CharacterStatePersistence,
) -> str:
    from dnd_board.rules.timed_spells import sync
    next_conditions = updated_conditions(sheet.conditions, condition, active)
    sync(room, sheet.id, next_conditions)
    if condition == ConditionType.UNCONSCIOUS and active and sheet.id in room.death_saves:
        room.death_saves[sheet.id] = replace(room.death_saves[sheet.id], addedUnconscious=False)
    if state := room.knockouts.get(sheet.id):
        if condition == ConditionType.UNCONSCIOUS and active:
            room.knockouts[sheet.id] = replace(state, addedUnconscious=False)
        elif (condition == ConditionType.UNCONSCIOUS and not active) or (condition == ConditionType.DEAD and active):
            room.knockouts.pop(sheet.id)
    sheet_id = sheet.tokenId
    room.condition_overrides[sheet_id] = next_conditions
    if active:
        room.condition_durations.setdefault(sheet_id, {})[condition] = ConditionDuration.MANUAL
        if breaks_concentration(next_conditions, sheet.suppressedConditions, sheet.conditionImmunities):
            clear_active_concentration(room, sheet_id, persistence)
            next_conditions = room.condition_overrides[sheet_id]
    else:
        room.condition_durations.setdefault(sheet_id, {}).pop(condition, None)
        room.condition_removals.setdefault(sheet_id, {}).pop(condition, None)
        room.suppressed_conditions[sheet_id] = [
            current for current in room.suppressed_conditions.get(sheet_id, [])
            if current != condition
        ]
        remove_active_condition_sources(room, sheet_id, condition)
    persistence.persist_conditions(room.id, sheet.id, next_conditions)
    persistence.save_room(room)
    return sheet_id


def _reduce_suffocation(room, actor, decrease):
    from uuid import uuid4

    state = room.breathing.get(actor)
    if state and state.levels and decrease > 0:
        room.breathing[actor] = replace(state, levels=max(0, state.levels - decrease), revision=uuid4().hex)


def update_exhaustion_state(
    room: Room,
    sheet: CharacterSheet,
    level: int,
    persistence: CharacterStatePersistence,
) -> str:
    sheet_id = sheet.tokenId
    state = room.intake.get(sheet_id)
    next_level = min(6, max(state.protected if state else 0, level))
    _reduce_suffocation(room, sheet_id, sheet.exhaustionLevel - next_level)
    if next_level:
        room.exhaustion_levels[sheet_id] = next_level
    else:
        room.exhaustion_levels.pop(sheet_id, None)
    next_conditions = conditions_for_exhaustion_level(
        room.condition_overrides.get(sheet_id, sheet.conditions),
        next_level,
    )
    if next_level >= 6:
        room.knockouts.pop(sheet_id, None)
        next_conditions = normalize_conditions([*next_conditions, ConditionType.DEAD])
    room.condition_overrides[sheet_id] = next_conditions
    if next_level >= 6 and sheet_id in room.active_concentrations:
        clear_active_concentration(room, sheet_id, persistence)
    if next_level:
        room.condition_durations.setdefault(sheet_id, {})[ConditionType.EXHAUSTION] = ConditionDuration.MANUAL
    else:
        room.condition_durations.setdefault(sheet_id, {}).pop(ConditionType.EXHAUSTION, None)
    persistence.persist_conditions(room.id, sheet.id, room.condition_overrides[sheet_id])
    persistence.save_room(room)
    return sheet_id


def conditions_for_exhaustion_level(
    conditions: list[ConditionType],
    exhaustion_level: int,
) -> list[ConditionType]:
    next_conditions = [condition for condition in conditions if condition != ConditionType.EXHAUSTION]
    if exhaustion_level > 0:
        next_conditions.append(ConditionType.EXHAUSTION)
    return normalize_conditions(next_conditions)


def _reset_exhaustion(
    room: Room,
    sheet: CharacterSheet,
    persistence: CharacterStatePersistence,
) -> None:
    current_level = room.exhaustion_levels.get(sheet.tokenId, sheet.exhaustionLevel)
    state = room.intake.get(sheet.tokenId)
    next_level = max(state.protected if state else 0, current_level - 1)
    _reduce_suffocation(room, sheet.tokenId, current_level - next_level)
    if next_level > 0:
        room.exhaustion_levels[sheet.tokenId] = next_level
    else:
        room.exhaustion_levels.pop(sheet.tokenId, None)
    next_conditions = conditions_for_exhaustion_level(
        room.condition_overrides.get(sheet.tokenId, sheet.conditions),
        next_level,
    )
    room.condition_overrides[sheet.tokenId] = next_conditions
    room.hit_points[sheet.tokenId] = sheet.hp.current
    persistence.persist_conditions(room.id, sheet.id, next_conditions)


def clear_death_saves(room: Room, sheet_id: str, conditions: list[ConditionType]) -> list[ConditionType]:
    state = room.death_saves.pop(sheet_id, None)
    if state and state.addedUnconscious:
        return [c for c in conditions if c != ConditionType.UNCONSCIOUS]
    return list(conditions)


def _apply_zero_hp_rules(room: Room, target: CharacterSheet, resolution: RollResolution) -> str | None:
    conditions = resolution.targetConditions
    label = None
    updates = [u for u in resolution.sheetUpdates or [] if u.tokenId == target.tokenId]
    # Effect executions already resolved each HP change in order. Plain
    # damage and healing cards have no effect execution and resolve here.
    result = next((u.dyingResult for u in updates if u.dyingResult is not None), None)
    if result is not None:
        if result.dead:
            return f"{target.name} gains Dead"
        if result.progress:
            return f"{target.name} is unconscious · {result.progress.failures}/3 death save failures"
        return None
    if resolution.targetHp.current > 0 or ConditionType.DEAD in conditions:
        conditions = clear_death_saves(room, target.id, conditions)
    elif resolution.damageTaken > 0:
        state = room.death_saves.get(target.id, DeathSaves(addedUnconscious=ConditionType.UNCONSCIOUS not in conditions))
        result = damage_at_zero(state, resolution.damageTaken, target.hp.current, target.hp.temporary,
                                target.hp.max, bool(resolution.roll.criticalHit))
        if target.kind != TokenKind.CHARACTER or result.dead:
            room.death_saves.pop(target.id, None)
            conditions = normalize_conditions([*conditions, ConditionType.DEAD])
            label = f"{target.name} gains Dead"
        elif result.progress:
            room.death_saves[target.id] = result.progress
            conditions = normalize_conditions([*conditions, ConditionType.UNCONSCIOUS])
            label = f"{target.name} is unconscious · {result.progress.failures}/3 death save failures"
    from dnd_board.rules.shared.condition_effects import unconscious_posture

    conditions = unconscious_posture(conditions, target.suppressedConditions, target.conditionImmunities)
    resolution.targetConditions = conditions
    for update in updates:
        update.conditions = conditions
    return label


def _resolve_damage_triggered_condition_saves(
    room: Room,
    roll: RollPayload,
    target: CharacterSheet,
    resolution: RollResolution,
) -> Generator[object, bool, list[tuple[str, list[ConditionType], RollPayload]]]:
    from dnd_board.application.save_choice import choose_failure, voluntary_save

    if not _roll_can_apply_damage(roll) or not _damage_was_taken(target.hp, resolution.targetHp):
        return []
    removals = room.condition_removals.get(target.id, {})
    active_conditions = set(target.conditions)
    grouped_removals: dict[tuple[AbilityType, int, bool], list[ConditionType]] = {}
    for condition, removal in removals.items():
        if condition in active_conditions:
            grouped_removals.setdefault(
                (removal.savingThrow, removal.saveDc, removal.advantage),
                [],
            ).append(condition)

    outcomes: list[tuple[str, list[ConditionType], RollPayload]] = []
    for (saving_throw, save_dc, advantage), conditions in grouped_removals.items():
        condition_label = _text_list_label([enum_label(condition) for condition in conditions])
        forced_failure_conditions = condition_saving_throw_forced_failure_conditions(target, saving_throw)
        if not forced_failure_conditions and (yield from choose_failure(target, saving_throw, save_dc, condition_label)):
            outcomes.append((
                f"{target.name} voluntarily fails DC {save_dc} {enum_label(saving_throw)} save after damage. "
                f"{condition_label} remains",
                [],
                voluntary_save(target, saving_throw, save_dc, condition_label),
            ))
            continue
        response_roll = response_ability_roll(
            sheet=target,
            ability=saving_throw,
            action_id="damage-save",
            label=f"{enum_label(saving_throw)} Save",
            source_label="Damage",
            modifier=save_modifier(target, saving_throw),
            advantage=advantage,
            allow_circumstance=not forced_failure_conditions,
        )
        consume_circumstance(room, target, response_roll)
        advantage_label = roll_advantage_log_label(response_roll)
        forced_failure_label = (
            f" due to {_text_list_label([enum_label(condition) for condition in forced_failure_conditions])}"
            if forced_failure_conditions
            else ""
        )
        if not forced_failure_conditions and response_roll.total >= save_dc:
            outcomes.append(
                (
                    f"{target.name} passes DC {save_dc} {enum_label(saving_throw)} "
                    f"save{advantage_label} after taking damage and ends {condition_label}",
                    conditions,
                    response_roll,
                )
            )
        else:
            outcomes.append(
                (
                    f"{target.name} fails DC {save_dc} {enum_label(saving_throw)} "
                    f"save{advantage_label}{forced_failure_label} after taking damage; "
                    f"{condition_label} remains",
                    [],
                    response_roll,
                )
            )
    return outcomes


def _concentration_dc(damage_taken: int) -> int:
    return min(30, max(10, damage_taken // 2))


def _concentration_save(
    room: Room, target: CharacterSheet, source: CharacterSheet | None,
    triggering_roll: RollPayload, active: ActiveConcentration, dc: int,
) -> RollPayload:
    source_modifiers = (
        applicable_character_modifiers(
            source,
            CalculationType.CONCENTRATION_SAVE,
            ModifierScope.CAUSED_BY_OWNER,
            triggering_roll,
            target,
            source,
        )
        if source is not None
        else []
    )
    source_disadvantage = any(
        modifier.operation == ModifierOperation.DISADVANTAGE
        for _label, modifier in source_modifiers
    )
    owner_modifiers = applicable_character_modifiers(
        target,
        CalculationType.CONCENTRATION_SAVE,
        ModifierScope.OWNER,
        triggering_roll,
        target,
        source,
    )
    owner_advantage = any(
        modifier.operation == ModifierOperation.ADVANTAGE
        for _label, modifier in owner_modifiers
    )
    response_roll = response_ability_roll(
        sheet=target,
        ability=AbilityType.CONSTITUTION,
        action_id="concentration-save",
        label="Concentration Save",
        source_label=active.spellName,
        modifier=save_modifier(target, AbilityType.CONSTITUTION),
        modifier_target=RollModifierEffectTarget.SAVING_THROW,
        advantage=owner_advantage,
        disadvantage=source_disadvantage,
    )
    extra = active_roll_modifier_breakdown(
        target, RollModifierEffectTarget.CONCENTRATION_SAVE, AbilityType.CONSTITUTION,
    ) + exhaustion_d20_modifier_breakdown(target)
    adjustment = sum(part.value for part in extra)
    response_roll = replace(
        response_roll, modifierBreakdown=[*response_roll.modifierBreakdown, *extra],
        total=response_roll.total + adjustment, modifier=response_roll.modifier + adjustment,
        d20TestType=D20TestType.SAVING_THROW, automaticSaveFailure=False, testDifficultyClass=dc,
    )
    consume_circumstance(room, target, response_roll)
    if source_disadvantage or owner_advantage:
        response_roll = replace(
            response_roll,
            modifierBreakdown=[
                *response_roll.modifierBreakdown,
                *(
                    RollModifierBreakdown(label, 0, modifier.description)
                    for label, modifier in source_modifiers
                    if modifier.operation == ModifierOperation.DISADVANTAGE
                ),
                *(
                    RollModifierBreakdown(label, 0, modifier.description)
                    for label, modifier in owner_modifiers
                    if modifier.operation == ModifierOperation.ADVANTAGE
                ),
            ],
        )
    return response_roll


def _settle_concentration(
    room: Room, target: CharacterSheet, persistence: CharacterStatePersistence,
    save: RollPayload | None, interrupted: bool,
) -> str | None:
    active = room.active_concentrations.get(target.id)
    if not active:
        return None
    if interrupted:
        reason = f"{target.name} loses concentration"
    elif save is None:
        return None
    else:
        label = f"DC {save.testDifficultyClass} Concentration save{roll_advantage_log_label(save)}"
        if save.testSucceeded:
            return f"{target.name} passes {label} for {active.spellName}"
        failure = "voluntarily fails" if save.voluntarySaveFailure else "fails"
        reason = f"{target.name} {failure} {label}"
    removed = clear_active_concentration(room, target.id, persistence)
    removed_label = f" and removes {_text_list_label(removed)}" if removed else ""
    return f"{reason}; {active.spellName} ends{removed_label}"


def concentration_spell_for_roll(
    source: CharacterSheet | None,
    roll: RollPayload,
) -> SpellEntry | None:
    if source is None or roll.source.section != SheetSectionType.SPELLS:
        return None
    spell = spell_for_cast(source, roll.source.sourceId)
    return spell if spell is not None and spell.concentration else None


def _apply_resolved_conditions(
    room: Room,
    sheet_id: str,
    previous_conditions: list[ConditionType],
    conditions: list[ConditionType],
    roll: RollPayload,
    source: CharacterSheet | None,
    persistence: CharacterStatePersistence,
    *, changes, applied=None, saved=None, immunities=(),
) -> None:
    room.condition_overrides[sheet_id] = list(conditions)
    from dnd_board.rules.timed_spells import sync
    grants = dict.fromkeys(effect.condition for effect in changes if effect.operation == ConditionOperation.ADD)
    sync(room, sheet_id, conditions, grants=grants, roll=roll)
    active_conditions = set(conditions)
    durations = room.condition_durations.setdefault(sheet_id, {})
    removals = room.condition_removals.setdefault(sheet_id, {})
    for condition in list(durations):
        if condition not in active_conditions:
            durations.pop(condition, None)
    for condition in list(removals):
        if condition not in active_conditions:
            removals.pop(condition, None)
    for effect in changes:
        if effect.operation != ConditionOperation.ADD or effect.condition not in active_conditions:
            continue
        if effect.duration is not None:
            durations[effect.condition] = {
                EffectDurationType.UNTIL_SHORT_REST: ConditionDuration.UNTIL_SHORT_REST,
                EffectDurationType.UNTIL_LONG_REST: ConditionDuration.UNTIL_LONG_REST,
            }.get(effect.duration.durationType, ConditionDuration.MANUAL)
        ending = next(
            (
                ending
                for ending in effect.endingConditions
                if ending.endingCondition == EndingConditionType.TARGET_TAKES_DAMAGE
                and ending.savingThrow is not None
            ),
            None,
        )
        if ending is not None and roll.damageSaveDc is not None:
            removals[effect.condition] = ConditionRemovalSave(
                savingThrow=ending.savingThrow.ability,
                saveDc=roll.damageSaveDc,
                advantage=ending.advantage,
            )
    # A successful save cannot attach a new source to a pre-existing condition.
    active = room.active_concentrations.get(source.id) if source else None
    grant = active.movementSpell if active else None
    if grant and grant.castId == roll.id and grant.compelledCondition:
        if saved or grant.compelledCondition in immunities or (applied is not None and not any(
            isinstance(a.effect, ConditionChangeEffect) and a.effect.operation == ConditionOperation.ADD
            and a.effect.condition == grant.compelledCondition for a in applied
        )):
            source = None
    _record_active_concentration_conditions(
        room,
        source,
        sheet_id,
        previous_conditions,
        conditions,
        roll,
        persistence,
        grants,
    )
    persistence.persist_conditions(room.id, sheet_id, conditions)


def _record_active_concentration_conditions(
    room: Room,
    source: CharacterSheet | None,
    target_sheet_id: str,
    previous_conditions: list[ConditionType],
    conditions: list[ConditionType],
    roll: RollPayload,
    persistence: CharacterStatePersistence,
    grants,
) -> None:
    # Sustained areas start at declaration. A delayed strike never restarts one.
    if roll.areaStrike or roll.conjuredStrike or roll.repeatedAttack is not None:
        return
    spell = concentration_spell_for_roll(source, roll)
    if spell is None or source is None:
        return
    caster_sheet_id = source.id
    active = room.active_concentrations.get(caster_sheet_id)
    if active is not None and active.spellId != spell.id:
        clear_active_concentration(room, caster_sheet_id, persistence)
        active = None
    if active is None:
        active = ActiveConcentration(
            casterSheetId=caster_sheet_id,
            spellId=spell.id,
            spellName=enum_label(spell.name),
            conditionSources=[],
        )
        room.active_concentrations[caster_sheet_id] = active
    active_conditions = set(conditions)
    previous_condition_set = set(previous_conditions)
    existing_source_keys = {
        (source_record.targetSheetId, source_record.condition)
        for source_record in active.conditionSources
    }
    for condition in grants:
        if condition not in active_conditions:
            continue
        source_key = (target_sheet_id, condition)
        if source_key in existing_source_keys:
            continue
        active.conditionSources.append(
            ActiveConditionSource(
                targetSheetId=target_sheet_id,
                condition=condition,
                spellId=spell.id,
                casterSheetId=caster_sheet_id,
                wasAlreadyActive=condition in previous_condition_set and not any(
                    prior.targetSheetId == target_sheet_id and prior.condition == condition and not prior.wasAlreadyActive
                    for other in room.active_concentrations.values() for prior in other.conditionSources
                ),
            )
        )


def _roll_can_apply_damage(roll: RollPayload) -> bool:
    if roll.resolution == RollResolutionMode.APPLY_DAMAGE:
        return True
    return roll.pendingEffect is not None and first_damage_effect(roll.pendingEffect) is not None


def _hit_point_damage_taken(before: HitPoints, after: HitPoints) -> int:
    return max(0, before.current - after.current) + max(0, before.temporary - after.temporary)


def _damage_was_taken(before: HitPoints, after: HitPoints) -> bool:
    return after.current < before.current or after.temporary < before.temporary


def _dedupe_response_rolls(response_rolls: list[RollPayload]) -> list[RollPayload]:
    deduped: list[RollPayload] = []
    seen: set[str] = set()
    for response_roll in response_rolls:
        if response_roll.id in seen:
            continue
        seen.add(response_roll.id)
        deduped.append(response_roll)
    return deduped


def _text_list_label(values: list[str]) -> str:
    if len(values) <= 1:
        return values[0] if values else ""
    return f"{', '.join(values[:-1])}, and {values[-1]}"


def _roll_queue_key(roll: RollPayload) -> tuple[str, str, str, str]:
    return roll.queue_key()
