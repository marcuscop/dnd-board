"""SRD 5.2.1 pp. 64, 98–100. Fuel belongs to the individual device."""
from dataclasses import replace
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from dnd_board.application.action_service import ActionServiceError, assert_activation_allowed
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.unarmed import free_hands
from dnd_board.character_sheet import EquipmentSlot, LampState, Precipitation, TimeEconomy, TokenKind, thief_level_three
from dnd_board.rules.encounter import ActionCategory, EncounterStatus, authorize_activation
from dnd_board.rules.equipment import EquipmentId as Gear
from dnd_board.rules.inventory import take
from dnd_board.rules.shared.condition_effects import activation_blocking_condition

SOLID = (Gear.CANDLES, Gear.TORCHES)
OPEN_FLAMES = (*SOLID, Gear.LAMP)
DEVICES = SOLID + (Gear.LAMP, Gear.HOODED_LANTERN, Gear.BULLSEYE_LANTERN)
CAPACITY = 6 * 3600


class Action(StrEnum):
    FILL = "fill"
    LIGHT = "light"
    SNUFF = "extinguish"
    LOWER = "lower"
    RAISE = "raise"
    ELAPSE = "elapse"
    IGNITE = "externalLight"
    OUT = "externalOut"
    SNUFF_SOLID = "snuff"


DM_ACTIONS = (Action.ELAPSE, Action.IGNITE, Action.OUT)


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item: str
    revision: str
    action: Action
    confirmed: StrictBool
    count: StrictInt = Field(default=1, ge=1)
    oil: str | None = None
    quantity: StrictInt | None = Field(default=None, ge=1)
    seconds: StrictInt | None = Field(default=None, ge=1, le=CAPACITY)
    bonus: StrictBool = False


def lamps(room):
    if not room.party:
        return
    for member in room.party.members:
        if not member.sheet:
            continue
        for item in member.sheet.equipment or []:
            if item.definitionId in DEVICES and item.lamp and item.lamp.lit:
                yield item


def douse(item):
    if item.definitionId not in OPEN_FLAMES or not item.lamp or not item.lamp.lit:
        return False
    item.lamp = replace(item.lamp, lit=False, revision=uuid4().hex)
    return True


def burn(state, seconds):
    left = max(0, state.seconds - seconds)
    return replace(state, seconds=left, lit=left > 0, revision=uuid4().hex)


def tick(room, seconds):
    changed = False
    for item in lamps(room):
        item.lamp = burn(item.lamp, seconds)
        changed = True
    return changed


def require(ok, message="Check the light, fuel and current turn"):
    if not ok:
        raise ActionServiceError(409, message)


def pair(actor, config, key):
    visible = [i for i in actor.equipment if i.id == key]
    saved = [i for i in config.equipment or [] if i.id == key]
    require(len(visible) == len(saved) == 1)
    item, original = visible[0], saved[0]
    held = item.definitionId == Gear.TORCHES and item.slot in (EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND)
    require(item.definitionId == original.definitionId and item.quantity == original.quantity
            and item.lamp == original.lamp and (held or item.slot == EquipmentSlot.CARRIED))
    return item, original


