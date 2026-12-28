"""SRD 5.2.1 pp. 14–16, 95–96, 100. Candle and Torch use."""
import json

import pytest

from dnd_board import server
from dnd_board.application.sheet_projection import project_sheet
from dnd_board.character_sheet import DamageType, EquipmentSlot, build_damage_roll_payload
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.shared.resources import ResourceId
from test_burning import sheet
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, start, turn
from test_lighting import A, B, command, grant, item
from test_oil import toss
from test_ready_attack import left, prepare, strike
from test_unarmed_actions import BASE, client, party, room


def slot(key, value="offHand"):
    return client.post(FIRST + "/equipment/" + key + "/slot", params=dict(playerKey=A, slot=value))


def attack(key, owner=A):
    params = dict(playerKey=owner, attackId=key, targets=json.dumps([B]))
    if room().encounter:
        params["turnId"] = turn()
    return client.post(FIRST + "/rolls/attack", params=params)


def torch():
    key = grant("torches")
    assert command(key, "externalLight", player="dm").is_success
    assert slot(key).is_success
    return key


@pytest.mark.parametrize("kind", ["candles", "torches"])
def test_burn(monkeypatch, kind):
    key = grant(kind)
    assert command(key, "light").status_code == 409
    assert command(key, "lower").status_code == 409
    assert command(key, "externalLight").status_code == 403
    box = grant("tinderbox")
    checkpoint(monkeypatch, room(), lambda: command(key, "light"))
    assert item(key).lamp.seconds == 3600 and item(box).quantity == 1
    assert command(key, "extinguish").status_code == 409
    assert command(key, "elapse", seconds=3599, player="dm").is_success
    checkpoint(monkeypatch, room(), lambda: command(key, "snuff"))
    assert not item(key).lamp.lit and item(key).lamp.seconds == 1
    assert command(key, "light").is_success
    checkpoint(monkeypatch, room(), lambda: command(key, "elapse", seconds=1, player="dm"))
    assert not item(key).lamp.lit and not item(key).lamp.seconds
    assert command(key, "light").status_code == 409
    assert command(key, "fill", oil=grant("oil"), quantity=1).status_code == 409


@pytest.mark.parametrize("kind", [EquipmentId.TORCHES, EquipmentId.CANDLES])
def test_stack(monkeypatch, kind):
    stack = equipment_item(kind, quantity=3)
    room().party.members[0].sheet.equipment.append(stack)
    server.save_room_to_disk(room())
    grant("tinderbox")
    assert not slot(stack.id).is_success
    light = lambda: command(stack.id, "light", count=3)
    checkpoint(monkeypatch, room(), light)
    assert light().status_code == 409
    first, second = [i for i in sheet(1).equipment if i.definitionId == kind]
    assert first.id == stack.id and first.quantity == 2 and not first.lamp
    assert second.id != stack.id and second.quantity == 1 and second.lamp.lit
    assert first.weight + second.weight == stack.weight


@pytest.mark.parametrize("face,loss", [(1, 0), (12, 1), (20, 1)])
def test_attack(monkeypatch, face, loss):
    key = torch()
    action = next(a for a in sheet(1).attacks if a.id == key)
    assert action.proficient and action.damageDie == "1"
    damage = build_damage_roll_payload(sheet(1), A, action)
    assert not damage.dice and damage.total == 1 and damage.damageType == DamageType.FIRE
    projection = next(a for a in project_sheet(sheet(1))["attacks"] if a["id"] == key)
    assert projection["readyEligible"] and not projection["opportunityEligible"]
    start()
    assert attack(key, B).status_code == 403
    monkeypatch.setattr("random.randint", lambda _, high: face if high == 20 else pytest.fail("Torch damage die"))
    checkpoint(monkeypatch, room(), lambda: attack(key))
    assert sheet(2).hp.current == 30 - loss and not sheet(2).burning
    assert not left(ResourceId.ACTION) and attack(key).is_success and attack(key).status_code == 409
    assert sheet(2).hp.current == 30 - 2 * loss


def test_timing(monkeypatch):
    key = grant("torches")
    grant("tinderbox")
    assert not attack(key).is_success and not slot(key, "twoHands").is_success
    start()
    checkpoint(monkeypatch, room(), lambda: command(key, "light"))
    assert not left(ResourceId.BONUS_ACTION) and left(ResourceId.ACTION)
    assert not attack(key).is_success
    assert slot(key).is_success and item(key).slot == EquipmentSlot.OFF_HAND
    assert command(key, "snuff").is_success and not attack(key).is_success
    assert command(key, "light").status_code == 409 and left(ResourceId.ACTION)


def test_readied(monkeypatch):
    key = torch()
    plan = prepare()
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), lambda: strike(plan, attackId=key))
    assert sheet(2).hp.current == 29


