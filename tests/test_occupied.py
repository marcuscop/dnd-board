"""SRD 5.2.1 pp. 14, 86, 181. No token positions required."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C, CreatureSize
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, condition, start, turn
from test_prone_movement import travel
from test_unarmed_actions import BASE, client, party, room, sheet


def end(mover="medium", occupant="large", **options):
    params = dict(playerKey="dm", turnId=turn(), moverSize=mover, occupantSize=occupant)
    return client.post(ENCOUNTER + "/advance", params=params | options)


@pytest.mark.parametrize("mover,other,passage,status", [
    ("medium", "medium", "ally", 200), ("large", "tiny", "ordinary", 200),
    ("tiny", "small", "ordinary", 409), ("medium", "medium", "incapacitated", 200),
    ("small", "large", "ordinary", 200), ("gargantuan", "small", "ordinary", 200),
    ("medium", "large", "ordinary", 409), ("small", "medium", "nimbleness", 200),
    ("medium", "medium", "nimbleness", 409), ("small", "small", "ordinary", 409),
    ("", "small", "ally", 400), ("medium", "unknown", "ally", 400),
])
def test_passage(mover, other, passage, status):
    start()
    result = travel("move", 5, moverSize=mover, occupantSize=other, passage=passage)
    assert result.status_code == status
    assert bool(sheet(1).movementSpent) == (status == 200)


@pytest.mark.parametrize("other,passage,cost", [
    ("tiny", "incapacitated", 5), ("small", "ally", 5), ("huge", "ordinary", 10),
    ("large", "incapacitated", 10), ("large", "nimbleness", 10),
])
def test_entry(monkeypatch, other, passage, cost):
    start()
    args = dict(moverSize="medium", occupantSize=other, passage=passage)
    checkpoint(monkeypatch, room(), lambda: travel("move", 5, **args))
    assert sheet(1).movementSpent == cost
    assert travel("crawl", 5, difficult=True, drag=True, **args).json()["movementSpent"] == cost + 20
    assert travel("move", 6, **args).status_code == 409
    server.rooms.clear()
    assert sheet(1).movementSpent == cost + 20


def test_stop():
    start()
    args = dict(moverSize="large", occupantSize="tiny", passage="ally", stopOccupied=True)
    for step in ("move", "crawl", "long", "swim"):
        assert travel(step, 5, **args).status_code == 409
    assert travel("drop", **args).status_code == 400
    assert not sheet(1).movementSpent
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    assert travel("move", 5, **args).status_code == 409 and not room().proposals


def test_size_and_review(monkeypatch):
    room().party.members[0].sheet.creatureSize = CreatureSize.SMALL
    server.save_room_to_disk(room())
    start()
    assert travel("move", 5, moverSize="tiny", occupantSize="huge").status_code == 409
    assert end().status_code == 409
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = travel("move", 5, moverSize="small", occupantSize="large").json()["proposal"]
    assert "Small passing through Large" in proposal["label"] and "Difficult Terrain" in proposal["label"]
    approve = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(approve, json={}))
    assert sheet(1).movementSpent == 10


@pytest.mark.parametrize("mover,other,falls", [
    ("tiny", "huge", False), ("medium", "small", False), ("small", "medium", True),
    ("medium", "medium", True), ("gargantuan", "gargantuan", True),
])
def test_end_turn(monkeypatch, mover, other, falls):
    start()
    stamp = turn()
    assert end(playerKey="player-1").status_code == 403
    assert end(occupant="").status_code == 400
    assert end(turnId="expired").status_code == 409
    assert turn() == stamp and C.PRONE not in sheet(1).conditions
    checkpoint(monkeypatch, room(), lambda: end(mover, other))
    assert turn() != stamp and end(turnId=stamp).status_code == 409
    server.rooms.clear()
    assert (C.PRONE in sheet(1).conditions) == falls
    assert C.PRONE not in sheet(2).conditions
    assert sum("ended turn sharing" in e.summary for e in room().events) == 1


def test_immunity():
    room().party.members[0].sheet.conditionImmunities = [C.PRONE]
    server.save_room_to_disk(room())
    start()
    assert end().is_success and C.PRONE not in sheet(1).conditions
    assert any("immune to Prone" in e.summary for e in room().events)


def test_zero_speed():
    start()
    assert condition("grappled").is_success and sheet(1).speed == 0
    assert end().is_success and C.PRONE in sheet(1).conditions
