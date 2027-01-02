"""Strong Wind, SRD pp. 8, 15, 182, 195."""
from dataclasses import replace
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    ConditionType as C, EquipmentSlot, MovementRate, SpeedMode, SpellId, SpellSource,
    build_spell_attack_roll_payload, condition_incoming_attack_disadvantage_conditions,
    condition_outgoing_attack_advantage_conditions,
)
from dnd_board.rules.equipment import EquipmentId, equipment_item
from test_burning import fire, sheet
from test_cast_payment import checkpoint
from test_controlled_mounts import control
from test_dodge import ENCOUNTER, FIRST, ORDER, advance, condition, start, turn
from test_falling import fall
from test_ground_oil import change, patch
from test_lighting import A, B, command, fill, grant, item
from test_precipitation import notice, weather
from test_prone_movement import travel
from test_ready_attack import prepare, strike
from test_tinderbox import ground, use
from test_unarmed_actions import BASE, client, party, room
from test_underwater import water
from test_underwater_range import attack


def update(actor=A, **params):
    current = room().weather.get(actor)
    args = dict(playerKey="dm", revision=current.revision if current else "initial")
    return client.post(BASE + "/sheet/" + actor + "/weather", params=args | params)


def wind(mode="strong", actor=A):
    return update(actor, wind=mode)


def equip(key):
    slot = EquipmentSlot.MAIN_HAND if key in (EquipmentId.DAGGER, EquipmentId.HAND_CROSSBOW) else EquipmentSlot.TWO_HANDS
    room().party.members[0].sheet.equipment = [replace(equipment_item(key), slot=slot, inventoryManaged=True)]
    if key != EquipmentId.DAGGER:
        ammo = EquipmentId.ARROWS if key == EquipmentId.SHORTBOW else EquipmentId.BOLTS
        room().party.members[0].sheet.equipment.append(equipment_item(ammo, quantity=10))
    server.save_room_to_disk(room())


@pytest.mark.parametrize("bow", [True, False])
def test_weapon(monkeypatch, bow):
    equip(EquipmentId.SHORTBOW if bow else EquipmentId.DAGGER)
    assert wind().is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    options = dict(attackId="shortbow", weaponOption=None) if bow else {}
    roll = attack(10, **options).json()["roll"]
    assert roll["disadvantageSources"] == ["strongWind"] and len(roll["dice"]) == 2
    if not bow:
        assert len(attack(None, weaponOption="strength").json()["roll"]["dice"]) == 1
    assert water(target=FIRST).is_success
    assert client.post(FIRST + "/circumstance?playerKey=dm&test=attackRoll&mode=advantage").is_success
    roll = attack(10, **options).json()["roll"]
    assert set(roll["disadvantageSources"]) == {"underwater", "strongWind"} and len(roll["dice"]) == 1


def test_ready(monkeypatch):
    equip(EquipmentId.DAGGER)
    plan = prepare()
    assert wind().is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    result = strike(plan, attackId="dagger", weaponOption="throwStrength", withinFiveFeet=False, distanceFeet=10)
    assert result.json()["resolution"]["roll"]["disadvantageSources"] == ["strongWind"]


def test_spell():
    from test_spell_sources import grant as spell
    assert wind().is_success
    roll = build_spell_attack_roll_payload(sheet(1), A, spell(SpellId.FIRE_BOLT, SpellSource.WIZARD))
    assert not roll.d20Disadvantage


def test_sandstorm(monkeypatch):
    assert wind().is_success and sheet(1).passiveChecks["perception"] == 10
    assert len(notice().json()["roll"]["dice"]) == 1
    checkpoint(monkeypatch, room(), lambda: wind("sandstorm"))
    assert sheet(1).passiveChecks["perception"] == 5 and sheet(2).passiveChecks["perception"] == 10
    assert notice().json()["roll"]["disadvantageSources"] == ["sandstorm"]
    assert weather("snow").is_success and sheet(1).weather.sandstorm
    assert len(notice(lightlyObscured=True).json()["roll"]["dice"]) == 2
    assert wind("calm").is_success and notice().json()["roll"]["disadvantageSources"] == ["precipitation"]
    assert weather("clear").is_success and sheet(1).passiveChecks["perception"] == 10


def test_flames(monkeypatch):
    lamp, lantern = grant("lamp"), grant("hoodedLantern")
    for key in (lamp, lantern):
        assert fill(key, grant("oil")).is_success and command(key, "externalLight", player="dm").is_success
    assert fire().is_success
    checkpoint(monkeypatch, room(), wind)
    assert not sheet(1).burning and not fire().is_success
    assert not item(lamp).lamp.lit and item(lamp).lamp.seconds == 21600 and item(lantern).lamp.lit
    assert not command(lamp, "externalLight", player="dm").is_success
    assert weather().is_success and wind("calm").is_success
    assert not command(lamp, "externalLight", player="dm").is_success
    assert weather("clear").is_success and command(lamp, "externalLight", player="dm").is_success
    assert wind(actor=B).is_success
    checkpoint(monkeypatch, room(), lambda: client.post(FIRST + "/inventory?playerKey=" + A,
                                                        json=dict(action="give", item=lamp, target=B)))
    assert not item(lamp, 2).lamp.lit


def test_oil(monkeypatch):
    ground()
    box = grant("tinderbox")
    assert change("light").is_success
    checkpoint(monkeypatch, room(), lambda: change("wind"))
    assert not patch().lit and patch().strongWind and not use(box).is_success
    assert change("rain").is_success and change("calm").is_success and not change("light").is_success
    assert change("clear").is_success and use(box).is_success


