"""Loading per weapon and activation. SRD 5.2.1 pp. 48, 90–91."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentSlot as Slot, enum_key
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.equipment import EquipmentId as Id, equipment_item
from dnd_board.rules.feats import GeneralFeatType, general_feat_feature
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, start, turn
from test_improvised import proposal, approve
from test_light_follow import follow
from test_ready_attack import ACTOR, prepare, strike
from test_unarmed_actions import client, party, room, sheet
from test_underwater_range import attack
from test_wind import equip


def shot(key="lightCrossbow", feet=10):
    return attack(feet, attackId=key, weaponOption=None)


def other():
    return attack(None, attackId="unarmedStrike", weaponOption=None)


def surge():
    assert client.post(FIRST + "/resources/actionSurge/rolls/actionSurge?playerKey=player-1&turnId=" + turn()).is_success


def remaining():
    return participant_state(room().encounter, ACTOR).activeActions


def blocked(response):
    assert response.status_code == 409 and "Loading" in response.text, response.text


@pytest.mark.parametrize("weapon", [Id.LIGHT_CROSSBOW, Id.HEAVY_CROSSBOW, Id.HAND_CROSSBOW])
def test_miss(monkeypatch, weapon):
    equip(weapon)
    start()
    key = enum_key(weapon)
    assert shot(key, 500).status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: shot(key))
    before = remaining()
    blocked(shot(key))
    assert remaining() == before and other().is_success
    assert not remaining() and other().status_code == 409
    assert advance().is_success and advance().is_success
    assert shot(key).is_success


@pytest.mark.parametrize("readied", [True, False])
def test_surge(monkeypatch, readied):
    equip(Id.LIGHT_CROSSBOW)
    start()
    assert shot().is_success
    surge()
    if readied:
        from test_ready import declare
        assert declare("attack").is_success
        plan = sheet(1).readied[0].id
        def second():
            return strike(plan, attackId="lightcrossbow", distanceFeet=10, withinFiveFeet=False)
    else:
        second = shot
    checkpoint(monkeypatch, room(), second)
    assert len(remaining()) == 2
    blocked(shot())
    assert other().is_success
    blocked(shot())
    assert other().is_success and not remaining()


def test_readied_first():
    equip(Id.LIGHT_CROSSBOW)
    plan = prepare(own_turn=True)
    result = strike(plan, attackId="lightcrossbow", distanceFeet=10, withinFiveFeet=False)
    assert result.is_success, result.text
    blocked(shot())
    assert other().is_success


@pytest.mark.parametrize("expert", [True, False])
def test_exception(expert):
    weapon = Id.LIGHT_CROSSBOW if expert else Id.SHORTBOW
    equip(weapon)
    if expert:
        room().party.members[0].sheet.feats = [general_feat_feature(enum_key(GeneralFeatType.CROSSBOW_EXPERT))]
        server.save_room_to_disk(room())
    start()
    assert shot(enum_key(weapon)).is_success and shot(enum_key(weapon)).is_success
    assert shot(enum_key(weapon)).status_code == 409


def test_copies_and_bonus():
    weapon = equipment_item(Id.HAND_CROSSBOW)
    room().party.members[0].sheet.equipment = [
        replace(weapon, id=key, slot=slot, inventoryManaged=True)
        for key, slot in (("first", Slot.MAIN_HAND), ("second", Slot.CARRIED))]
    room().party.members[0].sheet.equipment.append(equipment_item(Id.BOLTS, quantity=3))
    server.save_room_to_disk(room())
    start()
    assert shot("first").is_success
    blocked(shot("first"))
    assert client.post(FIRST + "/equipment/first/slot?playerKey=player-1&slot=carried").is_success
    assert client.post(FIRST + "/equipment/second/slot?playerKey=player-1&slot=offHand").is_success
    assert follow(None, "second", targets='["player-2"]', distanceFeet=10).is_success
    assert shot("second").is_success and not remaining()


@pytest.mark.parametrize("ready", [True, False])
def test_equivalent(monkeypatch, ready):
    room().party.members[0].sheet.equipment.extend([
        equipment_item(Id.BOLTS, quantity=2), equipment_item(Id.ARROWS)])
    server.save_room_to_disk(room())
    choice = "lightCrossbow-dexterity-two"
    if ready:
        plan = prepare(own_turn=True)
        assert strike(plan, key="dm", attackId=None, distanceFeet=10, withinFiveFeet=False,
                      improvised=dict(objectName="Bolt trap", mode="shoot", ruling=choice)).is_success
    else:
        start()
        url = proposal("shoot", "Bolt trap")
        checkpoint(monkeypatch, room(), lambda: approve(url, choice, 10))
    url = proposal("shoot", "BOLT  TRAP")
    blocked(approve(url, choice, 10))
    assert approve(url, "shortbow-dexterity-two", 10).is_success


def test_four_attacks(monkeypatch):
    from test_extra_attack import build
    from test_underwater import water
    equip(Id.LIGHT_CROSSBOW)
    build(FIGHTER=20)
    assert water(target=FIRST).is_success
    start()
    assert other().is_success
    active = room()
    checkpoint(monkeypatch, active, lambda: shot(feet=81))
    assert active.roll_history[-1].resolution.roll.automaticMiss
    assert other().is_success
    blocked(shot())
    assert other().is_success and not remaining()


def test_overlap():
    from test_ready import declare
    equip(Id.LIGHT_CROSSBOW)
    start()
    assert shot().is_success
    surge()
    assert declare("attack").is_success
    assert strike(sheet(1).readied[0].id, attackId="unarmedStrike").is_success
    assert shot().is_success
    blocked(shot())
    assert other().is_success and not remaining()


def test_grant_scope():
    from dnd_board.rules.loading import fired_weapon
    from dnd_board.rules.shared.effects import FeatureMechanics
    equip(Id.LIGHT_CROSSBOW)
    actor = sheet(1)
    bow = next(a for a in actor.attacks if a.id == "lightcrossbow")
    for weapon in [Id.HAND_CROSSBOW, Id.LIGHT_CROSSBOW]:
        benefit = FeatureMechanics(ignoresLoading=(weapon,))
        actor.features = [replace(actor.features[0], mechanics=benefit)]
        assert bool(fired_weapon(actor, bow)) == (weapon != Id.LIGHT_CROSSBOW)


def test_authored_property():
    from dnd_board.character_sheet import AbilityType, AttackAction, DiceType, WeaponProperty
    equip(Id.SHORTBOW)
    room().party.members[0].sheet.attacks = [
        AttackAction("shortbow", "Clockwork bow", AbilityType.DEXTERITY, 1, DiceType.D6,
                     properties=[WeaponProperty.LOADING])
    ]
    server.save_room_to_disk(room())
    start()
    assert shot("shortbow").is_success
    blocked(shot("shortbow"))
    assert other().is_success
