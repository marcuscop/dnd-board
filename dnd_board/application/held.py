"""Cast on Ready. Hold the paid spell, then spend only a Reaction to release it."""
from dataclasses import replace
from time import time_ns
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictBool

from dnd_board.application import nearby
from dnd_board.application.action_service import (
    ActionOperations, ActionServiceError, _declare_spell, _spell_effect_instance_count, assert_activation_allowed,
    clear_conditions_after_event, consume_circumstance,
    assert_spell_cast_allowed, find_spell, replace_concentration, validate_spell_slot_level,
)
from dnd_board.application.declarations import Selection, TargetSight
from dnd_board.application.volley import bind_darts
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import public_subject, record_event
from dnd_board.application.hit_spells import hit_spell_declaration
from dnd_board.application.inspiration import offer_inspiration, offer_outgoing_inspiration
from dnd_board.application.resolution_service import ResolutionOperations, resolve_pending_roll
from dnd_board.application.room_state import ActiveConcentration, Player, Room
from dnd_board.character_sheet import (
    Cover, cover_from_origin,
    CharacterSheet, ConditionType, HeldSpell, SpellComponent, SpellDurationUnit, SpellEntry,
    SpellRangeType, TimeEconomy, TurnProtection, ability_modifier, attack_needs_distance, build_spell_healing_roll_payload,
    build_spell_damage_roll_payload, enum_key, enum_label, spell_casting_ability,
)
from dnd_board.rules.encounter import ActionCategory, EncounterStatus
from dnd_board.rules.shared.effects import ApplyEffect, HealingEffect
from dnd_board.rules.shared.resources import allows_slot_instead


