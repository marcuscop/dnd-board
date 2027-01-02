from __future__ import annotations

import random
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from enum import StrEnum
from time import time_ns
from typing import Any, TYPE_CHECKING

from dnd_board.rules.shared.check_senses import CheckSenses
from dnd_board.rules.loading import fired_weapon
from dnd_board.application import ammunition, flurry
from dnd_board.rules.martial_arts import FLURRY, bonus_strike
from dnd_board.application.save_choice import SaveRequest, offer_save, voluntary_save
from dnd_board.application.history import log_outcome
from dnd_board.application.inspiration import Resume, offer_inspiration, offer_outgoing_inspiration, single_die
from dnd_board.rules.dying import death_save, DeathSaves, stabilize
from dnd_board.rules.shared.condition_effects import normalize_conditions
from dnd_board.application.resource_service import (
    SpellSlotLimitError, check_cast_payment, payable_resource_costs, spend_sheet_resources,
    validate_resource_payment, resolved_resource_costs,
)
from dnd_board.application.resolution_interactions import resolution_prompt_for_d20_test, spell_interrupt_prompt
from dnd_board.application.encounter_service import authorize_action, commit_action_authorization
from dnd_board.application.room_state import Player, Room
from dnd_board.rules.shared.tool_types import SELECTABLE_TOOL_TYPES, ToolType
from dnd_board.character_sheet import (
    Cover,
    ActivationTiming,
    AttackActionType,
    AbilityRollType,
    TokenKind,
    D20TestType, condition_d20_roll, d20_sources, matching_circumstance,
    AbilityType,
    CharacterSheet, PartyMemberSheet,
    ConditionType,
    DiceType,
    DamageType,
    CheckBonus,
    RollModifierBreakdown,
    RollModifierEffectTarget,
    RollPayload,
    RollLogEntry,
    RollLogEntryType,
    RollResolution,
    RollResolutionMode,
    RollSource,
    SheetSectionType,
    SkillType,
    SpellSaveOutcome,
    SpellComponent, SpellEntry, SpellId,
    spell_cast_key,
    TimeEconomy,
    active_roll_modifier_breakdown,
    ability_modifier,
    armor_training_disadvantage_sources,
    condition_saving_throw_advantage_conditions,
    condition_saving_throw_disadvantage_conditions,
    condition_saving_throw_forced_failure_conditions,
    creature_type_list_label,
    enum_key,
    enum_label,
    enum_value,
    build_ability_check_roll_payload,
    build_combined_attack_roll_payload,
    build_damage_roll_payload,
    build_roll_action_payload,
    build_saving_throw_roll_payload,
    build_spell_attack_roll_payload,
    build_spell_condition_roll_payload,
    build_spell_damage_roll_payload,
    build_spell_healing_roll_payload,
    build_spell_temporary_hit_points_roll_payload,
    roll_log_entry_to_dict,
    roll_payload_to_dict,
    roll_resolution_to_dict,
    resolution_interceptor_prompt_to_dict,
    sanitize_identifier,
    untrained_worn_armor,
    weapon_attack_is_wielded,
)
from dnd_board.rules.shared.weapon_effects import (
    build_bound_weapon_attack_payload,
    build_bound_weapon_spell_attack_payload,
    build_bound_weapon_spell_effect_payload,
    eligible_weapon_attacks,
    weapon_selection_effect,
)
from dnd_board.rules.shared.character_effects import (
    activated_effect_node,
    added_condition_types,
    character_allocation_value,
    direct_damage_action_at,
    first_attack_roll_effect,
    ongoing_effects_after_ending,
    scaled_instance_count,
)
from dnd_board.rules.shared.condition_effects import (
    action_failure_chance, casting_restriction,
    activation_blocking_condition,
    conditions_ending_on_event,
)
from dnd_board.rules.shared.effects import CalculationType, ChoiceEffect, EndingConditionType, RepeatedEffect, ResolutionEventType
from dnd_board.rules.shared.resources import (
    CASTING_SLOT_IDS, InsufficientResourceError,
    allows_slot_instead, spell_slot_level,
    ResourceCost,
    ResourceId,
    ResourceUpdate,
)
from dnd_board.rules.metamagic import QUICKENED_KEY_PREFIX, quickened_variant
from dnd_board.rules.encounter import (
    record_spell_cast, spell_timing_blocker,
    ActionCategory, ActivationKey, ActivationKind, interaction_usage_allowed, record_interaction_usage,
)

if TYPE_CHECKING:
    from dnd_board.application.character_state_service import CharacterStatePersistence


@dataclass(frozen=True)
class ActionOperations:
    all_sheets: Callable[[Room], list[CharacterSheet]]
    inventory: Callable[[Room, str], PartyMemberSheet]
    state_persistence: CharacterStatePersistence
    save: Callable[[Room], None]
    broadcast: Callable[[Room, dict[str, Any]], Awaitable[None]]
    broadcast_room: Callable[[Room], Awaitable[None]]
    broadcast_sheets: Callable[[Room], Awaitable[None]]
    history_limit: int


class ActionServiceError(Exception):
    def __init__(self, status_code: int, detail: str) -> None:
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class SpellRollType(StrEnum):
    HEALING = "healing"
    TEMPORARY_HIT_POINTS = "temporaryHitPoints"
    EFFECT = "effect"


def consume_circumstance(room: Room, sheet: CharacterSheet, roll: RollPayload | None) -> None:
    # A response can lead to more rolls on the same projected character.
    if roll is not None and roll.circumstance is not None:
        if room.circumstances.get(sheet.id) is roll.circumstance:
            room.circumstances.pop(sheet.id)
        sheet.circumstance = room.circumstances.get(sheet.id)


def response_ability_roll(
    *,
    sheet: CharacterSheet,
    ability: AbilityType,
    action_id: str,
    label: str,
    source_label: str,
    modifier: int,
    advantage: bool = False,
    disadvantage: bool = False,
    advantage_conditions: list[ConditionType] | None = None,
    disadvantage_conditions: list[ConditionType] | None = None,
    saving_throw_conditions: bool = True,
    allow_circumstance: bool = True,
    modifier_target: RollModifierEffectTarget = RollModifierEffectTarget.SAVING_THROW,
    pending_conditions: list[ConditionType] | None = None,
) -> RollPayload:
    if saving_throw_conditions:
        advantage_conditions = (advantage_conditions or []) + condition_saving_throw_advantage_conditions(
            sheet,
            ability,
            pending_conditions,
        )
        disadvantage_conditions = (disadvantage_conditions or []) + condition_saving_throw_disadvantage_conditions(
            sheet,
            ability,
        )
    else:
        from dnd_board.character_sheet import (
            condition_ability_check_advantage_conditions, condition_ability_check_disadvantage_conditions,
        )
        advantage_conditions = (advantage_conditions or []) + condition_ability_check_advantage_conditions(sheet, ability)
        disadvantage_conditions = (disadvantage_conditions or []) + condition_ability_check_disadvantage_conditions(sheet, ability)
    disadvantage_sources = armor_training_disadvantage_sources(sheet, ability)
    from dnd_board.character_sheet import dodge_save_bonus

    dodge = dodge_save_bonus(sheet, ability) if saving_throw_conditions else None
    kind = D20TestType.SAVING_THROW if saving_throw_conditions else D20TestType.ABILITY_CHECK
    ruling = matching_circumstance(sheet, kind) if allow_circumstance else None
    positive, negative = d20_sources(
        advantage or bool(advantage_conditions) or bool(dodge),
        disadvantage or bool(disadvantage_conditions or disadvantage_sources), ruling,
    )
    dice, die_roll, die = condition_d20_roll(extra_advantage=positive, extra_disadvantage=negative)
    created_at = time_ns()
    modifier_breakdown = [RollModifierBreakdown(source=label, value=modifier)] if modifier else []
    if dodge:
        modifier_breakdown.append(dodge)
    if saving_throw_conditions:
        from dnd_board.character_sheet import active_cover_conditions, cover_saving_throw_bonus_breakdown
        modifier_breakdown.extend(cover_saving_throw_bonus_breakdown(active_cover_conditions(sheet), ability))
    modifier_breakdown.extend(active_roll_modifier_breakdown(sheet, modifier_target, ability))
    total_modifier = sum(part.value for part in modifier_breakdown)
    return RollPayload(
        id=f"roll-{created_at}",
        sheetId=sheet.id,
        tokenId=sheet.tokenId,
        roller=sheet.owner,
        source=RollSource(
            section=SheetSectionType.ABILITY_SCORES,
            sourceId=enum_key(ability),
            actionId=action_id,
        ),
        sourceLabel=source_label,
        resolution=RollResolutionMode.NONE,
        label=label,
        iconUrl=None,
        dice=dice,
        diceType=DiceType.D20,
        die=die, circumstance=ruling, d20Advantage=positive, d20Disadvantage=negative,
        modifier=total_modifier,
        modifierBreakdown=modifier_breakdown,
        total=die_roll + total_modifier,
        createdAt=created_at,
        advantageConditions=advantage_conditions or None,
        disadvantageConditions=disadvantage_conditions or None,
        disadvantageSources=disadvantage_sources or None,
    )


def roll_advantage_log_label(roll: RollPayload) -> str:
    if roll.die == "2d20kh1":
        return " with Advantage"
    if roll.die == "2d20kl1":
        return " with Disadvantage"
    return ""


def ability_check_modifier(sheet: CharacterSheet, ability: AbilityType) -> int:
    return ability_modifier(getattr(sheet.abilityScores, enum_key(ability)))


def skill_modifier(sheet: CharacterSheet, skill_name: str, fallback_ability: AbilityType) -> int:
    skill = next((candidate for candidate in sheet.skills if candidate.name == skill_name), None)
    return skill.modifier if skill is not None else ability_check_modifier(sheet, fallback_ability)


def save_modifier(sheet: CharacterSheet, ability: AbilityType) -> int:
    saving_throw = next((save for save in sheet.savingThrows if save.ability == ability), None)
    modifier = ability_check_modifier(sheet, ability)
    if saving_throw is not None and saving_throw.proficient:
        modifier += sheet.proficiencyBonus
    return modifier


