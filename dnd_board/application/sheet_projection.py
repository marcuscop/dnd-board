from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from dnd_board.rules.metamagic import QUICKENED_KEY_PREFIX, quickening_cost
from dnd_board.character_sheet import (
    AttackRangeType,
    CharacterSheet,
    DamageType,
    EquipmentSlot,
    SpellEntry, SpellId,
    spell_cast_key,
    enum_key,
    enum_label,
    serialize_dataclass,
    attack_requires_wielded_weapon,
    attack_needs_distance,
    weapon_attack_is_wielded,
)
from dnd_board.rules.shared.condition_effects import critical_on_close_hit
from dnd_board.rules.shared.character_effects import (
    activated_effect_label,
    activated_effect_node,
    first_applied_effect,
    first_attack_roll_effect,
    scaled_instance_count,
)
from dnd_board.rules.shared.effects import (
    ActivatedEffect,
    ApplyEffect,
    AttackRollEffect,
    ChoiceEffect,
    ConditionalEffect,
    ConditionChangeEffect,
    ContestedCheckEffect,
    DamageEffect,
    EffectNode,
    FeatureMechanics,
    HealingEffect,
    RepeatedEffect,
    SavingThrowEffect,
    ScalingBasis,
    SequenceEffect,
    TemporaryHitPointsEffect,
    SelectWeaponEffect,
)
from dnd_board.rules.shared.weapon_effects import blocked_opportunity, eligible_weapon_attacks, weapon_selection_effect
from dnd_board.rules.shared.resources import ResourceId, allows_slot_instead
from dnd_board.rules.equipment import valid_equipment_slots
from dnd_board.rules.inventory import catalog


class ActionControlKind(Enum):
    ATTACK = "attack"
    DAMAGE = "damage"
    HEALING = "healing"
    TEMPORARY_HIT_POINTS = "temporaryHitPoints"
    EFFECT = "effect"
    BOUND_WEAPON_ATTACK = "boundWeaponAttack"
    BOUND_WEAPON_EFFECT = "boundWeaponEffect"


@dataclass(frozen=True)
class SpellControlChoice:
    index: int
    label: str


@dataclass(frozen=True)
class EffectActionControl:
    kind: ActionControlKind
    label: str
    effectIndex: int | None = None
    instanceCount: int = 1
    choices: tuple[SpellControlChoice, ...] = ()
    attackId: str | None = None
    damageType: DamageType | None = None
    attackRange: AttackRangeType | None = None


@dataclass(frozen=True)
class SpellCastOption:
    slotLevel: int
    actions: tuple[EffectActionControl, ...]
    pactSlot: bool = False


@dataclass(frozen=True)
class SpellControlProjection:
    requiresSpellSlot: bool
    allowsFreeCast: bool
    actions: tuple[EffectActionControl, ...]
    castOptions: tuple[SpellCastOption, ...] = ()


