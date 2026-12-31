"""SRD 5.2.1 pp. 14–15, 50–51, 182, 188. Own-turn movement with declared endpoints."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C
from dnd_board.rules.shared.resources import ResourceId as R
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_extra_attack import build
from test_falling import jumper
from test_movement_actions import check
from test_prone_movement import travel
from test_ready_attack import left, retry
from test_step_wind import step
from test_unarmed_actions import BASE, client, party, room, sheet
from test_unarmored_movement import gear, slot


def setup(level=9):
    build(MONK=level, FIGHTER=2)
    gear()
    start()


def cross(route="vertical", feet=10, end="supported", **options):
    return travel(route, feet, surfaceEnd=end, **options)


def drop(entry="dry", distance=20):
    return cross(end="fall", fallFeet=distance, fallEntry=entry)


def test_level():
    setup(8)
    assert not sheet(1).surfaceSteps
    assert cross().status_code == cross("liquid").status_code == 409


@pytest.mark.parametrize("item,position", [("armor","armor"), ("shield","mainHand"), ("shield","offHand")])
def test_equipment(item, position):
    setup()
    assert slot(item, position).is_success and not sheet(1).surfaceSteps
    assert cross().status_code == 409
    assert slot(item, "carried").is_success and cross("liquid").is_success


@pytest.mark.parametrize("route", ["vertical", "liquid"])
def test_budget(monkeypatch, route):
    setup()
    assert set(sheet(1).surfaceSteps) == {"vertical", "liquid"}
    checkpoint(monkeypatch, room(), lambda: cross(route, 10, difficult=True, drag=True))
    assert sheet(1).movementSpent == 30 and not sheet(1).specialSpeeds
    assert sheet(1).flurry.focus == 9 and left(R.ACTION) == left(R.BONUS_ACTION) == left(R.REACTION) == 1
    assert check().json()["provokes"]
    assert cross(route, 16).status_code == 409
    assert step().is_success and not check().json()["provokes"]
    assert cross(route, 60).is_success and sheet(1).movementSpent == 90
    assert advance().is_success and not sheet(1).surfaceSteps
    assert cross(route).status_code == 409


def test_invalid():
    setup()
    assert travel("vertical", 10).status_code == 400
    assert cross("move").status_code == cross("climb").status_code == 400
    assert cross(mode="fly").status_code == cross(checkOnly=True).status_code == 400
    assert cross(end="enter").status_code == cross(fallFeet=10).status_code == 400
    assert drop(distance=0).status_code == cross(end="fall").status_code == 400
    assert cross(playerKey="player-2").status_code == 403
    assert cross(turnId="old").status_code == 409
    assert sheet(1).movementSpent == 0


def test_interruption(monkeypatch):
    setup()
    checkpoint(monkeypatch, room(), lambda: cross(end="interrupted"))
    assert condition("grappled").is_success and cross().status_code == 409
    assert condition("grappled", False).is_success
    assert condition("prone").is_success and cross().status_code == 409
    assert sheet(1).movementSpent == 10 and jumper().hp.current == 30


def test_entry(monkeypatch):
    setup()
    checkpoint(monkeypatch, room(), lambda: cross("liquid", 20, "enter"))
    assert jumper().hp.current == 30 and not sheet(1).underwater
    assert C.PRONE not in sheet(1).conditions
    assert travel("swim", 10).is_success and sheet(1).movementSpent == 40


@pytest.mark.parametrize("entry,loss", [("dry",10), ("liquid",10), ("athletics",5), ("acrobatics",5)])
def test_fall(monkeypatch, entry, loss):
    setup()
    monkeypatch.setattr("random.randint", lambda a,b: 19 if b == 20 else 5)
    checkpoint(monkeypatch, room(), lambda: drop(entry))
    assert sheet(1).movementSpent == 10 and jumper().hp.current == 30 - loss
    assert C.PRONE in sheet(1).conditions and left(R.REACTION) == int(loss == 10)


def test_inspiration(monkeypatch):
    setup()
    room().resource_uses.setdefault("player-1", {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda a,b: 1 if b == 20 else 5)
    result = drop("athletics").json()
    assert advance().status_code == 409 and jumper().hp.current == 30
    url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
    monkeypatch.setattr("random.randint", lambda a,b: 19 if b == 20 else 5)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet(1).movementSpent == 10 and jumper().hp.current == 25 and not left(R.REACTION)


def test_review(monkeypatch):
    setup()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    monkeypatch.setattr("random.randint", lambda *_: 3)
    proposal = drop().json()["proposal"]
    assert "vertical surface 10 ft" in proposal["label"] and "Fall 20 ft" in proposal["label"]
    assert not sheet(1).movementSpent and jumper().hp.current == 30
    url = f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm"
    assert slot("shield", "offHand").is_success
    assert client.post(url, json={}).status_code == 409
    assert slot("shield", "carried").is_success
    retry(monkeypatch, lambda: client.post(url, json={}))
    assert sheet(1).movementSpent == 10 and jumper().hp.current == 24