def resolve_damage_save_for_roll(
    roll: RollPayload,
    target: CharacterSheet,
    *, voluntary_failure: bool = False, hide_source: bool = False,
) -> tuple[str | None, RollPayload | None, RollPayload]:
    if (
        (roll.resolution != RollResolutionMode.APPLY_DAMAGE and roll.pendingEffect is None)
        or roll.damageSavingThrow is None
        or roll.damageSaveDc is None
        or roll.damageSaveOutcome is None
        or roll.damageSaveOutcome == SpellSaveOutcome.NONE
    ):
        return None, None, roll
    if roll.damageSaveSucceeded is not None:
        return _previous_save_outcome(roll, target)

    if roll.ignoresSaveCover:
        target = replace(target, directionalCover=Cover.CLEAR)
    disadvantage = _damage_save_disadvantage_applies(roll, target)
    source_label = "Saving throw" if hide_source else roll.label
    response_roll = voluntary_save(
        target, roll.damageSavingThrow, roll.damageSaveDc, source_label,
    ) if voluntary_failure else response_ability_roll(
        sheet=target,
        ability=roll.damageSavingThrow,
        action_id="save",
        label=f"{enum_label(roll.damageSavingThrow)} Save",
        source_label=source_label,
        modifier=save_modifier(target, roll.damageSavingThrow),
        disadvantage=disadvantage,
        pending_conditions=added_condition_types(roll.pendingEffect),
        allow_circumstance=damage_save_can_succeed(roll, target),
    )
    save_label = " (voluntary failure)" if voluntary_failure else roll_advantage_log_label(response_roll)
    forced_failure = _damage_save_forced_failure_applies(roll, target)
    forced_failure_conditions = condition_saving_throw_forced_failure_conditions(
        target,
        roll.damageSavingThrow,
    )
    forced_failure_label = _damage_save_forced_failure_label(
        target,
        forced_failure,
        forced_failure_conditions,
    )
    if voluntary_failure or forced_failure or forced_failure_conditions or response_roll.total < roll.damageSaveDc:
        return (
            f"{target.name} fails DC {roll.damageSaveDc} {enum_label(roll.damageSavingThrow)} "
            f"save{save_label}{forced_failure_label}",
            response_roll,
            replace(roll, damageSaveSucceeded=False),
        )
    if roll.damageSaveOutcome == SpellSaveOutcome.HALF_DAMAGE:
        return (
            f"{target.name} passes DC {roll.damageSaveDc} {enum_label(roll.damageSavingThrow)} "
            f"save{save_label} for half damage",
            response_roll,
            replace(roll, damageSaveSucceeded=True),
        )
    if roll.damageSaveOutcome == SpellSaveOutcome.NEGATES:
        return (
            f"{target.name} passes DC {roll.damageSaveDc} {enum_label(roll.damageSavingThrow)} "
            f"save{save_label} and takes no damage",
            response_roll,
            replace(roll, total=0, damageComponents=None, damageSaveSucceeded=True),
        )
    return (
        f"{target.name} passes DC {roll.damageSaveDc} {enum_label(roll.damageSavingThrow)} "
        f"save{save_label}",
        response_roll,
        replace(roll, damageSaveSucceeded=True),
    )


def resolve_damage_save_prompt_against_target(
    roll: RollPayload,
    target: CharacterSheet,
    *, voluntary_failure: bool = False, hide_source: bool = False,
) -> RollResolution:
    assert roll.damageSavingThrow is not None
    assert roll.damageSaveDc is not None
    if roll.ignoresSaveCover:
        target = replace(target, directionalCover=Cover.CLEAR)
    disadvantage = _damage_save_disadvantage_applies(roll, target)
    source_label = "Saving throw" if hide_source else roll.sourceLabel
    response_roll = voluntary_save(
        target, roll.damageSavingThrow, roll.damageSaveDc, source_label,
    ) if voluntary_failure else response_ability_roll(
        sheet=target,
        ability=roll.damageSavingThrow,
        action_id="save",
        label=f"{enum_label(roll.damageSavingThrow)} Save",
        source_label=source_label,
        modifier=save_modifier(target, roll.damageSavingThrow),
        disadvantage=disadvantage,
        pending_conditions=added_condition_types(roll.pendingEffect),
        allow_circumstance=damage_save_can_succeed(roll, target),
    )
    save_label = " (voluntary failure)" if voluntary_failure else roll_advantage_log_label(response_roll)
    forced_failure = _damage_save_forced_failure_applies(roll, target)
    forced_failure_conditions = condition_saving_throw_forced_failure_conditions(
        target,
        roll.damageSavingThrow,
    )
    forced_failure_label = _damage_save_forced_failure_label(
        target,
        forced_failure,
        forced_failure_conditions,
    )
    if voluntary_failure or forced_failure or forced_failure_conditions or response_roll.total < roll.damageSaveDc:
        outcome = (
            f"{target.name} fails DC {roll.damageSaveDc} {enum_label(roll.damageSavingThrow)} "
            f"save{save_label}{forced_failure_label}; resolve failed-save damage/effects next"
        )
    else:
        outcome = (
            f"{target.name} passes DC {roll.damageSaveDc} {enum_label(roll.damageSavingThrow)} "
            f"save{save_label}; resolve passed-save damage/effects next"
        )
    return RollResolution(
        id=f"resolution-{time_ns()}",
        roll=response_roll,
        targetSheetId=target.id,
        targetTokenId=target.tokenId,
        targetName=target.name,
        targetArmorClass=target.armorClass,
        targetHp=target.hp,
        targetConditions=target.conditions,
        outcome=outcome,
        createdAt=time_ns(),
    )


def _previous_save_outcome(
    roll: RollPayload,
    target: CharacterSheet,
) -> tuple[str, None, RollPayload]:
    assert roll.damageSavingThrow is not None
    assert roll.damageSaveDc is not None
    if not roll.damageSaveSucceeded:
        return (
            f"{target.name} previously failed the DC {roll.damageSaveDc} "
            f"{enum_label(roll.damageSavingThrow)} save",
            None,
            roll,
        )
    if roll.damageSaveOutcome == SpellSaveOutcome.HALF_DAMAGE:
        return (
            f"{target.name} previously passed the DC {roll.damageSaveDc} "
            f"{enum_label(roll.damageSavingThrow)} save for half damage",
            None,
            replace(roll, damageSaveSucceeded=True),
        )
    if roll.damageSaveOutcome == SpellSaveOutcome.NEGATES:
        return (
            f"{target.name} previously passed the DC {roll.damageSaveDc} "
            f"{enum_label(roll.damageSavingThrow)} save and takes no damage",
            None,
            replace(roll, total=0, damageComponents=None, damageSaveSucceeded=True),
        )
    return (
        f"{target.name} previously passed the DC {roll.damageSaveDc} "
        f"{enum_label(roll.damageSavingThrow)} save",
        None,
        replace(roll, damageSaveSucceeded=True),
    )


def _damage_save_disadvantage_applies(roll: RollPayload, target: CharacterSheet) -> bool:
    return bool(
        roll.damageSaveDisadvantageCreatureTypes
        and set(roll.damageSaveDisadvantageCreatureTypes).intersection(target.creatureTypes)
    )


def _damage_save_forced_failure_applies(roll: RollPayload, target: CharacterSheet) -> bool:
    return bool(
        roll.damageSaveForcedFailureCreatureTypes
        and set(roll.damageSaveForcedFailureCreatureTypes).intersection(target.creatureTypes)
    )


def damage_save_can_succeed(roll: RollPayload, target: CharacterSheet) -> bool:
    return not _damage_save_forced_failure_applies(roll, target) and not bool(
        condition_saving_throw_forced_failure_conditions(target, roll.damageSavingThrow)
    )


def _damage_save_forced_failure_label(
    target: CharacterSheet,
    creature_type_forced_failure: bool,
    condition_forced_failures: list[ConditionType],
) -> str:
    labels = []
    if creature_type_forced_failure:
        labels.append(creature_type_list_label(target.creatureTypes))
    labels.extend(enum_label(condition) for condition in condition_forced_failures)
    return f" due to {_text_list_label(labels)}" if labels else ""


def _text_list_label(values: list[str]) -> str:
    if len(values) <= 1:
        return values[0] if values else ""
    return f"{', '.join(values[:-1])}, and {values[-1]}"


def check_bonus_strike(sheet, attack=None):
    if not bonus_strike(sheet, attack):
        raise ActionServiceError(409, "Bonus Unarmed Strike requires Martial Arts and an eligible strike")


async def create_attack_action(
    room: Room,
    player: Player,
    sheet: CharacterSheet,
    attack_id: str,
    operations: ActionOperations,
    *,
    damage_only: bool = False,
    weapon_option: str | None = None,
    turn_id: str | None = None,
    bonus: bool = False,
    sequence: str | None = None,
) -> dict[str, Any]:
    attack = find_attack(sheet, attack_id, damage_only=damage_only)
    sequence_key = flurry.key(sheet, sequence, bonus, attack) if sequence is not None else None
    if sequence_key and (damage_only or not room.selection or room.selection.actor != sheet.id):
        raise ActionServiceError(409, "Choose a target for this Flurry strike")
    if bonus:
        if damage_only:
            raise ActionServiceError(400, "Choose a combined attack")
        check_bonus_strike(sheet, attack)
    if weapon_option and weapon_option.startswith("bond-"):
        from dnd_board.application.weapon_bonds import select_attack
        attack = select_attack(sheet, attack, weapon_option)
        weapon_option = None
    return await _create_attack_action_for(
        room,
        player,
        sheet,
        attack,
        operations,
        damage_only=damage_only,
        bonus=bonus,
        sequence_key=sequence_key,
        weapon_option=weapon_option,
        turn_id=turn_id,
    )