def test_review_and_coating(monkeypatch):
    grant("oil")
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert toss().is_success and sheet(2).coating
    key = torch()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    start()
    proposal = attack(key).json()["proposal"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert command(key, "externalOut", player="dm").is_success
    assert not client.post(url, json={}).is_success and left(ResourceId.ACTION)
    assert command(key, "externalLight", player="dm").is_success
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert sheet(2).hp.current == 24 and not sheet(2).burning


def test_inspiration(monkeypatch):
    from test_inspiration import grant as inspire
    key = torch()
    start()
    inspire(client, room=BASE)
    monkeypatch.setattr("random.randint", lambda *_: 1)
    path = server.save_path(room().id)
    before = path.read_bytes()

    def pause():
        pending = attack(key).json()["inspiration"]
        assert len(pending["dice"]) == 1 and pending["dice"][0]["value"] == 1
        url = BASE + "/inspiration/" + pending["id"] + "?dieIndex=0&playerKey="
        assert client.post(url + B).status_code == 403
        assert command(key, "externalOut", player="dm").status_code == 409
        assert path.read_bytes() == before
        return url + A

    url = pause()
    server.rooms.clear()
    assert client.post(url).status_code == 404 and sheet(2).hp.current == 30 and left(ResourceId.ACTION)
    url = pause()
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet(2).hp.current == 29 and not left(ResourceId.ACTION)


def test_transfer_expiry(monkeypatch):
    key = torch()
    assert command(key, "elapse", seconds=3594, player="dm").is_success
    give = lambda: client.post(FIRST + "/inventory?playerKey=" + A, json=dict(action="give", item=key, target=B))
    assert give().status_code == 409 and slot(key, "carried").is_success
    checkpoint(monkeypatch, room(), give)
    assert item(key, 2).lamp.seconds == 6
    url = BASE + "/sheet/" + B + "/equipment/" + key + "/slot?playerKey=" + B + "&slot=offHand"
    assert client.post(url).is_success
    assert any(a.id == key for a in sheet(2).attacks)
    start()
    assert advance().is_success
    checkpoint(monkeypatch, room(), advance)
    assert not item(key, 2).lamp.lit and all(a.id != key for a in sheet(2).attacks)


def test_opportunity():
    key = torch()
    start()
    assert advance().is_success
    response = client.post(BASE + "/sheet/" + B + "/opportunity", params=dict(playerKey="dm", turnId=turn()),
                           json=dict(attackId=key, attacker=A, departure="own", visible=True, leaves=True,
                                     confirmed=True, withinFiveFeet=True))
    assert response.status_code == 409 and "eligible" in response.text and left(ResourceId.REACTION)


def test_untrained_and_submerged():
    from dnd_board.character_sheet import ClassType, CharacterClassLevel, build_attack_roll_payload
    key = torch()
    room().party.members[0].sheet.classes = [CharacterClassLevel(ClassType.ADVENTURER, 1)]
    room().underwater[A] = True
    server.save_room_to_disk(room())
    actor = sheet(1)
    strike = next(a for a in actor.attacks if a.id == key)
    roll = build_attack_roll_payload(actor, A, strike)
    assert not strike.proficient and roll.modifier == 3 and roll.d20Disadvantage


@pytest.mark.parametrize("policy", ["automatic", "approval"])
def test_no_standalone_damage(policy):
    key = torch()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    response = client.post(FIRST + "/rolls/damage", params=dict(playerKey=A, attackId=key, targets=json.dumps([B])))
    assert response.status_code == 409 and not room().proposals and sheet(2).hp.current == 30


@pytest.mark.parametrize("lit", [True, False])
@pytest.mark.parametrize("kind", ["shortRest", "longRest"])
def test_rest(monkeypatch, lit, kind):
    key = torch()
    if not lit:
        assert command(key, "elapse", seconds=10, player="dm").is_success and command(key, "snuff").is_success
    room().hit_points[A] = 5
    server.save_room_to_disk(room())
    checkpoint(monkeypatch, room(), lambda: client.post(BASE + "/sheet/rest?playerKey=dm&rest=" + kind))
    assert sheet(1).hp.current == (30 if kind == "longRest" else 5)
    assert not item(key).lamp.lit and item(key).lamp.seconds == (0 if lit else 3590)
    assert command(key, "externalLight", player="dm").is_success != lit


def test_slot_refresh(monkeypatch):
    key = grant("torches")
    assert command(key, "externalLight", player="dm").is_success
    refreshed = []

    async def observe(live):
        refreshed.append(any(a.id == key for a in sheet(1).attacks))

    monkeypatch.setattr(server, "broadcast_sheet_state", observe)
    assert slot(key).is_success and slot(key, "carried").is_success
    assert refreshed == [True, False]
