"""SRD 5.2.1 pp. 93–95, 97. Door and container checks and Crowbar leverage."""
from copy import deepcopy

import pytest

from dnd_board import server
from dnd_board.character_sheet import ProficiencyLevel
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, condition, start
from test_jumping import configure
from test_lighting import A, B, grant, item
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room
from test_utilize import check

CARP = "carpentersTools"
SMITH = "smithsTools"


def task(key, **changes):
    return check(key, **(dict(tool=CARP, ability="strength", subject="Gate", detail="Pry open door") | changes))


def strength(**changes):
    return client.post(FIRST + "/rolls/ability-check", params=dict(playerKey=A, ability="strength") | changes)


@pytest.mark.parametrize("tool,operation", [(CARP, "Seal"), (CARP, "Pry open"), (SMITH, "Pry open")])
@pytest.mark.parametrize("object_type", ["door", "container"])
@pytest.mark.parametrize("face", [16, 17])
def test_task(party, monkeypatch, tool, operation, object_type, face):
    key = grant(tool)
    grant("crowbar")
    start()
    board = deepcopy((room().board_id, room().fog, room().tokens))
    monkeypatch.setattr("random.randint", lambda *_: face)
    choice = f"{operation} {object_type}"
    roll = task(key, tool=tool, detail=choice).json()["roll"]
    assert roll["testDifficultyClass"] == 20 and roll["testSucceeded"] == (face == 17)
    assert len(roll["dice"]) == 1 and roll["modifier"] == 3 and not roll.get("checkSkill")
    assert not left(ResourceId.ACTION) and item(key).quantity == 1
    server.rooms.clear()
    assert board == (room().board_id, room().fog, room().tokens)
    event, = [e for e in room().events if "Gate" in e.summary]
    assert not event.dmOnly and choice in event.summary and ("Success" if face == 17 else "Failure") in event.summary


def test_denials(party):
    key, bar = grant(SMITH), grant("crowbar")
    start()
    assert task(key).status_code == 409
    for bad in [dict(detail="Seal door"), dict(detail="Break lock"), dict(subject=" "), dict(confirmed=False),
                dict(wearer=B), dict(ability="intelligence"), dict(difficultyClass=15)]:
        assert task(key, tool=SMITH, **bad).status_code in (400, 409)
    for bad in [dict(crowbar=bar), dict(leverage=True), dict(crowbar=key, leverage=True),
                dict(crowbar=bar, leverage=True, ability="dexterity"), dict(crowbar=bar, leverage=True, mapItem="shared")]:
        assert strength(**bad).status_code == 400
    assert left(ResourceId.ACTION)


def test_leverage(party, monkeypatch):
    key, bar = grant(CARP), grant("crowbar")
    args = dict(crowbar=bar, leverage=True)
    monkeypatch.setattr("random.randint", lambda *_: 14)
    roll = strength(**args).json()["roll"]
    assert len(roll["dice"]) == 2 and roll["modifier"] == 3
    config = room().party.members[0].sheet
    config.proficiencies = ["Carpenter’s Tools"]
    config.baseSkills = {"athletics": ProficiencyLevel.PROFICIENT}
    server.save_room_to_disk(room())
    for count in (2, 1):
        if count == 1:
            assert condition("poisoned").is_success
        roll = task(key, skill="athletics", **args).json()["roll"]
        assert len(roll["dice"]) == count and roll["modifier"] == 6 and roll["testSucceeded"]


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(party, monkeypatch, policy):
    key, bar = grant(SMITH), grant("crowbar")
    configure(level=3)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = task(key, tool=SMITH, bonus=True, crowbar=bar, leverage=True).json()["proposal"]
    assert all(s in proposal["label"] for s in ("Gate", "Pry open door", "Fast Hands", "DC 20", "Crowbar Advantage"))
    assert left(ResourceId.BONUS_ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets":[B]}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert not client.post(url, json={}).is_success
    assert sum("Crowbar Advantage" in e.summary for e in room().events) == 1


@pytest.mark.parametrize("part", ["bar", "kit", "ordinary"])
def test_transfer(party, part):
    key, bar = grant(CARP), grant("crowbar")
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    args = dict(crowbar=bar, leverage=True)
    result = strength(**args) if part == "ordinary" else task(key, **args)
    proposal = result.json()["proposal"]
    assert "Crowbar Advantage" in proposal["label"]
    assert client.post(FIRST + "/inventory?playerKey=" + A,
                       json=dict(action="give", item=key if part == "kit" else bar, target=B)).is_success
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).status_code in (400, 409)
    assert not any("Crowbar Advantage" in e.summary for e in room().events)


def test_inspiration_history(party, monkeypatch):
    bar = grant("crowbar")
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 16)
    result = strength(crowbar=bar, leverage=True, difficultyClass=20).json()
    url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?dieIndex=0&playerKey=" + A
    assert condition("poisoned").status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: 17)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    event, = [e for e in room().events if "Crowbar Advantage" in e.summary]
    assert event.summary.count("Crowbar Advantage") == 1 and "Success" in event.summary
