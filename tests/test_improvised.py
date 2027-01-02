"""SRD 5.2.1 pp. 7, 15–16, 90–91, 183. The DM rules per use."""
import json

import pytest

from dnd_board import server
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, start, turn
from test_opportunity import react, remaining
from test_ready_attack import ACTOR, TARGET, left, prepare, strike
from test_unarmed_actions import BASE, client, party, room, sheet


def send(mode="melee", name="Frying pan", target=TARGET, **extra):
    params = dict(playerKey=ACTOR, targets=json.dumps([target]))
    if room().encounter:
        params["turnId"] = turn()
    return client.post(FIRST + "/improvised", params=params, json=dict(mode=mode, objectName=name, **extra))


def proposal(*args, **kwargs):
    response = send(*args, **kwargs)
    assert response.is_success, response.text
    return BASE + "/proposals/" + response.json()["proposal"]["id"] + "/approve?playerKey=dm"


def approve(url, choice, feet=5, **kwargs):
    return client.post(url, json=dict(improvised=choice, distanceFeet=feet, **kwargs))


@pytest.mark.parametrize("mode,name,damage,ability,bonus", [
    ("melee", "Shortbow as a club", "bludgeoning", "strength", 3),
    ("throw", "Thrown longsword", "slashing", "dexterity", 0),
    ("melee", "Broken glass", "piercing", "strength", 3),
])
def test_default(monkeypatch, mode, name, damage, ability, bonus):
    start()
    url = proposal(mode, name)
    assert left(ResourceId.ACTION) and not room().pending_rolls
    monkeypatch.setattr("random.randint", lambda a,b: 16 if b == 20 else 2)
    active = room()
    checkpoint(monkeypatch, active, lambda: approve(url, damage))
    roll = active.roll_history[-1].resolution.roll
    assert roll.attackHit and name in roll.sourceLabel
    assert roll.modifier == bonus and server.enum_key(roll.attackAbility) == ability
    component, = roll.damageComponents
    assert component.die == "1d4" and component.total == 2 + bonus
    assert server.enum_key(component.damageType) == damage
    assert not left(ResourceId.ACTION) and not active.pending_rolls
    assert not any(i.id.startswith("improvised-") for i in sheet(1).equipment)


@pytest.mark.parametrize("mode,choice,feet,bonus,die", [
    ("melee", "club-strength", 5, 6, "1d4"),
    ("melee", "glaive-strength-two", 10, 6, "1d10"),
    ("throw", "javelin-throwStrength", 30, 6, "1d6"),
    ("throw", "dagger-throwDexterity", 20, 3, "1d4"),
    ("shoot", "shortbow-dexterity-two", 80, 3, "1d6"),
])
def test_equivalent(monkeypatch, mode, choice, feet, bonus, die):
    if mode == "shoot":
        from dnd_board.rules.equipment import EquipmentId, equipment_item
        room().party.members[0].sheet.equipment.append(equipment_item(EquipmentId.ARROWS))
        server.save_room_to_disk(room())
    url = proposal(mode, "Table leg")
    monkeypatch.setattr("random.randint", lambda *_: 1)
    result = approve(url, choice, feet)
    assert result.is_success, result.text
    roll = room().roll_history[-1].resolution.roll
    assert roll.modifier == bonus and roll.damageComponents[0].die == die
    assert roll.die == "d20" and "Table leg as" in roll.sourceLabel


@pytest.mark.parametrize("feet,die", [(20, "d20"), (21, "2d20kl1"), (60, "2d20kl1")])
def test_throw(monkeypatch, feet, die):
    start()
    url = proposal("throw", "Stone")
    for distance in (None, -1, 61):
        assert approve(url, "bludgeoning", distance).status_code == 409
    assert approve(url, "club-strength").status_code == 409
    assert left(ResourceId.ACTION)
    active = room()
    checkpoint(monkeypatch, active, lambda: approve(url, "bludgeoning", feet))
    assert active.roll_history[-1].resolution.roll.die == die


