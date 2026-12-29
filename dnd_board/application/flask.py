"""Thrown gear that replaces an attack. SRD 5.2.1 pp. 94, 97–98, 177–179."""
import random
from dataclasses import dataclass, replace
from time import time_ns
from typing import ClassVar
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from dnd_board.application import burning, ready, unarmed
from dnd_board.application.action_service import (
    ActionServiceError, assert_activation_allowed, consume_action_resources, finish_test,
    publish_self_resolution, store_roll,
)
from dnd_board.application.character_state_service import apply_roll_result_flow
from dnd_board.application.history import record_event
from dnd_board.application.inspiration import offer_inspiration
from dnd_board.application.resolution_service import run_resolution
from dnd_board.application.room_state import Player
from dnd_board.application.save_choice import SaveRequest, failed_save, offer_save
from dnd_board.character_sheet import (
    AbilityType, ConditionType, CreatureType, DamageCoating, DamageType, DiceType, EquipmentSlot, ReadyResponse, RollPayload,
    RollResolutionMode, RollSource, SheetSectionType, TimeEconomy, TokenKind, ability_modifier,
    enum_key, active_cover_conditions, build_saving_throw_roll_payload, condition_saving_throw_forced_failure_conditions,
)
from dnd_board.rules.encounter import ActionCategory, ActivationKey, ActivationKind, authorize_activation
from dnd_board.rules.equipment import EquipmentId
from dnd_board.rules.inventory import take
from dnd_board.rules.shared.character_effects import character_allocation_value
from dnd_board.rules.shared.condition_effects import activation_blocking_condition
from dnd_board.rules.shared.effects import CalculationType


@dataclass(frozen=True)
class ThrowEffect:
    kind: DamageType
    dice: tuple[int, DiceType] | None = None
    targets: tuple[CreatureType, ...] = ()
    ignites: bool = False
    needs_sight: bool = True
    coating_bonus: int = 0
    coating_turns: int = 0


EFFECTS = {
    EquipmentId.ALCHEMISTS_FIRE: ThrowEffect(DamageType.FIRE, (1, DiceType.D4), ignites=True),
    EquipmentId.ACID: ThrowEffect(DamageType.ACID, (2, DiceType.D6)),
    EquipmentId.HOLY_WATER: ThrowEffect(DamageType.RADIANT, (2, DiceType.D8), (CreatureType.FIEND, CreatureType.UNDEAD)),
    EquipmentId.OIL: ThrowEffect(DamageType.FIRE, needs_sight=False, coating_bonus=5, coating_turns=10),
}


