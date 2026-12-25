"""SRD 5.2.1 pp. 14, 64, 99, 183–185. Distance, approach and final landing."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import AbilityScores, CharacterClassLevel, ClassType, ConditionType
from dnd_board.rules.classes.rogue.base import RogueSubclassType
from dnd_board.rules.feats import general_feat_feature
from test_cast_payment import checkpoint
from test_dodge import advance, condition, start, take
from test_movement_actions import move
from test_prone_movement import travel
from test_unarmed_actions import BASE, client, party, room, sheet


def configure(strength=15, level=None):
    hero = room().party.members[0]
    hero.abilityScores = AbilityScores(strength, 18, 10, 10, 10, 10)
    if level:
        hero.sheet.classes = [CharacterClassLevel(ClassType.ROGUE, level, subclass=RogueSubclassType.THIEF)]
    server.save_room_to_disk(room())
    start()


@pytest.mark.parametrize("step,standing,running", [("long", 7, 15), ("high", 2, 5)])
def test_limits(monkeypatch, step, standing, running):
    configure()
    assert travel(step, standing + 1).status_code == 409
    assert travel(step, running + 1, approach="fresh").status_code == 409
    checkpoint(monkeypatch, room(), lambda: travel(step, running, approach="fresh"))
    assert sheet(1).movementSpent == 10 + running
    assert take().is_success and advance().is_success
    assert not sheet(1).movementSpent


def test_budget():
    configure()
    assert travel("long", 7, approach="paid").status_code == 409
    assert travel("move", 10, difficult=True).is_success
    assert travel("long", 11, approach="paid").status_code == 409
    assert move().is_success
    assert travel("long", 12, approach="paid", drag=True, difficult=True).json()["movementSpent"] == 56
    assert travel("high", 2).json()["movementSpent"] == 58


def test_reach():
    configure()
    result = travel("high", 2, heightInches=71).json()
    assert "reach 10 ft" in result["outcome"] and result["movementSpent"] == 2


def test_zero():
    configure(3)
    assert travel("high", 1, approach="fresh").status_code == 409
    assert travel("high", 0).status_code == 400


def test_denials():
    start()
    assert travel("high", 1, landing=True).status_code == 400
    assert travel("long", 1, heightInches=1).status_code == 400
    assert travel("long", 1, vault=True).status_code == 400
    assert travel("move", 1, approach="fresh").status_code == 400
    assert travel("long", 1, dexterity=True).status_code == 409
    assert travel("long", 1, playerKey="player-2").status_code == 403
    assert travel("drop").is_success
    assert travel("high", 1).status_code == 409
    assert travel("stand").is_success and condition("grappled").is_success
    assert travel("long", 1, landing=True).status_code == 409


def test_thief():
    configure(8, 3)
    assert travel("long", 9).status_code == 409
    assert travel("long", 9, dexterity=True).is_success
    assert travel("high", 3).status_code == 409
    assert travel("high", 3, dexterity=True).is_success


@pytest.mark.parametrize("vault", [False, True])
def test_obstacle(monkeypatch, vault):
    configure(8, 3)
    faces = iter([4, 11])
    monkeypatch.setattr("random.randint", lambda *_: next(faces))
    roll = travel("long", 9, dexterity=True, checkOnly=True, vault=vault).json()["roll"]
    assert "obstacle up to 2.25 ft" in roll["label"]
    assert roll["testSucceeded"] is vault and roll["total"] == (10 if vault else 3)
    assert not sheet(1).movementSpent and not sheet(1).conditions
    assert travel("long", 9, dexterity=True).is_success


@pytest.mark.parametrize("path", ["success", "failure", "inspiration", "lucky"])
def test_landing(monkeypatch, path):
    if path == "lucky":
        room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    if path == "inspiration":
        room().resource_uses.setdefault("player-1", {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 10 if path == "success" else 9)
    attempt = lambda: travel("long", 6, landing=True)
    if path in ("inspiration", "lucky"):
        result = attempt().json()
        assert not sheet(1).movementSpent and not sheet(1).conditions
        assert advance().status_code == 409
        if path == "inspiration":
            url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
        else:
            url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?playerKey=player-1&use=true"
        monkeypatch.setattr("random.randint", lambda *_: 18)
        attempt = lambda: client.post(url)
    checkpoint(monkeypatch, room(), attempt)
    assert sheet(1).movementSpent == 6 and not room().pending_rolls
    assert (ConditionType.PRONE in sheet(1).conditions) == (path == "failure")


def test_review(monkeypatch):
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = travel("long", 11, approach="fresh", landing=True).json()["proposal"]
    assert "DC 10" in proposal["label"] and "spend 21 ft" in proposal["label"]
    assert not sheet(1).movementSpent
    approve = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    monkeypatch.setattr("random.randint", lambda *_: 9)
    checkpoint(monkeypatch, room(), lambda: client.post(approve, json={}))
    assert sheet(1).movementSpent == 21 and ConditionType.PRONE in sheet(1).conditions


def test_immunity(monkeypatch):
    room().party.members[0].sheet.conditionImmunities = [ConditionType.PRONE]
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    roll = travel("long", 6, landing=True).json()["roll"]
    assert not roll["testSucceeded"] and "immune" in roll["label"]
    assert sheet(1).movementSpent == 6 and not sheet(1).conditions


def test_independent_checks(monkeypatch):
    start()
    assert travel("long", 4, landing=True, checkOnly=True).status_code == 400
    checkpoint(monkeypatch, room(), lambda: travel("long", 4, checkOnly=True, vault=True))
    assert not sheet(1).movementSpent
    assert travel("long", 4, landing=True).json()["roll"]["checkSkill"] == "acrobatics"
    assert sheet(1).movementSpent == 4


def test_lose_jumper(monkeypatch):
    configure(8, 3)
    assert travel("high", 3, dexterity=True).is_success
    url = BASE + "/sheet/player-1/level?playerKey=dm&delta=-1&className=rogue"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet(1).movementSpent == 3 and not sheet(1).specialSpeeds
    assert travel("long", 5, dexterity=True).status_code == 409
