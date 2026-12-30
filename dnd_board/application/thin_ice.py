"""DM-declared loads on 10-foot squares of thin ice. SRD pp. 195–196."""
from dataclasses import asdict, replace
from fractions import Fraction
import random
from time import time_ns
from uuid import uuid4

from dnd_board.application.campaign_state import CampaignEvent, ThinSquare
from dnd_board.application.history import record_event
from dnd_board.character_sheet import TokenKind, WaterExposure


def weight(square):
    # Compare decimal pounds exactly, including a small load added at the limit.
    return sum(Fraction(str(x)) for x in [square.other, *square.occupants.values()])


def view(state):
    return {"revision": state.revision, "squares": [
        dict(asdict(square), name=name, tolerance=square.tolerance, total=float(weight(square)))
        for name, square in state.squares.items()
    ]}


def forget(room, actor):
    for square in room.thin_ice.squares.values():
        if not square.broken and actor in square.occupants:
            del square.occupants[actor]
            room.thin_ice.revision = uuid4().hex


def immerse(room, player, sheet):
    key = sheet.id
    old = room.exposures.get(key, WaterExposure("initial"))
    room.exposures[key] = replace(old, revision=uuid4().hex, immersed=True)
    if key in room.ice and room.ice[key].present:
        room.ice[key] = replace(room.ice[key], revision=uuid4().hex, present=False)
    label = f"{sheet.name} fell through Thin Ice into Frigid Water"
    if room.burning.pop(key, None):
        label += " · fire extinguished"
    record_event(room, player, key, "environment", label)


def update(room, player, sheets, request):
    state = room.thin_ice
    name = " ".join(request.name.split())
    if not name or request.revision != state.revision:
        raise ValueError("Check the square name and latest loads")
    squares = state.squares
    square = squares.get(name)
    if request.action == "create":
        if any(n.casefold() == name.casefold() for n in squares):
            raise ValueError("This square already exists")
        square = ThinSquare(tuple(random.randint(1, 10) for _ in range(3)))
        squares[name] = square
        summary = f"Rolled {list(square.dice)} × 10 · tolerance {square.tolerance} lb"
    elif not square:
        raise ValueError("Unknown square")
    elif request.action == "retire":
        if square.occupants and not square.broken:
            raise ValueError("Remove all occupants first")
        del squares[name]
        summary = "Square retired"
    else:
        if square.broken:
            raise ValueError("This square is already broken")
        party = {s.id: s for s in sheets if s.kind == TokenKind.CHARACTER}
        loads = {entry.id: entry.pounds for entry in request.occupants}
        if len(loads) != len(request.occupants) or not loads.keys() <= party.keys():
            raise ValueError("Choose each party character only once")
        if any(loads.keys() & other.occupants.keys() for n, other in squares.items()
               if n != name and not other.broken):
            raise ValueError("Remove the character from the previous square first")
        updated = replace(square, occupants=loads, other=request.other)
        total = weight(updated)
        broken = total > square.tolerance
        squares[name] = replace(updated, broken=broken)
        summary = f"{float(total)} / {square.tolerance} lb · " + ("broken" if broken else "holding")
        if broken:
            for key in loads:
                immerse(room, player, party[key])
            if loads:
                summary += " · record Frigid Water on each affected sheet"
    state.revision = uuid4().hex
    room.events.append(CampaignEvent(uuid4().hex, time_ns(), "environment", player.player_key,
                                     "", f"Thin Ice · {name} · {summary}", True))
    return summary
