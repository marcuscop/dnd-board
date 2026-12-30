"""Extended travel, SRD pp. 192, 196."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C
from dnd_board.rules.feats import general_feat_feature
from test_breathing import level
from test_cast_payment import checkpoint
from test_elapsed import add, seconds
from test_journey import begin, change, state
from test_navigation import survival
from test_rest_timing import A, B, report
from test_unarmed_actions import BASE, client, party, room, sheet


def finish(hours=1):
    return change(unit="hour", count=hours)


def resolve(key=A, who="dm", revision=None):
    return client.post(BASE + f"/journey/{key}/save", params={
        "playerKey": who, "revision": revision or room().rest_progress.revision,
    })


def full_day(**options):
    assert begin(**options).is_success
    assert change(unit="day", count=1).is_success
    assert not state()["marchSaves"]


def test_hours(monkeypatch):
    full_day(participants=[A, B])
    assert begin(participants=[B]).is_success
    assert change(unit="minute", count=59).is_success
    assert not state()["marchSaves"]
    assert begin(participants=[B, A]).is_success
    assert not finish().is_success
    assert state()["rates"][0]["limit"] == 1
    checkpoint(monkeypatch, room(), lambda: change(unit="minute", count=1))
    assert state()["travelMinutes"] == {A:481, B:540}
    assert state()["marchSaves"] == [B] and state()["marchDC"] == 11
    monkeypatch.setattr("random.randint", lambda *_: 8)
    assert resolve(B, B).json()["roll"]["testSucceeded"]
    assert begin(participants=[B]).is_success and finish().is_success
    assert state()["marchDC"] == 12
    assert not resolve(B).json()["roll"]["testSucceeded"]
    assert sheet(2).exhaustionLevel == 1
    assert begin(participants=[B]).is_success and finish().is_success
    roll = resolve(B).json()["roll"]
    assert roll["testDifficultyClass"] == 13 and roll["total"] == 9
    assert sheet(2).exhaustionLevel == 2


def test_day(monkeypatch):
    assert not change(newDay=True).is_success
    full_day(mounted=False)
    assert report("short").is_success and report().is_success
    assert add(12).is_success
    assert begin(mounted=True).is_success
    assert not change(newDay=True).is_success
    assert finish().is_success
    assert resolve().is_success
    assert state()["travelMinutes"] == {A:540}
    before = seconds(), sheet(1).exhaustionLevel
    assert not change(who=A, newDay=True).is_success
    assert not change(newDay=False).is_success
    checkpoint(monkeypatch, room(), lambda: change(newDay=True))
    assert not state()["travelMinutes"] and not state()["mountMinutes"]
    assert (seconds(), sheet(1).exhaustionLevel) == before


def test_altitude(monkeypatch):
    for invalid in (dict(altitude=-1), dict(altitude=True), dict(altitude=9999, acclimated=[A]),
                    dict(altitude=10000, acclimated=[B]), dict(altitude=20001, acclimated=[A])):
        assert not begin(**invalid).is_success
    assert begin(altitude=20000, acclimated=[A]).is_success and finish().is_success
    assert begin(altitude=20001, natives=[A], acclimated=[A]).is_success and finish().is_success
    assert begin(altitude=9999).is_success and finish().is_success
    assert state()["travelMinutes"] == {A:180}
    assert change(newDay=True).is_success
    group = dict(altitude=10000, participants=[A,B], acclimated=[B])
    assert begin(**group).is_success
    server.rooms.clear()
    assert not finish(5).is_success
    assert "16 mi" in finish(4).json()["summary"]
    assert seconds() == 7 * 3600
    assert state()["travelMinutes"] == {A:480, B:240}
    for dc in (11,12):
        assert begin(**group).is_success
        assert not change(unit="minute", count=31).is_success
        assert change(unit="minute", count=30).is_success
        assert state()["marchSaves"] == [A] and state()["marchDC"] == dc
        assert resolve().is_success
    assert state()["travelMinutes"] == {A:600, B:300}
    assert seconds() == 8 * 3600


def test_queue(monkeypatch):
    full_day(participants=[A,B])
    assert begin(participants=[A,B]).is_success and finish().is_success
    revision = state()["revision"]
    server.rooms.clear()
    assert survival().status_code == 409
    assert not report().is_success and not change(newDay=True).is_success
    assert not add(5).is_success and not begin().is_success
    assert resolve(B).status_code == 409 and resolve(A, B).status_code == 403
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: resolve(A, A, revision))
    assert resolve(A, A, revision).status_code == 409
    assert resolve(B, B, revision).status_code == 409
    server.rooms.clear()
    assert state()["marchSaves"] == [B] and sheet(1).exhaustionLevel == 1
    checkpoint(monkeypatch, room(), lambda: resolve(B))
    assert not state()["marchSaves"] and sheet(2).exhaustionLevel == 1
    assert seconds() == 9 * 3600 and survival().is_success


@pytest.mark.parametrize("path", ["voluntary", "lucky", "inspiration"])
def test_interrupt(monkeypatch, path):
    config = room().party.members[0].sheet
    config.askBeforeSave = path == "voluntary"
    if path == "lucky":
        config.feats = [general_feat_feature("lucky")]
    if path == "inspiration":
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    full_day()
    assert begin().is_success and finish().is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    result = resolve().json()
    assert not sheet(1).exhaustionLevel and not resolve().is_success
    if path == "voluntary":
        server.rooms.clear()
        result = resolve().json()
        url = BASE + "/save-choices/" + result["saveChoice"]["id"] + "?playerKey=player-1&fail=true"
    elif path == "inspiration":
        url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
    else:
        url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?playerKey=player-1&use=true"
    monkeypatch.setattr("random.randint", lambda *_: 18)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet(1).exhaustionLevel == int(path == "voluntary")
    assert not state()["marchSaves"] and not client.post(url).is_success


@pytest.mark.parametrize("immune", [True, False])
def test_lethal(monkeypatch, immune):
    if immune:
        room().party.members[0].sheet.conditionImmunities = [C.EXHAUSTION]
        server.save_room_to_disk(room())
    assert level(5).is_success
    full_day(pace="Slow", halfSpeed=True)
    assert begin(pace="Slow", halfSpeed=True).is_success and finish().is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), resolve)
    assert sheet(1).exhaustionLevel == (5 if immune else 6)
    assert (C.DEAD in sheet(1).conditions) != immune
    assert begin().is_success == immune


def test_old_stage_and_fraction():
    import json

    assert begin().is_success
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    progress = data["runtime"]["rest_progress"]
    del progress["travelMinutes"], progress["marchSaves"]
    for key in ("altitude", "acclimated", "natives"):
        del progress["stage"][key]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert state()["stage"]["altitude"] == 0 and not state()["travelMinutes"]
    assert finish(8).is_success
    assert begin().is_success and change(unit="minute", count=1).is_success
    assert begin(altitude=10000).is_success
    assert change(unit="minute", count=29).is_success
    assert state()["travelMinutes"] == {A: 539} and not state()["marchSaves"]
    assert begin(altitude=10000).is_success
    assert change(unit="minute", count=1).is_success
    assert state()["travelMinutes"] == {A: 541} and state()["marchDC"] == 11
    assert resolve().is_success and begin().is_success
    assert state()["rates"][0]["limit"] == 59


def test_scene_guard():
    import asyncio
    from test_server import FakeSocket

    game = room()
    game.tokens[A].inScene = True
    npc = server.add_npc(game, server.get_room_board(game), "Scout")
    full_day()
    assert begin().is_success and finish().is_success
    dm = server.Player("socket", "DM", "dm", FakeSocket(), game.id)
    asyncio.run(server.handle_message(dm, {"type": "clear_scene"}))
    asyncio.run(server.handle_message(dm, {"type": "delete_token", "tokenId": npc.id}))
    assert game.tokens[A].inScene and npc.id in game.tokens
    assert dm.websocket.messages[-1]["type"] == "token_delete_failed"
    assert resolve().is_success
    asyncio.run(server.handle_message(dm, {"type": "clear_scene"}))
    assert not game.tokens[A].inScene
