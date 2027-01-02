"""SRD 5.2.1 pp. 11, 177. The table declares the cue, sight line and special sense."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, condition, start
from test_fall_reaction import decide, policy
from test_first_aid import A
from test_hearing import no_dice, view
from test_journey import begin
from test_navigation import survival
from test_precipitation import notice, weather
from test_ready_attack import left
from test_sleep import sleep
from test_travel_checks import check as travel
from test_unarmed_actions import client, party, room
from test_utilize import check, kit

SENSE = dict(requiresSight=True, blindsightFeet=10, sightDistance=10, totalCover=False)


def test_blind(monkeypatch):
    checkpoint(monkeypatch, room(), lambda: condition("blinded"))
    sheet = view()
    assert sheet["blinded"] and sheet.get("obscuredPassive") is None
    assert sheet["passiveChecks"]["perception"] == sheet["hearingPassive"] == 10
    assert notice(requiresHearing=True).json()["roll"]["dice"]
    assert client.post(FIRST + "/circumstance?playerKey=dm&test=abilityCheck&mode=advantage").is_success
    monkeypatch.setattr("random.randint", no_dice)
    assert notice(lightlyObscured=True).json()["roll"]["automaticCheckFailure"]
    assert survival(skill="investigation", ability="intelligence", requiresSight=True).json()["roll"]["testSucceeded"] is False
    assert room().circumstances and not room().pending_inspiration
    assert "Blinded" in room().events[-1].summary
    checkpoint(monkeypatch, room(), lambda: client.post(FIRST + "/rolls/ability-check",
               params=dict(playerKey=A, ability="dexterity", requiresSight=True)))
    assert "Automatic failure" in room().events[-1].summary
    checkpoint(monkeypatch, room(), lambda: condition("blinded", False))
    assert view()["obscuredPassive"] == 5


@pytest.mark.parametrize("distance,cover,blocked", [(0, False, False), (10, False, False), (11, False, True), (2, True, True)])
def test_range(distance, cover, blocked):
    assert condition("blinded").is_success
    params = SENSE | dict(sightDistance=distance, totalCover=cover)
    roll = notice(**params).json()["roll"]
    assert bool(roll["dice"]) != blocked
    assert "Blindsight 10 ft" in roll["label"]
    if blocked:
        assert roll["testSucceeded"] is False
    assert condition("blinded", False).is_success
    assert bool(notice(**params, heavilyObscured=True).json()["roll"]["dice"]) != blocked
    assert not view()["blinded"] and notice(requiresSight=True).json()["roll"]["dice"]


@pytest.mark.parametrize("bad", [dict(sightDistance=-1), dict(blindsightFeet=0), dict(requiresSight=False),
                                 dict(lightlyObscured=True, heavilyObscured=True)])
def test_invalid(bad):
    policy("approval")
    assert notice(**(SENSE | bad)).status_code == 400
    assert notice(requiresSight=True, blindsightFeet=10, sightDistance=1).status_code == 400
    assert not room().roll_history and not room().proposals


def test_light():
    assert len(notice(lightlyObscured=True, **SENSE).json()["roll"]["dice"]) == 1
    assert len(notice(lightlyObscured=True, **(SENSE | dict(sightDistance=11))).json()["roll"]["dice"]) == 2
    assert weather().is_success
    assert len(notice(lightlyObscured=True, **SENSE).json()["roll"]["dice"]) == 2
    assert condition("deafened").is_success
    assert notice(requiresHearing=True, **SENSE).json()["roll"]["automaticCheckFailure"]


@pytest.mark.parametrize("immune", [False, True])
def test_protection(immune):
    if immune:
        room().party.members[0].sheet.conditionImmunities = [C.BLINDED]
    else:
        room().suppressed_conditions[A] = [C.BLINDED]
    server.save_room_to_disk(room())
    assert condition("blinded").is_success
    server.rooms.clear()
    assert not view()["blinded"] and len(notice(lightlyObscured=True).json()["roll"]["dice"]) == 2
    assert notice(requiresSight=True, heavilyObscured=True).json()["roll"]["automaticCheckFailure"]


def test_unaware():
    assert sleep().is_success
    assert survival(**SENSE).status_code == 409
    assert sleep(False).is_success and survival(**SENSE).json()["roll"]["dice"]


def test_search():
    assert begin(pace="Slow").is_success and condition("blinded").is_success
    assert not travel("Search", requiresSight=True).json()["roll"]["dice"]
    assert len(travel("Search", **SENSE).json()["roll"]["dice"]) == 2


def test_review(monkeypatch):
    policy("approval")
    proposal = notice(**SENSE).json()["proposal"]
    assert "Blindsight 10 ft at 10 ft · No Total Cover" in proposal["label"]
    assert condition("blinded").is_success
    assert decide(proposal["id"]).status_code == 409 and not room().roll_history
    assert decide(proposal["id"], "decline").is_success
    retry = notice(**(SENSE | dict(totalCover=True))).json()["proposal"]
    assert "Total Cover" in retry["label"] and "Automatic failure" in retry["label"]
    checkpoint(monkeypatch, room(), lambda: decide(retry["id"]))
    assert not room().proposals and "Automatic failure" in room().events[-1].summary


def test_tool(monkeypatch, kit):
    start()
    assert condition("blinded").is_success
    monkeypatch.setattr("random.randint", no_dice)
    checkpoint(monkeypatch, room(), lambda: check(kit, requiresSight=True))
    assert not left(ResourceId.ACTION) and "Inconclusive" in room().events[-1].summary
