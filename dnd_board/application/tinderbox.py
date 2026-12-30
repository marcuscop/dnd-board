"""SRD 5.2.1 p. 100. Location-based fires. Portable lights use lighting.py."""
from dataclasses import replace
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt

from dnd_board.application import ground_oil
from dnd_board.application.action_service import ActionServiceError, assert_activation_allowed
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.unarmed import free_hands
from dnd_board.character_sheet import EquipmentSlot, TimeEconomy
from dnd_board.rules.encounter import (
    ActionCategory, Kindling, authorize_activation, participant_state, replace_participant_state,
)
from dnd_board.rules.equipment import EquipmentId
from dnd_board.rules.shared.condition_effects import activation_blocking_condition


class Fire(StrEnum):
    OIL = "oil"
    EXPOSED = "exposed"
    OTHER = "other"
    FINISH = "finish"
    STOP = "stop"


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    fire: Fire
    confirmed: StrictBool
    item: str | None = Field(default=None, min_length=1)
    location: str | None = Field(default=None, min_length=1, max_length=80)
    patch: str | None = None
    revision: str | None = None
    attempt: str | None = None
    seconds: StrictInt | None = Field(default=None, ge=60)


def require(ok, detail="Check the fire, elapsed time and current turn"):
    if not ok:
        raise ActionServiceError(409, detail)


def active(encounter):
    return bool(encounter and any(p.kindling for p in encounter.participantStates))


def plan(room, actor, cmd, turn):
    ground_oil.check_turn(room, actor, turn)
    encounter = room.encounter
    current = next((p for p in encounter.participantStates if p.participantId == actor.id), None) if encounter else None
    pending = current.kindling if current else None
    finishing = cmd.fire in (Fire.FINISH, Fire.STOP)
    patch = cmd.fire == Fire.OIL
    quick = patch or cmd.fire == Fire.EXPOSED
    require(cmd.confirmed and bool(pending) == finishing)
    require((cmd.patch is not None) == patch and (cmd.revision is not None) == patch)
    require((cmd.location is not None) == (cmd.fire in (Fire.OTHER, Fire.EXPOSED)))
    require((cmd.seconds is not None) == (cmd.fire == Fire.OTHER and not encounter))
    require(cmd.attempt == (pending.id if pending else None))
    if cmd.fire == Fire.STOP:
        require(cmd.item is None)
        return f"Stop kindling · {pending.location}"
    require(not encounter or encounter.currentParticipantId == actor.id)
    # Keep the original tool binding private when projecting the encounter.
    if pending:
        require(not pending.turns and cmd.item in (None, pending.item))
    tool = pending.item if pending else cmd.item
    require(tool)
    tools = [i for i in actor.equipment if i.id == tool]
    require(len(tools) == 1 and tools[0].definitionId == EquipmentId.TINDERBOX
            and tools[0].slot == EquipmentSlot.CARRIED and tools[0].quantity > 0 and free_hands(actor) > 0,
            "Check the carried Tinderbox and free hand")
    timing = TimeEconomy.BONUS_ACTION if quick else TimeEconomy.ACTION
    require(not activation_blocking_condition(actor.conditions, timing, explicit_suppressions=actor.suppressedConditions))
    if quick:
        auth = authorize_activation(encounter, actor.id, timing, ActionCategory.ITEM)
        require(auth.allowed, auth.reason or "Bonus Action unavailable")
    if patch:
        area = room.ground_oil.get(cmd.patch)
        require(area and not area.lit and not area.heavyRain and area.revision == cmd.revision, "Check the exposed Oil square")
        return f"Tinderbox · Light ground Oil · {area.location} · Bonus Action"
    location = pending.location if pending else cmd.location
    require(all(p.location.casefold() != location.casefold() for p in room.ground_oil.values()),
            "Select the Oil square directly or give the other fire a distinct name")
    if quick:
        return f"Tinderbox · Light exposed fuel · {location} · Bonus Action"
    verb = "Begin kindling" if cmd.fire == Fire.OTHER and encounter else "Light fire"
    return f"Tinderbox · {verb} · {location} · 1 minute"


async def use(room, player, actor, cmd, turn, operations):
    label = plan(room, actor, cmd, turn)
    if cmd.fire in (Fire.EXPOSED, Fire.OIL):
        auth = await assert_activation_allowed(room, actor, player, TimeEconomy.BONUS_ACTION, "Tinderbox", label,
                                               operations, ActionCategory.ITEM, turn)
        commit_action_authorization(room, actor.id, auth)
        if cmd.fire == Fire.OIL:
            ground_oil.ignite(room, room.ground_oil[cmd.patch])
    elif room.encounter:
        state = participant_state(room.encounter, actor.id)
        attempt = Kindling(uuid4().hex, cmd.item, cmd.location) if cmd.fire == Fire.OTHER else None
        room.encounter = replace_participant_state(room.encounter, replace(state, kindling=attempt))
    record_event(room, player, actor.id, "environment", f"{actor.name} · {label}")
    await operations.broadcast_room(room)
    await operations.broadcast_sheets(room)
    return {"roomId": room.id, "outcome": label}
