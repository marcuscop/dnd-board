"""Martial Arts Bonus Unarmed Strike. SRD 5.2.1 pp. 10, 50, 177, 190."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType, EquipmentSlot
from dnd_board.rules.shared.resources import ResourceId as R
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, take, turn
from test_light_follow import open_attack, follow
from test_martial_dc import monk
from test_martial_rolls import equip, Id, roll
from test_ready_attack import left
from test_unarmed_actions import BASE, answer, client, party, room, sheet


def damage(option="martialDexterity", key="unarmedStrike", **params):
    return roll(option, key, turnId=turn(), bonus=True, **params)


def control(action="grapple", ability="dexterity"):
    return client.post(FIRST + "/unarmed", params=dict(playerKey="player-1", turnId=turn(), bonus=True),
                       json=dict(action=action, target="player-2", dcAbility=ability))


def test_independent(monkeypatch):
    monk()
    start()
    monkeypatch.setattr("random.randint", lambda a,b: 1)
    result = damage(targets='["player-2"]')
    assert result.is_success, result.text
    assert left(R.ACTION) == 1 and not left(R.BONUS_ACTION)
    assert control().status_code == damage().status_code == 409
    assert take().is_success
    assert advance().is_success
    assert damage().status_code == 409
    assert advance().is_success and take().is_success
    assert damage("strength").is_success


def test_access():
    start()
    assert damage("strength").status_code == control(ability="strength").status_code == 409
    monk()
    assert damage("strength", equip(Id.CLUB)).status_code == 409
    assert control("release").status_code == control("escapeAthletics").status_code == 400
    equip(Id.RAPIER)
    assert damage("strength").status_code == control(ability="strength").status_code == 409
    equip(Id.QUARTERSTAFF, EquipmentSlot.TWO_HANDS)
    assert control().status_code == 409
    assert condition("incapacitated").is_success
    assert damage().status_code == control("push").status_code == 400
    assert left(R.BONUS_ACTION) == 1


@pytest.mark.parametrize("first", [True, False])
def test_light(monkeypatch, first):
    open_attack(monkeypatch)
    before, after = (damage, follow) if first else (follow, damage)
    assert control().status_code == 409
    result = before(targets='["player-2"]')
    assert result.is_success, result.text
    assert room().hit_points["player-2"] == (20 if first else 24)
    assert after().status_code == 409 and not left(R.BONUS_ACTION)


def test_extra_attack(monkeypatch):
    monk()
    room().party.members[0].sheet.classes[0].level = 5
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    ordinary = lambda: roll("strength", turnId=turn(), targets='["player-2"]')
    assert ordinary().is_success
    assert damage(targets='["player-2"]').is_success
    assert ordinary().is_success
    assert ordinary().status_code == damage().status_code == 409


@pytest.mark.parametrize("action", ["grapple", "prone", "push", "resist"])
def test_save(monkeypatch, action):
    monk()
    start()
    assert control("push" if action == "resist" else action).is_success
    assert room().pending_save.public()["dc"] == 15
    monkeypatch.setattr("random.randint", lambda a,b: b)
    checkpoint(monkeypatch, room(), lambda: answer("fail=false&ability=strength") if action == "resist" else answer())
    assert left(R.ACTION) == 1 and not left(R.BONUS_ACTION)
    assert (ConditionType.PRONE in sheet().conditions) == (action == "prone")
    assert bool(sheet().grapples) == (action == "grapple")
    assert any("5 ft away" in e.summary for e in room().events) == (action == "push")


@pytest.mark.parametrize("path", ["approval", "direct", "inspiration", "untargeted"])
def test_damage(monkeypatch, path):
    monk()
    start()
    monkeypatch.setattr("random.randint", lambda a,b: 15 if b == 20 else 3)
    attack = lambda: damage(targets='["player-2"]')
    if path == "approval":
        assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
        proposal = attack().json()["proposal"]
        assert "Bonus Action" in proposal["label"]
        attempt = lambda: client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={})
        equip(Id.RAPIER)
        assert attempt().status_code == 409 and left(R.BONUS_ACTION)
        equip(Id.CLUB)
    elif path == "inspiration":
        room().resource_uses.setdefault("player-1", {})["heroicInspiration"] = 1
        server.save_room_to_disk(room())
        assert attack().is_success
        url = BASE + "/inspiration/" + room().pending_inspiration.id + "?dieIndex=1&playerKey=player-1"
        attempt = lambda: client.post(url)
    else:
        attempt = damage if path == "untargeted" else attack
    checkpoint(monkeypatch, room(), attempt)
    assert left(R.ACTION) == 1 and not left(R.BONUS_ACTION)
    if path != "untargeted":
        assert room().hit_points["player-2"] == 23


def test_timing(monkeypatch):
    from dnd_board.character_sheet import TimeEconomy
    from dnd_board.rules.shared.character_effects import CharacterEffectExecutionContext
    monk()
    start()
    monkeypatch.setattr("random.randint", lambda a,b: b)
    result = damage().json()["roll"]
    pending = next(r for r in room().pending_rolls.values() if r.id == result["id"])
    context = CharacterEffectExecutionContext(pending, sheet(), sheet(1))
    assert context.source_time_economy() == TimeEconomy.BONUS_ACTION
    result = client.post(BASE + "/rolls/" + result["id"] + "/resolve?playerKey=dm&targetSheetId=player-2")
    assert result.is_success
    assert room().hit_points["player-2"] == 14


def test_reviewed_grapple(monkeypatch):
    monk()
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = control().json()["proposal"]
    assert "Dexterity DC 15 · Bonus Action" in proposal["label"]
    approve = lambda: client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={})
    equip(Id.RAPIER)
    assert approve().status_code == 409 and not room().pending_save
    equip(Id.CLUB)
    assert approve().is_success
    checkpoint(monkeypatch, room(), answer)
    assert sheet().grapples[0].dc == 15 and not left(R.BONUS_ACTION)
