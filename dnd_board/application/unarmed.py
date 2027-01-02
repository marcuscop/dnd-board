"""Standard humanoid unarmed options, SRD 5.2.1 pp. 182 and 190."""
from dataclasses import replace
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, StrictInt

from dnd_board.application import flurry
from dnd_board.application.action_service import (
    ActionOperations, ActionServiceError, assert_activation_allowed, consume_action_resources,
    assisted_check, check_bonus_strike, clear_conditions_after_event, consume_circumstance, log_dice,
)
from dnd_board.application.character_state_service import updated_conditions
from dnd_board.application.history import public_subject, record_event
from dnd_board.application.inspiration import offer_inspiration
from dnd_board.application.room_state import Player, Room
from dnd_board.application.save_choice import SaveRequest, offer_save, voluntary_save
from dnd_board.character_sheet import (
    Cover, cover_from_origin,
    AbilityType, AttackKind, CharacterSheet, ConditionType, EquipmentSlot, Grapple, RollPayload, SkillType,
    TimeEconomy, build_saving_throw_roll_payload,
    condition_immunity_blocks, condition_saving_throw_forced_failure_conditions,
)
from dnd_board.rules.martial_arts import FLURRY, strike_dcs
from dnd_board.rules.encounter import ActionCategory, ActivationKey, ActivationKind
from dnd_board.rules.shared.character_effects import character_allocation_value
from dnd_board.rules.shared.condition_effects import condition_blocks_all_actions
from dnd_board.rules.shared.effects import CalculationType


class Action(StrEnum):
    GRAPPLE = "grapple"
    PRONE = "prone"
    PUSH = "push"
    RELEASE = "release"
    ATHLETICS = "escapeAthletics"
    ACROBATICS = "escapeAcrobatics"


DCAbility = Literal["strength", "dexterity"]


class Move(BaseModel):
    distanceFeet: StrictInt | None = None
    target: str
    action: Action
    dcAbility: DCAbility | None = None


STRIKES = {Action.GRAPPLE: "Grapple", Action.PRONE: "Shove prone", Action.PUSH: "Push 5 ft"}


def strike_dc(actor: CharacterSheet, ability: DCAbility | None) -> int:
    dc = strike_dcs(actor).get(ability or "strength")
    if dc is None:
        raise ActionServiceError(409, "Check the available Unarmed Strike DCs and equipment")
    return dc


def strike_size(actor: CharacterSheet, target: CharacterSheet) -> str:
    attacker, defender = actor.creatureSize, target.creatureSize
    if attacker and defender and defender.value > attacker.value + 1:
        raise ActionServiceError(409, "Target must be at most one size larger")
    pair = " against ".join(size.name.title() if size else "unknown" for size in (attacker, defender))
    if not attacker or not defender:
        return f"{pair} · Confirm at most one size larger"
    return pair


def free_hands(sheet: CharacterSheet, slots: dict[str, EquipmentSlot] | None = None) -> int:
    occupied = {EquipmentSlot.TWO_HANDS: 2, EquipmentSlot.MAIN_HAND: 1, EquipmentSlot.OFF_HAND: 1}
    used = sum(occupied.get((slots or {}).get(i.id, i.slot), 0) for i in sheet.equipment)
    weapon = sheet.activeConcentration.conjuredWeapon if sheet.activeConcentration else None
    return 2 - used - int(bool(weapon and weapon.present)) - sum(g.sourceId == sheet.id for g in sheet.grapples)


def end_invalid_holds(room: Room, release: Grapple | None = None) -> None:
    if not room.grapples:
        return
    original = room.grapples
    room.grapples = [
        g for g in original if g != release
        and public_subject(room, g.sourceId) and public_subject(room, g.targetId)
        and ConditionType.GRAPPLED in room.condition_overrides.get(g.targetId, ())
        and not any(condition_blocks_all_actions(c) for c in room.condition_overrides.get(g.sourceId, ()))
    ]
    for target in {g.targetId for g in original} - {g.targetId for g in room.grapples}:
        if target in room.condition_overrides:
            room.condition_overrides[target] = updated_conditions(
                room.condition_overrides[target], ConditionType.GRAPPLED, False,
            )