def project_sheet(sheet: CharacterSheet) -> dict[str, object]:
    from dnd_board.application.reaction_attack import eligible, options
    from dnd_board.character_sheet import AttackKind, TokenKind
    from dnd_board.rules.martial_arts import bonus_strike, ordinary_strike, patient_defense, step_of_the_wind, strike_dcs
    from dnd_board.rules import loads
    from dnd_board.application.held import can_hold

    def reaction_controls(attack, kind, prefix):
        allowed = eligible(sheet, attack, kind)
        choices = options(sheet, attack, kind) if allowed else []
        return {
            prefix + "Eligible": allowed,
            prefix + "Options": [{"id": enum_key(option.id), "label": option.label} for option in choices],
        }

    from dnd_board.application.initiative_recovery import choices as recovery_choices

    from dnd_board.application.supplies import NEEDS
    from dnd_board.rules.weather import options as temperature_options
    projected = serialize_dataclass(sheet)
    if defense := patient_defense(sheet):
        projected["patientDefense"] = dict(focus=defense.focus, free=defense.free.label, focused=defense.focused.label)
    if step := step_of_the_wind(sheet, True):
        projected["stepWind"] = dict(passenger=step.passenger, focus=next(
            (r.currentUses for r in sheet.resources if r.resource == step.costs[0].resource), 0))
    projected["strikeDCs"] = strike_dcs(sheet)
    if bonus_strike(sheet):
        projected["bonusStrike"] = True
    if sheet.kind == TokenKind.CHARACTER:
        projected["loadOptions"] = loads.options(sheet)
    projected["dailyNeeds"] = NEEDS
    projected["temperatureOptions"] = temperature_options(sheet)
    if refills := [choice.public() for choice in recovery_choices(sheet)]:
        projected["initiativeRefills"] = refills
    if projected.pop("knockout", None) is not None:
        projected["knockoutResting"] = sheet.knockoutResting
        if sheet.knockoutResting:
            projected["knockoutRestSeconds"] = sheet.knockout.restSeconds
    projected["attackNeedsDistance"] = attack_needs_distance(sheet)
    projected["criticalOnCloseHit"] = critical_on_close_hit(sheet.conditions, sheet.suppressedConditions)
    projected["attacks"] = [
        {
            **serialized,
            **({"flurryEligible": True} if sheet.flurry and ordinary_strike(attack) else {}),
            **({"bonusStrike": True} if bonus_strike(sheet, attack) else {}),
            **reaction_controls(attack, AttackKind.OPPORTUNITY, "opportunity"),
            **reaction_controls(attack, AttackKind.READIED, "ready"),
            "available": weapon_attack_is_wielded(sheet, attack),
            "unavailableReason": (
                None
                if weapon_attack_is_wielded(sheet, attack)
                else "Weapon is not wielded"
            ),
            "requiresWieldedWeapon": attack_requires_wielded_weapon(sheet, attack),
        }
        for attack, serialized in zip(sheet.attacks, projected["attacks"])
    ]
    from dnd_board.application.weapon_bonds import attack_choices, control
    if bond := control(sheet):
        projected["weaponBond"] = bond
        for attack, data in zip(sheet.attacks, projected["attacks"]):
            options = [{"id": c.key, "label": c.label} for c in attack_choices(sheet, attack)]
            if options:
                if attack.activeSpellConditions:
                    options.extend(data.get("weaponAttackOptions", []))
                data["weaponAttackOptions"] = options
    for attack, data in zip(sheet.attacks, projected["attacks"]):
        if not any(o.modification.damageDice and o.modification.fixedAbility for o in attack.weaponAttackOptions or ()):
            continue
        for option in data.get("weaponAttackOptions") or ():
            key = option["id"]
            if key.startswith("bond-"):
                from dnd_board.application.weapon_bonds import select_attack
                selected = select_attack(sheet, attack, key)
            else:
                from dnd_board.character_sheet import effective_attack_action
                selected = effective_attack_action(sheet, attack, key)
            option["damageDie"] = selected.damageDie
    from dnd_board.application.ammunition import label as ammo_label
    from dnd_board.application.weapon_range import limits
    from dnd_board.character_sheet import melee_reach
    for attack, data in zip(sheet.attacks, projected["attacks"]):
        options = [*data.get("weaponAttackOptions", []), *data.get("readyOptions", [])]
        keys = {"", *(o["id"] for o in options)}
        if ammo := ammo_label(sheet, attack):
            data["ammunition"] = ammo
        if reach := melee_reach(attack):
            data["reachFeet"] = reach
        ranges = {key: bounds for key in keys if (bounds := limits(sheet, attack, key or None))}
        if ranges:
            data["weaponRanges"] = ranges
    projected["stock"] = catalog()
    from dnd_board.rules.equipment import held_benefit, worn_benefit

    projected["equipment"] = [
        {
            **serialized,
            **({"gripNote": note} if (note := held_benefit(sheet, item)[1] or worn_benefit(sheet.id, sheet.equipment, item)[1]) else {}),
            "validSlots": [
                enum_key(slot)
                for slot in EquipmentSlot
                if slot in valid_equipment_slots(item)
            ],
        }
        for item, serialized in zip(sheet.equipment, projected["equipment"])
    ]
    projected["abilities"] = [
        {
            **serialized,
            "controls": serialize_dataclass(feature_action_controls(sheet, ability.mechanics)),
        }
        for ability, serialized in zip(sheet.abilities, projected["abilities"])
    ]
    from dnd_board.application.table_spells import casting_options
    from dnd_board.application.exchanges import choices
    projected["exchanges"] = [
        {"key": key, "label": label, "activation": enum_key(rule.activation),
         "temporary": rule.extendUntilLongRest}
        for key, label, rule, _ in choices(sheet)
    ]
    from dnd_board.rules.shared.condition_effects import casting_restriction, speechless_condition
    projected["speechless"] = bool(speechless_condition(sheet))
    projected["tableCasts"] = [
        {"key": option.key, "label": option.label, "effect": option.spell.tableEffect.summary,
         "requirement": option.requirement, "slot": option.slot,
         **({"castBlock": reason} if (reason := casting_restriction(sheet, option.spell)) else {})}
        for option in casting_options(sheet)
    ]
    projected["spells"] = [
        {
            **serialized,
            "castKey": spell_cast_key(sheet, spell),
            "canHold": can_hold(spell),
            **({"castBlock": reason} if (reason := casting_restriction(sheet, spell)) else {}),
            **({"movementSpell": {"openingDash": spell.mechanics.movementOnCast is not None,
                                 "summary": spell.mechanics.movementSummary}}
               if spell.mechanics and spell.mechanics.bonusMovementActions else {}),
            **({"repeatedAttack": serialize_dataclass(spell.mechanics.repeatedAttack)}
               if spell.mechanics and spell.mechanics.repeatedAttack else {}),
            **({"conjuredWeapon": serialize_dataclass(spell.mechanics.conjuredWeapon)}
               if spell.mechanics and spell.mechanics.conjuredWeapon else {}),
            **({"area": serialize_dataclass(spell.mechanics.sustainedArea)}
               if spell.mechanics and spell.mechanics.sustainedArea else {}),
            **({"protection": {"extraTargets": rule.extraTargetsPerLevel, "immunity": enum_label(rule.immunity)}}
               if spell.mechanics and (rule := spell.mechanics.turnProtection) else {}),
            **({"quickened": {"key": QUICKENED_KEY_PREFIX + spell_cast_key(sheet, spell),
                              "resource": enum_key(cost.resource), "amount": cost.amount}}
               if (cost := quickening_cost(sheet, spell)) else {}),
            "controls": serialize_dataclass(spell_control_projection(sheet, spell)),
        }
        for spell, serialized in zip(sheet.spells, projected["spells"])
    ]
    return projected


