"""SRD 5.2.1 pp. 182–183, Help with a skill or tool."""
import pytest

from dnd_board import server
from dnd_board.rules.equipment import tool_equipment_item
from dnd_board.rules.shared.tool_types import ToolType
from dnd_board.application.assistance import active
from dnd_board.character_sheet import ConditionType, Grapple, ProficiencyLevel
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, FIRST, ORDER, advance, condition, start, turn
from test_unarmed_actions import BASE, act, client, party, room

ALLY = BASE + "/sheet/player-2"


@pytest.fixture(autouse=True)
def trained(party):
    config = room().party.members[0].sheet
    config.baseSkills = {"athletics": ProficiencyLevel.EXPERTISE, "survival": ProficiencyLevel.PROFICIENT}
    config.proficiencies = ["Thieves’ Tools"]
    server.save_room_to_disk(room())
    start()


def grants():
    return active(room().encounter)


def help_check(key="player-1", stamp=None, **changes):
    data = dict(target="player-2", skill="athletics", confirmed=True)
    return client.post(FIRST + "/help", params=dict(playerKey=key, turnId=stamp or turn()), json=data | changes)


def dismiss(key="dm"):
    return client.post(f"{FIRST}/help/{grants()[0].id}/dismiss", params=dict(playerKey=key, turnId=turn()))


def check(actor=ALLY, **params):
    return client.post(actor + "/rolls/ability-check", params=dict(playerKey="dm", ability="wisdom", skill="athletics") | params)


def test_denials():
    assert help_check(key="player-2").status_code == 403
    assert help_check(stamp="old").status_code == 409
    for args in (dict(target="player-1"), dict(target="player-3"), dict(confirmed=False),
                 dict(skill=None), dict(skill="arcana"), dict(tool="thievesTools"), dict(skill=None, tool="diceSet")):
        assert help_check(**args).status_code in (400, 409)
    assert condition("incapacitated").is_success
    assert help_check().status_code == 400 and not grants()
    assert condition("incapacitated", False).is_success
    assert help_check(skill="survival").is_success
    assert help_check().status_code == 409
    assert dismiss("player-1").status_code == 403
    assert dismiss().is_success and not grants()
    assert help_check().status_code == 409
    assert advance().is_success
    assert help_check().status_code == 409


def test_next_matching_check(monkeypatch):
    assert help_check().is_success
    assert advance().is_success
    server.rooms.clear()
    assert len(check(skill="survival").json()["roll"]["dice"]) == 1
    assert len(check(FIRST).json()["roll"]["dice"]) == 1
    assert client.post(ALLY + "/rolls/saving-throw?playerKey=dm&ability=strength").is_success
    assert check(difficultyClass=0).status_code == 400
    assert grants()
    rolls = iter([3, 13])
    monkeypatch.setattr("random.randint", lambda a, b: next(rolls))
    roll = check(difficultyClass=18).json()["roll"]
    assert roll["dice"] == [3, 13] and roll["total"] == 13 and not roll["testSucceeded"]
    assert "Help" in roll["label"]
    server.rooms.clear()
    assert not grants()
    monkeypatch.setattr("random.randint", lambda a, b: 8)
    assert check().json()["roll"]["dice"] == [8]


@pytest.mark.parametrize("mode,count", [("advantage", 2), ("disadvantage", 1)])
def test_combined(mode, count):
    assert help_check(skill=None, tool="thievesTools").is_success
    assert client.post(FIRST + "/resources/actionSurge/rolls/actionSurge?playerKey=player-1&turnId=" + turn()).is_success
    assert help_check().is_success and len(grants()) == 2
    assert client.post(ALLY + "/circumstance?playerKey=dm&test=abilityCheck&mode=" + mode).is_success
    roll = check(tool="thievesTools").json()["roll"]
    assert len(roll["dice"]) == count and not grants()


def test_escape(monkeypatch):
    room().grapples.append(Grapple("player-3", "player-2", 14))
    room().condition_overrides["player-2"] = [ConditionType.GRAPPLED]
    assert help_check().is_success and advance().is_success

    def escape():
        response = act("escapeAthletics", 2, 3, turn="&turnId=" + turn())
        if response.is_success:
            assert len(response.json()["roll"]["dice"]) == 2
        return response

    checkpoint(monkeypatch, room(), escape)
    assert not grants()


