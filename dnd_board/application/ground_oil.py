"""SRD 5.2.1 p. 98. The table confirms level ground, occupancy and ignition."""
from enum import StrEnum
from time import time_ns
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from dnd_board.application.action_service import ActionServiceError, assert_activation_allowed, publish_self_resolution
from dnd_board.application.campaign_state import GroundPatch
from dnd_board.application.character_state_service import apply_roll_result_flow
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.resolution_service import run_resolution
from dnd_board.application.unarmed import free_hands
from dnd_board.character_sheet import (
    DamageType, DiceType, EquipmentSlot, GroundView, RollPayload, RollResolutionMode, RollSource,
    SheetSectionType, TimeEconomy, TokenKind, thief_level_three,
)
from dnd_board.rules.encounter import ActionCategory, EncounterStatus, authorize_activation
from dnd_board.rules.equipment import EquipmentId
from dnd_board.rules.inventory import take
from dnd_board.rules.shared.condition_effects import activation_blocking_condition


class Pour(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    item: str
    quantity: StrictInt = Field(ge=1)
    location: str = Field(min_length=1, max_length=80)
    feet: StrictInt = Field(ge=0, le=5)
    confirmed: StrictBool
    bonus: StrictBool = False


class Action(StrEnum):
    ENTER = "enter"
    LEAVE = "leave"
    WIND = "wind"
    CALM = "calm"
    RAIN = "rain"
    CLEAR = "clear"
    LIGHT = "light"
    REMOVE = "remove"
    END = "endTurn"
    NEXT = "nextTurn"


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    patch: str
    revision: str
    action: Action


def check_turn(room, sheet, turn):
    if (sheet.kind != TokenKind.CHARACTER or turn != (room.encounter.turnId if room.encounter else None)
            or room.encounter and room.encounter.status != EncounterStatus.ACTIVE):
        raise ActionServiceError(409, "Check the character and current turn")


def plan(room, actor, config, request, turn):
    check_turn(room, actor, turn)
    items = [i for i in actor.equipment if i.id == request.item]
    originals = [i for i in config.equipment or [] if i.id == request.item]
    if len(items) != 1 or len(originals) != 1 or any(
        i.definitionId != EquipmentId.OIL or i.quantity != request.quantity for i in items + originals
    ):
        raise ActionServiceError(409, "Check the Oil flask and quantity")
    if not request.confirmed or items[0].slot != EquipmentSlot.CARRIED or free_hands(actor) < 1:
        raise ActionServiceError(409, "Confirm a free hand, access and level ground")
    if any(p.location.casefold() == request.location.casefold() for p in room.ground_oil.values()):
        raise ActionServiceError(409, "Give the square a distinct location")
    if request.bonus and not thief_level_three(actor.classes):
        raise ActionServiceError(409, "Fast Hands requires Thief level 3")
    cost = TimeEconomy.BONUS_ACTION if request.bonus else TimeEconomy.ACTION
    auth = authorize_activation(room.encounter, actor.id, cost, ActionCategory.ITEM)
    if not auth.allowed or activation_blocking_condition(actor.conditions, cost, explicit_suppressions=actor.suppressedConditions):
        raise ActionServiceError(409, auth.reason or "Cannot pour Oil now")
    timing = "Fast Hands · Bonus Action" if request.bonus else "Action"
    return f"Pour Oil · {request.location} · 5-foot square · {request.feet} ft · Utilize · {timing}", cost, items[0]


async def pour(room, player, actor, config, request, turn, operations):
    label, cost, item = plan(room, actor, config, request, turn)
    auth = await assert_activation_allowed(room, actor, player, cost, "Pour Oil", label, operations,
                                           ActionCategory.ITEM, turn)
    commit_action_authorization(room, actor.id, auth)
    take(config, item, 1)
    if item.quantity == 1:
        room.equipment_slots.get(actor.id, {}).pop(item.id, None)
    room.ground_oil[uuid4().hex] = GroundPatch(uuid4().hex, request.location)
    record_event(room, player, actor.id, "inventory", f"{actor.name} · {label} · spent one flask · unlit")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"roomId": room.id, "outcome": label}


def stamp(room):
    return room.encounter.turnId if room.encounter else "outside"


def project(room, sheet):
    if sheet.kind == TokenKind.CHARACTER:
        sheet.fastHands = thief_level_three(sheet.classes)
        sheet.groundOil = tuple(
            GroundView(key, patch.revision, patch.location, patch.lit, sheet.id in patch.occupants,
                       room.ground_hits.get(sheet.id) == stamp(room), patch.anchor, patch.remaining,
                       not room.encounter and bool(room.ground_hits), patch.heavyRain, patch.strongWind)
            for key, patch in room.ground_oil.items()
        )