async def _create_attack_action_for(
    room: Room,
    player: Player,
    sheet: CharacterSheet,
    attack,
    operations: ActionOperations,
    *,
    damage_only: bool = False,
    bonus: bool = False,
    sequence_key: ActivationKey | None = None,
    improvised: bool = False,
    weapon_option: str | None = None,
    turn_id: str | None = None,
) -> dict[str, Any]:
    if not weapon_attack_is_wielded(sheet, attack):
        raise ActionServiceError(409, f"{attack.name} is not currently wielded")
    if weapon_option is not None and not any(
        enum_key(option.id) == weapon_option
        for option in attack.weaponAttackOptions or []
    ):
        raise ActionServiceError(400, "Invalid weapon attack option")
    from dnd_board.application import weapon_range

    missed, long_range = (None, False) if damage_only else weapon_range.selected(room, sheet, player, attack, weapon_option)
    label = "Damage Roll" if damage_only else "Attack Roll"
    activation = None if damage_only else attack.activation
    if bonus or sequence_key:
        activation = TimeEconomy.BONUS_ACTION
    attack_activation_key = sequence_key if bonus or sequence_key else ActivationKey(ActivationKind.ATTACK_ACTION, "attack")
    ammo = None if damage_only else ammunition.prepare(sheet, attack, weapon_option, improvised=improvised)
    loading = None if damage_only else fired_weapon(sheet, attack, weapon_option, improvised=improvised)
    part = sheet.flurry.strike - 1 if sequence_key else None
    await assert_activation_allowed(
        room,
        sheet,
        player,
        activation,
        attack.name,
        label,
        operations,
        ActionCategory.ATTACK,
        turn_id,
        activation_key=attack_activation_key, part_id=part, loading=loading,
    )
    try:
        if missed:
            payload = missed
        elif damage_only:
            payload = build_damage_roll_payload(sheet, player.player_key, attack, weapon_option)
        else:
            payload = build_combined_attack_roll_payload(sheet, player.player_key, attack, weapon_option, long_range=long_range)
        if improvised:
            payload.improvisedAttack = replace(attack, mechanics=None)
        if bonus or sequence_key:
            prefix = flurry.label(sheet) if sequence_key else "Bonus Action"
            payload = replace(payload, attackActivation=activation, sourceLabel=f"{prefix} · {payload.sourceLabel}")
    except ValueError as error:
        raise ActionServiceError(400, str(error)) from error
    costs = FLURRY.costs if sequence_key else attack.resourceCosts
    if damage_only:
        shot_costs = ammunition.tracker_costs(attack)
        costs = tuple(c for c in costs if c not in shot_costs)
    await consume_action_resources(
        room,
        sheet,
        player,
        costs,
        payload,
        operations,
        ammo=ammo,
        activation=activation,
        category=ActionCategory.ATTACK,
        turn_id=turn_id,
        activation_instances=sheet.flurry.total if sequence_key else 1 if bonus else character_allocation_value(
            sheet,
            CalculationType.ATTACKS_PER_ACTION,
            participant_sheets=operations.all_sheets(room),
        ),
        activation_key=attack_activation_key, part_id=part, loading=loading,
    )
    return await store_outgoing_roll(room, sheet, payload, operations)


def bound_weapon_selection(sheet, entry, attack_id):
    mechanics = entry.mechanics
    if not mechanics or any(sanitize_identifier(enum_key(a.id)) == sanitize_identifier(attack_id)
                            for a in entry.rollActions or ()):
        return None
    return next((
        (index, attack)
        for index, root in enumerate(mechanics.activatedEffects)
        if (found := weapon_selection_effect(root)) is not None
        for attack in eligible_weapon_attacks(sheet, found[1].eligibility)
        if attack.id == attack_id
    ), None)


async def create_bound_weapon_ability_action(
    room: Room,
    player: Player,
    sheet: CharacterSheet,
    entry,
    attack_id: str,
    operations: ActionOperations,
    turn_id: str | None,
    weapon_option: str | None,
) -> dict[str, Any]:
    mechanics = entry.mechanics
    selection = bound_weapon_selection(sheet, entry, attack_id)
    if selection is None:
        raise ActionServiceError(404, "Ability attack not found")
    effect_index, attack = selection
    if not weapon_attack_is_wielded(sheet, attack):
        raise ActionServiceError(409, "Weapon is not currently wielded")
    bond = None
    if weapon_option and weapon_option.startswith("bond-"):
        from dnd_board.application.weapon_bonds import select_attack
        bond = select_attack(sheet, attack, weapon_option)
    elif weapon_option is not None and not any(
        enum_key(o.id) == weapon_option for o in attack.weaponAttackOptions or ()
    ):
        raise ActionServiceError(400, "Invalid weapon attack option")
    ammo = ammunition.prepare(sheet, bond or attack, None if bond else weapon_option)
    loading = fired_weapon(sheet, bond or attack, None if bond else weapon_option)
    await assert_activation_allowed(
        room,
        sheet,
        player,
        entry.activation,
        entry.name,
        "Attack Roll",
        operations,
        ActionCategory.ATTACK,
        turn_id,
        loading=loading,
        activation_key=ActivationKey(ActivationKind.ATTACK_ACTION, "attack"),
    )
    from dnd_board.application import weapon_range

    missed, long_range = weapon_range.selected(room, sheet, player, bond or attack, None if bond else weapon_option)
    try:
        payload = build_bound_weapon_attack_payload(
            sheet,
            player.player_key,
            mechanics,
            effect_index,
            attack_id,
            None,
            source=RollSource(SheetSectionType.ABILITIES, entry.id, f"weapon-attack-{effect_index}"),
            source_label=entry.name,
            label=entry.name,
            automatic_miss=missed, long_range=long_range,
            weapon_option=None if bond else weapon_option,
            bonded_attack=bond,
        )
    except ValueError as error:
        raise ActionServiceError(400, str(error)) from error
    resource_costs = (
        *((ResourceCost(entry.resourceId),) if entry.resourceId is not None else ()),
        *attack.resourceCosts,
    )
    await consume_action_resources(
        room,
        sheet,
        player,
        resource_costs,
        payload,
        operations,
        activation=entry.activation, ammo=ammo,
        category=ActionCategory.ATTACK,
        turn_id=turn_id,
        activation_instances=character_allocation_value(
            sheet,
            CalculationType.ATTACKS_PER_ACTION,
            participant_sheets=operations.all_sheets(room),
        ),
        loading=loading,
        activation_key=ActivationKey(ActivationKind.ATTACK_ACTION, "attack"),
    )
    return await store_outgoing_roll(room, sheet, payload, operations)


async def create_spell_attack_action(
    room: Room,
    player: Player,
    sheet: CharacterSheet,
    spell_id: str,
    spell_slot_level: int | None,
    operations: ActionOperations,
    turn_id: str | None = None,
) -> dict[str, Any]:
    spell = find_spell(sheet, spell_id)
    validate_spell_slot_level(sheet, spell, spell_slot_level)
    if spell.mechanics and spell.mechanics.repeatedAttack:
        raise ActionServiceError(409, "Use the combined melee spell attack")
    if spell.mechanics is None or not any(
        first_attack_roll_effect(effect) is not None
        for effect in spell.mechanics.activatedEffects
    ):
        raise ActionServiceError(404, "Spell attack not found")
    await assert_activation_allowed(
        room,
        sheet,
        player,
        spell.castingTime,
        enum_label(spell.name),
        "Spell Attack",
        operations,
        ActionCategory.MAGIC,
        turn_id,
    )
    await assert_spell_cast_allowed(room, sheet, player, spell, operations, spell_slot_level)
    try:
        payload = build_spell_attack_roll_payload(sheet, player.player_key, spell)
    except ValueError as error:
        raise ActionServiceError(400, str(error)) from error
    return await _declare_spell(room, sheet, player, spell, payload, spell_slot_level, operations, turn_id)


async def create_bound_weapon_spell_action(
    room: Room,
    player: Player,
    sheet: CharacterSheet,
    spell_id: str,
    effect_index: int,
    equipment_instance_id: str,
    choice_index: int | None,
    operations: ActionOperations,
    turn_id: str | None = None,
) -> dict[str, Any]:
    spell = find_spell(sheet, spell_id)
    validate_spell_slot_level(sheet, spell, None)
    await assert_activation_allowed(
        room,
        sheet,
        player,
        spell.castingTime,
        enum_label(spell.name),
        "Bound Weapon Attack",
        operations,
        ActionCategory.MAGIC,
        turn_id,
    )
    await assert_spell_cast_allowed(room, sheet, player, spell, operations, None)
    from dnd_board.application import weapon_range

    missed, long_range = None, False
    weapon = next((a for a in sheet.attacks if a.id == equipment_instance_id), None)
    ammo = ammunition.prepare(sheet, weapon) if weapon else None
    if weapon:
        missed, long_range = weapon_range.selected(room, sheet, player, weapon, None)
    try:
        payload = build_bound_weapon_spell_attack_payload(
            sheet,
            player.player_key,
            spell,
            effect_index,
            equipment_instance_id,
            choice_index,
            automatic_miss=missed, long_range=long_range,
        )
    except ValueError as error:
        await log_blocked_roll(
            room,
            sheet,
            player,
            enum_label(spell.name),
            "Bound Weapon Attack",
            str(error),
            operations,
        )
        raise ActionServiceError(400, str(error)) from error
    return await _declare_spell(
        room, sheet, player, spell, payload, None, operations, turn_id,
        ammo=ammo, shot_costs=ammunition.tracker_costs(weapon) if weapon else (),
    )


async def create_spell_damage_action(
    room: Room,
    player: Player,
    sheet: CharacterSheet,
    spell_id: str,
    effect_index: int,
    spell_slot_level: int | None,
    instance_index: int | None,
    damage_save_succeeded: bool | None,
    choice_index: int | None,
    operations: ActionOperations,
    turn_id: str | None = None,
) -> dict[str, Any]:
    spell = find_spell(sheet, spell_id)
    validate_spell_slot_level(sheet, spell, spell_slot_level)
    recurring = spell.mechanics and spell.mechanics.repeatedAttack
    if recurring and recurring.opening:
        raise ActionServiceError(409, "Confirm placement and choose a target in Quick action")
    if recurring and spell.resourceId and spell_slot_level is not None and not allows_slot_instead(spell.resourceId):
        raise ActionServiceError(409, "This preparation cannot use a slot")
    activation_instances = _spell_effect_instance_count(
        sheet, spell, effect_index, spell_slot_level, choice_index
    )
    if activation_instances > 1:
        if instance_index is None:
            instance_index = 0
        if spell_slot_level is None and any(cost.resource == ResourceId.SPELL_SLOT for cost in spell.resourceCosts or ()):
            spell_slot_level = spell.level
    activation_key = _spell_activation_key(
        spell_cast_key(sheet, spell), effect_index, spell_slot_level, choice_index, uses_pact_slot(spell),
    )
    activation_authorization = await assert_activation_allowed(
        room,
        sheet,
        player,
        spell.castingTime,
        enum_label(spell.name),
        "Spell Damage",
        operations,
        ActionCategory.MAGIC,
        turn_id,
        activation_key=activation_key,
        part_id=instance_index,
    )
    if activation_authorization.activeAction is None:
        await assert_spell_cast_allowed(room, sheet, player, spell, operations, spell_slot_level)
    try:
        payload = build_spell_damage_roll_payload(
            sheet,
            player.player_key,
            spell,
            effect_index,
            spell_slot_level,
            instance_index,
            damage_save_succeeded,
            choice_index,
        )
    except ValueError as error:
        raise ActionServiceError(404, str(error)) from error
    if recurring:
        from dnd_board.application.repeated_attacks import cast
        return await cast(room, player, sheet, spell, spell_slot_level, turn_id, operations, payload)
    return await _declare_spell(
        room,
        sheet,
        player,
        spell,
        payload,
        spell_slot_level,
        operations,
        turn_id,
        continuation=activation_authorization.activeAction is not None,
        activation_instances=activation_instances,
        activation_key=activation_key,
        part_id=instance_index,
    )