def feature_action_controls(
    sheet: CharacterSheet,
    mechanics: FeatureMechanics | None,
) -> tuple[EffectActionControl, ...]:
    if mechanics is None:
        return ()
    return _bound_weapon_controls(sheet, mechanics.activatedEffects)


def spell_control_projection(sheet: CharacterSheet, spell: SpellEntry) -> SpellControlProjection:
    requires_spell_slot = any(cost.resource == ResourceId.SPELL_SLOT for cost in (spell.resourceCosts or ()))
    return SpellControlProjection(
        requiresSpellSlot=requires_spell_slot,
        allowsFreeCast=allows_slot_instead(spell.resourceId),
        actions=spell_action_controls(sheet, spell, None),
        castOptions=tuple(
            SpellCastOption(level, spell_action_controls(sheet, spell, level), pact)
            for level, pact in spell_slot_options(sheet, spell)
        ),
    )


def spell_slot_options(sheet: CharacterSheet, spell: SpellEntry) -> tuple[tuple[int, bool], ...]:
    if spell.mechanics and spell.mechanics.repeatedAttack and spell.resourceId and not allows_slot_instead(spell.resourceId):
        return ()
    requires_spell_slot = any(cost.resource == ResourceId.SPELL_SLOT for cost in (spell.resourceCosts or ()))
    scales_by_spell_slot = any(
        effect_scales_by_spell_slot(effect)
        for effect in (spell.mechanics.activatedEffects if spell.mechanics is not None else ())
    )
    if not requires_spell_slot and not scales_by_spell_slot and not allows_slot_instead(spell.resourceId):
        return ()
    paid = {(part.slotLevel, part.pactSlot) for part in sheet.spellParts
            if part.castKey == spell_cast_key(sheet, spell) and part.slotLevel}
    slots = set(paid)
    for pool in sheet.resources:
        level = pool.spellSlotLevel
        if not level or level < spell.level or not pool.currentUses:
            continue
        pact = pool.resource == ResourceId.PACT_MAGIC_SLOTS
        if pact and not (spell.level and (requires_spell_slot or allows_slot_instead(spell.resourceId))):
            continue
        slots.add((level, pact))
    # Preserve the legacy default when both pools are available.
    return tuple(sorted(slots, key=lambda pair: (pair[1], pair[0])))