def forget(room, actor):
    room.ground_hits.pop(actor, None)
    for patch in room.ground_oil.values():
        if actor in patch.occupants:
            patch.occupants.remove(actor)
            patch.revision = uuid4().hex


def finish_turn(room, encounter, mounts):
    # Count the two subsequent ends, including the final end-of-turn hit.
    for key, patch in list(room.ground_oil.items()):
        if (patch.lit and patch.anchor in (encounter.currentParticipantId, *mounts)
                and patch.litTurn != encounter.turnId):
            patch.remaining -= 1
            patch.revision = uuid4().hex
            if not patch.remaining:
                del room.ground_oil[key]
    room.ground_hits.clear()


def ignite(room, patch):
    if patch.exposed:
        raise ActionServiceError(409, "Weather extinguishes open flames")
    patch.lit = True
    patch.anchor = room.encounter.currentParticipantId if room.encounter else None
    patch.litTurn = room.encounter.turnId if room.encounter else None
    patch.revision = uuid4().hex


async def change(room, player, sheet, request, turn, operations):
    check_turn(room, sheet, turn)
    patch = room.ground_oil.get(request.patch)
    if not patch or patch.revision != request.revision:
        raise ActionServiceError(409, "Check the current Oil patch")
    inside = sheet.id in patch.occupants
    action = request.action
    if action == Action.ENTER and not inside:
        patch.occupants.append(sheet.id)
        label = f"{sheet.name} entered"
    elif action == Action.LEAVE and inside:
        patch.occupants.remove(sheet.id)
        label = f"{sheet.name} left"
    elif action in (Action.RAIN, Action.CLEAR, Action.WIND, Action.CALM):
        if room.proposals:
            raise ActionServiceError(409, "Finish pending reviews first")
        wind = action in (Action.WIND, Action.CALM)
        active = action in (Action.RAIN, Action.WIND)
        if active == (patch.strongWind if wind else patch.heavyRain):
            raise ActionServiceError(409, "Check current weather")
        if wind:
            patch.strongWind = active
            label = "Strong Wind" if active else "Wind cleared"
        else:
            patch.heavyRain = active
            label = "Heavy rain" if active else "Rain cleared"
        if patch.exposed and patch.lit:
            patch.lit = False
            patch.anchor = patch.litTurn = None
            label += " · fire extinguished"
    elif action == Action.LIGHT and not patch.lit:
        ignite(room, patch)
        label = "Ignition confirmed"
    elif action == Action.REMOVE:
        del room.ground_oil[request.patch]
        label = "Patch removed"
    elif action == Action.END and not room.encounter and patch.lit and inside:
        label = f"{sheet.name} ends turn here"
    elif action == Action.NEXT and not room.encounter and room.ground_hits:
        room.ground_hits.clear()
        for other in room.ground_oil.values():
            other.revision = uuid4().hex
        label = "New turn confirmed for all ground Oil"
    else:
        raise ActionServiceError(409, "Check the patch, position and timing")
    if action != Action.LIGHT:
        patch.revision = uuid4().hex
    record_event(room, player, sheet.id, "environment", f"Ground Oil · {patch.location} · {label}")
    if action in (Action.ENTER, Action.END) and patch.lit:
        result = await hit(room, sheet, operations, patch)
        if result:
            return result
    await operations.broadcast_sheets(room)
    return {"roomId": room.id, "outcome": label}


async def hit(room, sheet, operations, patch=None):
    if room.ground_hits.get(sheet.id) == stamp(room):
        return {}
    if patch is None:
        patch = next((p for p in room.ground_oil.values() if p.lit and sheet.id in p.occupants), None)
    if not patch:
        return {}
    room.ground_hits[sheet.id] = stamp(room)
    if not room.encounter:
        # A new hit changes the scope of a pending table-wide next-turn command.
        for other in room.ground_oil.values():
            other.revision = uuid4().hex
    now = time_ns()
    roll = RollPayload(
        id=f"ground-oil-{now}", sheetId=sheet.id, tokenId=sheet.tokenId, roller="dm",
        source=RollSource(SheetSectionType.DICE_ROLLER, "groundOil", "damage"),
        sourceLabel="Ground Oil", resolution=RollResolutionMode.APPLY_DAMAGE,
        label=f"Ground Oil · {patch.location} · 5 Fire", iconUrl=None, dice=[], diceType=DiceType.D4,
        die="", modifierBreakdown=[], modifier=0, total=5, createdAt=now, damageType=DamageType.FIRE,
    )
    flow = apply_roll_result_flow(room, roll, sheet, None, None, operations.all_sheets(room),
                                  operations.state_persistence)

    async def publish(result):
        response = await publish_self_resolution(room, roll, result, operations)
        await operations.broadcast_sheets(room)
        return response

    return await run_resolution(room, flow, publish)