async def perform(room: Room, player: Player, sheet: CharacterSheet, target: CharacterSheet,
                  action: Action, turn_id: str | None, operations: ActionOperations, *,
                  reaction: AttackKind | None = None, dc_ability: DCAbility | None = None, bonus: bool = False,
                  sequence: str | None = None):
    sequence_key = flurry.key(sheet, sequence, bonus) if sequence is not None else None
    if sequence_key and (reaction or action not in STRIKES):
        raise ActionServiceError(400, "Choose a Flurry strike")
    if bonus:
        if reaction or action not in STRIKES:
            raise ActionServiceError(400, "Choose a Bonus Unarmed Strike")
        check_bonus_strike(sheet)
    if not all(public_subject(room, s.id) for s in (sheet, target)):
        raise ActionServiceError(409, "Both creatures need public sheets")
    if action in STRIKES and cover_from_origin(target) == Cover.TOTAL:
        raise ActionServiceError(409, "Total Cover blocks this strike")
    escape = action in (Action.ATHLETICS, Action.ACROBATICS)
    source, victim = (target, sheet) if escape else (sheet, target)
    hold = next((g for g in sheet.grapples if (g.sourceId, g.targetId) == (source.id, victim.id)), None)

    async def finish(message: str, roll: RollPayload | None = None):
        record_event(room, player, sheet.id, "unarmed", f"{sheet.name} → {target.name} · {message}")
        if roll:
            return await log_dice(room, roll, operations)
        operations.save(room)
        return {"roomId": room.id}

    if escape or action == Action.RELEASE:
        if dc_ability is not None:
            raise ActionServiceError(400, "The existing hold already has a DC")
        if hold is None:
            raise ActionServiceError(409, "No such grapple")
        if not escape:
            end_invalid_holds(room, hold)
            return await finish("Released")
    if action in STRIKES:
        strike_size(sheet, target)
    if action == Action.GRAPPLE and (hold or free_hands(sheet) < 1):
        raise ActionServiceError(409, "Already grappling this target or no free hand")

    if (action == Action.GRAPPLE and ConditionType.GRAPPLED in target.conditions
            and not any(g.targetId == target.id for g in target.grapples)):
        raise ActionServiceError(409, "Resolve the existing manual grapple first")

    label = STRIKES.get(action, "Escape")
    dc = hold.dc if escape else strike_dc(sheet, dc_ability)
    if dc_ability == "dexterity":
        label += " (using Dexterity)"
    category = ActionCategory.OTHER if escape else ActionCategory.ATTACK
    if reaction:
        prefix = "Readied Attack" if reaction == AttackKind.READIED else "Opportunity Attack"
        label = f"{prefix} · {label}"
    activation = TimeEconomy.REACTION if reaction else TimeEconomy.ACTION
    if bonus or sequence_key:
        activation = TimeEconomy.BONUS_ACTION
        prefix = flurry.label(sheet) if sequence_key else "Bonus Action"
        label = f"{prefix} · {label}"
    key = sequence_key if escape or reaction or bonus or sequence_key else ActivationKey(ActivationKind.ATTACK_ACTION, "attack")
    part = sheet.flurry.strike - 1 if sequence_key else None
    await assert_activation_allowed(room, sheet, player, activation, label, label,
                                    operations, category, turn_id, activation_key=key, part_id=part)

    async def resolve(roll: RollPayload):
        roll.testDifficultyClass = dc
        spent = await consume_action_resources(
            room, sheet, player, FLURRY.costs if sequence_key else (), roll, operations, activation=activation,
            category=category, turn_id=turn_id, activation_key=key, part_id=part,
            activation_instances=sheet.flurry.total if sequence_key else 1 if escape or reaction or bonus else character_allocation_value(
                sheet, CalculationType.ATTACKS_PER_ACTION, participant_sheets=operations.all_sheets(room),
            ),
        )
        if reaction:
            clear_conditions_after_event(room, sheet, operations.state_persistence, is_attack=True)
            await operations.broadcast_room(room)
        if spent and not escape:
            # The defender rolls, but the attack belongs to the initiator.
            roll.resourcesSpent = [replace(update, ownerSheetId=sheet.id) for update in spent]
        roller = sheet if escape else target
        consume_circumstance(room, roller, roll)

        async def apply(result: RollPayload):
            success = result.testSucceeded
            if escape:
                if success:
                    end_invalid_holds(room, hold)
                outcome = "escaped" if success else "still grappled"
            elif success:
                outcome = "resisted"
            elif action == Action.PUSH:
                outcome = "DM moves target 5 ft away"
            else:
                condition = ConditionType.GRAPPLED if action == Action.GRAPPLE else ConditionType.PRONE
                if condition_immunity_blocks(target, condition):
                    outcome = "immune"
                else:
                    if action == Action.GRAPPLE:
                        room.grapples.append(Grapple(sheet.id, target.id, dc))
                    room.condition_overrides[target.id] = updated_conditions(target.conditions, condition, True)
                    outcome = "grappled" if action == Action.GRAPPLE else "knocked prone"
            return await finish(f"{label} · DC {dc} · {outcome}", result)

        if not roll.automaticSaveFailure and not roll.voluntarySaveFailure:
            pending = await offer_inspiration(room, roller, roll, apply)
            if pending:
                return pending
        return await apply(roll)

    if escape:
        ability, skill = ((AbilityType.STRENGTH, SkillType.ATHLETICS) if action == Action.ATHLETICS
                          else (AbilityType.DEXTERITY, SkillType.ACROBATICS))
        return await resolve(assisted_check(room, sheet, sheet.owner, ability, skill))

    async def defend(fail: bool, ability: AbilityType):
        return await resolve(voluntary_save(target, ability, dc, label) if fail else
                             build_saving_throw_roll_payload(target, target.owner, ability))

    choices = (AbilityType.STRENGTH, AbilityType.DEXTERITY)
    if all(condition_saving_throw_forced_failure_conditions(target, a) for a in choices):
        return await defend(False, choices[0])
    offer_save(room, SaveRequest(target, choices[0], dc, f"{sheet.name} · {label}", choices), defend)
    return {"roomId": room.id}
