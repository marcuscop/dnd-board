"""Slippery Ice, SRD 5.2.1 pp. 181, 187, 196."""
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C
from test_burning import begin, fire, sheet
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, take, turn
from test_prone_movement import travel
from test_unarmed_actions import BASE, client, party, room

A = "player-1"


def saves():
    return sum(event.kind == "rollCreated" and "Slippery Ice" in event.summary for event in room().events)


def report(present=True, **changes):
    state = sheet(1).ice
    params = dict(playerKey="dm", revision=state.revision if state else "initial", present=present)
    if room().encounter:
        params["turnId"] = turn()
    return client.post(FIRST + "/ice", params=params | changes)


def enter():
    return travel("move", 5, slippery=True, difficult=True)


def test_cost(monkeypatch):
    start()
    for step, feet in [("stand", 0), ("correct", 2), ("climb", 1), ("move", 16)]:
        assert not travel(step, feet, slippery=True).is_success
    assert not sheet(1).ice and not saves()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), enter)
    assert sheet(1).movementSpent == 10 and C.PRONE in sheet(1).conditions
    assert not enter().is_success and not travel("crawl", 1).is_success
    assert travel("crawl", 5, slippery=True).is_success and sheet(1).movementSpent == 25
    assert not travel("stand").is_success and saves() == 1
    checkpoint(monkeypatch, room(), lambda: travel("crawl", 2, slippery=False))
    assert not sheet(1).ice.present and sheet(1).movementSpent == 29


def test_entry(monkeypatch):
    start()
    monkeypatch.setattr("random.randint", lambda *_: 18)
    roll = enter().json()["roll"]
    assert roll["testDifficultyClass"] == 10 and roll["testSucceeded"]
    assert sheet(1).ice.present and sheet(1).ice.entered == turn()
    assert "roll" not in travel("move", 1, slippery=True).json()
    assert travel("move", 1, slippery=False).is_success
    server.rooms.clear()
    assert "roll" not in enter().json() and sheet(1).movementSpent == 23
    assert report(False).is_success and advance().is_success
    checkpoint(monkeypatch, room(), report)
    assert sheet(1).ice.entered == turn() and sheet(1).movementSpent == 0
    assert saves() == 2
    checkpoint(monkeypatch, room(), advance)
    assert saves() == 3
    assert report(False).is_success and "roll" in enter().json()


def test_placement(monkeypatch):
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    del data["runtime"]["ice"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert not sheet(1).ice and report(playerKey=A).status_code == 403
    checkpoint(monkeypatch, room(), report)
    assert not saves() and not report(False, revision="initial").is_success
    assert fire().is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), begin)
    assert C.PRONE in sheet(1).conditions and sheet(1).hp.current == 29
    assert not report(False, turnId="old").is_success
    assert report(False).is_success and C.PRONE in sheet(1).conditions
    assert travel("stand").is_success


@pytest.mark.parametrize("effect", ["stunned", "paralyzed", "petrified", "unconscious"])
def test_forced(effect):
    room().party.members[0].sheet.askBeforeSave = True
    start()
    assert condition(effect).is_success
    roll = report().json()["roll"]
    assert roll["automaticSaveFailure"] and not room().pending_save and C.PRONE in sheet(1).conditions


def test_immunity(monkeypatch):
    room().party.members[0].sheet.conditionImmunities = [C.PRONE]
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert "immune" in enter().json()["roll"]["label"]
    assert C.PRONE not in sheet(1).conditions and sheet(1).ice.present


def test_modifiers(monkeypatch):
    start()
    assert take().is_success
    monkeypatch.setattr("random.randint", lambda *_: 19)
    assert enter().json()["roll"]["d20Advantage"]
    assert condition("prone").is_success and condition("restrained").is_success
    assert advance().is_success and advance().is_success
    assert C.PRONE in sheet(1).conditions
    assert room().roll_history[-1].roll.d20Disadvantage


@pytest.mark.parametrize("boundary", [False, True])
def test_choice(boundary, monkeypatch):
    room().party.members[0].sheet.askBeforeSave = True
    server.save_room_to_disk(room())
    if boundary:
        assert report().is_success
        attempt = begin
    else:
        start()
        attempt = enter
    assert attempt().is_success and room().pending_save
    assert not advance().is_success and not sheet(1).movementSpent
    server.rooms.clear()
    assert not room().pending_save and attempt().is_success
    url = BASE + "/save-choices/" + room().pending_save.id + "?fail=true&playerKey="
    assert client.post(url + "player-2").status_code == 403
    checkpoint(monkeypatch, room(), lambda: client.post(url + A))
    assert sheet(1).movementSpent == (0 if boundary else 10)
    assert C.PRONE in sheet(1).conditions and sheet(1).ice.present
    assert not client.post(url + A).is_success and saves() == 1


def test_review(monkeypatch):
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = enter().json()["proposal"]
    assert "Slippery Ice" in proposal["label"] and "DC 10" in proposal["label"]
    assert not sheet(1).ice and not saves() and report().status_code == 409
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert sheet(1).movementSpent == 10 and saves() == 1


def test_mount(monkeypatch):
    from test_controlled_mounts import control, walk
    room().party.members[1].sheet.askBeforeSave = True
    start()
    assert control().is_success
    assert walk(5, slippery=True).json() == {"roomId": room().id, "pending": True}
    choice = BASE + "/save-choices/" + room().pending_save.id + "?fail=false&playerKey="
    assert client.post(choice + A).status_code == 403
    monkeypatch.setattr("random.randint", lambda *_: 10)
    checkpoint(monkeypatch, room(), lambda: client.post(choice + "player-2"))
    assert not sheet(1).ice and sheet(2).ice.present and C.PRONE not in sheet(2).conditions
    assert advance().is_success and room().pending_save.request.sheet.id == "player-2"
    choice = BASE + "/save-choices/" + room().pending_save.id + "?fail=true&playerKey=player-2"
    checkpoint(monkeypatch, room(), lambda: client.post(choice))
    assert C.PRONE in sheet(2).conditions and C.PRONE not in sheet(1).conditions


def test_inspiration(monkeypatch):
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    assert report().is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    start()
    assert room().pending_inspiration and not saves() and not advance().is_success
    url = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=player-1&dieIndex=0"
    monkeypatch.setattr("random.randint", lambda *_: 10)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert C.PRONE not in sheet(1).conditions and saves() == 1
    assert advance().is_success


def test_lucky(monkeypatch):
    from dnd_board.rules.feats import general_feat_feature
    room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    prompt = enter().json()["prompt"]
    assert not sheet(1).movementSpent and not sheet(1).ice
    url = BASE + "/resolution-prompts/" + prompt["id"] + "/respond?playerKey=player-1&use=true"
    monkeypatch.setattr("random.randint", lambda *_: 19)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert C.PRONE not in sheet(1).conditions and sheet(1).movementSpent == 10
    assert sheet(1).ice.present and saves() == 1 and not client.post(url).is_success
