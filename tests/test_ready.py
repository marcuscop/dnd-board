"""Ready timing through the sheet, initiative and durable checkpoint paths."""
import pytest

from dnd_board import server
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, FIRST, ORDER, advance, condition, start, take, turn
from test_movement_actions import check, configure
from test_unarmed_actions import client, party, room, sheet


def post(data, key="player-1", stamp=None):
    return client.post(FIRST + "/ready", params=dict(playerKey=key, turnId=stamp or turn()), json=data)


def declare(response="move", **updates):
    return post(dict(dict(response=response, trigger="The door opens", perceivable=True), **updates))


def react(**kwargs):
    return post(dict(id=sheet(1).readied[0].id, finished=True, **kwargs))


def test_window():
    start()
    assert declare("dodge").is_success
    assert take().status_code == 409
    plan, = sheet(1).readied
    assert not sheet(1).dodging
    assert advance().is_success
    server.rooms.clear()
    assert sheet(1).readied == (plan,)
    assert post(dict(id=plan.id, finished=False)).status_code == 409
    assert not sheet(1).dodging
    assert react().is_success
    server.rooms.clear()
    assert sheet(1).dodging and not sheet(1).readied
    assert post(dict(id=plan.id, finished=True)).status_code == 409
    assert advance().is_success and not sheet(1).dodging


def test_declaration():
    assert post({}, stamp="outside").status_code == 422
    data = dict(trigger="A bell rings", perceivable=True, response="move")
    assert post(data, stamp="outside").status_code == 409
    start()
    assert post(data, key="player-2").status_code == 403
    assert post(data, stamp="old").status_code == 409
    assert declare(trigger="  ").status_code == declare("spell").status_code == 422
    assert declare(perceivable=False).status_code == 409
    assert condition("incapacitated").is_success and declare().status_code == 400
    assert condition("incapacitated", False).is_success
    assert post(data, key="dm").is_success
    assert advance().is_success and declare().status_code == 409
    assert advance().is_success and not sheet(1).readied
    assert declare().is_success and react().is_success


def test_competing_reactions():
    start()
    assert declare("dodge").is_success
    assert client.post(FIRST + "/resources/actionSurge/rolls/actionSurge?playerKey=player-1&turnId=" + turn()).is_success
    assert declare("move").is_success
    dodge, move = sheet(1).readied
    assert post(dict(id=move.id, finished=True)).is_success
    assert sheet(1).readied == (dodge,)
    assert react().status_code == 409 and not sheet(1).dodging


def test_movement():
    configure()
    assert declare().is_success and advance().is_success
    assert condition("grappled").is_success
    assert react().status_code == 409
    assert condition("grappled", False).is_success
    assert condition("slowed").is_success and react().status_code == 400
    assert condition("slowed", False).is_success
    assert react(mode="climb").status_code == 400
    assert "50 ft" in react(mode="fly").json()["outcome"]
    assert check().json()["provokes"] and not sheet(1).dashes


@pytest.mark.parametrize("response", ["dash", "disengage"])
def test_response_turn(response):
    configure()
    assert declare(response).is_success and advance().is_success
    assert not sheet(1).dashes and not sheet(1).disengaged
    assert react().is_success
    server.rooms.clear()
    assert check().json()["provokes"] == (response == "dash")
    assert [r.feet for r in sheet(1).dashes] == ([30] if response == "dash" else [])
    assert advance().is_success
    assert not sheet(1).disengaged and not sheet(1).dashes


@pytest.mark.parametrize("path", ["declare", "move", "dodge", "dash", "disengage", "expire", "remove", "end"])
def test_checkpoint(monkeypatch, path):
    start()
    if path != "declare":
        assert declare(path if path in ("dodge", "dash", "disengage") else "move").is_success
        assert advance().is_success
    attempt = {
        "declare": declare, "expire": advance,
        "remove": lambda: client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[1:]),
        "end": lambda: client.delete(ENCOUNTER + "?playerKey=dm"),
    }.get(path, react)
    checkpoint(monkeypatch, room(), attempt)
    assert len(sheet(1).readied) == int(path == "declare")


def test_private_trigger():
    start()
    assert declare().is_success
    plan, = sheet(1).readied
    for key in ("player-1", "dm", "player-2"):
        for path in (FIRST, FIRST.removesuffix("/player-1")):
            response = client.get(path, params=dict(playerKey=key))
            assert response.is_success
            assert (plan.trigger in response.text) == (key != "player-2")
            assert (plan.id in response.text) == (key != "player-2")
    assert post(dict(id=plan.id, finished=True), key="player-2").status_code == 403


def test_round_boundary():
    order = [dict(participantId="player-3", initiative=21), *ORDER]
    assert client.post(ENCOUNTER + "?playerKey=dm", json=order).is_success
    assert advance().is_success
    assert declare("disengage").is_success
    stamp = turn()
    plan, = sheet(1).readied
    assert advance().is_success and advance().is_success
    server.rooms.clear()
    assert room().encounter.round == 2 and sheet(1).readied == (plan,)
    assert post(dict(id=plan.id, finished=True), stamp=stamp).status_code == 409
    assert react().is_success and not check().json()["provokes"]
    assert advance().is_success and check().json()["provokes"]
