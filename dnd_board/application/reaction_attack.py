"""Single-target strikes paid for with a Reaction."""
from dataclasses import replace

from pydantic import BaseModel, StrictBool, StrictInt

from dnd_board.rules.loading import fired_weapon
from dnd_board.application import ammunition, improvised as objects, nearby, unarmed, weapon_range
from dnd_board.application.action_service import (
    ActionServiceError, assert_activation_allowed, clear_conditions_after_outgoing_roll,
    consume_action_resources, consume_circumstance,
)
from dnd_board.application.declarations import TargetSight
from dnd_board.application.history import public_subject
from dnd_board.application.inspiration import offer_outgoing_inspiration
from dnd_board.application.resolution_service import ResolutionOperations, resolve_pending_roll
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import (
    Cover, cover_from_origin,
    AttackAction, AttackActionType, AttackKind, AttackRangeType, CharacterSheet, ConditionType, RollPayload,
    TimeEconomy, melee_reach, build_combined_attack_roll_payload, effective_attack_action, enum_key, weapon_attack_is_wielded,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.shared.character_effects import first_attack_roll_effect
from dnd_board.rules.shared.effects import AttackRollEffect, AttackRollType


class Strike(BaseModel):
    confirmed: StrictBool
    distanceFeet: StrictInt | None = None
    withinFiveFeet: StrictBool
    defenderSeesAttacker: StrictBool | None = None
    targetSight: TargetSight | None = None
    cover: Cover | None = None
    nearbyEnemy: str | None = None
    attackId: str | None = None
    improvised: objects.Reaction | None = None
    weaponOption: str | None = None
    control: unarmed.Action | None = None
    sizeAllowed: StrictBool = False
    dcAbility: unarmed.DCAbility | None = None


def eligible(sheet: CharacterSheet, attack: AttackAction, kind: AttackKind) -> bool:
    if kind == AttackKind.OPPORTUNITY and (
        attack.attackRange != AttackRangeType.MELEE or attack.attackType in (AttackActionType.THROWN_WEAPON, AttackActionType.TORCH)
    ):
        return False
    effects = attack.mechanics.activatedEffects if attack.mechanics else []
    return (
        not attack.placeholder and attack.activation == TimeEconomy.ACTION and attack.attackKind == AttackKind.STANDARD
        and weapon_attack_is_wielded(sheet, attack)
        and len(effects) == 1 and isinstance(effects[0], AttackRollEffect)
        and effects[0].attack.attackType == AttackRollType.WEAPON
        and not first_attack_roll_effect(effects[0].onHit) and not first_attack_roll_effect(effects[0].onMiss)
    )


def options(sheet: CharacterSheet, attack: AttackAction, kind: AttackKind):
    return [option for option in attack.weaponAttackOptions or ()
            if eligible(sheet, effective_attack_action(sheet, attack, enum_key(option.id)), kind)]


async def strike(room: Room, player: Player, actor: CharacterSheet, target: CharacterSheet,
                 turn: str, request: Strike, kind: AttackKind, operations: ResolutionOperations):
    if not room.encounter or target.id == actor.id or not all(
        public_subject(room, s.id) and any(p.participantId == s.id for p in room.encounter.participants)
        for s in (actor, target)
    ):
        raise ActionServiceError(409, "Choose two different public encounter participants")
    if kind == AttackKind.OPPORTUNITY and actor.opportunityBlocked:
        raise ActionServiceError(409, "No Opportunity Attacks until the start of your next turn")
    if request.nearbyEnemy is not None or request.cover is not None or request.defenderSeesAttacker is not None or request.targetSight is not None:
        if player.player_key != "dm" or request.control:
            raise ActionServiceError(409, "Only the DM can rule on cover or sight for an attack roll")
        if kind == AttackKind.OPPORTUNITY and request.targetSight in ("unseen", "absent"):
            raise ActionServiceError(409, "Opportunity Attacks require a visible mover")
    if request.nearbyEnemy is not None:
        if kind == AttackKind.OPPORTUNITY:
            raise ActionServiceError(409, "Opportunity Attacks are melee attacks")
        request = nearby.confirmed_request(request, actor.id, target.id, operations.all_sheets(room))
    if cover_from_origin(target, request.cover) == Cover.TOTAL:
        raise ActionServiceError(409, "Total Cover blocks this attack")
    if not request.confirmed:
        raise ActionServiceError(409, "Confirm this attack and target")
    label = "Readied Attack" if kind == AttackKind.READIED else "Opportunity Attack"
    if (ConditionType.CHARMED in actor.conditions and ConditionType.CHARMED not in actor.suppressedConditions
            and any(source.targetSheetId == actor.id and source.casterSheetId == target.id
                    and source.condition == ConditionType.CHARMED
                    for active in room.active_concentrations.values() for source in active.conditionSources)):
        raise ActionServiceError(409, "A Charmed creature cannot attack its charmer")
    actions = operations.action_operations
    if request.control:
        if (request.improvised or request.attackId is not None or request.weaponOption is not None or not request.withinFiveFeet
                or request.control not in (unarmed.Action.GRAPPLE, unarmed.Action.PRONE, unarmed.Action.PUSH)):
            raise ActionServiceError(400, "Choose one Grapple or Shove within 5 feet")
        weapon_range.check_reach(5, request.distanceFeet, request.withinFiveFeet)
        if not request.sizeAllowed:
            raise ActionServiceError(409, "Target must be at most one size larger")
        result = await unarmed.perform(room, player, actor, target, request.control, turn, actions, reaction=kind,
                                       dc_ability=request.dcAbility)
        if not room.pending_save and not room.pending_inspiration:
            await actions.broadcast_sheets(room)
        return result, None

    if request.dcAbility is not None:
        raise ActionServiceError(400, "Only Grapple and Shove choose a DC")
    if request.improvised:
        if player.player_key != "dm" or request.attackId or request.weaponOption or request.control:
            raise ActionServiceError(409, "Only the DM can confirm a single improvised attack")
        actor, attack = objects.prepare(actor, request.improvised, request.improvised.ruling)
    else:
        attack = next((a for a in actor.attacks if a.id == request.attackId), None)
    if not attack or not eligible(actor, attack, kind):
        raise ActionServiceError(409, "Choose an eligible wielded weapon or Unarmed Strike")
    if request.weaponOption is not None and not any(
        enum_key(option.id) == request.weaponOption for option in options(actor, attack, kind)
    ):
        raise ActionServiceError(400, "Choose an eligible weapon option")
    effective = effective_attack_action(actor, attack, request.weaponOption)
    if limit := melee_reach(effective):
        weapon_range.check_reach(limit, request.distanceFeet, request.withinFiveFeet)
        long_range = False
    else:
        long_range = weapon_range.check(weapon_range.limits(actor, attack, request.weaponOption),
                                        request.distanceFeet, target, request.withinFiveFeet)
    if target.dodging and request.defenderSeesAttacker is None:
        raise ActionServiceError(409, "Confirm whether the dodging defender sees the attacker")
    ammo = ammunition.prepare(actor, effective, improvised=bool(request.improvised))
    await assert_activation_allowed(room, actor, player, TimeEconomy.REACTION, attack.name, label,
                                    actions, ActionCategory.ATTACK, turn)
    try:
        payload = (weapon_range.miss(actor, player, effective, request.distanceFeet) if long_range and actor.underwater
                   else build_combined_attack_roll_payload(actor, player.player_key, attack, request.weaponOption, long_range=long_range))
    except ValueError as error:
        raise ActionServiceError(400, str(error)) from error
    if request.improvised:
        payload.improvisedAttack = replace(attack, mechanics=None)
    # Keep the bound response independent of an existing draggable attack card.
    payload = replace(payload, source=replace(payload.source, actionId=enum_key(kind)),
                      attackKind=kind, sourceLabel=f"{label} · {attack.name}",
                      withinFiveFeet=request.withinFiveFeet, nearbyEnemy=request.nearbyEnemy is not None,
                      defenderSeesAttacker=request.defenderSeesAttacker, targetSight=request.targetSight, cover=request.cover)
    await consume_action_resources(room, actor, player, attack.resourceCosts, payload, actions,
                                   activation=TimeEconomy.REACTION, category=ActionCategory.ATTACK, turn_id=turn, ammo=ammo)
    consume_circumstance(room, actor, payload)

    async def resolve(roll: RollPayload):
        clear_conditions_after_outgoing_roll(room, actor, roll, actions)
        await actions.broadcast_room(room)
        result = await resolve_pending_roll(room, roll, target, False, operations)
        await actions.broadcast_sheets(room)
        return result

    loading = fired_weapon(actor, effective, improvised=bool(request.improvised))
    if payload.automaticMiss:
        return await resolve(payload), loading
    return await offer_outgoing_inspiration(room, actor, payload, resolve), loading