async def create_spell_simple_action(
    room: Room,
    player: Player,
    sheet: CharacterSheet,
    spell_id: str,
    effect_index: int,
    spell_slot_level: int | None,
    operations: ActionOperations,
    *,
    action_type: SpellRollType,
    dash_mode=None, components_confirmed: bool = False,
    choice_index: int | None = None,
    equipment_instance_id: str | None = None,
    turn_id: str | None = None,
) -> dict[str, Any]:
    spell = find_spell(sheet, spell_id)
    validate_spell_slot_level(sheet, spell, spell_slot_level)
    if spell.mechanics and spell.mechanics.repeatedAttack:
        raise ActionServiceError(409, "Use the combined melee spell attack")
    movement_spell = spell.mechanics and spell.mechanics.bonusMovementActions
    if movement_spell and (action_type != SpellRollType.EFFECT or effect_index or choice_index is not None or equipment_instance_id is not None):
        raise ActionServiceError(400, "Use the movement spell casting control")
    if not movement_spell and (dash_mode is not None or components_confirmed):
        raise ActionServiceError(400, "This spell does not grant a movement action")
    labels = {
        SpellRollType.HEALING: "Spell Healing",
        SpellRollType.TEMPORARY_HIT_POINTS: "Temporary Hit Points",
        SpellRollType.EFFECT: "Spell Effect",
    }
    await assert_activation_allowed(
        room,
        sheet,
        player,
        spell.castingTime,
        enum_label(spell.name),
        labels[action_type],
        operations,
        ActionCategory.MAGIC,
        turn_id,
    )
    await assert_spell_cast_allowed(room, sheet, player, spell, operations, spell_slot_level)
    if movement_spell:
        from dnd_board.application.movement import cast_movement_spell
        return await cast_movement_spell(room, player, sheet, spell, spell_slot_level, turn_id,
                                         dash_mode, components_confirmed, operations)
    try:
        if action_type == SpellRollType.HEALING:
            payload = build_spell_healing_roll_payload(
                sheet,
                player.player_key,
                spell,
                effect_index,
                spell_slot_level,
            )
        elif action_type == SpellRollType.TEMPORARY_HIT_POINTS:
            payload = build_spell_temporary_hit_points_roll_payload(
                sheet,
                player.player_key,
                spell,
                effect_index,
                spell_slot_level,
            )
        else:
            payload = (
                build_bound_weapon_spell_effect_payload(
                    sheet,
                    player.player_key,
                    spell,
                    effect_index,
                    equipment_instance_id,
                )
                if equipment_instance_id is not None
                else build_spell_condition_roll_payload(
                    sheet,
                    player.player_key,
                    spell,
                    effect_index,
                    choice_index,
                )
            )
    except ValueError as error:
        if equipment_instance_id is not None:
            await log_blocked_roll(
                room,
                sheet,
                player,
                enum_label(spell.name),
                labels[action_type],
                str(error),
                operations,
            )
        raise ActionServiceError(400 if equipment_instance_id is not None else 404, str(error)) from error
    if spell.targeting.reactionGroup or spell.targeting.willingTouchesPerLevel:
        # Only the predeclared selection can apply this casting to several recipients.
        from dnd_board.rules.timed_spells import duration
        from dnd_board.rules.shared.character_effects import added_condition_types
        payload.singleAssignment = True
        for condition in added_condition_types(payload.pendingEffect):
            if rounds := duration(condition):
                payload.timedRounds = rounds
                break
    return await _declare_spell(
        room,
        sheet,
        player,
        spell,
        payload,
        spell_slot_level,
        operations,
        turn_id,
    )


def validate_ability_roll(ability_key, skill_key, tool_key, difficulty_class, saving_throw=False):
    ability = enum_value(AbilityType, ability_key)
    if ability is None:
        raise ActionServiceError(404, "Ability not found")
    tool = enum_value(ToolType, tool_key)
    if tool_key is not None and (tool not in SELECTABLE_TOOL_TYPES or saving_throw):
        raise ActionServiceError(400, "Choose a specific tool for an ability check")
    skill = enum_value(SkillType, skill_key)
    if skill_key is not None and (skill is None or saving_throw):
        raise ActionServiceError(400, "Choose a valid skill for an ability check")
    if difficulty_class is not None and not 1 <= difficulty_class <= 99:
        raise ActionServiceError(400, "Difficulty Class must be between 1 and 99")
    return ability, skill, tool


async def create_ability_score_action(
    room: Room,
    player: Player,
    sheet: CharacterSheet,
    ability_key: str,
    operations: ActionOperations,
    *,
    saving_throw: bool = False,
    skill_key: str | None = None,
    tool_key: str | None = None,
    senses: CheckSenses = CheckSenses(),
    check_bonus: CheckBonus | None = None,
    turn_id: str | None = None,
    difficulty_class: int | None = None,
    travel_label: str | None = None,
) -> dict[str, Any]:
    ability, skill, tool = validate_ability_roll(ability_key, skill_key, tool_key, difficulty_class, saving_throw)
    if saving_throw:
        async def decide(fail: bool):
            if fail:
                failed = voluntary_save(sheet, ability, difficulty_class, "Saving throw")
                failed.roller = player.player_key
                return await store_roll(room, failed, operations)
            rolled = build_saving_throw_roll_payload(sheet, player.player_key, ability)
            rolled.testDifficultyClass = difficulty_class
            return await finish_test(room, sheet, rolled, operations)

        if sheet.askBeforeSave and not condition_saving_throw_forced_failure_conditions(sheet, ability):
            return offer_save(room, SaveRequest(sheet, ability, difficulty_class, "Saving throw"), decide)
        return await decide(False)
    payload = assisted_check(room, sheet, player.player_key, ability, skill, tool, check_bonus=check_bonus,
                             senses=senses)
    if travel_label:
        payload.label = f"{travel_label} · {payload.label}"
    payload.testDifficultyClass = difficulty_class
    return await finish_test(room, sheet, payload, operations)


def can_stabilize(sheet: CharacterSheet) -> bool:
    return (sheet.kind == TokenKind.CHARACTER and sheet.hp.current == 0 and sheet.hp.max > 0
            and ConditionType.DEAD not in sheet.conditions)


def stabilize_sheet(room: Room, sheet: CharacterSheet) -> None:
    progress = room.death_saves.get(sheet.id) or DeathSaves(addedUnconscious=ConditionType.UNCONSCIOUS not in sheet.conditions)
    room.death_saves[sheet.id] = stabilize(progress)
    room.condition_overrides[sheet.id] = list(dict.fromkeys([*sheet.conditions, ConditionType.UNCONSCIOUS]))


async def create_first_aid_action(room: Room, player: Player, sheet: CharacterSheet, target: CharacterSheet,
                                  turn_id: str | None, operations: ActionOperations):
    authorization = await assert_activation_allowed(
        room, sheet, player, TimeEconomy.ACTION, "Help", "First aid", operations, ActionCategory.OTHER, turn_id,
    )
    commit_action_authorization(room, sheet.id, authorization)
    roll = assisted_check(room, sheet, player.player_key, AbilityType.WISDOM, SkillType.MEDICINE)
    roll.firstAidTarget = target.id
    roll.testDifficultyClass = 10
    roll.label = f"First aid for {target.name} · {roll.label}"
    return await finish_test(room, sheet, roll, operations)


async def create_death_saving_throw_action(
    room: Room,
    player: Player,
    sheet: CharacterSheet,
    operations: ActionOperations,
) -> dict[str, Any]:
    from dnd_board.character_sheet import build_death_saving_throw_roll_payload

    if sheet.hp.current > 0 or ConditionType.DEAD in sheet.conditions:
        raise ActionServiceError(409, "Death saves are only available at 0 Hit Points")
    state = room.death_saves.get(sheet.id)
    if state and state.stable:
        raise ActionServiceError(409, "Character is stable")
    if encounter := room.encounter:
        current = encounter.currentParticipantId
        if sheet.id not in (current, encounter.controlled_mount(current)) or (state and state.lastTurn == encounter.turnId):
            raise ActionServiceError(409, "Death saves are due once on your own turn")
    if any(prompt.ownerSheetId == sheet.id for prompt in room.pending_resolution_prompts.values()):
        raise ActionServiceError(409, "Resolve the pending decision first")
    payload = build_death_saving_throw_roll_payload(sheet, player.player_key)
    payload.testDifficultyClass = 10
    return await finish_test(room, sheet, payload, operations)


def consume_check_help(room: Room, sheet: CharacterSheet, skill: SkillType | None, tool: ToolType | None = None) -> bool:
    # A combined skill and tool check consumes every matching grant even when
    # Disadvantage cancels the extra die. Inspiration reuses this same roll.
    assisted = False
    if room.encounter and (skill or tool):
        def matches(h):
            return h.target == sheet.id and (
                (skill and h.skill == skill) or (tool and h.tool == tool)
            )

        states = []
        for state in room.encounter.participantStates:
            remaining = tuple(h for h in state.checkHelp if not matches(h))
            if remaining != state.checkHelp:
                assisted = True
                state = replace(state, checkHelp=remaining)
            states.append(state)
        if assisted:
            room.encounter = replace(room.encounter, participantStates=tuple(states))
    return assisted


def consume_footwear(room, sheet, ability, skill):
    if ability == AbilityType.DEXTERITY and skill == SkillType.ACROBATICS:
        return room.footwear.pop(sheet.id, None) is not None
    return False


def validate_perception(sheet: CharacterSheet, skill: SkillType | None, senses=CheckSenses()) -> None:
    if senses.sight and sheet.unaware:
        raise ActionServiceError(409, "Unaware of surroundings. Sight is unavailable until awareness returns.")
    if senses.hearing and sheet.unaware:
        raise ActionServiceError(409, "Unaware of surroundings. Hearing is unavailable until awareness returns.")
    if skill == SkillType.PERCEPTION and sheet.unaware:
        raise ActionServiceError(409, "Unaware of surroundings. Perception is unavailable until awareness returns.")


def assisted_check(room, sheet, roller, ability, skill=None, tool=None, *, vault=False, check_bonus=None,
                   senses=CheckSenses(), penalty=None):
    validate_perception(sheet, skill, senses)
    if senses.blocked(sheet):
        # No roll to consume Help, footwear, a circumstance or a reroll.
        return build_ability_check_roll_payload(sheet, roller, ability, skill, tool, senses=senses)
    assisted = consume_check_help(room, sheet, skill, tool)
    footwear = consume_footwear(room, sheet, ability, skill)
    stage = room.rest_progress.stage
    return build_ability_check_roll_payload(sheet, roller, ability, skill, tool, assisted=assisted, vault=vault,
                                            pace_mode=stage.check(sheet.id, ability, skill) if stage else None,
                                            footwear=footwear, check_bonus=check_bonus, senses=senses, penalty=penalty)