def spell_action_controls(
    sheet: CharacterSheet,
    spell: SpellEntry,
    spell_slot_level: int | None,
) -> tuple[EffectActionControl, ...]:
    if spell.mechanics is None or spell.mechanics.meleeHitSpell or spell.mechanics.sustainedArea or spell.mechanics.conjuredWeapon or spell.id == SpellId.HUNTER_S_MARK:
        return ()

    if spell.mechanics.bonusMovementActions:
        return (EffectActionControl(ActionControlKind.EFFECT, "Cast " + enum_label(spell.name), 0),)
    roots = spell.mechanics.activatedEffects
    weapon_controls = _bound_weapon_controls(sheet, roots)
    damage_actions = [
        root for root in roots
        if weapon_selection_effect(root) is None
        and first_applied_effect(root, DamageEffect) is not None
    ]
    healing_actions = [
        root for root in roots
        if weapon_selection_effect(root) is None
        and first_applied_effect(root, HealingEffect) is not None
        and first_applied_effect(root, DamageEffect) is None
    ]
    temporary_hit_point_actions = [
        root for root in roots
        if weapon_selection_effect(root) is None
        and first_applied_effect(root, TemporaryHitPointsEffect) is not None
    ]
    condition_actions = [
        root for root in roots
        if weapon_selection_effect(root) is None
        and _contains_condition_change(root)
        and first_applied_effect(root, DamageEffect) is None
    ]
    controls: list[EffectActionControl] = list(weapon_controls)
    has_attack = any(
        weapon_selection_effect(root) is None and first_attack_roll_effect(root) is not None
        for root in roots
    )
    has_combined_attack = any(first_attack_roll_effect(root) is not None for root in damage_actions)
    if has_attack and not has_combined_attack:
        controls.append(EffectActionControl(ActionControlKind.ATTACK, "Attack Roll"))

    for effect_index, root in enumerate(damage_actions):
        repeated = _direct_repeated_effect(root)
        instance_count = (
            scaled_instance_count(repeated.instances, sheet, spell.level, spell_slot_level)
            if repeated is not None
            else 1
        )
        authored_label = activated_effect_label(root, "")
        attack = first_attack_roll_effect(root)
        controls.append(EffectActionControl(
            kind=ActionControlKind.DAMAGE,
            attackRange=attack.attack.attackRange if attack else None,
            label=(authored_label or "Instance") if instance_count > 1
            else (authored_label or "Cast") if attack is not None
            else (authored_label or "Damage"),
            effectIndex=effect_index,
            instanceCount=instance_count,
            choices=_effect_choices(root),
        ))
    for effect_index, root in enumerate(healing_actions):
        controls.append(EffectActionControl(
            ActionControlKind.HEALING,
            activated_effect_label(root, "Heal"),
            effectIndex=effect_index,
        ))
    for effect_index, root in enumerate(temporary_hit_point_actions):
        controls.append(EffectActionControl(
            ActionControlKind.TEMPORARY_HIT_POINTS,
            activated_effect_label(root, "Temp HP"),
            effectIndex=effect_index,
        ))
    for effect_index, root in enumerate(condition_actions):
        controls.append(EffectActionControl(
            ActionControlKind.EFFECT,
            activated_effect_label(root, "Effect"),
            effectIndex=effect_index,
            choices=_effect_choices(root),
        ))
    return tuple(controls)


