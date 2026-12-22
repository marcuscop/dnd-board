"""Exchange tracked resources without declaring a spell or opening spell reactions."""
from dnd_board.application.action_service import ActionOperations, ActionServiceError, assert_activation_allowed
from dnd_board.application.encounter_service import commit_action_authorization
from dnd_board.application.history import record_event
from dnd_board.application.resource_service import spend_sheet_resources
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import CharacterSheet, enum_key
from dnd_board.rules.encounter import ActionCategory


def choices(sheet: CharacterSheet):
    pools = {r.resource: r for r in sheet.resources}
    for feature in sheet.features:
        for rule in feature.mechanics.exchanges if feature.mechanics else ():
            source = pools.get(rule.cost.resource)
            target = pools.get(rule.gain)
            if not source or not target or source.currentUses < rule.cost.amount:
                continue
            amount = rule.amount if rule.extendUntilLongRest else min(rule.amount, target.maxUses - target.currentUses)
            if amount <= 0:
                continue
            key = f"{feature.id}-{enum_key(source.resource)}-{enum_key(target.resource)}"
            label = f"{feature.name} · {source.name} −{rule.cost.amount} → {target.name} +{amount}"
            yield key, label, rule, target


async def exchange(room: Room, player: Player, sheet: CharacterSheet, key: str, turn: str | None,
                   operations: ActionOperations):
    options = [option for option in choices(sheet) if option[0] == key]
    if len(options) != 1:
        raise ActionServiceError(409, "Choose an available exchange")
    _, label, rule, target = options[0]
    authorization = await assert_activation_allowed(
        room, sheet, player, rule.activation, label, "Exchange", operations, ActionCategory.FEATURE, turn,
    )
    event_count = len(room.events)
    previous = room.encounter, room.resource_uses, room.long_rest_capacity
    room.resource_uses = {**room.resource_uses, sheet.tokenId: dict(room.resource_uses.get(sheet.tokenId, {}))}
    room.long_rest_capacity = dict(room.long_rest_capacity)
    try:
        spend_sheet_resources(room, sheet, (rule.cost,))
        commit_action_authorization(room, sheet.id, authorization)
        maximum = target.maxUses
        if rule.extendUntilLongRest:
            extra = dict(room.long_rest_capacity.get(sheet.tokenId, {}))
            room.long_rest_capacity[sheet.tokenId] = extra
            extra[target.resource] = extra.get(target.resource, 0) + rule.amount
            maximum += rule.amount
        room.resource_uses[sheet.tokenId][target.id] = min(maximum, target.currentUses + rule.amount)
        record_event(room, player, sheet.id, "exchange", f"{sheet.name} · {label}")
        operations.save(room)
    except (OSError, ValueError) as error:
        room.encounter, room.resource_uses, room.long_rest_capacity = previous
        del room.events[event_count:]
        raise ActionServiceError(503, "Could not save the exchange") from error
    await operations.broadcast_sheets(room)
    await operations.broadcast_room(room)
    return {"roomId": room.id, "outcome": label}
