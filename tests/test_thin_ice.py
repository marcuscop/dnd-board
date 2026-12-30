"""Thin Ice shared loads and Frigid Water handoff. SRD 5.2.1 pp. 195–196."""
import json
from dataclasses import replace

from dnd_board import server
from dnd_board.character_sheet import TokenKind
from test_burning import fire, sheet
from test_cast_payment import checkpoint
from test_elapsed import seconds
from test_exposure import cold, record
from test_ice import report
from test_navigation import survival
from test_unarmed_actions import BASE, client, party, room

A, B = "player-1", "player-2"


def send(action="create", name="West", who="dm", **fields):
    data = dict(action=action, name=name, revision=room().thin_ice.revision)
    return client.post(BASE + "/thin-ice", params={"playerKey": who}, json=data | fields)


def load(weights, other=0, name="West", **fields):
    return send("load", name, occupants=[dict(id=k, pounds=v) for k, v in weights], other=other, **fields)


def square(name="West"):
    return room().thin_ice.squares[name]


def test_tolerance(monkeypatch):
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    del data["runtime"]["thin_ice"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert not room().thin_ice.squares
    draws = []
    def roll(lo, hi):
        assert (lo, hi) == (1, 10)
        draws.append(1)
        return [1, 5, 10][(len(draws) - 1) % 3]
    monkeypatch.setattr("random.randint", roll)
    checkpoint(monkeypatch, room(), send)
    assert len(draws) == 6 and square().tolerance == 160 and square().dice == (1, 5, 10)
    assert not send(name=" west ").is_success and not send(name="East", revision="initial").is_success
    assert load([(A, 130.1)], 29.9).is_success and not square().broken
    assert load([(A, 120)]).is_success and len(draws) == 6
    checkpoint(monkeypatch, room(), lambda: send(name="East"))
    assert len(draws) == 12 and not load([(A, 20)], name="East").is_success
    assert load([], 161, name="East").is_success and square("East").broken
    assert not square().broken and not room().exposures
    assert not load([], name="East").is_success and not send("retire").is_success
    checkpoint(monkeypatch, room(), lambda: send("retire", "East"))
    assert load([]).is_success and send("retire").is_success and not room().thin_ice.squares


def test_break(monkeypatch):
    monkeypatch.setattr("random.randint", lambda *_: 10)
    assert send().is_success and square().tolerance == 300
    assert fire().is_success and report().is_success
    assert record(12).is_success
    old = sheet(1).exposure.revision
    weights = [(A, 200), (B, 0)]
    assert load(weights, 100).is_success and not square().broken
    assert not sheet(2).exposure and sheet(1).ice.present
    checkpoint(monkeypatch, room(), lambda: load(weights, 100.01))
    assert square().broken and not sheet(1).ice.present and not sheet(1).burning
    assert sheet(1).exposure.deep == 12 and not sheet(3).exposure
    for i in (1, 2):
        s = sheet(i)
        assert s.exposure.immersed and s.exposure.frigid == 0
        assert s.hp.current == 30 and not s.underwater and not s.exhaustionLevel and not s.breathing
    assert not seconds() and not cold(revision=old).is_success
    assert not load(weights).is_success
    assert send("retire").is_success and sheet(2).exposure.immersed
    checkpoint(monkeypatch, room(), lambda: cold(0))
    assert not sheet(1).exposure.immersed and sheet(1).exposure.deep == 12
    assert sheet(2).exposure.immersed and not cold(0).is_success


def test_continuity(monkeypatch):
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert send().is_success and square().tolerance == 30
    assert cold(9).is_success
    assert load([(A, 31)]).is_success and sheet(1).exposure.frigid == 9
    assert cold().is_success and not sheet(1).exhaustionLevel
    checkpoint(monkeypatch, room(), cold)
    assert sheet(1).exposure.frigid == 11 and sheet(1).exhaustionLevel == 1


def test_privacy():
    assert send(who=A).status_code == 403
    assert send().is_success
    assert load([(B, 301)]).is_success
    for who in ("dm", A, B):
        body = client.get(BASE + "/sheet?playerKey=" + who).json()
        history = client.get(BASE + "/events?playerKey=" + who).json()
        assert ("thinIce" in body) == (who == "dm")
        assert ("West" in str(history)) == (who == "dm")
        assert "fell through Thin Ice" in str(history)
    room().tokens["secret"] = replace(room().tokens[A], id="secret", kind=TokenKind.ASSET, owner="dm")
    assert send(name="East").is_success
    assert not load([("secret", 301)], name="East").is_success


def test_denials():
    assert not send(name=" ").is_success and not send(dice=[10]*3).is_success
    assert send().is_success
    stamp = room().thin_ice.revision
    for value in [-1, True, "2", None]:
        assert not load([(A, value)]).is_success and not load([], value).is_success
    assert not load([(A, 1), (A, 1)]).is_success
    assert not load([("unknown", 100)]).is_success and room().thin_ice.revision == stamp
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    assert survival().json()["proposal"] and load([(A, 500)]).status_code == 409
    assert not square().broken and not room().exposures


def test_pending(monkeypatch):
    room().party.members[0].sheet.askBeforeSave = True
    assert send().is_success and cold(11).json()["saveChoice"]
    assert load([(B, 301)]).status_code == 409
    assert not square().broken and not sheet(2).exposure
    url = BASE + "/save-choices/" + room().pending_save.id + "?fail=true&playerKey=" + A
    assert client.post(url).is_success
    checkpoint(monkeypatch, room(), lambda: load([(A, square().tolerance), (B, 0.001)]))
    assert square().broken and sheet(1).exposure.frigid == 11 and sheet(2).exposure.immersed
