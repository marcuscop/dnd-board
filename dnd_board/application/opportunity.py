"""Confirm a qualifying departure before resolving the attack against that mover."""
from pydantic import StrictBool

from dnd_board.application import movement, reaction_attack
from dnd_board.application.action_service import ActionServiceError
from dnd_board.application.resolution_service import ResolutionOperations
from dnd_board.application.room_state import Player, Room
from dnd_board.character_sheet import AttackKind, CharacterSheet


class Request(reaction_attack.Strike):
    attacker: str
    departure: movement.Departure
    visible: StrictBool
    leaves: StrictBool


async def react(room: Room, player: Player, actor: CharacterSheet, mover: CharacterSheet,
                turn: str, request: Request, operations: ResolutionOperations):
    if not movement.departure_provokes(mover, request.departure, request.visible, request.leaves):
        raise ActionServiceError(409, "Confirm an eligible attack before the creature leaves reach")
    result, _ = await reaction_attack.strike(room, player, actor, mover, turn, request, AttackKind.OPPORTUNITY, operations)
    return result
