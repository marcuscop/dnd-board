"""SRD 5.2.1 pp. 64, 95, 98–100. Cumulative fuel on individual items."""
import pytest

from dnd_board import server
from dnd_board.rules.shared.resources import ResourceId
from test_burning import sheet
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_jumping import configure
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room

A, B = "player-1", "player-2"


def grant(kind):
    assert client.post(FIRST + "/inventory?playerKey=dm", json=dict(action="grant", item=kind)).is_success
    return sheet(1).equipment[-1].id


def item(key, who=1):
    return next(i for i in sheet(who).equipment if i.id == key)


def command(key, action, owner=A, player=None, **updates):
    params = dict(playerKey=player or owner)
    if room().encounter:
        params["turnId"] = turn()
    state = item(key, int(owner[-1])).lamp
    body = dict(item=key, revision=state.revision if state else "", action=action, confirmed=True)
    return client.post(BASE + "/sheet/" + owner + "/lighting", params=params, json=body | updates)


def fill(key, oil):
    return command(key, "fill", oil=oil, quantity=1)


@pytest.mark.parametrize("kind", ["lamp", "hoodedLantern", "bullseyeLantern"])
def test_fuel(monkeypatch, kind):
    key, oil = grant(kind), grant("oil")
    assert command(key, "light").status_code == 409
    assert command(key, "fill", oil=oil, quantity=2).status_code == 409
    checkpoint(monkeypatch, room(), lambda: fill(key, oil))
    assert item(key).lamp.seconds == 21600 and not item(key).lamp.lit
    assert not any(i.id == oil for i in sheet(1).equipment)
    assert command(key, "light").status_code == 409
    box = grant("tinderbox")
    checkpoint(monkeypatch, room(), lambda: command(key, "light"))
    first = item(key).lamp
    assert first.lit and command(key, "light").status_code == 409
    assert command(key, "elapse", seconds=30).status_code == 403
    checkpoint(monkeypatch, room(), lambda: command(key, "elapse", player="dm", seconds=21599))
    assert command(key, "extinguish", revision=first.revision).status_code == 409
    checkpoint(monkeypatch, room(), lambda: command(key, "extinguish"))
    assert item(key).lamp.seconds == 1 and not item(key).lamp.lit
    assert command(key, "elapse", player="dm", seconds=1).status_code == 409
    fresh = grant("oil")
    assert fill(key, fresh).status_code == 409
    assert command(key, "light").is_success and item(key).lamp.seconds == 1 and item(box).quantity == 1
    checkpoint(monkeypatch, room(), lambda: command(key, "elapse", player="dm", seconds=1))
    assert not item(key).lamp.lit and not item(key).lamp.seconds
    assert command(key, "light").status_code == 409 and fill(key, fresh).is_success


def test_round(monkeypatch):
    key = grant("hoodedLantern")
    grant("tinderbox")
    assert fill(key, grant("oil")).is_success
    start()
    checkpoint(monkeypatch, room(), lambda: command(key, "light"))
    assert left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert command(key, "lower").status_code == 409
    assert command(key, "elapse", player="dm", seconds=60).status_code == 409
    assert advance().is_success and item(key).lamp.seconds == 21600
    assert command(key, "extinguish").status_code == 409
    checkpoint(monkeypatch, room(), advance)
    assert item(key).lamp.seconds == 21594
    checkpoint(monkeypatch, room(), lambda: command(key, "lower"))
    assert item(key).lamp.lowered and item(key).lamp.lit
    assert advance().is_success and advance().is_success and item(key).lamp.seconds == 21588
    assert command(key, "lower").status_code == 409
    checkpoint(monkeypatch, room(), lambda: command(key, "raise"))
    assert not item(key).lamp.lowered and not left(ResourceId.BONUS_ACTION)
    assert command(key, "extinguish").is_success and not left(ResourceId.ACTION)