def test_fog(monkeypatch):
    assert update(fog=True).is_success
    assert C.HEAVILY_OBSCURED in condition_outgoing_attack_advantage_conditions(sheet(1))
    assert C.HEAVILY_OBSCURED in condition_incoming_attack_disadvantage_conditions(sheet(1))
    checkpoint(monkeypatch, room(), wind)
    assert not sheet(1).weather.fog and not update(fog=True).is_success
    assert not condition_outgoing_attack_advantage_conditions(sheet(1))
    assert wind("calm").is_success and update(fog=True).is_success
    assert condition("heavilyObscured").is_success and wind().is_success
    assert C.HEAVILY_OBSCURED in sheet(1).conditions


def test_flight(monkeypatch):
    room().party.members[0].sheet.specialSpeeds = [MovementRate(SpeedMode.FLY, 30)]
    start()
    assert wind().is_success
    checkpoint(monkeypatch, room(), lambda: travel("move", 5, mode="fly"))
    assert sheet(1).weather.aloft and advance().status_code == 409
    assert not update(aloft=False, playerKey=A).is_success
    checkpoint(monkeypatch, room(), lambda: update(aloft=False))
    assert sheet(1).movementSpent == 5 and advance().is_success
    assert update(aloft=True).is_success and advance().is_success
    assert not advance().is_success
    monkeypatch.setattr("random.randint", lambda *_: 2)
    checkpoint(monkeypatch, room(), fall)
    assert not sheet(1).weather.aloft and sheet(1).hp.current == 28 and C.PRONE in sheet(1).conditions
    assert advance().is_success


def test_mount():
    start()
    assert control().is_success and wind(actor=B).is_success and update(B, aloft=True).is_success
    assert not advance().is_success
    path = ENCOUNTER + "?playerKey=dm"
    states = client.put(path, json=ORDER[::-1]).json()["encounter"]["participantStates"]
    assert [s["participantId"] for s in states if s.get("directedThisTurn")] == [B]
    assert client.put(path, json=ORDER[:1]).status_code == 409
    assert not advance().is_success
    assert update(B, aloft=False).is_success
    assert client.put(path, json=ORDER[:1]).is_success and advance().is_success


def test_liquid(monkeypatch):
    start()
    assert wind().is_success and update(aloft=True).is_success
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = fall(entry="athletics").json()["proposal"]
    assert "Strong Wind" in proposal["label"] and sheet(1).weather.aloft and not advance().is_success
    monkeypatch.setattr("random.randint", lambda _, sides: 19 if sides == 20 else 4)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert not sheet(1).weather.aloft and sheet(1).hp.current == 28 and advance().is_success


def test_legacy():
    assert weather("snow").is_success
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    for key in ("strongWind", "sandstorm", "fog", "aloft"):
        del data["runtime"]["weather"][A][key]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert not sheet(1).weather.strongWind and sheet(1).passiveChecks["perception"] == 5
    assert not update(aloft=True).is_success and not update(fog=True, wind="strong").is_success
    assert not update(wind="strong", playerKey=A).is_success
    assert wind().is_success and not update(wind="calm", revision="initial").is_success


@pytest.mark.parametrize("feet", [80, 81])
def test_bound_weapon(monkeypatch, feet):
    from dnd_board.character_sheet import CharacterClassLevel, ClassType
    from test_spell_sources import PATH, setup_caster, grant as spell, live, start_turns

    caster = setup_caster([spell(SpellId.TRUE_STRIKE, SpellSource.WIZARD)])
    game, _ = live()
    config = game.party.members[0].sheet
    config.classes = [CharacterClassLevel(ClassType.FIGHTER, 1), CharacterClassLevel(ClassType.WIZARD, 3)]
    config.equipment = [replace(equipment_item(EquipmentId.SHORTBOW), slot=EquipmentSlot.TWO_HANDS, inventoryManaged=True)]
    config.equipment.append(equipment_item(EquipmentId.ARROWS))
    start_turns(caster)
    assert caster.post(PATH + "/weather?playerKey=dm&revision=initial&wind=strong").is_success
    args = dict(playerKey=A, equipmentInstanceId="shortbow", choiceIndex=0, turnId=live()[0].encounter.turnId,
                targets=json.dumps([B]), distanceFeet=feet)
    monkeypatch.setattr("random.randint", lambda *_: 1)
    result = caster.post(PATH + "/spells/trueStrike/rolls/weapon-attack", params=args)
    assert result.is_success
    roll = live()[0].roll_history[-1].resolution.roll
    assert [p.value for p in roll.disadvantageSources] == (["Strong Wind", "Long range"] if feet > 80 else ["Strong Wind"])
    assert roll.die == "2d20kl1"


def test_resume(monkeypatch):
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    start()
    assert wind().is_success and update(aloft=True).is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    first = fall(entry="acrobatics").json()["inspiration"]
    assert sheet(1).weather.aloft and not wind("calm").is_success
    server.rooms.clear()
    assert sheet(1).weather.aloft and not advance().is_success
    pending = fall(entry="acrobatics").json()["inspiration"]
    assert pending["id"] != first["id"]
    url = BASE + "/inspiration/" + pending["id"] + "?playerKey=player-1&dieIndex=0"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert not sheet(1).weather.aloft and not client.post(url).is_success
    assert advance().is_success