async def resolve_saving_throw(room, player, sheet, operations, dc, label, commit, *,
                             ability=AbilityType.CONSTITUTION, advantage=False, disadvantage_source=None,
                             pending_conditions=None):

    async def decide(fail):
        roll = (voluntary_save(sheet, ability, dc, label) if fail else
                build_saving_throw_roll_payload(sheet, player.player_key, ability, extra_advantage=advantage,
                                                disadvantage_source=disadvantage_source,
                                                pending_conditions=pending_conditions))
        roll.roller = player.player_key
        roll.label = f"{label} · DC {dc} · {roll.label}"
        roll.testDifficultyClass = dc
        if fail or roll.automaticSaveFailure:
            return await commit(roll)
        return await finish_test(room, sheet, roll, operations, continuation=commit)

    if sheet.askBeforeSave and not condition_saving_throw_forced_failure_conditions(sheet, ability):
        return offer_save(room, SaveRequest(sheet, ability, dc, label), decide)
    return await decide(False)


async def finish_test(room: Room, sheet: CharacterSheet, payload: RollPayload, operations: ActionOperations,
                      *, continuation: Resume | None = None):
    if payload.automaticCheckFailure:
        return await store_roll(room, payload, operations)
    consume_circumstance(room, sheet, payload)

    async def resume(chosen: RollPayload):
        return await finalize_test(room, sheet, chosen, operations, continuation=continuation)

    return await offer_inspiration(room, sheet, payload, resume) or await resume(payload)


async def finalize_test(room: Room, sheet: CharacterSheet, payload: RollPayload, operations: ActionOperations,
                        *, continuation: Resume | None = None, ignored: set[str] | None = None):
    prompt = resolution_prompt_for_d20_test(payload, sheet, ignored, encounter=room.encounter)
    if prompt is not None:
        if continuation:
            room.nested_checks[prompt.id] = continuation
        room.pending_resolution_prompts[prompt.id] = prompt
        prompt_data = resolution_interceptor_prompt_to_dict(prompt)
        await operations.broadcast(room, {"type": "resolution_prompt_created", "prompt": prompt_data})
        return {"roomId": room.id, "prompt": prompt_data}
    if continuation:
        return await continuation(payload)
    return await store_roll(room, payload, operations)


async def create_sheet_entry_action(
    room: Room,
    player: Player,
    sheet: CharacterSheet,
    entry_id: str,
    action_id: str,
    operations: ActionOperations,
    *,
    resource_entry: bool,
    turn_id: str | None = None,
    weapon_option: str | None = None,
) -> dict[str, Any]:
    entries = sheet.resources if resource_entry else sheet.abilities
    entry = next(
        (candidate for candidate in entries if sanitize_identifier(candidate.id) == sanitize_identifier(entry_id)),
        None,
    )
    if entry is None:
        raise ActionServiceError(404, "Resource not found" if resource_entry else "Ability not found")
    action = next(
        (
            candidate
            for candidate in entry.rollActions or []
            if sanitize_identifier(enum_key(candidate.id)) == sanitize_identifier(action_id)
        ),
        None,
    )
    if action is None:
        if resource_entry:
            raise ActionServiceError(404, "Roll action not found")
        return await create_bound_weapon_ability_action(
            room,
            player,
            sheet,
            entry,
            action_id,
            operations,
            turn_id,
            weapon_option,
        )
    if weapon_option is not None:
        raise ActionServiceError(400, "This action has no weapon options")
    source_label = entry.name if resource_entry else entry.source
    category = action.mechanics.actionCategory if action.mechanics else ActionCategory.FEATURE
    await assert_activation_allowed(
        room,
        sheet,
        player,
        action.activation or entry.activation,
        source_label,
        enum_label(action.name),
        operations,
        category,
        turn_id,
        timing=action.activationTiming,
    )
    limit = action.mechanics.activationLimit if action.mechanics else None
    if limit is not None:
        reason = None
        if room.encounter is None:
            reason = "Start an encounter before using this turn-limited feature"
        elif not interaction_usage_allowed(room.encounter, sheet.id, limit.resource, limit.scope):
            reason = "This feature has already been used this turn or round"
        if reason:
            await log_blocked_roll(room, sheet, player, source_label, enum_label(action.name), reason, operations)
            raise ActionServiceError(409, reason)
    source = RollSource(
        section=SheetSectionType.RESOURCES if resource_entry else SheetSectionType.ABILITIES,
        sourceId=entry.id,
        actionId=enum_key(action.id),
    )
    payload = build_roll_action_payload(
        sheet,
        player.player_key,
        source,
        action,
        source_label=source_label,
    )
    await consume_action_resources(
        room,
        sheet,
        player,
        action.resourceCosts,
        payload,
        operations,
        activation=action.activation or entry.activation,
        category=category,
        turn_id=turn_id,
        timing=action.activationTiming,
        activation_key=ActivationKey(ActivationKind.FEATURE, entry.id, enum_key(action.id)),
    )
    if limit is not None and room.encounter is not None:
        room.encounter = record_interaction_usage(room.encounter, sheet.id, limit.resource, limit.scope)
    return await store_outgoing_roll(room, sheet, payload, operations)


async def create_ad_hoc_dice_action(
    room: Room,
    player: Player,
    dice: str,
    count: int,
    operations: ActionOperations,
) -> dict[str, Any]:
    dice_type = enum_value(DiceType, dice)
    if dice_type is None:
        raise ActionServiceError(400, "Invalid dice type")
    dice_count = min(20, max(1, count))
    rolls = [random.randint(1, dice_type.value) for _ in range(dice_count)]
    created_at = time_ns()
    payload = RollPayload(
        id=f"roll-{created_at}",
        sheetId=player.player_key,
        tokenId=player.player_key,
        roller=player.player_key,
        source=RollSource(
            section=SheetSectionType.DICE_ROLLER,
            sourceId=enum_key(dice_type),
            actionId="roll",
        ),
        sourceLabel="Dice Roller",
        resolution=RollResolutionMode.NONE,
        label=f"{dice_count}{enum_key(dice_type)}",
        iconUrl=None,
        dice=rolls,
        diceType=dice_type,
        die=f"{dice_count}{enum_key(dice_type)}",
        modifier=0,
        modifierBreakdown=[],
        total=sum(rolls),
        createdAt=created_at,
    )
    sheet = next((s for s in operations.all_sheets(room) if s.id == player.player_key), None)
    if sheet is not None:
        async def resume(chosen: RollPayload):
            return await log_dice(room, chosen, operations)

        pending = await offer_inspiration(room, sheet, payload, resume)
        if pending:
            return pending
    return await log_dice(room, payload, operations)


async def log_dice(room: Room, payload: RollPayload, operations: ActionOperations):
    log_entry = append_roll_log_entry(room, _created_log_entry(payload), operations.history_limit)
    operations.save(room)
    await operations.broadcast(
        room,
        {
            "type": "roll_logged",
            "roll": roll_payload_to_dict(payload),
            "logEntry": roll_log_entry_to_dict(log_entry),
        },
    )
    return {
        "roomId": room.id,
        "roll": roll_payload_to_dict(payload),
        "logEntry": roll_log_entry_to_dict(log_entry),
    }


async def store_outgoing_roll(
    room: Room,
    sheet: CharacterSheet,
    payload: RollPayload,
    operations: ActionOperations,
) -> dict[str, Any]:
    if payload.automaticMiss:
        return await finalize_outgoing_roll(room, sheet, payload, operations)
    consume_circumstance(room, sheet, payload)

    async def resume(chosen: RollPayload):
        return await finalize_outgoing_roll(room, sheet, chosen, operations)

    return await offer_outgoing_inspiration(room, sheet, payload, resume)


async def finalize_outgoing_roll(room: Room, sheet: CharacterSheet, payload: RollPayload, operations: ActionOperations):
    response = await store_roll(room, payload, operations)
    state_changed = clear_conditions_after_outgoing_roll(room, sheet, payload, operations)
    if payload.resourcesSpent or state_changed:
        operations.save(room)
        await operations.broadcast_room(room)
    return response


async def attach_prepared_proactive_resource(
    room: Room,
    sheet: CharacterSheet,
    payload: RollPayload,
    operations: ActionOperations,
) -> None:
    resource = room.prepared_proactive_resources.pop(sheet.id, None)
    if resource is None:
        return
    payload.proactiveResource = resource
    await operations.broadcast(room, {
        "type": "proactive_resource_prepared",
        "sheetId": sheet.id,
        "resource": None,
    })


def commit_death_save(room: Room, roll: RollPayload, operations: ActionOperations) -> None:
    from dnd_board.application.character_state_service import clear_death_saves
    from dnd_board.rules.shared.character_effects import resolved_d20

    sheet = operations.state_persistence.rebuild_sheet(room, roll.tokenId)
    if sheet is None or sheet.hp.current or ConditionType.DEAD in sheet.conditions:
        raise ActionServiceError(409, "Death save no longer applies")
    state = room.death_saves.get(sheet.id, DeathSaves(addedUnconscious=ConditionType.UNCONSCIOUS not in sheet.conditions))
    turn = room.encounter.turnId if room.encounter else None
    result = death_save(state, resolved_d20(roll), roll.total, turn, healing_blocked=sheet.healingBlocked)
    if result.recovered:
        room.hit_points[sheet.id] = 1
        from dnd_board.application.knockout import recover
        conditions = recover(room, sheet.id, clear_death_saves(room, sheet.id, sheet.conditions))
        outcome = "regains 1 HP"
    elif result.dead:
        room.death_saves.pop(sheet.id, None)
        room.knockouts.pop(sheet.id, None)
        conditions = normalize_conditions([*sheet.conditions, ConditionType.DEAD])
        outcome = "dead"
    else:
        progress = result.progress
        assert progress is not None
        room.death_saves[sheet.id] = progress
        conditions = normalize_conditions([*sheet.conditions, ConditionType.UNCONSCIOUS])
        outcome = "stable" if progress.stable else f"{progress.successes}/3 successes, {progress.failures}/3 failures"
    room.condition_overrides[sheet.id] = conditions
    roll.label = f"Death Saving Throw · {outcome}"


