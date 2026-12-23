"""Resolve one ordinary Reaction against the departing creature before the DM moves it."""
from dataclasses import replace

from pydantic import BaseModel, StrictBool

from dnd_board.application import movement, unarmed
from dnd_board.application.action_service import (
    ActionServiceError, assert_activation_allowed, clear_conditions_after_outgoing_roll,
    consume_action_resources, consume_circumstance,
)
from dnd_board.application.history import public_subject
from dnd_board.application.inspiration import offer_inspiration
from dnd_board.application.resolution_service import ResolutionOperations, resolve_pending_roll
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import (
    AttackAction, AttackActionType, AttackKind, AttackRangeType, CharacterSheet, ConditionType, RollPayload,
    TimeEconomy, WeaponProperty, build_combined_attack_roll_payload, effective_attack_action, enum_key, weapon_attack_is_wielded,
)
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.shared.character_effects import first_attack_roll_effect
from dnd_board.rules.shared.effects import AttackRollEffect, AttackRollType


class Request(BaseModel):
    attacker: str
    departure: movement.Departure
    visible: StrictBool
    leaves: StrictBool
    confirmed: StrictBool
    withinFiveFeet: StrictBool
    defenderSeesAttacker: StrictBool | None = None
    attackId: str | None = None
    weaponOption: str | None = None
    control: unarmed.Action | None = None
    sizeAllowed: StrictBool = False


def eligible(sheet: CharacterSheet, attack: AttackAction) -> bool:
    effects = attack.mechanics.activatedEffects if attack.mechanics else []
    return (
        not attack.placeholder and attack.activation == TimeEconomy.ACTION and attack.attackKind == AttackKind.STANDARD
        and attack.attackRange == AttackRangeType.MELEE and attack.attackType != AttackActionType.THROWN_WEAPON
        and weapon_attack_is_wielded(sheet, attack)
        and len(effects) == 1 and isinstance(effects[0], AttackRollEffect)
        and effects[0].attack.attackType == AttackRollType.WEAPON
        and not first_attack_roll_effect(effects[0].onHit) and not first_attack_roll_effect(effects[0].onMiss)
    )


def melee_options(sheet: CharacterSheet, attack: AttackAction):
    return [option for option in attack.weaponAttackOptions or ()
            if eligible(sheet, effective_attack_action(sheet, attack, enum_key(option.id)))]


async def react(room: Room, player: Player, actor: CharacterSheet, mover: CharacterSheet,
                turn: str, request: Request, operations: ResolutionOperations):
    if not room.encounter or mover.id == actor.id or not all(
        public_subject(room, s.id) and any(p.participantId == s.id for p in room.encounter.participants)
        for s in (actor, mover)
    ):
        raise ActionServiceError(409, "Choose two different public encounter participants")
    if not request.confirmed or not movement.departure_provokes(
        mover, request.departure, request.visible, request.leaves,
    ):
        raise ActionServiceError(409, "Confirm an eligible attack before the creature leaves reach")
    if (ConditionType.CHARMED in actor.conditions and ConditionType.CHARMED not in actor.suppressedConditions
            and any(source.targetSheetId == actor.id and source.casterSheetId == mover.id
                    and source.condition == ConditionType.CHARMED
                    for active in room.active_concentrations.values() for source in active.conditionSources)):
        raise ActionServiceError(409, "A Charmed creature cannot attack its charmer")
    actions = operations.action_operations
    if request.control:
        if (request.attackId is not None or request.weaponOption is not None or not request.withinFiveFeet
                or request.control not in (unarmed.Action.GRAPPLE, unarmed.Action.PRONE, unarmed.Action.PUSH)):
            raise ActionServiceError(400, "Choose one Grapple or Shove within 5 feet")
        if not request.sizeAllowed or (actor.creatureSize and mover.creatureSize
                                      and mover.creatureSize.value > actor.creatureSize.value + 1):
            raise ActionServiceError(409, "Target must be at most one size larger")
        result = await unarmed.perform(room, player, actor, mover, request.control, turn, actions, opportunity=True)
        if not room.pending_save and not room.pending_inspiration:
            await actions.broadcast_sheets(room)
        return result

    attack = next((a for a in actor.attacks if a.id == request.attackId), None)
    if not attack or not eligible(actor, attack):
        raise ActionServiceError(409, "Choose a wielded melee weapon or Unarmed Strike")
    if request.weaponOption is not None and not any(
        enum_key(option.id) == request.weaponOption for option in melee_options(actor, attack)
    ):
        raise ActionServiceError(400, "Choose a melee weapon option")
    if not request.withinFiveFeet and (attack.attackType == AttackActionType.UNARMED_STRIKE
                                      or WeaponProperty.REACH not in (attack.properties or [])):
        raise ActionServiceError(409, "This attack requires a target within 5 feet")
    if mover.dodging and request.defenderSeesAttacker is None:
        raise ActionServiceError(409, "Confirm whether the dodging mover sees the attacker")
    await assert_activation_allowed(room, actor, player, TimeEconomy.REACTION, attack.name, "Opportunity Attack",
                                    actions, ActionCategory.ATTACK, turn)
    payload = build_combined_attack_roll_payload(actor, player.player_key, attack, request.weaponOption)
    # This attack is bound to the mover, independent of any existing draggable attack card.
    payload = replace(payload, source=replace(payload.source, actionId="opportunity"),
                      attackKind=AttackKind.OPPORTUNITY, sourceLabel=f"Opportunity Attack · {attack.name}",
                      withinFiveFeet=request.withinFiveFeet,
                      defenderSeesAttacker=request.defenderSeesAttacker if mover.dodging else None)
    await consume_action_resources(room, actor, player, attack.resourceCosts, payload, actions,
                                   activation=TimeEconomy.REACTION, category=ActionCategory.ATTACK, turn_id=turn)
    consume_circumstance(room, actor, payload)

    async def resolve(roll: RollPayload):
        clear_conditions_after_outgoing_roll(room, actor, roll, actions)
        await actions.broadcast_room(room)
        result = await resolve_pending_roll(room, roll, mover, False, operations)
        await actions.broadcast_sheets(room)
        return result

    return await offer_inspiration(room, actor, payload, resolve) or await resolve(payload)
