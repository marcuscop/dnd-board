"""Step of the Wind. SRD 5.2.1 pp. 50–52, 180–181, 183–185."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import CreatureSize, MovementRate, SpeedMode
from dnd_board.rules.shared.resources import ResourceId as R
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, FIRST, ORDER, advance, condition, start, turn
from test_extra_attack import build
from test_martial_rolls import equip, Id
from test_movement_actions import move, check
from test_patient_defense import defend
from test_prone_movement import travel
from test_ready_attack import left, retry
from test_unarmed_actions import BASE, client, party, room, sheet


def step(focused=True, key="player-1", stamp=None, **options):
    return client.post(FIRST + "/step-wind", params=dict(playerKey=key, turnId=stamp or (
        turn() if room().encounter else "outside")), json=dict(focused=focused, **options))


def carry(**options):
    return step(**({"passenger": "player-2", "confirmed": True} | options))


@pytest.mark.parametrize("focused", [True, False])
def test_payment(monkeypatch, focused):
    build(MONK=2)
    equip(Id.RAPIER)
    start()
    checkpoint(monkeypatch, room(), lambda: step(focused))
    assert sheet(1).flurry.focus == 2 - focused
    assert left(R.BONUS_ACTION) == 0 and left(R.ACTION) == left(R.REACTION) == 1
    assert check().json()["provokes"] != focused
    assert step(False).status_code == defend(False).status_code == 409
    assert move().is_success
    assert travel("move", 3 * sheet(1).speed).is_success
    assert travel("move", 1).status_code == 409
    assert advance().is_success
    assert not sheet(1).dashes and not sheet(1).disengaged and sheet(1).jumpMultiplier == 1


def test_denials():
    build(MONK=1, FIGHTER=9)
    assert step(False).status_code == 409
    start()
    assert step(False).status_code == step().status_code == 409
    assert left(R.BONUS_ACTION) == 1


def test_timing():
    build(MONK=2)
    start()
    assert step(key="player-2").status_code == 403
    assert step(stamp="old").status_code == 409
    assert step(mode="fly").status_code == 400
    assert condition("incapacitated").is_success and not step().is_success
    assert left(R.BONUS_ACTION) == 1 and sheet(1).flurry.focus == 2
    assert condition("incapacitated", False).is_success and advance().is_success
    assert step().status_code == 409


def test_empty():
    build(MONK=2)
    room().party.members[0].sheet.specialSpeeds = [MovementRate(SpeedMode.FLY, 45)]
    room().resource_uses["player-1"] = {"focusPoints": 0}
    start()
    assert step().status_code == 409
    assert step(False, mode="fly").is_success
    assert sheet(1).dashes[0].feet == 55 and sheet(1).jumpMultiplier == 1


@pytest.mark.parametrize("kind,approach,limit", [
    ("high","standing",5), ("high","fresh",10), ("long","standing",15), ("long","fresh",30),
])
def test_jumps(monkeypatch, kind, approach, limit):
    build(MONK=2)
    room().party.members[0].abilityScores.strength = 15
    start()
    assert step().is_success
    assert travel(kind, limit+1, approach=approach).status_code == 409
    checkpoint(monkeypatch, room(), lambda: travel(kind, limit, approach=approach))
    assert sheet(1).movementSpent == limit + (10 if approach == "fresh" else 0)


def test_reach():
    build(MONK=2)
    start()
    assert step().is_success
    result = travel("high", 12, heightInches=72, approach="fresh", difficult=True)
    assert "reach 21 ft" in result.json()["outcome"] and sheet(1).movementSpent == 34
    assert travel("long", 32, approach="paid", difficult=True).status_code == 409


@pytest.mark.parametrize("end", ["advance", "remove", "end"])
def test_passenger(monkeypatch, end):
    build(MONK=10)
    room().party.members[1].sheet.creatureSize = CreatureSize.LARGE
    start()
    checkpoint(monkeypatch, room(), carry)
    assert sheet(1).passengerId == "player-2" and sheet().travelingWith == "player-1"
    assert sheet(1).flurry.focus == 9
    assert client.put(ENCOUNTER + "?playerKey=dm", json=ORDER).is_success
    assert "player-2" in travel("move", 10).json()["outcome"]
    assert sheet(1).movementSpent == 10 and not sheet().movementSpent
    assert not sheet().disengaged and not sheet().dashes and sheet().jumpMultiplier == 1
    facts = dict(playerKey="dm", turnId=turn(), visible=True, leaves=True)
    path = BASE + "/sheet/player-2/departure"
    assert not client.get(path, params=facts | dict(departure="displaced")).json()["provokes"]
    assert client.get(path, params=facts | dict(departure="own")).json()["provokes"]
    retry(monkeypatch, {"advance":advance,
        "remove":lambda:client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[:1]),
        "end":lambda:client.delete(ENCOUNTER + "?playerKey=dm")}[end])
    assert not sheet(1).passengerId and not sheet().travelingWith


@pytest.mark.parametrize("level,size", [(9,None),(10,CreatureSize.HUGE),(10,CreatureSize.GARGANTUAN)])
def test_limits(level, size):
    build(MONK=level, FIGHTER=1)
    room().party.members[1].sheet.creatureSize = size
    start()
    assert carry().status_code == 409 and carry(focused=False).status_code == 409
    assert carry(passenger="player-1").status_code == carry(passenger="player-3").status_code == 409
    assert carry(confirmed=False).status_code == 409
    assert left(R.BONUS_ACTION) == 1 and sheet(1).flurry.focus == level
    assert step().is_success


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(monkeypatch, policy):
    build(MONK=10)
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy="+policy).is_success
    proposal = carry().json()["proposal"]
    assert "Hero2" in proposal["label"] and "1 Focus" in proposal["label"]
    assert left(R.BONUS_ACTION) == 1 and sheet(1).flurry.focus == 10
    url = f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm"
    for ruling in (dict(withinFiveFeet=False), dict(distanceFeet=6), dict(distanceFeet=-1)):
        assert client.post(url, json=ruling).status_code == 409
        assert left(R.BONUS_ACTION) == 1 and sheet(1).flurry.focus == 10
        assert proposal["id"] in room().proposals
    target = room().party.members[1].sheet
    target.creatureSize = CreatureSize.HUGE
    assert client.post(url, json={}).status_code == 409
    room().party.members[1].sheet.creatureSize = None
    retry(monkeypatch, lambda: client.post(url, json={"distanceFeet":5}))
    assert sheet().travelingWith == "player-1"


def test_zero_speed():
    build(MONK=2)
    start()
    assert condition("grappled").is_success
    assert step().is_success
    assert sheet(1).dashes[0].feet == 0 and sheet(1).disengaged
    assert travel("long", 1).status_code == 409


def test_solo_review():
    build(MONK=10)
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    assert step().is_success and not room().proposals and not sheet(1).passengerId