async def publish_self_resolution(room, payload, resolution, operations):
    if resolution.concentrationUpdates:
        operations.save(room)
    resolution_data = roll_resolution_to_dict(resolution)
    log_entry = append_roll_log_entry(
        room,
        RollLogEntry(
            id=f"log-{resolution.id}",
            entryType=RollLogEntryType.ROLL_RESOLVED,
            createdAt=resolution.createdAt,
            roll=payload,
            resolution=resolution,
        ),
        operations.history_limit,
    )
    operations.save(room)
    await operations.broadcast(
        room,
        {
            "type": "roll_resolved",
            "rollId": payload.id,
            "tokenId": payload.tokenId,
            "resolution": resolution_data,
            "logEntry": roll_log_entry_to_dict(log_entry),
        },
    )
    return {
        "roomId": room.id,
        "roll": roll_payload_to_dict(payload),
        "resolution": resolution_data,
        "logEntry": roll_log_entry_to_dict(log_entry),
    }


async def store_roll(
    room: Room,
    payload: RollPayload,
    operations: ActionOperations,
) -> dict[str, Any]:
    if payload.flaskThrower:
        from dnd_board.application.flask import finish_save
        return await finish_save(room, payload, operations)
    if payload.exposureAfterSave:
        from dnd_board.application.exposure import finish_save
        return await finish_save(room, payload, operations)
    if payload.ridingSave:
        from dnd_board.application.riding import finish_save
        return await finish_save(room, payload, operations)
    if payload.fallFeet is not None:
        from dnd_board.application.falling import impact
        sheet = next(s for s in operations.all_sheets(room) if s.id == payload.sheetId)
        return await impact(room, sheet, payload.fallFeet, f"Fall {payload.fallFeet} ft · liquid", operations, payload)
    if payload.jumpLandingSpent is not None:
        from dnd_board.application.movement import land
        land(room, payload, operations)
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
        return await log_dice(room, payload, operations)
    if payload.utilizeTask:
        if payload.sampleInquiry:
            payload.label += " · DM reveals the answer privately" if payload.testSucceeded else " · Inconclusive"
        if payload.scrapName and payload.testSucceeded:
            from dnd_board.application.scrap import assemble
            assemble(operations.inventory(room, payload.sheetId), payload.scrapName)
            payload.label += " · Assembled for 1 minute"
        if payload.footwearWearer and payload.testSucceeded:
            from dnd_board.application.utilize import modify_footwear
            modify_footwear(room, payload)
        if payload.ignitePatch and payload.testSucceeded:
            from dnd_board.application.ground_oil import ignite
            patch = room.ground_oil.get(payload.ignitePatch)
            if not patch or patch.lit:
                raise ActionServiceError(409, "Check the Oil square")
            ignite(room, patch)
            payload.label += " · Oil lit"
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
        return await log_dice(room, payload, operations)
    # First aid uses the final kept check, including Inspiration and D20 prompts.
    # It has a fixed recipient and never creates a reusable roll card.
    if payload.firstAidTarget:
        target = next(s for s in operations.all_sheets(room) if s.id == payload.firstAidTarget)
        if payload.testSucceeded:
            if target.knockoutResting is not None and target.hp.current > 0:
                from dnd_board.application.knockout import recover
                room.condition_overrides[target.id] = recover(room, target.id, target.conditions)
                operations.state_persistence.persist_conditions(room.id, target.id, room.condition_overrides[target.id])
                payload.label += " · Knockout ended"
            else:
                stabilize_sheet(room, target)
                payload.label += " · Stable at 0 HP"
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
        return await log_dice(room, payload, operations)
    if payload.source.section == SheetSectionType.ABILITY_SCORES and payload.source.actionId == enum_key(AbilityRollType.DEATH_SAVE):
        commit_death_save(room, payload, operations)
    if _roll_resolves_immediately(payload):
        from dnd_board.application.character_state_service import apply_roll_result

        target = next(
            (sheet for sheet in operations.all_sheets(room) if sheet.id == payload.sheetId),
            None,
        )
        if target is None:
            raise ActionServiceError(404, "Sheet not found")
        resolution = apply_roll_result(
            room,
            payload,
            target,
            target,
            None,
            operations.all_sheets(room),
            operations.state_persistence,
        )
        return await publish_self_resolution(room, payload, resolution, operations)

    if room.selection and room.selection.actor == payload.sheetId and room.selection.roll_id is None:
        room.selection.roll_id = payload.id
    room.pending_rolls[_roll_queue_key(payload)] = payload
    if payload.timedRounds and not room.selection:
        await operations.broadcast_sheets(room)
    roll = roll_payload_to_dict(payload)
    log_entry = append_roll_log_entry(room, _created_log_entry(payload), operations.history_limit)
    operations.save(room)
    await operations.broadcast(
        room,
        {"type": "roll_created", "roll": roll, "logEntry": roll_log_entry_to_dict(log_entry)},
    )
    return {"roomId": room.id, "roll": roll, "logEntry": roll_log_entry_to_dict(log_entry)}


async def consume_action_resources(
    room: Room,
    sheet: CharacterSheet,
    player: Player,
    costs: tuple[ResourceCost, ...],
    payload: RollPayload,
    operations: ActionOperations,
    spell_slot_level: int | None = None,
    *,
    casting_spell: bool = False,
    activation: TimeEconomy | None = None,
    category: ActionCategory = ActionCategory.OTHER,
    turn_id: str | None = None,
    activation_instances: int = 1,
    timing: ActivationTiming = ActivationTiming.UNRESTRICTED,
    activation_key: ActivationKey | None = None,
    part_id: int | None = None,
    loading: str | None = None,
    ammo=None,
) -> list[ResourceUpdate]:
    authorization = authorize_action(
        room,
        sheet.id,
        activation,
        category,
        turn_id,
        timing=timing,
        activation_key=activation_key,
        part_id=part_id, fired_weapon=loading,
        sheet=sheet,
        participant_sheets=operations.all_sheets(room),
    )
    if not authorization.allowed:
        reason = authorization.reason or "Action is unavailable"
        await log_blocked_roll(
            room,
            sheet,
            player,
            payload.sourceLabel,
            payload.label,
            reason,
            operations,
        )
        raise ActionServiceError(409, reason)
    try:
        payable_costs = payable_resource_costs(
            costs,
            continuation=authorization.activeAction is not None,
        )
        spent = spend_sheet_resources(
            room, sheet, payable_costs, spell_slot_level, casting_spell=casting_spell,
        )
    except (InsufficientResourceError, SpellSlotLimitError) as error:
        await log_blocked_roll(
            room,
            sheet,
            player,
            payload.sourceLabel,
            payload.label,
            str(error),
            operations,
        )
        raise ActionServiceError(409, str(error)) from error
    except ValueError as error:
        raise ActionServiceError(400, str(error)) from error
    encounter_before = room.encounter
    commit_action_authorization(
        room,
        sheet.id,
        authorization,
        activation_instances,
        activation_key,
        part_id,
    )
    if ammo:
        ammunition.spend(room, sheet, operations.inventory(room, sheet.id), ammo)
        await operations.broadcast_sheets(room)
    activation_resource = authorization.resource
    if encounter_before != room.encounter and activation_resource is not None and room.encounter is not None:
        participant = next(
            entry for entry in room.encounter.participantStates
            if entry.participantId == sheet.id
        )
        state = next(entry for entry in participant.resources if entry.resource == activation_resource)
        spent.append(ResourceUpdate(state.resource, state.resource.value, state.current, state.maximum))
    # A paid continuation changes the part count without another resource
    # spend. The usual resourcesSpent notification will skip that change.
    if authorization.activeAction and encounter_before != room.encounter and not spent:
        await operations.broadcast_room(room)
    payload.resourcesSpent = spent or None
    return spent


async def assert_activation_allowed(
    room: Room,
    sheet: CharacterSheet,
    player: Player,
    activation: TimeEconomy | None,
    source_label: str,
    roll_label: str,
    operations: ActionOperations,
    category: ActionCategory = ActionCategory.OTHER,
    turn_id: str | None = None,
    *,
    timing: ActivationTiming = ActivationTiming.UNRESTRICTED,
    activation_key: ActivationKey | None = None,
    part_id: int | None = None,
    loading: str | None = None,
) -> ActivationAuthorization:
    authorization = authorize_action(
        room,
        sheet.id,
        activation,
        category,
        turn_id,
        timing=timing,
        activation_key=activation_key,
        part_id=part_id, fired_weapon=loading,
        sheet=sheet,
        participant_sheets=operations.all_sheets(room),
    )
    if not authorization.allowed:
        reason = authorization.reason or "Action is unavailable"
        await log_blocked_roll(room, sheet, player, source_label, roll_label, reason, operations)
        raise ActionServiceError(409, reason)
    blocking_condition = activation_blocking_condition(
        sheet.conditions, activation, explicit_suppressions=sheet.suppressedConditions,
    )
    if blocking_condition is None:
        return authorization
    reaction_only = activation == TimeEconomy.REACTION and blocking_condition == ConditionType.SLOWED
    scope = "Reactions" if reaction_only else "Actions, Bonus Actions, and Reactions"
    await log_blocked_roll(
        room,
        sheet,
        player,
        source_label,
        roll_label,
        f"{enum_label(blocking_condition)} prevents {scope}",
        operations,
    )
    detail = (
        f"{enum_label(blocking_condition)} creatures cannot take Reactions"
        if reaction_only
        else f"{enum_label(blocking_condition)} creatures cannot take Actions, Bonus Actions, or Reactions"
    )
    raise ActionServiceError(400, detail)


async def assert_spell_cast_allowed(
    room: Room,
    sheet: CharacterSheet,
    player: Player,
    spell: SpellEntry,
    operations: ActionOperations,
    slot_level: int | None,
) -> None:
    if reason := casting_restriction(sheet, spell):
        raise ActionServiceError(409, reason)
    blocker = spell_timing_blocker(room.encounter, sheet.id, spell.level, spell.quickeningCost is not None)
    if blocker:
        raise ActionServiceError(409, blocker)
    try:
        check_cast_payment(room.encounter, sheet.id, spell_payment(spell, slot_level))
    except SpellSlotLimitError as error:
        await log_blocked_roll(room, sheet, player, enum_label(spell.name), "Spell Cast", str(error), operations)
        raise ActionServiceError(409, str(error)) from error
    if untrained_worn_armor(sheet) is not None:
        reason = "Untrained armor prevents spellcasting"
        await log_blocked_roll(room, sheet, player, enum_label(spell.name), "Spell Cast", reason, operations)
        raise ActionServiceError(409, reason)
    # The spoken component precedes a spell attack. Only change this request's
    # projection here. The durable source ends when the cast is declared.
    if sheet.hidden and SpellComponent.VERBAL in spell.components:
        sheet.hidden = None
    failure = action_failure_chance(sheet.conditions, spell.castingTime, spell.components)
    if failure is None:
        return
    condition, chance = failure
    check = random.randint(1, chance.denominator)
    spell_label = enum_label(spell.name)
    if check <= chance.numerator:
        reason = (
            f"{enum_label(condition)} somatic delay fails on "
            f"1d{chance.denominator} ({check})"
        )
        await log_blocked_roll(
            room,
            sheet,
            player,
            spell_label,
            "Spell Cast",
            reason,
            operations,
        )
        raise ActionServiceError(400, f"{enum_label(condition)} somatic spell failed")
    await log_roll_note(
        room,
        sheet,
        player,
        spell_label,
        (
            f"{enum_label(condition)} somatic check succeeds on "
            f"1d{chance.denominator} ({check}); spell continues"
        ),
        DiceType.D4,
        [check],
        operations,
    )