class Declare(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    castKey: str
    slot: int | None = None
    protection: StrictBool
    trigger: str = Field(min_length=1, max_length=160)
    confirmed: StrictBool


class Release(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    abandon: StrictBool = False
    confirmed: StrictBool = False
    targets: list[str] = Field(default_factory=list)
    invalid: int = Field(default=0, ge=0)
    withinFiveFeet: StrictBool | None = None
    defenderSeesAttacker: StrictBool | None = None
    targetSight: TargetSight | None = None
    cover: Cover | None = None
    nearbyEnemy: str | None = None


def can_hold(spell: SpellEntry) -> bool:
    if (spell.castingTime != TimeEconomy.ACTION or spell.castingDuration or not spell.mechanics
            or set(spell.components) != {SpellComponent.VERBAL, SpellComponent.SOMATIC}):
        return False
    if spell.mechanics.readyRangedAttack or spell.mechanics.readyDartsBlockedBy:
        return spell.targeting.rangeType == SpellRangeType.DISTANCE
    if spell.targeting.rangeType != SpellRangeType.TOUCH:
        return False
    if spell.mechanics.readyMeleeAttack:
        return True
    if spell.mechanics.turnProtection:
        return True
    effects = spell.mechanics.activatedEffects
    return bool(spell.duration.unit == SpellDurationUnit.INSTANTANEOUS and effects and len(effects) == 1
                and isinstance(effects[0], ApplyEffect) and isinstance(effects[0].effect, HealingEffect))


async def declare(room: Room, player: Player, sheet: CharacterSheet, request: Declare, turn: str,
                  actions: ActionOperations):
    if not room.encounter or room.encounter.currentParticipantId != sheet.id or not request.confirmed:
        raise ActionServiceError(409, "Confirm a perceivable trigger and components on your turn")
    spell = find_spell(sheet, request.castKey, protection=request.protection)
    if not can_hold(spell):
        raise ActionServiceError(409, "Choose a supported one-action spell")
    slot = request.slot
    if slot is not None and not spell.level:
        raise ActionServiceError(409, "Cantrips do not use a slot")
    if slot is None and not spell.resourceId and spell.level:
        raise ActionServiceError(409, "Choose a spell slot")
    if slot is not None and spell.resourceId and not allows_slot_instead(spell.resourceId):
        raise ActionServiceError(409, "This source cannot use a spell slot")
    validate_spell_slot_level(sheet, spell, slot)
    level = slot or spell.level
    label = enum_label(spell.name)
    try:
        ability = spell_casting_ability(sheet, spell)
    except ValueError as error:
        raise ActionServiceError(409, str(error)) from error
    plan = HeldSpell(uuid4().hex, request.trigger, replace(spell.status), ability, level, 1)
    if spell.mechanics.readyRangedAttack or spell.mechanics.readyDartsBlockedBy:
        plan.rangeFeet = spell.targeting.distanceFeet
        plan.darts = spell.mechanics.readyDartsBlockedBy is not None
        plan.limit = _spell_effect_instance_count(sheet, spell, 0, slot, None)
    plan.melee = spell.mechanics.readyMeleeAttack
    if rule := spell.mechanics.turnProtection:
        plan.limit += (level - spell.level) * rule.extraTargetsPerLevel
        amount = max(0, ability_modifier(getattr(sheet.abilityScores, enum_key(ability))))
        plan.protection = TurnProtection([], rule.immunity, amount, rule.casterTurns, level, 0)
    await assert_activation_allowed(room, sheet, player, TimeEconomy.ACTION, label, "Ready", actions,
                                    ActionCategory.MAGIC, turn)
    await assert_spell_cast_allowed(room, sheet, player, spell, actions, slot)

    async def finish(interrupted: bool):
        clear_conditions_after_event(room, sheet, actions.state_persistence, activating=True, is_spell=True)
        if not interrupted:
            if not spell.concentration:
                await replace_concentration(room, sheet, actions)
            room.active_concentrations[sheet.id] = ActiveConcentration(sheet.id, spell.id, label, [], held=plan)
        result = "Interrupted" if interrupted else "Holding until next turn"
        record_event(room, player, sheet.id, "ready", f"{sheet.name} · {label} L{level} · {result}")
        await actions.broadcast_sheets(room)
        return {"outcome": result}

    return await _declare_spell(room, sheet, player, spell, hit_spell_declaration(sheet, spell, "casting"),
                                slot, actions, turn, after_cast=finish)


async def release(room: Room, player: Player, sheet: CharacterSheet, request: Release, turn: str,
                  sheets: list[CharacterSheet], actions: ActionOperations, resolution: ResolutionOperations):
    active = room.active_concentrations.get(sheet.id)
    if (not active or not (plan := active.held) or plan.id != request.id or not room.encounter
            or room.encounter.turnId != turn or room.encounter.status != EncounterStatus.ACTIVE):
        raise ActionServiceError(409, "Check the turn and held spell")
    label = active.spellName

    async def publish(result):
        record_event(room, player, sheet.id, "ready", f"{sheet.name} · {label} · {result}")
        await actions.broadcast_room(room)
        await actions.broadcast_sheets(room)
        return {"outcome": result}

    if request.abandon:
        del room.active_concentrations[sheet.id]
        return await publish("Ended Concentration")
    targets = request.targets
    if (not request.confirmed or not 1 <= len(targets) + request.invalid <= plan.limit
            or (plan.darts and len(targets) + request.invalid != plan.limit)
            or (not plan.darts and len(set(targets)) != len(targets))):
        raise ActionServiceError(409, "Confirm the finished trigger and eligible targets")
    available = {s.id: s for s in sheets if public_subject(room, s.id)}
    if any(key not in available for key in targets):
        raise ActionServiceError(404, "Choose visible creatures")
    if request.nearbyEnemy is not None:
        if player.player_key != "dm" or plan.darts or plan.melee or not plan.rangeFeet or len(targets) != 1:
            raise ActionServiceError(409, "Only the DM can confirm nearby enemies on a ranged attack")
        request = nearby.confirmed_request(request, sheet.id, targets[0], sheets)
    if request.cover is not None and (player.player_key != "dm" or plan.darts or not (plan.rangeFeet or plan.melee)):
        raise ActionServiceError(409, "Only the DM can rule on cover for a held attack")
    if any(key != sheet.id and cover_from_origin(available[key], request.cover) == Cover.TOTAL for key in targets):
        raise ActionServiceError(409, "Total Cover blocks this spell")
    recipients = [available[key] for key in targets if ConditionType.DEAD not in available[key].conditions]
    auth = await assert_activation_allowed(room, sheet, player, TimeEconomy.REACTION, label, "Release",
                                           actions, turn_id=turn)
    payload = None
    projectiles = []
    if recipients and not plan.protection:
        matches = [s for s in sheet.spells if s.id == active.spellId and s.status == plan.preparation]
        if len(matches) != 1 or not can_hold(matches[0]):
            raise ActionServiceError(409, "Check the original spell preparation")
        try:
            if spell_casting_ability(sheet, matches[0]) != plan.ability:
                raise ActionServiceError(409, "Restore the original casting ability")
            spell = matches[0]
            if plan.rangeFeet or plan.melee:
                projectiles = bind_projectiles(sheet, player, spell, plan, request, recipients)
            else:
                payload = build_spell_healing_roll_payload(sheet, player.player_key, spell, 0, plan.level)
        except ValueError as error:
            raise ActionServiceError(409, str(error)) from error
        if payload:
            payload.source = replace(payload.source, actionId="release-" + uuid4().hex)
    commit_action_authorization(room, sheet.id, auth)
    del room.active_concentrations[sheet.id]
    if recipients and plan.protection:
        grant = replace(plan.protection, targets=[s.id for s in recipients], startedAt=time_ns() // 1000)
        room.active_concentrations[sheet.id] = replace(active, held=None, protection=grant)
    result = ", ".join(s.name for s in recipients)
    if failed := request.invalid + len(targets) - len(recipients):
        result += f" · No effect on {failed} invalid target(s)"
    if plan.darts and len(projectiles) < len(recipients):
        result += f" · Shield blocked {len(recipients) - len(projectiles)} dart(s)"
    if projectiles:
        room.selection = Selection(sheet.id, [], False, None, projectiles=projectiles)
    if not payload:
        return await publish("Released · " + result)

    async def resolve(roll):
        response = await resolve_pending_roll(room, roll, recipients[0], False, resolution)
        await actions.broadcast_room(room)
        await actions.broadcast_sheets(room)
        return response

    return await offer_inspiration(room, sheet, payload, resolve) or await resolve(payload)


def bind_projectiles(sheet, player, spell, plan, request, recipients):
    """Freeze assignments before any damage or decision, including repeated recipients."""
    blocker = spell.mechanics.readyDartsBlockedBy
    if (plan.darts != bool(blocker) or plan.melee != spell.mechanics.readyMeleeAttack
            or not (blocker or spell.mechanics.readyRangedAttack or plan.melee)
            or plan.limit != _spell_effect_instance_count(sheet, spell, 0, plan.level or None, None)):
        raise ActionServiceError(409, "Restore the original spell effect")
    if request.cover is not None or request.defenderSeesAttacker is not None or request.targetSight is not None:
        if player.player_key != "dm" or plan.darts:
            raise ActionServiceError(409, "Only the DM can rule on cover or sight for an attack roll")
    if plan.darts:
        return bind_darts(sheet, player, spell, plan.level, recipients)
    target = recipients[0]
    close, sees = request.withinFiveFeet, request.defenderSeesAttacker
    needs_close = attack_needs_distance(target)
    if ((needs_close or target.dodging) and player.player_key != "dm"
            or needs_close and close is None or target.dodging and sees is None):
        raise ActionServiceError(409, "Ask the DM to release with distance and sight confirmed")
    roll = build_spell_damage_roll_payload(sheet, player.player_key, spell, 0, plan.level or None)
    roll.source = replace(roll.source, actionId="release-" + uuid4().hex)
    roll.withinFiveFeet = bool(close)
    roll.defenderSeesAttacker = sees
    roll.targetSight = request.targetSight
    roll.nearbyEnemy = request.nearbyEnemy is not None
    roll.cover = request.cover
    return [(target.id, roll)]


async def resolve_projectile(room, caster, target, payload, actions, resolution):
    """Resume through the selected-target loop after each optional decision."""
    consume_circumstance(room, caster, payload)

    async def resolve(roll):
        from dnd_board.application.hiding import reveal_attack
        reveal_attack(room, caster, roll)
        clear_conditions_after_event(room, caster, actions.state_persistence,
                                     is_attack=roll.containsAttack, deals_damage=not roll.containsAttack)
        return await resolve_pending_roll(room, roll, target, False, resolution)

    return await offer_outgoing_inspiration(room, caster, payload, resolve)