def plan(room, actor, config, cmd, turn, dm):
    action = cmd.action
    if action in DM_ACTIONS and not dm:
        raise ActionServiceError(403, "Only the DM can confirm time and external effects")
    require(cmd.confirmed and actor.kind == TokenKind.CHARACTER)
    require(turn == (room.encounter.turnId if room.encounter else None)
            and (not room.encounter or room.encounter.status == EncounterStatus.ACTIVE))
    item, original = pair(actor, config, cmd.item)
    solid = item.definitionId in SOLID
    require(item.definitionId in DEVICES and item.quantity == cmd.count)
    require(item.quantity == 1 or solid and not item.lamp and item.slot == EquipmentSlot.CARRIED)
    state = item.lamp or LampState(seconds=3600 if solid else 0)
    require(state.revision == cmd.revision)
    require((action == Action.ELAPSE) == (cmd.seconds is not None))
    require(action == Action.FILL or cmd.oil is None and cmd.quantity is None)
    require(not cmd.bonus or action == Action.SNUFF and thief_level_three(actor.classes))
    oil = cost = None
    if action == Action.FILL:
        require(not solid and not state.lit and not state.seconds and cmd.oil and cmd.quantity)
        oil, _ = pair(actor, config, cmd.oil)
        require(oil.definitionId == Gear.OIL and oil.quantity == cmd.quantity)
        state = replace(state, seconds=CAPACITY)
        label = "Fill with one Oil flask"
    elif action in (Action.LIGHT, Action.IGNITE):
        require(not state.lit and state.seconds)
        require(not (actor.weather and actor.weather.precipitation == Precipitation.RAIN
                     and item.definitionId in OPEN_FLAMES), "Heavy rain extinguishes open flames")
        if action == Action.LIGHT:
            require(any(i.definitionId == Gear.TINDERBOX and i.slot == EquipmentSlot.CARRIED
                        and i.quantity > 0 for i in actor.equipment), "A carried Tinderbox is required")
            cost = TimeEconomy.BONUS_ACTION
        state = replace(state, lit=True)
        label = "Light with Tinderbox" if cost else "External ignition"
    elif action in (Action.SNUFF, Action.SNUFF_SOLID, Action.OUT):
        require(state.lit and (action == Action.OUT or solid == (action == Action.SNUFF_SOLID)))
        if action == Action.SNUFF:
            cost = TimeEconomy.BONUS_ACTION if cmd.bonus else TimeEconomy.ACTION
        state = replace(state, lit=False)
        label = "External extinction" if action == Action.OUT else "Extinguish"
    elif action in (Action.LOWER, Action.RAISE):
        require(item.definitionId == Gear.HOODED_LANTERN and state.lowered != (action == Action.LOWER))
        cost = TimeEconomy.BONUS_ACTION
        state = replace(state, lowered=not state.lowered)
        label = "Lower hood" if state.lowered else "Raise hood"
    else:
        require(state.lit and not room.encounter)
        state = burn(state, cmd.seconds)
        label = f"Burn for {cmd.seconds} seconds"
    if action not in DM_ACTIONS:
        require(free_hands(actor) > 0 or action == Action.SNUFF_SOLID and item.slot != EquipmentSlot.CARRIED, "Confirm access and a free hand")
        timing = cost or TimeEconomy.ACTION
        require(not activation_blocking_condition(actor.conditions, timing, explicit_suppressions=actor.suppressedConditions))
        if room.encounter:
            require(room.encounter.currentParticipantId == actor.id)
        if cost:
            auth = authorize_activation(room.encounter, actor.id, cost, ActionCategory.ITEM)
            require(auth.allowed, auth.reason or "Action unavailable")
            label += " · Bonus Action" if cost == TimeEconomy.BONUS_ACTION else " · Utilize"
    name = item.name
    if sum(i.name == name for i in actor.equipment) > 1:
        name += f" #{item.id[-6:]}"
    return original, replace(state, revision=uuid4().hex), oil, cost, f"{name} · {label}"


async def change(room, player, actor, config, cmd, turn, dm, operations):
    device, state, oil, cost, label = plan(room, actor, config, cmd, turn, dm)
    if cost:
        auth = await assert_activation_allowed(room, actor, player, cost, "Lighting", label, operations,
                                               ActionCategory.ITEM, turn)
        commit_action_authorization(room, actor.id, auth)
    if oil:
        take(config, oil, 1)
        if oil.quantity == 1:
            room.equipment_slots.get(actor.id, {}).pop(oil.id, None)
    if device.quantity > 1:
        # Only the ignited unit gets a clock. Preserve the original stack ID.
        device = take(config, device, 1)
        config.equipment.append(device)
    device.lamp = state
    record_event(room, player, actor.id, "inventory", f"{actor.name} · {label} · {state.seconds} s of burn time left")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"roomId": room.id, "outcome": label}
