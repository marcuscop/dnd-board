"""SRD pp. 181, 186, 195. The particular task determines whether hearing is necessary."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, condition, start
from test_fall_reaction import decide, policy
from test_first_aid import A
from test_journey import begin
from test_navigation import survival
from test_precipitation import notice, weather
from test_ready_attack import left
from test_sleep import sleep
from test_travel_checks import check as travel
from test_unarmed_actions import client, party, room
from test_utilize import check, kit
from test_wind import wind


def view():
    return client.get(FIRST + "?playerKey=" + A).json()["sheet"]


def no_dice(*args):
    pytest.fail("Automatic failure must not roll")


@pytest.mark.parametrize("skill,ability", [("perception", "wisdom"), ("insight", "intelligence"), (None, "charisma")])
def test_failure(monkeypatch, skill, ability):
    checkpoint(monkeypatch, room(), lambda: condition("deafened"))
    assert client.post(FIRST + "/circumstance?playerKey=dm&test=abilityCheck&mode=advantage").is_success
    monkeypatch.setattr("random.randint", no_dice)

    def attempt():
        params = dict(playerKey=A, ability=ability, requiresHearing=True)
        response = client.post(FIRST + "/rolls/ability-check", params=params | ({"skill": skill} if skill else {}))
        if response.is_success:
            roll = response.json()["roll"]
            assert not roll["dice"] and roll["automaticCheckFailure"] and roll["testSucceeded"] is False
            assert "Deafened" in roll["label"] and not roll.get("circumstance")
        assert room().circumstances and not room().pending_inspiration and not room().pending_resolution_prompts
        return response

    checkpoint(monkeypatch, room(), attempt)
    assert not room().circumstances  # DM rulings last only for the session.
    assert "Automatic failure" in room().events[-1].summary


def test_passive(monkeypatch):
    assert view()["hearingPassive"] == 10
    assert condition("deafened").is_success and weather().is_success
    server.rooms.clear()
    sheet = view()
    assert sheet["deafened"] and sheet.get("hearingPassive") is None
    assert sheet["passiveChecks"]["perception"] == sheet["obscuredPassive"] == 5
    assert len(notice().json()["roll"]["dice"]) == 2
    assert notice(requiresHearing=True).json()["roll"]["testSucceeded"] is False
    assert client.post(FIRST + "/rolls/saving-throw?playerKey=dm&ability=wisdom").json()["roll"]["dice"]
    checkpoint(monkeypatch, room(), lambda: condition("deafened", False))
    assert view()["hearingPassive"] == 5
    assert len(notice(requiresHearing=True).json()["roll"]["dice"]) == 2


@pytest.mark.parametrize("immune", [False, True])
def test_protection(immune):
    if immune:
        room().party.members[0].sheet.conditionImmunities = [C.DEAFENED]
    else:
        room().suppressed_conditions[A] = [C.DEAFENED]
    server.save_room_to_disk(room())
    assert condition("deafened").is_success
    server.rooms.clear()
    assert not view()["deafened"] and view()["hearingPassive"] == 10
    assert len(notice(requiresHearing=True).json()["roll"]["dice"]) == 1


def test_review(monkeypatch):
    policy("approval")
    proposal = notice(requiresHearing=True).json()["proposal"]
    assert "Requires hearing" in proposal["label"]
    assert condition("deafened").is_success
    assert decide(proposal["id"]).status_code == 409 and not room().roll_history
    assert decide(proposal["id"], "decline").is_success
    retry = notice(requiresHearing=True).json()["proposal"]
    assert "Automatic failure" in retry["label"]
    checkpoint(monkeypatch, room(), lambda: decide(retry["id"]))
    assert not room().proposals and "Automatic failure" in room().events[-1].summary


def test_search(monkeypatch):
    assert wind().is_success and view()["hearingPassive"] == 10
    assert begin(pace="Slow").is_success and view()["hearingPassive"] == 15
    assert condition("deafened").is_success
    assert len(travel("Search").json()["roll"]["dice"]) == 2
    monkeypatch.setattr("random.randint", no_dice)
    roll = travel("Search", requiresHearing=True).json()["roll"]
    assert not roll["testSucceeded"] and roll["testDifficultyClass"]


def test_unaware():
    assert sleep().is_success and view().get("hearingPassive") is None
    assert survival(skill="insight", requiresHearing=True).status_code == 409
    assert sleep(False).is_success and view()["hearingPassive"] == 10


def test_utilize(monkeypatch, kit):
    start()
    assert condition("deafened").is_success
    monkeypatch.setattr("random.randint", no_dice)
    checkpoint(monkeypatch, room(), lambda: check(kit, requiresHearing=True))
    assert not left(ResourceId.ACTION) and not room().pending_rolls
    assert "Inconclusive" in room().events[-1].summary
