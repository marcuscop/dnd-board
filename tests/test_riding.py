"""SRD 5.2.1 pp. 15–16. Independent riders use their own movement and saves."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C, CreatureSize
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.feats import general_feat_feature
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, FIRST, ORDER, advance, condition, start, take, turn
from test_movement_actions import check, move
from test_prone_movement import travel
from test_ready import declare, react
from test_unarmed_actions import BASE, client, party, room, sheet

A, B = "player-1", "player-2"


def ride(action="mount", mount=B, actor=A, key=None, **options):
    body = dict(action=action, mount=mount, confirmed=True,
                spent=participant_state(room().encounter, actor).movementSpent if room().encounter else 0)
    return client.post(BASE + "/sheet/" + actor + "/ride",
                       params=dict(playerKey=key or actor, turnId=turn() if room().encounter else "outside"),
                       json=body | options)


def mounted():
    return room().encounter and any(s.mountId for s in room().encounter.participantStates)


def test_eligibility():
    assert ride().status_code == 409
    room().party.members[0].sheet.creatureSize = CreatureSize.MEDIUM
    room().party.members[1].sheet.creatureSize = CreatureSize.LARGE
    server.save_room_to_disk(room())
    start()
    assert ride(mount=A).status_code == ride(mount="player-3").status_code == 409
    assert ride(confirmed=False).status_code == ride(spent=5).status_code == 409
    assert ride(key=B).status_code == 403
    assert ride(actor=B, mount=A).status_code == 409
    assert not mounted() and ride().is_success
    assert ride().status_code == 409
    assert advance().is_success and ride(actor=B, mount=A).status_code == 409


@pytest.mark.parametrize("size", [CreatureSize.MEDIUM, CreatureSize.SMALL])
def test_size(size):
    room().party.members[0].sheet.creatureSize = CreatureSize.MEDIUM
    room().party.members[1].sheet.creatureSize = size
    server.save_room_to_disk(room())
    start()
    assert ride().status_code == 409 and not mounted()


def test_cost(monkeypatch):
    room().party.members[0].sheet.speed = 25
    server.save_room_to_disk(room())
    start()
    assert travel("move", 2).is_success
    checkpoint(monkeypatch, room(), ride)
    assert mounted() and sheet(1).movementSpent == 14
    assert ride("dismount").status_code == 409
    assert move().is_success
    checkpoint(monkeypatch, room(), lambda: ride("dismount"))
    assert not mounted() and sheet(1).movementSpent == 26
    assert ride().is_success and ride("dismount").is_success
    assert sheet(1).movementSpent == 50 and ride().status_code == 409


def test_independent():
    start()
    original = room().encounter.participants
    assert ride().is_success and take().is_success
    assert travel("move", 1).status_code == 409
    assert not check(departure="displaced").json()["provokes"]
    assert advance().is_success
    assert room().encounter.currentParticipantId == B and room().encounter.participants == original
    assert client.post(BASE + "/sheet/" + B + "/dodge", params=dict(playerKey=B, turnId=turn())).is_success
    assert client.post(BASE + "/sheet/" + B + "/travel",
                       params=dict(playerKey=B, turnId=turn(), step="move", feet=20, spent=0)).is_success
    assert sheet(2).movementSpent == 20 and not sheet(1).movementSpent
    assert ride("dismount").status_code == 409
    assert advance().is_success and mounted() and ride("dismount").is_success


def test_denials():
    start()
    assert travel("drop").is_success and ride().status_code == 409
    assert travel("stand").is_success and ride().is_success
    assert declare().is_success and advance().is_success
    assert react().status_code == 409
    assert ride(actor=B, mount=A).status_code == 409
    assert advance().is_success
    assert condition("grappled").is_success and ride("dismount").status_code == 409
    assert ride("clear").status_code == 403


@pytest.mark.parametrize("path", ["remove", "rider", "end", "clear", "reorder"])
def test_cleanup(monkeypatch, path):
    start()
    assert ride().is_success
    attempt = {
        "remove": lambda: client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[:1]),
        "rider": lambda: client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[1:]),
        "end": lambda: client.delete(ENCOUNTER + "?playerKey=dm"),
        "clear": lambda: ride("clear", key="dm"),
        "reorder": lambda: client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[::-1]),
    }[path]
    checkpoint(monkeypatch, room(), attempt)
    assert bool(mounted()) == (path == "reorder")


@pytest.mark.parametrize("trigger", ["forced", "mountProne", "riderProne"])
@pytest.mark.parametrize("face", [9, 10])
def test_save(monkeypatch, trigger, face):
    start()
    assert ride().is_success and advance().is_success
    if trigger != "forced":
        assert ride(trigger).status_code == 409
        assert condition("prone", actor=2 if trigger == "mountProne" else 1).is_success
    monkeypatch.setattr("random.randint", lambda *_: face)
    checkpoint(monkeypatch, room(), lambda: ride(trigger))
    assert mounted() == (face == 10)
    assert (C.PRONE in sheet(1).conditions) == (face == 9 or trigger == "riderProne")
    assert (C.PRONE in sheet(2).conditions) == (trigger == "mountProne")
    assert not room().pending_rolls
    if face == 9:
        assert "unoccupied space within 5 ft" in room().events[-1].summary


@pytest.mark.parametrize("path", ["voluntary", "automatic", "lucky", "inspiration", "immune"])
def test_interrupt(monkeypatch, path):
    config = room().party.members[0].sheet
    config.askBeforeSave = path in ("voluntary", "automatic")
    if path == "lucky":
        config.feats = [general_feat_feature("lucky")]
    if path == "inspiration":
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    if path == "immune":
        config.conditionImmunities = [C.PRONE]
    server.save_room_to_disk(room())
    start()
    assert ride().is_success
    if path == "automatic":
        assert condition("stunned").is_success
    monkeypatch.setattr("random.randint", lambda *_: 20 if path == "automatic" else 2)
    attempt = lambda: ride("forced")
    if path in ("voluntary", "inspiration", "lucky"):
        result = attempt().json()
        assert mounted() and advance().status_code == 409
        if path == "voluntary":
            url = BASE + "/save-choices/" + result["saveChoice"]["id"] + "?playerKey=player-1&fail=true"
        elif path == "inspiration":
            url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
        else:
            url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?playerKey=player-1&use=true"
        monkeypatch.setattr("random.randint", lambda *_: 18)
        attempt = lambda: client.post(url)
    checkpoint(monkeypatch, room(), attempt)
    assert mounted() == (path in ("inspiration", "lucky"))
    assert (C.PRONE in sheet(1).conditions) == (path in ("voluntary", "automatic"))
    assert sheet(1).movementSpent == 15


def test_review(monkeypatch):
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = ride().json()["proposal"]
    assert "spend 15 ft" in proposal["label"] and not mounted() and not sheet(1).movementSpent
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [A]}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert mounted() and sheet(1).movementSpent == 15
    proposal = ride("dismount").json()["proposal"]
    assert condition("prone").is_success
    assert client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).status_code == 409
    assert mounted()


@pytest.mark.parametrize("rider,mount", [(CreatureSize.GARGANTUAN, None), (None, CreatureSize.TINY)])
def test_impossible_unknown_size(rider, mount):
    room().party.members[0].sheet.creatureSize = rider
    room().party.members[1].sheet.creatureSize = mount
    server.save_room_to_disk(room())
    start()
    assert ride().status_code == 409 and not mounted()
