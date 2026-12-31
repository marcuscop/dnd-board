"""Flurry of Blows, SRD 5.2.1 pp. 14, 50–51, 177, 190."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType
from dnd_board.rules.shared.resources import ResourceId as R
from test_bonus_strike import damage
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_martial_dc import monk
from test_martial_rolls import equip, Id
from test_prone_movement import travel
from test_ready_attack import left
from test_unarmed_actions import BASE, answer, client, party, room, sheet


def setup(monkeypatch, level=2, combat=True):
    monk()
    room().party.members[0].sheet.classes[-1].level = level
    server.save_room_to_disk(room())
    if combat:
        start()
    monkeypatch.setattr("random.randint", lambda a,b: 15 if b == 20 else 3)


def state():
    return sheet(1).flurry


def token():
    f = state()
    return f"{f.key}/{f.strike}"


def strike(action="damage", target=2, key=None, option="martialDexterity", weapon="unarmedStrike", **extra):
    params = dict(playerKey="player-1", flurryStrike=key or token()) | extra
    if room().encounter:
        params.setdefault("turnId", turn())
    if action == "end":
        return client.post(FIRST + "/flurry/end", params=params)
    if action == "damage":
        if target:
            params["targets"] = f'["player-{target}"]'
        if option:
            params["weaponOption"] = option
        return client.post(FIRST + "/rolls/attack", params=params | dict(attackId=weapon))
    return client.post(FIRST + "/unarmed", params=params, json=dict(
        target=f"player-{target}", action=action, dcAbility=option))


@pytest.mark.parametrize("level,total", [(2,2), (9,2), (10,3), (16,3)])
def test_count(monkeypatch, level, total):
    setup(monkeypatch, level)
    assert state().total == total
    for n in range(1, total+1):
        assert state().strike == n
        old = token()
        result = strike(target=2 if n == 1 else 3)
        assert result.is_success, result.text
        server.rooms.clear()
        assert left(R.ACTION) == 1 and not left(R.BONUS_ACTION)
        assert state().focus == level-1
        assert strike(key=old).status_code == 409
        assert damage().status_code == 409
    assert room().hit_points["player-2"] == 23 and room().hit_points["player-3"] == 30 - 7*(total-1)
    assert state().strike == 1


def test_access(monkeypatch):
    setup(monkeypatch, 1)
    assert not state() and strike(key="start-2/1").status_code == 409
    room().party.members[0].sheet.classes[-1].level = 2
    server.save_room_to_disk(room())
    assert strike(weapon=equip(Id.CLUB)).status_code == 409
    assert strike(target=None).status_code == 409
    assert strike(bonus=True).status_code == 409
    assert strike("release", option=None).status_code == 400
    assert strike(turnId="old").status_code == 409
    assert damage(targets='["player-2"]').is_success
    assert strike().status_code == 409
    assert advance().is_success and strike().status_code == 409
    assert state().focus == 2


def test_gear(monkeypatch):
    setup(monkeypatch)
    equip(Id.RAPIER)
    assert strike().status_code == 400
    assert strike("prone", option="dexterity").status_code == 409
    assert strike(option=None).is_success
    assert room().hit_points["player-2"] == 28
    assert strike("grapple", option="strength").is_success
    assert answer().is_success and sheet().grapples[0].dc == 12


def test_mixed(monkeypatch):
    setup(monkeypatch, 10)
    assert client.post(FIRST + "/resources/focusPoints?currentUses=1&playerKey=dm").is_success
    assert strike("grapple", option="dexterity").is_success
    assert strike().status_code == 409
    checkpoint(monkeypatch, room(), answer)
    assert state().strike == 2 and not state().focus
    assert strike("grapple", 3, option="strength").status_code == 409
    assert strike("prone", 3, option="dexterity").is_success
    checkpoint(monkeypatch, room(), lambda: answer(key=3))
    assert ConditionType.PRONE in sheet(3).conditions
    checkpoint(monkeypatch, room(), strike)
    assert state().strike == 1 and not state().focus
    assert advance().is_success and advance().is_success
    assert strike().status_code == 409 and left(R.BONUS_ACTION)


@pytest.mark.parametrize("end", [True, False])
def test_expiry(monkeypatch, end):
    setup(monkeypatch)
    assert travel("move", 5).is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), strike)
    old = token()
    assert travel("move", 1).status_code == 409
    if end:
        checkpoint(monkeypatch, room(), lambda: strike("end"))
        assert travel("move", 1).is_success and not left(R.BONUS_ACTION)
    else:
        checkpoint(monkeypatch, room(), advance)
        assert advance().is_success
    assert state().focus == 1 and state().strike == 1
    assert strike(key=old).status_code == 409


def test_free_play(monkeypatch):
    setup(monkeypatch, combat=False)
    assert strike().is_success and state().strike == 2
    old = token()
    assert strike().is_success and state().focus == 1 and not room().active_casts
    assert strike().is_success and strike(key=old).status_code == 409
    assert strike("end").is_success and not room().active_casts


@pytest.mark.parametrize("which", [1,2])
def test_approval(monkeypatch, which):
    setup(monkeypatch)
    if which == 2:
        assert strike().is_success
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = strike().json()["proposal"]
    assert f"Flurry of Blows · {which}/2" in proposal["label"]
    assert state().strike == which
    approve = lambda: client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={})
    equip(Id.RAPIER)
    assert approve().status_code in (400,409) and proposal["id"] in room().proposals
    equip(Id.CLUB)
    checkpoint(monkeypatch, room(), approve)
    assert state().focus == 1 and state().strike == 3 - which


def test_inspiration(monkeypatch):
    setup(monkeypatch)
    room().resource_uses.setdefault("player-1", {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    assert strike().is_success
    assert strike().status_code == 409
    url = BASE + "/inspiration/" + room().pending_inspiration.id + "?dieIndex=1&playerKey=player-1"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert state().strike == 2 and state().focus == 1
    assert condition("incapacitated").is_success
    assert strike().status_code == 400
    assert state().strike == 2 and strike("end").is_success


def test_resist(monkeypatch):
    setup(monkeypatch)
    monkeypatch.setattr("random.randint", lambda a,b: b)
    assert strike("push", option="strength").is_success
    checkpoint(monkeypatch, room(), lambda: answer("fail=false&ability=dexterity"))
    assert state().strike == 2 and state().focus == 1
    assert not any("5 ft away" in event.summary for event in room().events)
    assert strike("push", option="dexterity").is_success
    assert answer().is_success
    assert any("5 ft away" in event.summary for event in room().events)


def test_distance(monkeypatch):
    setup(monkeypatch)
    assert strike("prone", option="strength").is_success and answer().is_success
    proposal = strike().json()["proposal"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"withinFiveFeet": False}).status_code == 409
    assert state().strike == 2
    assert client.post(url, json={"withinFiveFeet": True}).is_success
    assert state().strike == 1 and state().focus == 1


def test_control_distance(monkeypatch):
    setup(monkeypatch)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = strike("prone", option="dexterity").json()["proposal"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"withinFiveFeet": False}).status_code == 409
    assert not room().pending_save and state().focus == 2 and left(R.BONUS_ACTION)
    assert client.post(url, json={"withinFiveFeet": True}).is_success
    checkpoint(monkeypatch, room(), answer)
    assert state().strike == 2 and state().focus == 1
