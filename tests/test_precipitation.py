"""Heavy Precipitation, SRD pp. 11, 184, 186, 195."""
from dataclasses import replace
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import TokenKind
from test_burning import fire, sheet
from test_cast_payment import checkpoint
from test_dodge import FIRST, start
from test_ground_oil import change, patch
from test_journey import begin
from test_lighting import A, B, command, fill, grant, item
from test_navigation import survival
from test_tinderbox import ground, use
from test_torch import attack, torch
from test_unarmed_actions import BASE, client, party, room
from test_utilize import check, kit


def weather(mode="rain", actor=A, **updates):
    state = room().weather.get(actor)
    params = dict(playerKey="dm", revision=state.revision if state else "initial", precipitation=mode)
    return client.post(BASE + "/sheet/" + actor + "/weather", params=params | updates)


def notice(**changes):
    return survival(skill="perception", **changes)


@pytest.mark.parametrize("mode", ["snow", "rain"])
def test_area(monkeypatch, mode):
    checkpoint(monkeypatch, room(), lambda: weather(mode))
    assert sheet(1).passiveChecks["perception"] == 5 and sheet(2).passiveChecks["perception"] == 10
    for sight in [True, False]:
        roll = notice(lightlyObscured=sight).json()["roll"]
        assert roll["disadvantageSources"] == ["precipitation"] and len(roll["dice"]) == 2
    assert len(survival().json()["roll"]["dice"]) == len(notice(ability="strength").json()["roll"]["dice"]) == 1
    checkpoint(monkeypatch, room(), lambda: weather("clear"))
    assert sheet(1).passiveChecks["perception"] == 10 and len(notice().json()["roll"]["dice"]) == 1


def test_sight():
    assert weather("snow", B).is_success
    assert sheet(1).obscuredPassive == 5 and sheet(1).passiveChecks["perception"] == 10
    assert not survival(lightlyObscured=True).is_success
    assert not notice(ability="strength", lightlyObscured=True).is_success
    assert client.post(BASE+"/action-policy?playerKey=dm&policy=approval").is_success
    proposal = notice(lightlyObscured=True).json()["proposal"]
    assert "Lightly Obscured" in proposal["label"] and weather().status_code == 409
    url = BASE+"/proposals/"+proposal["id"]+"/approve?playerKey=dm"
    assert client.post(url, json={}).is_success
    assert "Lightly Obscured" in room().roll_history[-1].roll.label
    assert len(room().roll_history[-1].roll.dice) == 2
    assert len(notice(playerKey="dm").json()["roll"]["dice"]) == 1


@pytest.mark.parametrize("pace", ["Slow", "Fast"])
def test_pace(pace):
    assert begin(pace=pace).is_success and weather().is_success
    slow = pace == "Slow"
    assert sheet(1).passiveChecks["perception"] == (10 if slow else 5)
    assert sheet(1).obscuredPassive == (10 if slow else 5)
    roll = notice().json()["roll"]
    assert roll["d20Disadvantage"] and len(roll["dice"]) == (1 if slow else 2)
    assert "precipitation" in roll["disadvantageSources"]


@pytest.mark.parametrize("kind", ["candles", "torches", "lamp", "hoodedLantern", "bullseyeLantern"])
def test_flames(monkeypatch, kind):
    device = grant(kind)
    if kind not in ("candles", "torches"):
        assert fill(device, grant("oil")).is_success
    grant("tinderbox")
    assert command(device, "light").is_success
    assert command(device, "elapse", player="dm", seconds=7).is_success
    before = item(device).lamp
    assert fire().is_success and weather("snow").is_success
    assert sheet(1).burning and item(device).lamp == before
    checkpoint(monkeypatch, room(), weather)
    protected = kind in ("hoodedLantern", "bullseyeLantern")
    assert item(device).lamp.lit == protected and item(device).lamp.seconds == before.seconds
    assert not sheet(1).burning and not fire().is_success
    if not protected:
        assert not command(device, "light").is_success
        assert not command(device, "externalLight", player="dm").is_success
        assert weather("clear").is_success and not item(device).lamp.lit
        assert command(device, "light").is_success and item(device).lamp.seconds == before.seconds


def test_transfer(monkeypatch):
    key = grant("torches")
    assert command(key, "externalLight", player="dm").is_success and weather("rain", B).is_success
    checkpoint(monkeypatch, room(), lambda: client.post(FIRST + "/inventory?playerKey=" + A,
                                                        json=dict(action="give", item=key, target=B)))
    assert not item(key, 2).lamp.lit and item(key, 2).lamp.seconds == 3600
    held = torch()
    start()
    assert weather().is_success and not item(held).lamp.lit and not attack(held).is_success


def test_oil(monkeypatch, kit):
    ground()
    box = grant("tinderbox")
    assert change("light").is_success and weather().is_success and patch().lit
    checkpoint(monkeypatch, room(), lambda: change("rain"))
    assert patch().heavyRain and not patch().lit
    assert not change("light").is_success and not use(box).is_success and not check(kit, 1).is_success
    assert change("enter").is_success and sheet(2).hp.current == 30
    checkpoint(monkeypatch, room(), lambda: change("clear"))
    assert not patch().lit and use(box).is_success and patch().lit


def test_permissions():
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    del data["runtime"]["weather"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert not sheet(1).weather and weather(playerKey=A).status_code == 403
    assert not weather("fog").is_success and weather().is_success
    assert not weather().is_success and weather("clear", revision="initial").status_code == 409
    room().tokens["hidden"] = replace(room().tokens[A], id="hidden", kind=TokenKind.ASSET, owner="dm")
    assert weather(actor="hidden").status_code == 400 and weather(actor="hidden", playerKey=B).status_code == 404


def test_retry(monkeypatch):
    from test_held_gear import MAIN, ROD, setup
    setup((ROD, MAIN, A))
    assert sheet(1).passiveChecks["perception"] == 15 and sheet(1).obscuredPassive == 10
    checkpoint(monkeypatch, room(), lambda: notice(lightlyObscured=True))
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    assert weather().is_success and sheet(1).passiveChecks["perception"] == 10
    result = notice().json()["inspiration"]
    assert weather("clear").status_code == 409
    path = BASE + "/inspiration/" + result["id"] + "?playerKey=player-1&dieIndex=0"
    checkpoint(monkeypatch, room(), lambda: client.post(path))
    assert not client.post(path).is_success and sheet(1).passiveChecks["perception"] == 10


def test_no_equipment_sheet(monkeypatch):
    room().party.members[0].sheet = None
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert weather("snow").is_success and fire().is_success
    checkpoint(monkeypatch, room(), weather)
    assert not sheet(1).burning and sheet(1).weather.precipitation.value == "Heavy rain"
    assert room().party.members[0].sheet is None


def test_tool_sight(monkeypatch):
    from test_navigation import NAV, TASKS, task
    tools = grant(NAV)
    assert client.post(BASE+"/action-policy?playerKey=dm&policy=approval").is_success
    proposal = task(tools, TASKS[2], skill="perception", lightlyObscured=True).json()["proposal"]
    assert "Lightly Obscured" in proposal["label"]
    url = BASE+"/proposals/"+proposal["id"]+"/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert any("Lightly Obscured" in event.summary for event in room().events)