def effect_scales_by_spell_slot(effect: EffectNode | None) -> bool:
    if effect is None:
        return False
    if isinstance(effect, RepeatedEffect) and effect.instances.basis == ScalingBasis.SPELL_SLOT_LEVEL:
        return True
    if isinstance(effect, ApplyEffect):
        return any(scaling.basis == ScalingBasis.SPELL_SLOT_LEVEL for scaling in getattr(effect.effect, "scaling", ()))
    return any(effect_scales_by_spell_slot(child) for child in _effect_children(effect))


def _contains_condition_change(effect: EffectNode | None) -> bool:
    if isinstance(effect, ApplyEffect):
        return isinstance(effect.effect, ConditionChangeEffect)
    return any(_contains_condition_change(child) for child in _effect_children(effect)) if effect is not None else False


def _effect_children(effect: EffectNode) -> tuple[EffectNode | None, ...]:
    if isinstance(effect, ActivatedEffect):
        return (effect.effect,)
    if isinstance(effect, SequenceEffect):
        return tuple(effect.effects)
    if isinstance(effect, SavingThrowEffect):
        return (effect.onFailure, effect.onSuccess)
    if isinstance(effect, AttackRollEffect):
        return (effect.onHit, effect.onMiss)
    if isinstance(effect, ConditionalEffect):
        return (effect.whenTrue, effect.whenFalse)
    if isinstance(effect, ContestedCheckEffect):
        return (effect.onSourceWin, effect.onTargetWin)
    if isinstance(effect, RepeatedEffect):
        return (effect.effect,)
    if isinstance(effect, ChoiceEffect):
        return tuple(choice.effect for choice in effect.choices)
    if isinstance(effect, SelectWeaponEffect):
        return (effect.effect,)
    return ()


def _direct_repeated_effect(effect: EffectNode) -> RepeatedEffect | None:
    core = activated_effect_node(effect)
    return core if isinstance(core, RepeatedEffect) else None


def _effect_choices(effect: EffectNode) -> tuple[SpellControlChoice, ...]:
    core = activated_effect_node(effect)
    if not isinstance(core, ChoiceEffect):
        return ()
    return tuple(SpellControlChoice(index, enum_label(choice.option)) for index, choice in enumerate(core.choices))


def _bound_weapon_controls(
    sheet: CharacterSheet,
    roots: list[EffectNode],
) -> tuple[EffectActionControl, ...]:
    controls: list[EffectActionControl] = []
    for effect_index, root in enumerate(roots):
        found = weapon_selection_effect(root)
        if found is None:
            continue
        _node_id, selection = found
        if blocked_opportunity(sheet, selection.effect):
            continue
        kind = (
            ActionControlKind.BOUND_WEAPON_ATTACK
            if first_attack_roll_effect(selection.effect) is not None
            else ActionControlKind.BOUND_WEAPON_EFFECT
        )
        choices = _effect_choices(selection.effect)
        label = activated_effect_label(root, "Use")
        for attack in eligible_weapon_attacks(sheet, selection.eligibility):
            controls.append(EffectActionControl(
                kind,
                f"{label} {attack.name}",
                effectIndex=effect_index,
                choices=choices,
                attackId=attack.id,
            ))
    return tuple(controls)