async def log_blocked_roll(
    room: Room,
    sheet: CharacterSheet,
    player: Player,
    source_label: str,
    roll_label: str,
    reason: str,
    operations: ActionOperations,
) -> RollLogEntry:
    return await log_roll_note(
        room,
        sheet,
        player,
        source_label,
        f"{roll_label} blocked: {reason}",
        DiceType.D20,
        [],
        operations,
        entry_type=RollLogEntryType.ROLL_BLOCKED,
        message_type="roll_blocked",
    )


async def log_roll_note(
    room: Room,
    sheet: CharacterSheet,
    player: Player,
    source_label: str,
    label: str,
    dice_type: DiceType,
    dice: list[int],
    operations: ActionOperations,
    *,
    entry_type: RollLogEntryType = RollLogEntryType.ROLL_CREATED,
    message_type: str = "roll_logged",
) -> RollLogEntry:
    created_at = time_ns()
    payload = RollPayload(
        id=f"roll-{created_at}",
        sheetId=sheet.id,
        tokenId=sheet.tokenId,
        roller=player.player_key,
        source=RollSource(
            section=SheetSectionType.ABILITIES,
            sourceId=sanitize_identifier(source_label),
            actionId="log",
        ),
        sourceLabel=source_label,
        resolution=RollResolutionMode.NONE,
        label=label,
        iconUrl=None,
        dice=dice,
        diceType=dice_type,
        die=enum_key(dice_type),
        modifier=0,
        modifierBreakdown=[],
        total=sum(dice),
        createdAt=created_at,
    )
    return await log_roll_payload(room, payload, operations, entry_type=entry_type, message_type=message_type)


async def log_roll_payload(
    room: Room, payload: RollPayload, operations: ActionOperations, *,
    entry_type: RollLogEntryType = RollLogEntryType.ROLL_CREATED,
    message_type: str = "roll_logged",
    checkpoint: bool = True,
) -> RollLogEntry:
    log_entry = append_roll_log_entry(
        room,
        RollLogEntry(
            id=f"log-{payload.id}",
            entryType=entry_type,
            createdAt=payload.createdAt,
            roll=payload,
        ),
        operations.history_limit,
    )
    if checkpoint:
        operations.save(room)
    await operations.broadcast(
        room,
        {"type": message_type, "logEntry": roll_log_entry_to_dict(log_entry)},
    )
    return log_entry


def append_roll_log_entry(
    room: Room,
    entry: RollLogEntry,
    history_limit: int,
) -> RollLogEntry:
    log_outcome(room, entry)
    room.roll_history.append(entry)
    room.roll_history = room.roll_history[-history_limit:]
    return entry


def clear_conditions_after_outgoing_roll(
    room: Room,
    sheet: CharacterSheet,
    roll: RollPayload,
    operations: ActionOperations,
) -> bool:
    is_spell = (not roll.conjuredStrike and not roll.repeatedAttack
                and roll.source.section == SheetSectionType.SPELLS and (not roll.areaStrike or roll.areaStrike == 1))
    is_attack = (
        roll.source.actionId == enum_key(RollResolutionMode.ATTACK_VS_ARMOR_CLASS)
        or roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS
    )
    deals_damage = roll.resolution == RollResolutionMode.APPLY_DAMAGE and not roll.areaStrike
    from dnd_board.application.hiding import reveal_attack
    revealed = reveal_attack(room, sheet, roll)
    return clear_conditions_after_event(room, sheet, operations.state_persistence, activating=True,
                                        is_spell=is_spell, is_attack=is_attack, deals_damage=deals_damage) or revealed


def clear_conditions_after_event(
    room: Room, sheet: CharacterSheet, persistence: CharacterStatePersistence, *,
    activating: bool = False, is_spell: bool = False, is_attack: bool = False, deals_damage: bool = False,
) -> bool:
    ended = set(
        conditions_ending_on_event(
            sheet.conditions,
            ResolutionEventType.SPELL_DECLARED,
            is_spell=is_spell,
        )
        + conditions_ending_on_event(
            sheet.conditions,
            ResolutionEventType.ACTION_DECLARED,
            is_attack=is_attack,
        )
        + conditions_ending_on_event(
            sheet.conditions,
            ResolutionEventType.DAMAGE_APPLIED,
            deals_damage=deals_damage,
        )
    )
    active_effects = list(room.ongoing_effects.get(sheet.id, []))
    remaining_effects = active_effects
    if is_spell:
        remaining_effects = ongoing_effects_after_ending(
            remaining_effects,
            EndingConditionType.OWNER_CASTS_SPELL,
            target_sheet_id=sheet.id,
        )
    if is_attack:
        remaining_effects = ongoing_effects_after_ending(
            remaining_effects,
            EndingConditionType.OWNER_ATTACKS,
            target_sheet_id=sheet.id,
        )
    if deals_damage:
        remaining_effects = ongoing_effects_after_ending(
            remaining_effects,
            EndingConditionType.OWNER_DEALS_DAMAGE,
            target_sheet_id=sheet.id,
        )
    if activating:
        remaining_effects = ongoing_effects_after_ending(
            remaining_effects,
            EndingConditionType.OWNER_ACTIVATES_ACTION,
            target_sheet_id=sheet.id,
        )
    if not ended and remaining_effects == active_effects:
        return False
    next_conditions = [condition for condition in sheet.conditions if condition not in ended]
    room.condition_overrides[sheet.tokenId] = next_conditions
    from dnd_board.application.character_state_service import remove_active_condition_sources
    for condition in ended:
        remove_active_condition_sources(room, sheet.id, condition)
        room.condition_durations.setdefault(sheet.tokenId, {}).pop(condition, None)
        room.condition_removals.setdefault(sheet.tokenId, {}).pop(condition, None)
    room.suppressed_conditions[sheet.tokenId] = [
        condition
        for condition in room.suppressed_conditions.get(sheet.tokenId, [])
        if condition not in ended
    ]
    persistence.persist_conditions(room.id, sheet.id, next_conditions)
    if remaining_effects != active_effects:
        room.ongoing_effects[sheet.id] = remaining_effects
        persistence.save_room(room)
    return True


def find_attack(sheet: CharacterSheet, attack_id: str, *, damage_only: bool = False):
    sanitized = sanitize_identifier(attack_id)
    attack = next(
        (candidate for candidate in sheet.attacks if sanitize_identifier(candidate.id) == sanitized),
        None,
    )
    if attack is None and sanitized == "main-hand" and sheet.attacks:
        attack = sheet.attacks[0]
    if attack is None:
        raise ActionServiceError(404, "Attack not found")
    if damage_only and attack.attackType == AttackActionType.TORCH:
        raise ActionServiceError(409, "Resolve Torch damage with the Attack action")
    return attack


PACT_PREFIX = "pact-"


def uses_pact_slot(spell: SpellEntry) -> bool:
    return any(cost.resource == ResourceId.PACT_MAGIC_SLOTS for cost in spell.resourceCosts or ())


def pact_variant(spell: SpellEntry) -> SpellEntry:
    # Keep the preparation, including its casting ability, for rolls and history.
    if not spell.level or (spell.resourceId and not allows_slot_instead(spell.resourceId)):
        raise ActionServiceError(409, "This source cannot use a Pact Magic slot")
    costs = spell_payment(spell, spell.level)
    if not any(cost.resource == ResourceId.SPELL_SLOT for cost in costs):
        raise ActionServiceError(409, "This casting has no spell slot payment")
    return replace(spell, resourceCosts=tuple(
        replace(cost, resource=ResourceId.PACT_MAGIC_SLOTS) if cost.resource == ResourceId.SPELL_SLOT else cost
        for cost in costs
    ))


def find_spell(sheet: CharacterSheet, spell_id: str, *, protection: bool = False, area: bool = False, conjured: bool = False) -> SpellEntry:
    requested = spell_id.strip().lower()
    method = requested.removeprefix(PACT_PREFIX)
    key = method.removeprefix(QUICKENED_KEY_PREFIX)
    candidates = [entry for entry in sheet.spells if spell_cast_key(sheet, entry).lower() == key]
    if len(candidates) == 1:
        mechanics = candidates[0].mechanics
        if (bool(mechanics and mechanics.turnProtection) != protection
                or bool(mechanics and mechanics.sustainedArea) != area
                or bool(mechanics and mechanics.conjuredWeapon) != conjured):
            raise ActionServiceError(409, "Use the casting control for this preparation")
        if candidates[0].id == SpellId.HUNTER_S_MARK:
            raise ActionServiceError(409, "Choose a creature with the mark control")
        if candidates[0].mechanics and candidates[0].mechanics.meleeHitSpell:
            raise ActionServiceError(409, "Cast this spell from a qualifying hit")
        spell = candidates[0]
        if method != key:
            try:
                spell = quickened_variant(sheet, spell)
            except ValueError as error:
                raise ActionServiceError(409, str(error)) from error
        return pact_variant(spell) if requested != method else spell
    if candidates or any(enum_key(entry.id).lower() == key for entry in sheet.spells):
        raise ActionServiceError(409, "Choose a specific spell source")
    raise ActionServiceError(404, "Spell not found")


