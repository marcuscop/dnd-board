"""SRD 5.2.1 pp. 14, 59, 64, 179, 181, 188–189. A check never records travel."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    ArmorCategory, CharacterClassLevel, ClassType, EquipmentItem, EquipmentSlot, EquipmentType,
    MovementRate, ProficiencyLevel, SpeedMode,
)
from dnd_board.rules.classes.rogue.base import RogueSubclassType
from test_cast_payment import checkpoint
from test_dodge import advance, condition, start, take
from test_movement_actions import move
from test_prone_movement import travel
from test_unarmed_actions import BASE, client, party, room, sheet


def configure():
    room().party.members[0].sheet.specialSpeeds = [
        MovementRate(SpeedMode.CLIMB, 25), MovementRate(SpeedMode.SWIM, 40), MovementRate(SpeedMode.FLY, 60)]
    server.save_room_to_disk(room())
    start()


@pytest.mark.parametrize("step", ["climb", "swim"])
@pytest.mark.parametrize("matching,difficult,expected", [
    (False, False, 10), (False, True, 15), (True, False, 5), (True, True, 10)])
def test_cost(monkeypatch, step, matching, difficult, expected):
    configure()
    mode = step if matching else "speed"
    checkpoint(monkeypatch, room(), lambda: travel(step, 5, difficult=difficult, mode=mode))
    assert sheet(1).movementSpent == expected
    assert travel(step, 1, mode=mode, drag=True).json()["movementSpent"] == expected + (2 if matching else 3)
    assert take().is_success


@pytest.mark.parametrize("step", ["climb", "swim"])
def test_ordinary_and_denials(step):
    start()
    assert travel(step, 5, mode=step).status_code == 400
    assert travel(step, 5).json()["movementSpent"] == 10
    assert travel(step, 11).status_code == 409
    assert travel("drop").is_success
    assert travel(step, 1).status_code == travel(step, 1, checkOnly=True).status_code == 409
    assert travel("stand").is_success
    assert travel(step, 2).is_success and sheet(1).movementSpent == 29
    assert travel(step, 1).status_code == 409


def test_switch():
    configure()
    assert travel("swim", 1, mode="climb").status_code == 400
    assert travel("climb", 1, mode="fly").status_code == 400
    assert travel("move", 1, checkOnly=True).status_code == 400
    assert travel("stand", checkOnly=True).status_code == 400
    assert travel("move", 10).is_success
    assert travel("swim", 30, mode="swim").is_success
    assert travel("climb", 1, mode="climb").status_code == 409
    assert move(mode="climb").is_success
    assert travel("climb", 10, mode="climb").json()["movementSpent"] == 50
    assert condition("grappled").is_success
    assert travel("swim", 1, mode="swim").status_code == 409
    assert advance().is_success and not sheet(1).movementSpent


@pytest.mark.parametrize("step", ["climb", "swim"])
@pytest.mark.parametrize("trained", [False, True])
def test_athletics(monkeypatch, step, trained):
    if trained:
        room().party.members[0].sheet.baseSkills = {"athletics": ProficiencyLevel.PROFICIENT}
    configure()
    monkeypatch.setattr("random.randint", lambda *_: 9)
    result = travel(step, 5, mode=step, checkOnly=True).json()["roll"]
    assert result["testDifficultyClass"] == 15 and result["testSucceeded"] is trained
    assert result["total"] == (15 if trained else 12)
    assert step.capitalize() in result["label"] and "Athletics" in result["label"]
    assert not sheet(1).movementSpent and take().is_success
    assert travel(step, 5, mode=step).json()["movementSpent"] == 5


def test_review(monkeypatch):
    configure()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    before = list(room().roll_history)
    proposal = travel("climb", 5, mode="climb", checkOnly=True).json()["proposal"]
    assert "DC 15" in proposal["label"] and room().roll_history == before
    approve = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(approve, json={}))
    assert sheet(1).movementSpent == 0
    proposal = travel("climb", 5, mode="climb", difficult=True).json()["proposal"]
    assert "spend 10 ft" in proposal["label"]
    assert condition("prone").is_success
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).status_code == 409
    assert not sheet(1).movementSpent


@pytest.mark.parametrize("level,heavy,speed", [(5, False, 30), (6, True, 30), (6, False, 40)])
def test_roving(level, heavy, speed):
    config = room().party.members[0].sheet
    config.classes = [CharacterClassLevel(ClassType.RANGER, level)]
    if heavy:
        config.equipment = [EquipmentItem("plate", "Plate", itemType=EquipmentType.ARMOR,
                                         slot=EquipmentSlot.ARMOR, armorCategory=ArmorCategory.HEAVY, armorClass=18)]
    server.save_room_to_disk(room())
    server.rooms.clear()
    start()
    assert sheet(1).speed == speed
    assert sheet(1).specialSpeeds == ([MovementRate(SpeedMode.CLIMB, speed), MovementRate(SpeedMode.SWIM, speed)]
                                      if level >= 6 else [])
    if level >= 6:
        assert condition("hasted").is_success
        assert all(r.feet == speed * 2 for r in sheet(1).specialSpeeds)
        assert move(mode="swim").json()["extraMovement"] == speed * 2


@pytest.mark.parametrize("level,authored,expected", [(2, 0, 0), (3, 0, 30), (3, 20, 30), (3, 50, 50)])
def test_thief(level, authored, expected):
    config = room().party.members[0].sheet
    config.classes = [CharacterClassLevel(ClassType.ROGUE, level, subclass=RogueSubclassType.THIEF)]
    if authored:
        config.specialSpeeds = [MovementRate(SpeedMode.CLIMB, authored)]
    server.save_room_to_disk(room())
    server.rooms.clear()
    start()
    assert sheet(1).specialSpeeds == ([MovementRate(SpeedMode.CLIMB, expected)] if expected else [])
    assert not room().party.members[0].sheet.specialSpeeds or room().party.members[0].sheet.specialSpeeds[0].feet == authored


def test_inspiration(monkeypatch):
    configure()
    room().resource_uses.setdefault("player-1", {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert travel("swim", 2, checkOnly=True).is_success
    assert room().pending_inspiration and not sheet(1).movementSpent
    assert travel("swim", 2).status_code == 409
    url = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=player-1&dieIndex=0"
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet(1).movementSpent == 0 and not room().pending_inspiration
    assert travel("swim", 2).json()["movementSpent"] == 4


def test_help(monkeypatch):
    from test_check_help import grants, help_check
    from test_dodge import turn
    room().party.members[0].sheet.baseSkills = {"athletics": ProficiencyLevel.PROFICIENT}
    configure()
    assert help_check().is_success and advance().is_success and grants()
    monkeypatch.setattr("random.randint", lambda *_: 10)
    url = BASE + "/sheet/player-2/travel"
    params = dict(playerKey="player-2", turnId=turn(), spent=0, feet=5, step="swim")
    assert client.post(url, params=params).is_success and grants()
    params.update(spent=10, checkOnly=True)
    roll = client.post(url, params=params).json()["roll"]
    assert roll["d20Advantage"] and not grants() and sheet(2).movementSpent == 10


def test_legacy_mode():
    configure()
    assert travel("move", 5, mode="swim", difficult=True).json()["movementSpent"] == 10
    assert "Swim" in room().events[-1].summary
