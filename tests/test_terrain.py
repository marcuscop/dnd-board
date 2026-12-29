"""SRD 5.2.1 pp. 14, 178–182, 188–189. Decisions 051, 052 and 085."""
import pytest

from dnd_board import server
from test_cast_payment import checkpoint
from test_climb_swim import configure
from test_dodge import advance, condition
from test_movement_actions import move
from test_prone_movement import travel
from test_unarmed_actions import BASE, client, party, room, sheet


@pytest.mark.parametrize("step,mode,cost", [
    ("move", "speed", 15), ("crawl", "speed", 20),
    ("climb", "speed", 20), ("swim", "speed", 20),
    ("climb", "climb", 15), ("swim", "swim", 15), ("move", "swim", 15),
])
def test_terrain_and_drag(step, mode, cost):
    configure()
    result = travel(step, 5, mode=mode, difficult=True, drag=True)
    assert result.json()["movementSpent"] == cost
    summary = room().events[-1].summary
    assert summary.count("+5 ft Difficult Terrain") == summary.count("+5 ft dragging") == 1
    assert f"spend {cost} ft" in summary
    server.rooms.clear()
    assert sheet(1).movementSpent == cost


def test_switch_with_costs(monkeypatch):
    configure()
    assert travel("move", 5, difficult=True).json()["movementSpent"] == 10
    assert travel("climb", 5, difficult=True).json()["movementSpent"] == 25
    assert travel("climb", 1, mode="climb").status_code == 409
    checkpoint(monkeypatch, room(), lambda: travel("swim", 5, mode="swim", difficult=True))
    assert sheet(1).movementSpent == 35
    assert travel("swim", 1, mode="swim", spent=25).status_code == 409
    assert travel("swim", 3, mode="swim", difficult=True).status_code == 409
    assert move(mode="swim").json()["extraMovement"] == 40
    assert travel("climb", 16, mode="climb", difficult=True).status_code == 409
    assert travel("climb", 15, mode="climb", difficult=True).json()["movementSpent"] == 65
    assert condition("grappled").is_success
    assert travel("swim", 1, mode="swim").status_code == 409
    assert advance().is_success and not sheet(1).movementSpent and not sheet(1).dashes


def test_review_costs(monkeypatch):
    configure()
    assert travel("drop").is_success and travel("stand").is_success
    assert sheet(1).movementSpent == 15
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    for check in (True, False):
        proposal = travel("swim", 5, mode="swim", difficult=True, drag=True, checkOnly=check).json()["proposal"]
        label = proposal["label"]
        assert "+5 ft Difficult Terrain · +5 ft dragging" in label
        assert ("no movement spent" if check else "spend 15 ft · 10 ft left") in label
        assert sheet(1).movementSpent == 15
        approve = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
        checkpoint(monkeypatch, room(), lambda: client.post(approve, json={}))
        assert sheet(1).movementSpent == (15 if check else 30)
    server.rooms.clear()
    assert sheet(1).movementSpent == 30
