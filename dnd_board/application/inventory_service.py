"""Apply a validated inventory command to a staged party and runtime."""
from enum import Enum

from pydantic import BaseModel, StrictInt

from dnd_board.application.encounter_service import authorize_action, commit_action_authorization
from dnd_board.character_sheet import ConditionType, PartyMemberSheet, TimeEconomy, enum_value
from dnd_board.rules.dying import DeathSaves, stabilize
from dnd_board.rules.encounter import ActionCategory
from dnd_board.rules.equipment import EquipmentId
from dnd_board.rules.inventory import STOCK, Use, acquire, balance, change, price, take


class Operation(str, Enum):
    OPEN = "open"
    CLOSE = "close"
    SET = "set"
    PAY = "pay"
    BUY = "buy"
    GRANT = "grant"
    GIVE = "give"
    USE = "use"


class Command(BaseModel):
    action: Operation
    quantity: StrictInt = 1
    item: str = ""
    target: str = ""
    turnId: str | None = None


DM_ONLY = {Operation.OPEN, Operation.CLOSE, Operation.SET, Operation.GRANT}


def apply(room, cmd, source, target, members, participants):
    action, count = cmd.action, cmd.quantity
    if not 0 <= count <= 1_000_000_000 or (not count and action != Operation.SET):
        raise ValueError("Invalid amount")
    if action in (Operation.OPEN, Operation.CLOSE):
        room.merchant_open = action == Operation.OPEN
        return "DM opened the merchant" if room.merchant_open else "DM closed the merchant"
    if room.encounter and action not in DM_ONLY and action != Operation.USE:
        raise ValueError("Finish the encounter before trading")
    if action not in DM_ONLY and (source.hp.current <= 0 or any(c in source.conditions for c in (
        ConditionType.DEAD, ConditionType.UNCONSCIOUS, ConditionType.INCAPACITATED,
        ConditionType.PARALYZED, ConditionType.STUNNED, ConditionType.PETRIFIED,
    ))):
        raise ValueError("This character cannot act")

    def config(sheet):
        if sheet is None or sheet.id not in members:
            raise ValueError("Choose a saved party member")
        member = members[sheet.id]
        if member.sheet is None:
            member.sheet = PartyMemberSheet()
        return member.sheet

    owner = config(source)
    if action == Operation.SET:
        owner.purse = change(count)
        return f"DM set {source.name}’s purse to {count} CP"
    if action in (Operation.BUY, Operation.GRANT):
        key = enum_value(EquipmentId, cmd.item)
        if key not in STOCK:
            raise ValueError("Unknown stock")
        if action == Operation.BUY:
            if not room.merchant_open:
                raise ValueError("The merchant is closed")
            cost = price(key, count)
            owner.purse = change(balance(source.purse) - cost)
        item = acquire(owner, key, count)
        if action == Operation.GRANT:
            return f"DM granted {source.name} {count} × {item.name}"
        return f"{source.name} bought {count} × {item.name} for {cost} CP"
    if action in (Operation.PAY, Operation.GIVE):
        recipient = config(target)
        if target.id == source.id:
            raise ValueError("Choose another party member")
        if action == Operation.PAY:
            owner.purse = change(balance(source.purse) - count)
            recipient.purse = change(balance(target.purse) + count)
            return f"{source.name} paid {target.name} {count} CP"

    item = next((i for i in source.equipment if i.id == cmd.item), None)
    if not item or not item.inventoryManaged or item.definitionId not in STOCK:
        raise ValueError("Choose an inventory item")
    stock = STOCK[item.definitionId]
    if action == Operation.GIVE:
        moved = take(owner, item, count)
        if any(i.id == moved.id for i in target.equipment):
            raise ValueError("Duplicate item")
        recipient.equipment = [*(recipient.equipment or []), moved]
        if count == item.quantity:
            room.equipment_slots.get(source.id, {}).pop(item.id, None)
        return f"{source.name} gave {target.name} {count} × {item.name}"
    if stock.use == Use.CONSUME:
        if room.encounter:
            raise ValueError("Finish the encounter before eating")
        take(owner, item, count)
        return f"{source.name} consumed {count} × {item.name}"
    if stock.use != Use.STABILIZE or count != 1 or not item.charges:
        raise ValueError("No use available")
    config(target)
    state = room.death_saves.get(target.id, DeathSaves(addedUnconscious=False))
    if (state.stable or target.hp.current or ConditionType.DEAD in target.conditions
            or ConditionType.UNCONSCIOUS not in target.conditions):
        raise ValueError("Choose a dying, unconscious character at zero HP")
    authorization = authorize_action(room, source.id, TimeEconomy.ACTION, ActionCategory.ITEM,
                                     cmd.turnId, sheet=source, participant_sheets=participants)
    if not authorization.allowed:
        raise ValueError(authorization.reason)
    commit_action_authorization(room, source.id, authorization)
    room.death_saves[target.id] = stabilize(state)
    original = next(i for i in owner.equipment if i.id == item.id)
    original.charges -= 1
    return f"{source.name} stabilized {target.name} with {item.name} · {original.charges} uses left"