@pytest.mark.parametrize("level", [2, 3])
def test_thief(monkeypatch, level):
    key = grant("lamp")
    assert fill(key, grant("oil")).is_success
    assert command(key, "externalLight", player="dm").is_success
    configure(level=level)
    if level == 2:
        assert command(key, "extinguish", bonus=True).status_code == 409
    else:
        checkpoint(monkeypatch, room(), lambda: command(key, "extinguish", bonus=True))
        assert not left(ResourceId.BONUS_ACTION) and left(ResourceId.ACTION)


def test_transfer(monkeypatch):
    key = grant("lamp")
    assert fill(key, grant("oil")).is_success
    assert command(key, "externalLight").status_code == 403
    checkpoint(monkeypatch, room(), lambda: command(key, "externalLight", player="dm"))
    assert command(key, "elapse", player="dm", seconds=90).is_success
    give = lambda: client.post(FIRST + "/inventory?playerKey=" + A, json=dict(action="give", item=key, target=B))
    checkpoint(monkeypatch, room(), give)
    assert item(key, 2).lamp.seconds == 21510 and item(key, 2).lamp.lit
    assert command(key, "extinguish", owner=B, player=A).status_code == 403
    checkpoint(monkeypatch, room(), lambda: command(key, "externalOut", owner=B, player="dm"))
    assert not item(key, 2).lamp.lit and item(key, 2).lamp.seconds == 21510


def test_rest(monkeypatch):
    key = grant("lamp")
    assert fill(key, grant("oil")).is_success and command(key, "externalLight", player="dm").is_success
    for kind, seconds in (("shortRest", 18000), ("longRest", 0)):
        checkpoint(monkeypatch, room(), lambda: client.post(BASE + "/sheet/rest?playerKey=dm&rest=" + kind))
        assert item(key).lamp.seconds == seconds and item(key).lamp.lit == bool(seconds)


def test_review(monkeypatch):
    key, oil = grant("lamp"), grant("oil")
    assert command(key, "lower").status_code == 409
    assert command(key, "fill", confirmed=False, oil=oil, quantity=1).status_code == 409
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = fill(key, oil).json()["proposal"]
    assert item(oil).quantity == 1 and not item(key).lamp
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [B]}).status_code == 400
    assert condition("incapacitated").is_success and client.post(url, json={}).status_code == 409
    assert condition("incapacitated", False).is_success
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert item(key).lamp.seconds == 21600


def test_interrupted_rest(monkeypatch):
    key = grant("lamp")
    assert fill(key, grant("oil")).is_success and command(key, "externalLight", player="dm").is_success
    live = room()
    live.hit_points[B] = 10
    live.resource_uses.setdefault(B, {})["heroicInspiration"] = 1
    server.save_room_to_disk(live)
    monkeypatch.setattr("random.randint", lambda *_: 2)
    path = server.save_path(live.id)
    before = path.read_bytes()

    def pause():
        response = client.post(BASE + "/sheet/rest?playerKey=dm&rest=shortRest",
                               json=[dict(sheetId=B, resourceId="hitDieD10", count=1)])
        assert response.is_success and item(key).lamp.seconds == 21600
        url = BASE + "/inspiration/" + room().pending_inspiration.id + "?dieIndex=0&playerKey="
        assert client.post(url + A).status_code == 403 and path.read_bytes() == before
        assert command(key, "extinguish").status_code == 409
        return url + B

    url = pause()
    server.rooms.clear()
    assert item(key).lamp.seconds == 21600 and client.post(url).status_code == 404
    url = pause()
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert not room().pending_rest and item(key).lamp.seconds == 18000 and sheet(2).hp.current == 12


def test_two_lamps(monkeypatch):
    first, second = grant("lamp"), grant("lamp")
    for key in (first, second):
        response = fill(key, grant("oil"))
        assert key[-6:] in response.json()["outcome"]
    assert command(second, "externalLight", player="dm").is_success
    assert command(second, "elapse", player="dm", seconds=21594).is_success
    start()
    assert advance().is_success
    checkpoint(monkeypatch, room(), advance)
    assert not item(second).lamp.lit and not item(second).lamp.seconds
    assert item(first).lamp.seconds == 21600 and not item(first).lamp.lit