def test_authority():
    assert send(ruling="fire").status_code == 422
    assert send(name="   ").status_code == 422
    assert send(target=ACTOR).status_code == 400
    url = proposal()
    assert approve(url.replace("=dm", "=" + ACTOR), "fire").status_code == 403
    assert approve(url, "unknown").status_code == 409
    assert approve(url, "fire", 6).status_code == 409
    assert approve(url, None).status_code == 409
    assert not room().roll_history and room().proposals


def test_ready(monkeypatch):
    plan = prepare()
    def respond(owner, feet):
        return strike(plan, key=owner, attackId=None, withinFiveFeet=False, distanceFeet=feet,
                      improvised=dict(objectName="Stone", mode="throw", ruling="bludgeoning"))
    assert respond(ACTOR, 60).status_code == respond("dm", 61).status_code == 409
    assert left(ResourceId.REACTION)
    active = room()
    checkpoint(monkeypatch, active, lambda: respond("dm", 60))
    assert not left(ResourceId.REACTION) and active.roll_history[-1].resolution.roll.die == "2d20kl1"


def test_opportunity(monkeypatch):
    start()
    def respond(mode):
        return react(attackId=None, improvised=dict(objectName="Bottle", mode=mode, ruling="piercing"))
    assert respond("throw").status_code == 409 and remaining()
    checkpoint(monkeypatch, room(), lambda: respond("melee"))
    assert not remaining()


@pytest.mark.parametrize("mode,feet,damage,expected", [
    ("melee", 5, "bludgeoning", "2d20kl1"), ("melee", 5, "piercing", "d20"),
    ("throw", 20, "piercing", "2d20kl1"), ("throw", 21, "bludgeoning", ""),
])
def test_submerged(monkeypatch, mode, feet, damage, expected):
    from test_underwater import water
    assert water(target=FIRST).is_success
    start()
    url = proposal(mode)
    if not expected:
        monkeypatch.setattr("random.randint", lambda *_: pytest.fail("automatic miss rolled dice"))
    active = room()
    checkpoint(monkeypatch, active, lambda: approve(url, damage, feet))
    roll = active.roll_history[-1].resolution.roll
    assert roll.die == expected and not left(ResourceId.ACTION)
    if not expected:
        assert roll.automaticMiss and not roll.dice


def test_critical_and_training(monkeypatch):
    from dnd_board.rules.feats import GeneralFeatType, general_feat_feature
    room().party.members[0].sheet.feats = [general_feat_feature(server.enum_key(GeneralFeatType.TAVERN_BRAWLER))]
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda a,b: 20 if b == 20 else 2)
    assert approve(proposal(), "bludgeoning").is_success
    roll = room().roll_history[-1].resolution.roll
    assert roll.modifier == 6 and roll.criticalHit
    assert roll.damageComponents[0].dice == [2, 2] and roll.damageComponents[0].total == 7


def test_inspiration(monkeypatch):
    room().resource_uses.setdefault(ACTOR, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 2)
    assert approve(proposal("throw"), "piercing", 40).is_success
    active = room()
    pending = active.pending_inspiration
    assert len(pending.roll.dice) == 2 and pending.roll.improvisedAttack
    url = BASE + "/inspiration/" + pending.id + "?playerKey=" + ACTOR + "&dieIndex=0"
    checkpoint(monkeypatch, active, lambda: client.post(url))
    assert active.roll_history[-1].resolution.roll.improvisedAttack and not active.pending_rolls


def test_retarget_and_cover(monkeypatch):
    url = proposal("throw")
    assert approve(url, "piercing", 20, nearbyEnemy=TARGET).status_code == 409
    assert approve(url, "piercing", 20, cover={TARGET:"total"}).status_code == 409
    active = room()
    checkpoint(monkeypatch, active, lambda: approve(url, "piercing", 20, targets=["player-3"], nearbyEnemy=TARGET))
    resolution = active.roll_history[-1].resolution
    assert resolution.targetSheetId == "player-3" and resolution.roll.die == "2d20kl1"
