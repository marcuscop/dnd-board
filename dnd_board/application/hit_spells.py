"""Optional spell damage that belongs to the attack currently being resolved."""
from dataclasses import replace
from time import time_ns

from dnd_board.character_sheet import (
    AttackActionType, CharacterSheet, DiceType, EffectChoicePromptOption, ResolutionInterceptorPrompt,
    ResolutionInterceptorTrigger, ResolutionInterceptorType, RollPayload, RollResolutionMode, RollSource,
    SheetSectionType, SpellEntry, WeaponCategory, enum_label, spell_cast_key, untrained_worn_armor,
)
from dnd_board.rules.encounter import (
    ActionCategory, EncounterState, UsageScope, authorize_activation, interaction_usage_allowed,
    spell_timing_blocker,
)
from dnd_board.rules.shared.character_effects import (
    direct_target_creature_types, first_damage_effect, scaled_dice_amount,
)
from dnd_board.rules.shared.condition_effects import activation_blocking_condition
from dnd_board.rules.shared.effects import ApplyEffect, DiceAmount
from dnd_board.rules.shared.resources import ResourceCost, ResourceId, allows_slot_instead


def hit_spell_choices(owner: CharacterSheet, encounter: EncounterState | None):
    for spell in owner.spells:
        if not spell.mechanics or not spell.mechanics.meleeHitSpell:
            continue
        if not authorize_activation(encounter, owner.id, spell.castingTime, ActionCategory.MAGIC).allowed:
            continue
        if spell_timing_blocker(encounter, owner.id, spell.level, False) or untrained_worn_armor(owner):
            continue
        if activation_blocking_condition(owner.conditions, spell.castingTime, spell.components,
                                         explicit_suppressions=owner.suppressedConditions):
            continue
        key = spell_cast_key(owner, spell)
        # Legacy preparations may have stored empty costs when this spell had two controls.
        payment = spell.resourceId or ResourceId.SPELL_SLOT
        spell = replace(spell, resourceCosts=(ResourceCost(payment),))
        if spell.resourceId and any(r.resource == spell.resourceId and r.currentUses > 0 for r in owner.resources):
            yield EffectChoicePromptOption(f"{key}-free", "Free cast · 1 per Long Rest"), spell, None
        if spell.resourceId and not allows_slot_instead(spell.resourceId):
            continue
        if interaction_usage_allowed(encounter, owner.id, ResourceId.SPELL_SLOT, UsageScope.ONCE_ON_ANY_TURN):
            for r in owner.resources:
                if r.spellSlotLevel and r.spellSlotLevel >= spell.level and r.currentUses > 0:
                    yield EffectChoicePromptOption(f"{key}-{r.spellSlotLevel}", f"Level {r.spellSlotLevel} slot"), spell, r.spellSlotLevel


def hit_spell_prompt(
    owner: CharacterSheet, target: CharacterSheet, attack: RollPayload, source: RollPayload,
    encounter: EncounterState | None, execution_id: int,
) -> ResolutionInterceptorPrompt | None:
    if not attack.boundAttackId and attack.source.section != SheetSectionType.ATTACKS:
        return None
    weapon = next((a for a in owner.attacks if a.id == (attack.boundAttackId or attack.source.sourceId)), None)
    if weapon is None or (weapon.attackType != AttackActionType.UNARMED_STRIKE
                          and weapon.weaponCategory != WeaponCategory.MELEE):
        return None
    choices = list(hit_spell_choices(owner, encounter))
    if not choices:
        return None
    label = enum_label(choices[0][1].name)
    now = time_ns()
    return ResolutionInterceptorPrompt(
        id=f"hit-spell-{now}", interceptorType=ResolutionInterceptorType.HIT_SPELL,
        trigger=ResolutionInterceptorTrigger.AFTER_HIT, sourceRoll=source, pendingRoll=attack,
        targetSheetId=target.id, targetTokenId=target.tokenId, targetName=target.name,
        ownerSheetId=owner.id, ownerTokenId=owner.tokenId, ownerName=owner.name, ownerPlayerKey=owner.owner,
        label=label, description="Spend a Bonus Action to add damage to this hit. Confirm you can speak.",
        useLabel=label, declineLabel="Skip", createdAt=now, interaction=None, effectExecutionId=execution_id,
        choiceOptions=[*(choice for choice, _, _ in choices), EffectChoicePromptOption("skip", "Skip")],
    )


def hit_spell_declaration(owner: CharacterSheet, spell: SpellEntry, kind: str = "hit") -> RollPayload:
    now = time_ns()
    label = enum_label(spell.name)
    return RollPayload(
        id=f"hit-spell-{now}", sheetId=owner.id, tokenId=owner.tokenId, roller=owner.owner,
        source=RollSource(SheetSectionType.SPELLS, spell_cast_key(owner, spell), kind),
        sourceLabel=label, label=label, resolution=RollResolutionMode.NONE, iconUrl=None,
        dice=[], diceType=DiceType.D20, die="d20", modifier=0, modifierBreakdown=[], total=0, createdAt=now,
    )


def hit_spell_damage(owner: CharacterSheet, target: CharacterSheet, spell: SpellEntry, slot: int | None) -> ApplyEffect:
    # A single typed damage pool keeps target bonuses, critical dice and defenses together.
    base = None
    count = bonus = 0
    for root in spell.mechanics.activatedEffects:
        types = direct_target_creature_types(root)
        if types and not set(types).intersection(target.creatureTypes):
            continue
        part = first_damage_effect(root)
        if base is None:
            base = part
        elif part.damageType != base.damageType or part.amount.diceType != base.amount.diceType:
            raise ValueError("Hit spell damage must share one damage type and die")
        dice, static = scaled_dice_amount(part, owner, spell.level, slot)
        count += dice
        bonus += static
    if base is None:
        raise ValueError("Missing hit spell damage")
    return ApplyEffect(replace(base, amount=DiceAmount(count, base.amount.diceType, bonus), scaling=[]))
