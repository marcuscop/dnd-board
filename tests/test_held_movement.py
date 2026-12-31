"""SRD 5.2.1 pp. 87, 182. Movement with active holds."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import CreatureSize, SheetFeature, TimeEconomy
from test_cast_payment import checkpoint
from test_dodge import FIRST, start, turn
from test_prone_movement import travel
from test_unarmed_actions import BASE, act, answer, client, party, room, sheet


def hold(wrestler=False, multiple=False):
    config = room().party.members[0].sheet
    if wrestler:
        config.feats = [SheetFeature("grappler", "Grappler", "Feat", TimeEconomy.PASSIVE, "")]
    if multiple:
        config.equipment = []
    server.save_room_to_disk(room())
    assert act().is_success and answer().is_success
    if multiple:
        assert act(target=3).is_success and answer(key=3).is_success
    start()


def carry(mover="medium", target="small", other=None, who="player-2", **kwargs):
    params = dict(playerKey="player-1", turnId=turn(), step="move", feet=5, spent=sheet(1).movementSpent)
    passengers = {who: target}
    if other:
        passengers["player-3"] = other
    return client.post(FIRST + "/travel", params=params | kwargs, json=dict(mover=mover, passengers=passengers))


@pytest.mark.parametrize("mover,target,wrestler,cost", [
    ("tiny","tiny",False,5), ("large","small",False,5), ("medium","small",False,10),
    ("medium","medium",False,10), ("medium","medium",True,5), ("medium","small",True,5),
    ("medium","large",True,10),
])
def test_cost(mover, target, wrestler, cost):
    hold(wrestler)
    result = carry(mover, target)
    assert result.json()["movementSpent"] == cost
    assert ("Fast Wrestler" in result.json()["outcome"]) == (wrestler and cost == 5)
    assert sheet().speed == sheet().movementSpent == 0
    assert travel("move", 1).json()["movementSpent"] == cost + 1


def test_multiple(monkeypatch):
    hold(multiple=True)
    checkpoint(monkeypatch, room(), lambda: carry(other="medium", difficult=True))
    assert sheet(1).movementSpent == 20
    assert carry(other="tiny", feet=6).status_code == 409
    assert carry(other="tiny").json()["movementSpent"] == 30
    server.rooms.clear()
    assert sheet(1).movementSpent == 30 and len(sheet(1).grapples) == 2


def test_invalid():
    room().party.members[0].sheet.creatureSize = CreatureSize.MEDIUM
    room().party.members[1].sheet.creatureSize = CreatureSize.SMALL
    hold()
    assert carry(who="player-3").status_code == carry(target="tiny").status_code == 409
    assert carry(mover="large").status_code == 409
    assert carry(step="drop", feet=0).status_code == carry(drag=True).status_code == 400
    assert carry(moverSize="large", occupantSize="tiny").status_code == 400
    assert carry(target="unknown").status_code == 400
    assert carry(step="swim", checkOnly=True).is_success
    assert sheet(1).movementSpent == 0
    assert carry(step="long", approach="fresh").json()["movementSpent"] == 30


def test_review(monkeypatch):
    hold()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    def propose():
        proposal = carry(step="crawl", difficult=True).json()["proposal"]
        assert "Hero2 (Small, +1 ft per foot)" in proposal["label"] and "spend 20 ft" in proposal["label"]
        return BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    url = propose()
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert sheet(1).movementSpent == 20
    assert travel("correct", 0, playerKey="dm").is_success
    url = propose()
    assert act("release", turn="&turnId="+turn()).is_success
    assert client.post(url, json={}).status_code == 409
    assert not sheet(1).movementSpent


def test_resumed_landing(monkeypatch):
    hold()
    room().resource_uses.setdefault("player-1", {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 9)
    prompt = carry(step="long", landing=True).json()["inspiration"]
    assert not sheet(1).movementSpent
    url = BASE + "/inspiration/" + prompt["id"] + "?playerKey=player-1&dieIndex=0"
    monkeypatch.setattr("random.randint", lambda *_: 18)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet(1).movementSpent == 10
    server.rooms.clear()
    assert sheet(1).movementSpent == 10 and sheet().speed == 0