def validate_spell_slot_level(
    sheet: CharacterSheet,
    spell: SpellEntry,
    spell_slot_level: int | None,
) -> None:
    if uses_pact_slot(spell):
        if (spell_slot_level is None or spell_slot_level < spell.level or not any(
            pool.resource == ResourceId.PACT_MAGIC_SLOTS and pool.spellSlotLevel == spell_slot_level
            for pool in sheet.resources
        )):
            raise ActionServiceError(409, "Choose the available Pact Magic slot level")
        return
    if spell_slot_level is None or spell.level == 0:
        return
    if spell_slot_level < spell.level:
        raise ActionServiceError(400, "Spell slot level is too low")
    available_levels = {
        resource.spellSlotLevel
        for resource in sheet.resources
        if resource.spellSlotLevel is not None and resource.resource != ResourceId.PACT_MAGIC_SLOTS
    }
    if spell_slot_level not in available_levels:
        raise ActionServiceError(400, "Spell slot level is not available")


def _spell_activation_key(
    spell_id: str,
    effect_index: int,
    spell_slot_level: int | None,
    choice_index: int | None,
    pact_slot: bool = False,
) -> ActivationKey:
    option_id = ":".join(
        str(value) for value in (
            effect_index,
            spell_slot_level if spell_slot_level is not None else 0,
            choice_index if choice_index is not None else 0,
        )
    )
    return ActivationKey(ActivationKind.SPELL, spell_id, option_id, pactSlot=pact_slot)


def _spell_effect_instance_count(
    sheet: CharacterSheet,
    spell: SpellEntry,
    effect_index: int,
    spell_slot_level: int | None,
    choice_index: int | None,
) -> int:
    if spell.mechanics is None:
        return 1
    node = activated_effect_node(direct_damage_action_at(spell.mechanics, effect_index))
    if isinstance(node, ChoiceEffect):
        selected = choice_index if choice_index is not None else 0
        if selected < 0 or selected >= len(node.choices):
            return 1
        node = activated_effect_node(node.choices[selected].effect)
    if not isinstance(node, RepeatedEffect):
        return 1
    return scaled_instance_count(node.instances, sheet, spell.level, spell_slot_level)


def spell_payment(spell: SpellEntry, slot_level: int | None) -> tuple[ResourceCost, ...]:
    costs = spell.resourceCosts or ()
    if uses_pact_slot(spell) or spell.resourceId is None or not allows_slot_instead(spell.resourceId):
        return costs
    payment = spell.resourceId if slot_level is None else ResourceId.SPELL_SLOT
    other_costs = tuple(cost for cost in costs if cost.resource not in (spell.resourceId, ResourceId.SPELL_SLOT))
    return (*other_costs, ResourceCost(payment))


async def resolve_slot_preservation(
    room: Room, sheet: CharacterSheet, costs: tuple[ResourceCost, ...], operations: ActionOperations,
    resume: Callable[[tuple[ResourceCost, ...]], Awaitable[dict[str, Any]]],
) -> dict[str, Any]:
    """Resolve a legal casting payment exactly once, before opening reactions."""
    slot = next((cost for cost in costs if cost.resource in CASTING_SLOT_IDS), None)
    if slot is None:
        return await resume(costs)
    level = spell_slot_level(slot.resource) or next(r.spellSlotLevel for r in sheet.resources if r.resource == slot.resource)
    for feature in sheet.features:
        die = feature.mechanics.preserveSlotOnMatchingDie if feature.mechanics else None
        if die is None or level > die.value:
            continue
        label = f"{feature.name} · Level {level} slot"
        roll = single_die(sheet, label, die.value, random.randint(1, die.value))

        async def finish(chosen: RollPayload) -> dict[str, Any]:
            match = chosen.total == level
            chosen.label = f"{label} · {'preserved' if match else 'no match'}"
            # Persist the die together with the cast, never a half-completed payment.
            await log_roll_payload(room, chosen, operations, checkpoint=False)
            return await resume(tuple(c for c in costs if c is not slot) if match else costs)

        return await offer_inspiration(room, sheet, roll, finish) or await finish(roll)
    return await resume(costs)


@dataclass
class PendingCast:
    prompt_id: str
    resume: Callable[[bool], Awaitable[dict[str, Any]]]
    response_spell: SpellEntry
    unavailable: set[str]


async def offer_spell_interrupt(
    room: Room, sheet: CharacterSheet, payload: RollPayload,
    ignored: set[str], unavailable: set[str], resume: Callable[[bool], Awaitable[dict[str, Any]]],
    operations: ActionOperations,
) -> bool:
    # Declines apply only to this declaration. Spent Reactions and reserved
    # payments apply across the entire chain, even outside initiative.
    if payload.automaticMiss:
        # A countered spell never reaches its weapon attack.
        payload = replace(payload, label=payload.sourceLabel, attackHit=None, automaticMiss=False,
                          resolution=RollResolutionMode.NONE)
    candidate = spell_interrupt_prompt(
        payload, sheet, ignored | unavailable, operations.all_sheets(room), room.encounter,
    )
    if candidate is None:
        return False
    prompt, spell = candidate
    ignored.add(prompt.ownerSheetId)
    room.pending_cast = PendingCast(prompt.id, resume, spell, unavailable)
    room.pending_resolution_prompts[prompt.id] = prompt
    await operations.broadcast(room, {
        "type": "resolution_prompt_created", "prompt": resolution_interceptor_prompt_to_dict(prompt),
    })
    return True


async def replace_concentration(room: Room, sheet: CharacterSheet, operations: ActionOperations):
    from dnd_board.application.character_state_service import clear_active_concentration, concentration_spell_for_roll

    # A retained or unassigned card cannot re-establish the prior concentration later.
    # An already released strike can finish damaging its remaining recipients.
    stale = [key for key, roll in room.pending_rolls.items()
             if roll.tokenId == sheet.tokenId and not roll.areaStrike
             and roll.repeatedAttack is None and concentration_spell_for_roll(sheet, roll)]
    for key in stale:
        del room.pending_rolls[key]
    replacing = sheet.id in room.active_concentrations
    if replacing:
        clear_active_concentration(room, sheet.id, operations.state_persistence)
    if stale or replacing:
        await operations.broadcast_sheets(room)


async def _declare_spell(
    room: Room,
    sheet: CharacterSheet,
    player: Player,
    spell: SpellEntry,
    payload: RollPayload,
    spell_slot_level: int | None,
    operations: ActionOperations,
    turn_id: str | None = None,
    *,
    continuation: bool = False,
    ammo=None,
    shot_costs: tuple[ResourceCost, ...] = (),
    after_cast: Callable[[bool], Awaitable[dict[str, Any]]] | None = None,
    activation_instances: int = 1,
    activation_key: ActivationKey | None = None,
    part_id: int | None = None,
) -> dict[str, Any]:
    costs = spell_payment(spell, spell_slot_level)
    level = spell_slot_level or spell.level
    ignored: set[str] = set()
    unavailable: set[str] = set()
    if not continuation:
        if spell.quickeningCost is not None:
            costs = (*costs, spell.quickeningCost)
            payload.label = f"Quickened Spell · {payload.label}"
        costs = resolved_resource_costs(costs, level)
        try:
            validate_resource_payment(sheet, costs + shot_costs)
        except InsufficientResourceError as error:
            await log_blocked_roll(room, sheet, player, payload.sourceLabel, payload.label, str(error), operations)
            raise ActionServiceError(409, str(error)) from error

    if spell.concentration and not continuation:
        await replace_concentration(room, sheet, operations)

    async def resume(interrupted: bool) -> dict[str, Any]:
        if not interrupted and not continuation and spell.components:
            if await offer_spell_interrupt(room, sheet, payload, ignored, unavailable, resume, operations):
                return {"roomId": room.id, "awaitingReaction": True}

        room.pending_cast = None
        payable = costs + shot_costs if not interrupted else tuple(
            cost for cost in costs
            if cost.resource != ResourceId.SPELL_SLOT and cost.resource not in CASTING_SLOT_IDS
        )
        await consume_action_resources(
            room, sheet, player, payable, payload, operations, level,
            casting_spell=True, activation=spell.castingTime, category=ActionCategory.MAGIC,
            ammo=None if interrupted else ammo,
            turn_id=turn_id, activation_instances=1 if interrupted else activation_instances,
            activation_key=activation_key, part_id=part_id,
        )
        if room.encounter and spell.mechanics and spell.mechanics.hitDefense:
            clear_conditions_after_outgoing_roll(room, sheet, payload, operations)
        if after_cast is not None:
            await operations.broadcast_room(room)
            return await after_cast(interrupted)
        if interrupted:
            operations.save(room)
            await operations.broadcast_room(room)
            return {"roomId": room.id, "interrupted": True}
        if room.encounter and spell.mechanics and spell.mechanics.hitDefense:
            from dnd_board.application import defenses
            defenses.set_defense(room, player, sheet, spell.mechanics.hitDefense)
            await operations.broadcast_room(room)
            await operations.broadcast_sheets(room)
            return {"roomId": room.id, "roll": roll_payload_to_dict(payload)}
        if spell.mechanics and spell.mechanics.compulsoryDash:
            from dnd_board.application.room_state import ActiveConcentration
            from dnd_board.character_sheet import MovementSpell
            grant = MovementSpell((), spell.duration.amount * 10, level, payload.createdAt // 1000,
                                  spell.mechanics.compulsoryDash, payload.id, payload.damageSaveDc)
            room.active_concentrations[sheet.id] = ActiveConcentration(
                sheet.id, spell.id, payload.sourceLabel, [], movementSpell=grant)
        return await store_outgoing_roll(room, sheet, payload, operations)

    async def declare(payment: tuple[ResourceCost, ...]) -> dict[str, Any]:
        nonlocal costs
        if SpellComponent.VERBAL in spell.components:
            from dnd_board.application.hiding import end
            end(room, sheet, player.player_key, "Verbal component")
        costs = payment
        if (spell.castingTime == TimeEconomy.REACTION or spell.quickeningCost is not None
                or check_cast_payment(room.encounter, sheet.id, costs)):
            unavailable.add(sheet.id)
        room.encounter = record_spell_cast(room.encounter, sheet.id, spell.level, spell.quickeningCost is not None)
        return await resume(False)

    if continuation:
        return await resume(False)
    return await resolve_slot_preservation(room, sheet, costs, operations, declare)


def _roll_resolves_immediately(roll: RollPayload) -> bool:
    return (
        (
            roll.resolution == RollResolutionMode.HEAL_SELF
            and roll.source.section != SheetSectionType.SPELLS
        )
        or roll.resolution == RollResolutionMode.APPLY_TO_SELF
    )


def _created_log_entry(payload: RollPayload) -> RollLogEntry:
    return RollLogEntry(
        id=f"log-{payload.id}",
        entryType=RollLogEntryType.ROLL_CREATED,
        createdAt=payload.createdAt,
        roll=payload,
    )


def _roll_queue_key(roll: RollPayload) -> tuple[str, str, str, str]:
    return roll.queue_key()