def test_utilize(monkeypatch):
    room().party.members[1].sheet.equipment.append(tool_equipment_item(ToolType.THIEVES_TOOLS))
    assert help_check(skill=None, tool="thievesTools").is_success and advance().is_success

    def task():
        response = check(ability="dexterity", skill="acrobatics", tool="thievesTools", task=0, turnId=turn(),
                         item="thievesTools", subject="Gate", detail="Other mundane lock", qualified=True, confirmed=True)
        if response.is_success:
            assert len(response.json()["roll"]["dice"]) == 2
        return response

    checkpoint(monkeypatch, room(), task)
    assert not grants()


@pytest.mark.parametrize("policy", ["adjudication", "approval"])
def test_review(monkeypatch, policy):
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = help_check().json()["proposal"]
    assert "Hero2" in proposal["label"] and "Athletics" in proposal["label"] and not grants()
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": ["player-3"]}).status_code == 400
    assert condition("incapacitated").is_success
    assert client.post(url, json={}).status_code == 400 and not grants()
    assert condition("incapacitated", False).is_success
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert len(grants()) == 1


@pytest.mark.parametrize("path", ["take", "dismiss", "consume", "expiry", "remove", "helper", "end", "inspiration"])
def test_checkpoint(monkeypatch, path):
    if path != "take":
        assert help_check().is_success
    if path == "expiry":
        assert advance().is_success and grants()
    if path == "inspiration":
        room().resource_uses.setdefault("player-2", {})["heroicInspiration"] = 1
        server.save_room_to_disk(room())
        assert check().is_success and not grants()
        url = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=player-2&dieIndex=1"
    attempt = {
        "take": help_check, "dismiss": dismiss, "consume": check, "expiry": advance,
        "remove": lambda: client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[:1]),
        "helper": lambda: client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[1:]),
        "end": lambda: client.delete(ENCOUNTER + "?playerKey=dm"),
        "inspiration": lambda: client.post(url),
    }[path]
    checkpoint(monkeypatch, room(), attempt)
    assert bool(grants()) == (path == "take")


def test_cross_round():
    # Move the helper to the bottom of initiative without changing the current turn.
    assert client.put(ENCOUNTER + "?playerKey=dm", json=[dict(participantId="player-2", initiative=21), ORDER[0]]).is_success
    assert help_check().is_success
    assert advance().is_success and room().encounter.round == 2 and grants()
    assert advance().is_success and not grants()
    assert client.delete(ENCOUNTER + "?playerKey=dm").is_success
    assert help_check(stamp="outside").status_code == 409


def test_contest(monkeypatch):
    from dnd_board.rules.classes.fighter.base import FighterSubclassType
    from dnd_board.character_sheet import (
        BattleMasterManeuverType, CharacterClassLevel, ClassOptionKind, ClassOptionSelection, ClassType,
    )
    room().party.members[1].sheet.classes = [CharacterClassLevel(
        ClassType.FIGHTER, 3, subclass=FighterSubclassType.BATTLE_MASTER,
        classOptions=[ClassOptionSelection(ClassOptionKind.MANEUVER, BattleMasterManeuverType.GRAPPLING_STRIKE)],
    )]
    assert client.put(ENCOUNTER + "?playerKey=dm", json=[*ORDER, dict(participantId="player-3", initiative=10)]).is_success
    assert help_check().is_success
    assert client.post(FIRST + "/resources/actionSurge/rolls/actionSurge?playerKey=player-1&turnId=" + turn()).is_success
    assert help_check(target="player-3").is_success and advance().is_success
    roll = client.post(ALLY + "/resources/superiorityDice/rolls/grapplingStrike?playerKey=player-2&turnId=" + turn()).json()["roll"]
    url = BASE + "/rolls/" + roll["id"] + "/resolve?playerKey=dm&targetSheetId=player-3"

    def contest():
        response = client.post(url)
        if response.is_success:
            rolls = response.json()["resolution"]["responseRolls"]
            assert [len(r["dice"]) for r in rolls] == [2, 2]
            assert all("Help" in r["label"] for r in rolls)
        return response

    checkpoint(monkeypatch, room(), contest)
    assert not grants()


def test_hearing():
    assert help_check().is_success and advance().is_success
    assert condition("deafened", actor=2).is_success
    assert check(requiresHearing=True).json()["roll"]["automaticCheckFailure"] and grants()
    assert len(check().json()["roll"]["dice"]) == 2 and not grants()


def test_sight():
    assert help_check().is_success and advance().is_success
    assert condition("blinded", actor=2).is_success
    assert check(requiresSight=True).json()["roll"]["automaticCheckFailure"] and grants()
    assert len(check(requiresSight=True, blindsightFeet=5, sightDistance=5, totalCover=False).json()["roll"]["dice"]) == 2
    assert not grants()
