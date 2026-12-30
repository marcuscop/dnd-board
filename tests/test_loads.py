"""Carrying capacity. SRD 5.2.1 pp. 5, 12, 86, 96, 178, 180, 182, 188."""
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import AbilityScores, CreatureSize, MovementRate, SpeedMode
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_movement_actions import configure, move
from test_prone_movement import travel
from test_unarmed_actions import BASE, client, party, room, sheet


def load(mode="drag", pounds=241, size="medium", who="player-1", **updates):
    current = room().loads.get("player-1")
    data = dict(revision=current.revision if current else "initial")
    if mode:
        data.update(mode=mode, size=size, pounds=pounds)
    params = dict(playerKey=who)
    if room().encounter:
        params["turnId"] = turn()
    return client.post(FIRST+"/load", params=params, json=data | updates)


def view():
    return client.get(FIRST+"?playerKey=dm").json()["sheet"]


@pytest.mark.parametrize("size,carry,maximum", [
    ("tiny",22,45), ("small",45,90), ("medium",45,90),
    ("large",90,180), ("huge",180,360), ("gargantuan",360,720),
])
def test_limits(size, carry, maximum):
    room().party.members[0].abilityScores = AbilityScores(3,10,10,10,10,10)
    server.save_room_to_disk(room())
    assert view()["loadOptions"][size] == dict(effective=size, carry=carry, maximum=maximum, hoist=maximum*4)
    assert load("carry", carry, size).is_success and sheet(1).speed == 30
    assert load("carry", carry+0.1, size).status_code == 400
    assert load("lift", maximum, size).is_success and sheet(1).speed == 5
    assert load("lift", maximum+0.1, size).status_code == 400


@pytest.mark.parametrize("mode", ["drag","lift","push"])
def test_threshold(monkeypatch, mode):
    assert load(mode, 240).is_success and sheet(1).speed == 30
    checkpoint(monkeypatch, room(), lambda: load(mode, 240.5))
    assert sheet(1).speed == 5 and view()["load"]["mode"] == mode
    assert load(mode, 481).status_code == 400
    checkpoint(monkeypatch, room(), lambda: load(None))
    assert sheet(1).speed == 30 and not sheet(1).load.mode
    assert load(revision="initial").status_code == 409


def test_build():
    config = room().party.members[0].sheet
    config.race = "Goliath"
    config.creatureSize = CreatureSize.MEDIUM
    server.save_room_to_disk(room())
    assert view()["loadOptions"] == {"medium":dict(effective="large",carry=480,maximum=960,hoist=3840)}
    assert load(size="large").status_code == 400
    assert load(pounds=480).is_success and sheet(1).speed == 30
    assert load(pounds=481).is_success and sheet(1).speed == 5
    assert sheet(1).creatureSize == CreatureSize.MEDIUM


def test_denials():
    assert load(who="player-2").status_code == 403
    for bad in [dict(size=""),dict(size="big"),dict(pounds=-1),dict(pounds=0),dict(pounds=True),
                dict(mode="hoist"),dict(mode="grapple"),dict(speed=5)]:
        assert not load(**bad).is_success
    assert not load(None).is_success
    assert load(who="dm").is_success and not load().is_success
    start()
    assert client.post(FIRST+"/load?playerKey=dm", json={"revision":sheet(1).load.revision}).status_code == 409
    assert load(None, who="dm").is_success


def test_movement(monkeypatch):
    configure()
    assert load().is_success
    assert [r.feet for r in sheet(1).specialSpeeds] == [5,5]
    assert not travel("move", 6).is_success
    checkpoint(monkeypatch, room(), lambda: travel("move", 5))
    assert not travel("move", 1, mode="fly").is_success
    assert move(mode="fly").json()["extraMovement"] == 5
    assert travel("swim", 5, mode="swim").is_success
    assert load(None).is_success
    assert sheet(1).movementSpent == 10 and sheet(1).dashes[0].feet == 5
    assert travel("move", 25).is_success and not travel("move", 1).is_success


def test_costs():
    start()
    assert move().is_success and load().is_success
    assert travel("move", 5).json()["movementSpent"] == 5
    assert travel("move", 10, drag=True, difficult=True).json()["movementSpent"] == 35
    assert not travel("move", 1).is_success
    assert advance().is_success and sheet(1).speed == 5 and not sheet(1).dashes


def test_low_speed():
    room().party.members[0].sheet.specialSpeeds = [MovementRate(SpeedMode.SWIM, 3)]
    server.save_room_to_disk(room())
    start()
    assert load().is_success and sheet(1).specialSpeeds[0].feet == 3
    assert condition("restrained").is_success and sheet(1).speed == 0
    assert not travel("move",1).is_success
    assert load(None).is_success and sheet(1).speed == 0


def test_review(monkeypatch):
    assert client.post(BASE+"/action-policy?playerKey=dm&policy=approval").is_success
    proposal = load().json()["proposal"]
    assert "Speed capped at 5 ft" in proposal["label"] and sheet(1).speed == 30
    url = BASE+"/proposals/"+proposal["id"]+"/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert sheet(1).speed == 5 and not client.post(url, json={}).is_success
    assert sum("Speed capped" in e.summary for e in room().events) == 1
    proposal = load(None).json()["proposal"]
    assert load("carry", 1, who="dm").is_success
    assert client.post(BASE+"/proposals/"+proposal["id"]+"/approve?playerKey=dm", json={}).status_code == 409
    assert sheet(1).load.pounds == 1


def test_legacy(monkeypatch):
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    del data["runtime"]["loads"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert not sheet(1).load and sheet(1).speed == 30
    checkpoint(monkeypatch, room(), load)
    assert sheet(1).speed == 5


def test_strength_change():
    assert load("carry",240).is_success
    room().party.members[0].abilityScores = AbilityScores(15,10,10,10,10,10)
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert sheet(1).speed == 0
    assert load("drag",240).is_success and sheet(1).speed == 5
    assert load(None).is_success and sheet(1).speed == 30


def test_mount():
    from test_controlled_mounts import B, SECOND, control, direct, walk
    start()
    assert control().is_success
    data = dict(revision="initial", mode="push", size="large", pounds=481)
    path = SECOND + "/load"
    assert client.post(path, params=dict(playerKey="player-1", turnId=turn()), json=data).status_code == 403
    assert client.post(path, params=dict(playerKey=B, turnId=turn()), json=data).is_success
    assert sheet(1).speed == 30 and sheet(2).speed == 5
    assert not walk(6).is_success
    assert direct("dash").json()["extraMovement"] == 5 and walk(10).is_success


def test_ready():
    from test_ready import declare, react
    configure()
    assert declare().is_success and advance().is_success
    assert load(who="dm").is_success and react(mode="fly").is_success
    assert "Move up to 5 ft" in room().events[-1].summary
