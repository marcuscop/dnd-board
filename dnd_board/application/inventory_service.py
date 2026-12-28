"""Apply a validated inventory command to a staged party and runtime."""
from enum import Enum
from uuid import uuid4
from dataclasses import replace

from pydantic import BaseModel, StrictInt

from dnd_board.application.encounter_service import authorize_action, commit_action_authorization
from dnd_board.character_sheet import ConditionType, PartyMemberSheet, TimeEconomy, enum_value, untrained_worn_armor
from dnd_board.rules.dying import DeathSaves, stabilize
from dnd_board.rules.equipment import EquipmentId
from dnd_board.rules.inventory import STOCK, Use, acquire, balance, change, price, take


class Operation(str, Enum):
    SET = "set"
    PAY = "pay"
    BUY = "buy"
    GRANT = "grant"
    GIVE = "give"
    ELAPSE = "elapse"
    USE = "use"


class Command(BaseModel):
    action: Operation
    quantity: StrictInt = 1
    item: str = ""
    target: str = ""
    objectName: str = ""
    revision: str = ""
    merchant: str = ""
    turnId: str | None = None


DM_ONLY = {Operation.SET, Operation.GRANT, Operation.ELAPSE}


def can_act(sheet):
    return sheet.hp.current > 0 and not any(c in sheet.conditions for c in (
        ConditionType.DEAD, ConditionType.UNCONSCIOUS, ConditionType.INCAPACITATED,
        ConditionType.PARALYZED, ConditionType.STUNNED, ConditionType.PETRIFIED,
    ))


def apply(room, cmd, source, target, members, participants):
    action, count = cmd.action, cmd.quantity
    if not 0 <= count <= 1_000_000_000 or (not count and action != Operation.SET):
        raise ValueError("Invalid amount")
    if room.encounter and action not in DM_ONLY and action != Operation.USE:
        raise ValueError("Finish the encounter before trading")
    if action not in DM_ONLY and not can_act(source):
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
            merchant = next((s for s in participants if s.id == cmd.merchant), None)
            if merchant is None or not merchant.tradeOpen or not can_act(merchant):
                raise ValueError("This merchant is unavailable")
            cost = price(key, count)
            owner.purse = change(balance(source.purse) - cost)
        item = acquire(owner, key, count)
        if action == Operation.GRANT:
            return f"DM granted {source.name} {count} × {item.name}"
        return f"{source.name} bought {count} × {item.name} from {merchant.name} for {cost} CP"
    if action in (Operation.PAY, Operation.GIVE):
        recipient = config(target)
        if target.id == source.id:
            raise ValueError("Choose another party member")
        if action == Operation.PAY:
            owner.purse = change(balance(source.purse) - count)
            recipient.purse = change(balance(target.purse) + count)
            return f"{source.name} paid {target.name} {count} CP"

    item = next((i for i in source.equipment if i.id == cmd.item), None)
    if not item or not item.inventoryManaged or (not item.scrap and item.definitionId not in STOCK):
        raise ValueError("Choose an inventory item")
    if action == Operation.ELAPSE:
        from dnd_board.application.scrap import elapse
        if room.encounter or not item.scrap or cmd.revision != item.scrap.revision or count > 60:
            raise ValueError("Check the item and elapsed time outside initiative")
        original = next(i for i in owner.equipment if i.id == item.id)
        return f"{source.name} · {elapse(owner, original, count)}"
    if action == Operation.GIVE:
        moved = take(owner, item, count)
        if moved.scrap:
            moved.scrap = replace(moved.scrap, revision=uuid4().hex)
        if any(i.id == moved.id for i in target.equipment):
            raise ValueError("Duplicate item")
        recipient.equipment = [*(recipient.equipment or []), moved]
        if count == item.quantity:
            room.equipment_slots.get(source.id, {}).pop(item.id, None)
        return f"{source.name} gave {target.name} {count} × {item.name}"
    if item.scrap:
        raise ValueError("Resolve the Tiny item at the table")
    stock = STOCK[item.definitionId]
    if stock.use == Use.CONSUME:
        if room.encounter:
            raise ValueError("Finish the encounter before eating")
        take(owner, item, count)
        return f"{source.name} consumed {count} × {item.name}"
    if count != 1 or not item.charges or item.charges < 1:
        raise ValueError("No use available")
    if stock.use == Use.STABILIZE:
        config(target)
        state = room.death_saves.get(target.id, DeathSaves(addedUnconscious=False))
        if (state.stable or target.hp.current or ConditionType.DEAD in target.conditions
                or ConditionType.UNCONSCIOUS not in target.conditions):
            raise ValueError("Choose a dying, unconscious character at zero HP")
    elif stock.use == Use.KNOCK:
        if untrained_worn_armor(source) is not None:
            raise ValueError("Untrained armor prevents spellcasting")
        object_name = " ".join(cmd.objectName.split())
        if not 1 <= len(object_name) <= 100:
            raise ValueError("Name a visible object within 60 feet (up to 100 characters)")
    else:
        raise ValueError("No use available")
    authorization = authorize_action(room, source.id, TimeEconomy.ACTION, stock.category,
                                     cmd.turnId, sheet=source, participant_sheets=participants)
    if not authorization.allowed:
        raise ValueError(authorization.reason)
    commit_action_authorization(room, source.id, authorization)
    original = next(i for i in owner.equipment if i.id == item.id)
    original.charges -= 1
    if stock.use == Use.KNOCK:
        result = f"{original.charges} uses left" if original.charges else "cracked and unusable"
        return (f"{source.name} cast Knock on {object_name} with {item.name} · "
                f"ring audible up to 300 feet · {result}")
    room.death_saves[target.id] = stabilize(state)
    return f"{source.name} stabilized {target.name} with {item.name} · {original.charges} uses left"
