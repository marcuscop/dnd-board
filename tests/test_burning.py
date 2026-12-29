"""SRD 5.2.1 p. 178. An ignition is distinct from its turn-start damage."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.application.room_state import ActiveConcentration
from dnd_board.character_sheet import ConditionType as C, DamageType as D, SpellId
from test_breathing import air
from test_cast_payment import checkpoint
from test_controlled_mounts import A, B, control, left
from test_dodge import ENCOUNTER, FIRST, ORDER, advance, condition, start, take, turn
from test_underwater import water
from test_unarmed_actions import BASE, client, party, room


def sheet(index):
    return next(hero for hero in server.all_room_sheets(room()) if hero.id == f"player-{index}")


def fire(active=True, actor=A, **params):
    args = dict(playerKey="dm", active=active)
    if actor in room().burning:
        args["revision"] = room().burning[actor]
    return client.post(BASE + "/sheet/" + actor + "/burning", params=args | params)


def roll(**params):
    args = dict(playerKey=A, confirmed=True, revision=room().burning.get(A, "expired"))
    if room().encounter:
        args["turnId"] = turn()
    return client.post(FIRST + "/extinguish", params=args | params)


def begin():
    return client.post(ENCOUNTER + "?playerKey=dm", json=ORDER)


def test_timing(monkeypatch):
    monkeypatch.setattr("random.randint", lambda *_: 3)
    assert fire(playerKey=A).status_code == 403
    checkpoint(monkeypatch, room(), fire)
    assert fire().status_code == 409 and sheet(1).hp.current == 30
    checkpoint(monkeypatch, room(), begin)
    assert sheet(1).hp.current == 27 and sheet(2).hp.current == 30
    assert advance().is_success and sheet(1).hp.current == 27
    assert roll().status_code == 409
    checkpoint(monkeypatch, room(), advance)
    assert sheet(1).hp.current == 24
    checkpoint(monkeypatch, room(), lambda: fire(False))
    assert advance().is_success and advance().is_success
    assert sheet(1).hp.current == 24 and not sheet(1).burning


@pytest.mark.parametrize("defense,loss", [("resistance", 1), ("immune", 0), ("both", 2), ("vulnerable", 6)])
def test_defenses(monkeypatch, defense, loss):
    config = room().party.members[0].sheet
    if defense in ("resistance", "both"):
        config.damageResistances = [D.FIRE]
    if defense in ("vulnerable", "both"):
        config.damageVulnerabilities = [D.FIRE]
    if defense == "immune":
        config.damageImmunities = [D.FIRE]
    monkeypatch.setattr("random.randint", lambda *_: 3)
    assert fire().is_success
    start()
    assert sheet(1).hp.current == 30 - loss and sheet(1).burning


def test_submerged(monkeypatch):
    start()
    assert fire().is_success and air("choke").is_success
    assert sheet(1).burning and sheet(1).hp.current == 30
    checkpoint(monkeypatch, room(), lambda: water(target=FIRST))
    assert sheet(1).underwater and not sheet(1).burning and sheet(1).breathing
    assert fire().status_code == 409
    assert water(False, target=FIRST).is_success
    assert advance().is_success and advance().is_success
    assert not sheet(1).burning and sheet(1).hp.current == 30


@pytest.mark.parametrize("prone", [True, False])
def test_action(monkeypatch, prone):
    start()
    assert fire().is_success
    if prone:
        assert condition("prone").is_success and sheet(1).burning
    assert roll(confirmed=False).status_code == roll(turnId="old").status_code == 409
    assert roll(playerKey=B).status_code == 403 and left(A) == 1
    checkpoint(monkeypatch, room(), roll)
    assert not sheet(1).burning and C.PRONE in sheet(1).conditions
    assert not sheet(1).movementSpent and not left(A) and take().status_code == 409
    assert fire().is_success and roll().status_code == 409 and sheet(1).burning


@pytest.mark.parametrize("block", ["incapacitated", "grappled", "immune", "mounted"])
def test_block(block):
    if block == "immune":
        room().party.members[0].sheet.conditionImmunities = [C.PRONE]
    start()
    assert fire().is_success
    if block == "mounted":
        assert control().is_success
    elif block != "immune":
        assert condition(block).is_success
    assert roll().status_code == (400 if block == "incapacitated" else 409) and left(A) == 1 and sheet(1).burning


@pytest.mark.parametrize("stale", [True, False])
def test_review(monkeypatch, stale):
    start()
    assert fire().is_success
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = roll().json()["proposal"]
    assert "Prone" in proposal["label"] and left(A) == 1 and sheet(1).burning
    path = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(path, json={"targets": [B]}).status_code == 400
    if stale:
        assert fire(False).is_success and fire().is_success
        assert client.post(path, json={}).status_code == 409 and left(A) == 1 and sheet(1).burning
    else:
        checkpoint(monkeypatch, room(), lambda: client.post(path, json={}))
        assert not left(A) and not sheet(1).burning


def test_shared_turn(monkeypatch):
    start()
    assert control().is_success
    assert fire().is_success and fire(actor=B).is_success
    monkeypatch.setattr("random.randint", lambda *_: 2)
    checkpoint(monkeypatch, room(), advance)
    assert sheet(1).hp.current == sheet(2).hp.current == 28


def test_concentration(monkeypatch):
    room().party.members[0].sheet.askBeforeSave = True
    room().active_concentrations[A] = ActiveConcentration(A, SpellId.BLESS, "Bless", [])
    assert fire().is_success
    monkeypatch.setattr("random.randint", lambda *_: 4)
    start()
    assert room().pending_save and fire(False).status_code == 409
    path = BASE + "/save-choices/" + room().pending_save.id + "?fail=true&playerKey="
    assert client.post(path + B).status_code == 403
    checkpoint(monkeypatch, room(), lambda: client.post(path + A))
    assert sheet(1).hp.current == 26 and sheet(1).burning and not room().active_concentrations
    assert client.post(path + A).status_code == 404 and roll().is_success


def test_private():
    room().tokens["hidden"] = replace(room().tokens[A], id="hidden", kind=server.TokenKind.ASSET, owner="dm")
    assert fire(actor="hidden").status_code == 409
    assert fire(actor="hidden", playerKey=A).status_code == 404


def test_outside(monkeypatch):
    assert fire().is_success
    checkpoint(monkeypatch, room(), roll)
    assert C.PRONE in sheet(1).conditions and not sheet(1).burning


def test_prone_at_zero():
    start()
    assert condition("prone").is_success and condition("grappled").is_success
    assert fire().is_success and sheet(1).speed == 0
    assert roll().is_success and not left(A) and C.PRONE in sheet(1).conditions


def test_restart_before_choice(monkeypatch):
    room().party.members[0].sheet.askBeforeSave = True
    room().active_concentrations[A] = ActiveConcentration(A, SpellId.BLESS, "Bless", [])
    assert fire().is_success
    monkeypatch.setattr("random.randint", lambda *_: 4)
    start()
    old = room().pending_save.id
    server.rooms.clear()
    assert not room().encounter and sheet(1).hp.current == 30 and sheet(1).burning
    start()
    assert old != room().pending_save.id
    path = BASE + "/save-choices/" + room().pending_save.id + "?fail=false&playerKey=" + A
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), lambda: client.post(path))
    assert sheet(1).hp.current == 26 and A in room().active_concentrations


@pytest.mark.parametrize("accept", [False, True])
def test_temporary_choice(monkeypatch, accept):
    import test_heroism as hero

    game = hero.setup()
    active, _ = hero.live()
    active.temporary_hit_points[B] = 7
    assert hero.cast(game, B).is_success
    assert game.post(hero.BASE + "/sheet/player-2/burning?playerKey=dm&active=true").is_success
    monkeypatch.setattr("random.randint", lambda *_: 2)
    assert hero.advance(game).is_success and active.protection_choice == (B, 3)
    assert active.temporary_hit_points[B] == 7
    checkpoint(monkeypatch, active, lambda: hero.choose(game, accept))
    assert hero.live()[0].temporary_hit_points[B] == (1 if accept else 5)


def test_dying(monkeypatch):
    room().hit_points[A] = 2
    assert fire().is_success
    monkeypatch.setattr("random.randint", lambda *_: 3)
    checkpoint(monkeypatch, room(), begin)
    assert sheet(1).hp.current == 0 and C.UNCONSCIOUS in sheet(1).conditions
    assert sheet(1).burning and roll().status_code >= 400


@pytest.mark.parametrize("blocked", ["spent", "incapacitated", "off_turn"])
def test_unavailable_proposal(blocked):
    start()
    assert fire().is_success
    if blocked == "spent":
        assert take().is_success
    elif blocked == "off_turn":
        assert advance().is_success
    else:
        assert condition("incapacitated").is_success
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    assert roll().status_code == 409 and not room().proposals and sheet(1).burning