class Throw(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gear: ClassVar[EquipmentId] = EquipmentId.ALCHEMISTS_FIRE
    unit: ClassVar[str] = "flask"
    item: str
    quantity: StrictInt = Field(ge=1)
    target: str
    feet: StrictInt = Field(ge=0, le=20)
    confirmed: StrictBool
    readied: str | None = None
    finished: StrictBool = False


class OilThrow(Throw):
    gear = EquipmentId.OIL


class HolyWaterThrow(Throw):
    gear = EquipmentId.HOLY_WATER


class AcidThrow(Throw):
    gear = EquipmentId.ACID
    unit = "vial"


KEY = ActivationKey(ActivationKind.ATTACK_ACTION, "attack")
DEX = AbilityType.DEXTERITY


def dc(actor):
    return 8 + ability_modifier(actor.abilityScores.dexterity) + actor.proficiencyBonus


def validate(room, actor, target, config, request, turn):
    if turn != (room.encounter.turnId if room.encounter else None):
        raise ActionServiceError(409, "Check the current turn")
    if actor.kind != TokenKind.CHARACTER or target.kind != TokenKind.CHARACTER:
        raise ActionServiceError(409, "Choose a character target")
    items = [i for i in actor.equipment if i.id == request.item]
    originals = [i for i in config.equipment or [] if i.id == request.item]
    if len(items) != 1 or len(originals) != 1 or any(
        i.definitionId != request.gear or i.quantity != request.quantity
        for i in items + originals
    ):
        raise ActionServiceError(409, f"Check the {request.unit} and quantity")
    if items[0].slot != EquipmentSlot.CARRIED or unarmed.free_hands(actor) < 1:
        raise ActionServiceError(409, f"Use a carried {request.unit} and a free hand")
    blind = ConditionType.BLINDED in set(actor.conditions) - set(actor.suppressedConditions)
    if (not request.confirmed or (EFFECTS[request.gear].needs_sight and blind)
            or ConditionType.FULL_COVER in active_cover_conditions(target)
            or (actor.id == target.id and request.feet)):
        raise ActionServiceError(409, f"Confirm {request.unit} access, distance and clear path")
    if (ConditionType.CHARMED in actor.conditions and ConditionType.CHARMED not in actor.suppressedConditions
            and any(source.targetSheetId == actor.id and source.casterSheetId == target.id
                    and source.condition == ConditionType.CHARMED
                    for active in room.active_concentrations.values() for source in active.conditionSources)):
        raise ActionServiceError(409, "A Charmed creature cannot harm its charmer")
    plan = next((p for p in actor.readied if p.id == request.readied and p.response == ReadyResponse.ATTACK), None)
    if request.readied is not None or request.finished:
        if not plan or not request.finished or not room.encounter:
            raise ActionServiceError(409, "Confirm a current readied Attack trigger")
        if target.id not in {p.participantId for p in room.encounter.participants}:
            raise ActionServiceError(409, "Confirm a current readied Attack trigger")
    cost = TimeEconomy.REACTION if plan else TimeEconomy.ACTION
    auth = authorize_activation(room.encounter, actor.id, cost, ActionCategory.ATTACK,
                                activation_key=None if plan else KEY)
    if not auth.allowed or activation_blocking_condition(actor.conditions, cost, explicit_suppressions=actor.suppressedConditions):
        raise ActionServiceError(409, auth.reason or f"Cannot throw the {request.unit} now")
    payment = "Readied Attack · Reaction" if plan else "Replace one attack"
    return f"{request.gear.value} → {target.name} · {request.feet} ft · DC {dc(actor)} Dexterity · {payment}"


async def throw(room, player, actor, target, inventory, request, turn, label, operations):
    plan = next((p for p in actor.readied if p.id == request.readied), None)
    cost = TimeEconomy.REACTION if plan else TimeEconomy.ACTION
    key = None if plan else KEY
    await assert_activation_allowed(room, actor, player, cost, request.gear.value, label, operations,
                                    ActionCategory.ATTACK, turn, activation_key=key)
    count = character_allocation_value(
        actor, CalculationType.ATTACKS_PER_ACTION, participant_sheets=operations.all_sheets(room),
    ) if room.encounter and room.encounter.currentParticipantId == actor.id else 1
    item = next(i for i in actor.equipment if i.id == request.item)

    forced = bool(condition_saving_throw_forced_failure_conditions(target, DEX))

    async def decide(fail):
        save = (failed_save(target, DEX, dc(actor), request.gear.value, automatic=forced) if fail or forced else
                build_saving_throw_roll_payload(target, target.owner, DEX))
        save.testDifficultyClass = dc(actor)
        save.label = f"{request.gear.value} · DC {dc(actor)} · {save.label}"
        save.flaskThrower = actor.id
        save.flaskItem = request.gear
        spent = await consume_action_resources(
            room, actor, player, (), save, operations, activation=cost, category=ActionCategory.ATTACK,
            turn_id=turn, activation_key=key, activation_instances=1 if plan else count,
        )
        if spent:
            save.resourcesSpent = [replace(update, ownerSheetId=actor.id) for update in spent]
        if plan:
            ready.finish_attack(room, player, actor, plan, count)
        # A rejected save response can restore a fresh copy of the party.
        take(inventory(room, actor), item, 1)
        if item.quantity == 1:
            room.equipment_slots.get(actor.id, {}).pop(item.id, None)
        record_event(room, player, actor.id, "inventory", f"{actor.name} · {label} · spent one {request.unit}")
        if fail or save.automaticSaveFailure:
            return await store_roll(room, save, operations)
        return await finish_test(room, target, save, operations)

    if target.askBeforeSave and not forced:
        return offer_save(room, SaveRequest(target, DEX, dc(actor), f"{actor.name} · {request.gear.value}"), decide)
    return await decide(False)


async def finish_save(room, save, operations):
    thrower = save.flaskThrower
    gear = save.flaskItem
    # Keep a non-targetable result on the defender’s card without replacing
    # an unrelated Dexterity save or re-entering the throw continuation.
    save = replace(save, flaskThrower=None, flaskItem=None, source=replace(save.source, sourceId=enum_key(gear)))

    async def publish():
        result = await store_roll(room, save, operations)
        await operations.broadcast_room(room)
        await operations.broadcast_sheets(room)
        return result

    if save.testSucceeded:
        return await publish()

    sheets = {s.id: s for s in operations.all_sheets(room)}
    actor, target = sheets[thrower], sheets[save.sheetId]
    effect = EFFECTS[gear]
    if effect.coating_bonus:
        # Use the active turn for readied throws and the thrower outside initiative.
        anchor = room.encounter.currentParticipantId if room.encounter else thrower
        room.coatings[target.id] = DamageCoating(
            uuid4().hex, anchor, effect.coating_turns, gear.value, effect.kind, effect.coating_bonus,
        )
        save.label += f" · Coated in {gear.value} for 1 minute"
        return await publish()

    # The type restriction applies to damage, never to targeting or the save.
    if effect.targets and not set(effect.targets).intersection(target.creatureTypes):
        save.label += " · No damage"
        return await publish()

    count, die = effect.dice
    kind = effect.kind
    faces = [random.randint(1, die.value) for _ in range(count)]
    now = time_ns()
    damage = RollPayload(
        id=f"flask-{now}", sheetId=actor.id, tokenId=actor.tokenId, roller=actor.owner,
        source=RollSource(SheetSectionType.DICE_ROLLER, enum_key(gear), "damage"),
        sourceLabel=gear.value, resolution=RollResolutionMode.APPLY_DAMAGE,
        label=f"{gear.value} · {count}d{die.value} {kind.name.title()}", iconUrl=None, dice=faces, diceType=die,
        die=f"{count if count > 1 else ''}d{die.value}", modifierBreakdown=[], modifier=0, total=sum(faces), createdAt=now, damageType=kind,
    )

    async def apply(kept):
        flow = apply_roll_result_flow(room, kept, target, actor, None, list(sheets.values()), operations.state_persistence)

        async def settle(resolution):
            if effect.ignites:
                if not target.underwater and not target.burning:
                    player = Player("flask", actor.name, actor.owner, None, room.id)
                    burning.confirm(room, player, target, True, None)
                resolution.outcome += " · Fire extinguished underwater" if target.underwater else " · Burning"
            await publish()
            return await publish_self_resolution(room, kept, resolution, operations)

        return await run_resolution(room, flow, settle)

    return await offer_inspiration(room, actor, damage, apply) or await apply(damage)
