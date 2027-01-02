"""SRD 5.2.1 pp. 15–16, 90. Bind distance to the chosen attack and target."""
import json
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentSlot, MovementRate, SpeedMode
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, start, turn
from test_ready_attack import ACTOR, TARGET, left, prepare, strike
from test_unarmed_actions import BASE, client, party, room, sheet
from test_underwater import water


def setup(weapon=EquipmentId.DAGGER):
    config = room().party.members[0].sheet
    slot = EquipmentSlot.MAIN_HAND if weapon == EquipmentId.DAGGER else EquipmentSlot.TWO_HANDS
    config.equipment = [replace(equipment_item(weapon), slot=slot, inventoryManaged=True)]
    if weapon == EquipmentId.SHORTBOW:
        config.equipment.append(equipment_item(EquipmentId.ARROWS, quantity=4))
    config.specialSpeeds = [MovementRate(SpeedMode.SWIM, 30)]
    server.save_room_to_disk(room())
    assert water(target=FIRST).is_success


def attack(feet, **kw):
    args = dict(playerKey=ACTOR, attackId="dagger", weaponOption="throwStrength", targets=json.dumps([TARGET]),
                turnId=turn() if room().encounter else None, distanceFeet=feet)
    return client.post(FIRST + "/rolls/attack", params={k: v for k, v in (args | kw).items() if v is not None})


@pytest.mark.parametrize("weapon,key,normal,maximum", [
    (EquipmentId.DAGGER, "dagger", 20, 60), (EquipmentId.SHORTBOW, "shortbow", 80, 320),
])
def test_range(monkeypatch, weapon, key, normal, maximum):
    setup(weapon)
    start()
    opts = dict(attackId=key, weaponOption="throwDexterity" if key == "dagger" else None)
    for feet in (None, -1, maximum + 1):
        assert attack(feet, **opts).status_code == 409
    assert attack(normal, targets=None, **opts).status_code == 409
    assert left(ResourceId.ACTION) == 1
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    checkpoint(monkeypatch, room(), lambda: attack(normal, **opts))
    assert not left(ResourceId.ACTION)
    assert not room().selection
    monkeypatch.setattr("random.randint", lambda *_: pytest.fail("automatic miss rolled dice"))
    active = room()
    checkpoint(monkeypatch, active, lambda: attack(maximum, **opts))
    resolution = active.roll_history[-1].resolution
    assert resolution.targetSheetId == TARGET and resolution.roll.attackHit is False
    assert not resolution.roll.dice and not resolution.roll.damageComponents
    assert not room().pending_rolls and not room().selection
    assert any("automatic miss" in event.summary for event in room().events)
    assert attack(maximum, **opts).status_code == 409


def test_throw(monkeypatch):
    setup()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert attack(6, weaponOption="strength").status_code == 409
    assert attack(5, weaponOption="strength").is_success
    assert not attack(None, weaponOption="strength").json()["roll"].get("d20Disadvantage")
    assert attack(20).json()["roll"]["disadvantageSources"] == ["underwater"]
    assert len(room().roll_history[-1].resolution.roll.dice) == 2
    assert attack(21).json()["roll"]["attackHit"] is False
    assert water(False, target=FIRST).is_success
    assert attack(None).status_code == 409
    assert not attack(20).json()["roll"].get("d20Disadvantage")


def test_readied(monkeypatch):
    setup()
    plan = prepare()
    def respond(distance, close=False):
        return strike(plan, attackId="dagger", weaponOption="throwStrength",
                      withinFiveFeet=close, distanceFeet=distance)
    assert respond(61).status_code == respond(35, True).status_code == 409
    assert left(ResourceId.REACTION) == 1 and sheet(1).readied
    active = room()
    checkpoint(monkeypatch, active, lambda: respond(21))
    assert active.roll_history[-1].resolution.roll.attackHit is False
    assert not left(ResourceId.REACTION) and not sheet(1).readied


def test_review(monkeypatch):
    setup()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = attack(20).json()["proposal"]
    assert proposal["ranges"] == [20, 60] and proposal["distanceFeet"] == 20
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json=dict(targets=["player-3"])).status_code == 409
    assert client.post(url, json=dict(distanceFeet=61)).status_code == 409
    assert client.post(url, json=dict(distanceFeet=20, withinFiveFeet=True)).status_code == 409
    assert water(False, target=FIRST).is_success
    assert client.post(url, json={}).status_code == 409
    assert water(target=FIRST).is_success
    active = room()
    checkpoint(monkeypatch, active, lambda: client.post(url, json=dict(distanceFeet=24, targets=["player-3"])))
    assert active.roll_history[-1].resolution.targetSheetId == "player-3"
    assert client.post(url, json={}).status_code == 404


def test_inspiration(monkeypatch):
    from test_ready_attack import retry

    setup()
    room().resource_uses.setdefault(ACTOR, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    assert attack(21).is_success and not room().pending_inspiration
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    assert attack(20).is_success and room().pending_inspiration
    pending = room().pending_inspiration
    assert len(pending.roll.dice) == 2 and room().selection.remaining == [TARGET]
    assert water(False, target=FIRST).status_code == 409
    active = room()
    url = BASE + "/inspiration/" + pending.id + "?playerKey=" + ACTOR + "&dieIndex=0"
    retry(monkeypatch, lambda: client.post(url))
    assert not active.selection and not active.pending_rolls
    assert active.roll_history[-1].resolution.targetSheetId == TARGET
    assert client.post(url).status_code == 404


def test_prone(monkeypatch):
    from test_dodge import condition

    setup()
    assert condition("prone", actor=2).is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    for distance, count in [(5, 1), (6, 2)]:
        assert attack(distance).is_success
        roll = room().roll_history[-1].resolution.roll
        assert len(roll.dice) == count and roll.d20Disadvantage


def test_bond(monkeypatch):
    from test_weapon_bonds import setup as pact, change, config, PATH, OTHER

    caster = pact(monkeypatch)
    assert change(caster).is_success
    assert caster.post(PATH + "/underwater?playerKey=dm&active=true").is_success
    params = dict(attackId=config().pactWeaponId, playerKey=ACTOR, weaponOption="bond-throw-charisma-radiant",
                  targets=json.dumps([OTHER]))
    path = PATH + "/rolls/attack"
    assert caster.post(path, params=params).status_code == 409
    assert not caster.post(path, params=params | dict(distanceFeet=21)).json()["roll"]["attackHit"]
    assert caster.post(path, params=params | dict(distanceFeet=20)).json()["roll"]["disadvantageSources"] == ["underwater"]


def test_readied_normal(monkeypatch):
    setup()
    plan = prepare()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    result = strike(plan, attackId="dagger", weaponOption="throwStrength", withinFiveFeet=False, distanceFeet=20)
    roll = result.json()["resolution"]["roll"]
    assert roll["disadvantageSources"] == ["underwater"] and len(roll["dice"]) == 2


@pytest.mark.parametrize("feet", [80, 81])
def test_true_strike(monkeypatch, feet):
    from dnd_board.character_sheet import CharacterClassLevel, ClassType, SpellId, SpellSource
    from test_spell_sources import PATH, setup_caster, grant, live, start_turns

    caster = setup_caster([grant(SpellId.TRUE_STRIKE, SpellSource.WIZARD)])
    game, _ = live()
    config = game.party.members[0].sheet
    config.classes = [CharacterClassLevel(ClassType.FIGHTER, 1), CharacterClassLevel(ClassType.WIZARD, 3)]
    config.equipment = [replace(equipment_item(EquipmentId.SHORTBOW), slot=EquipmentSlot.TWO_HANDS, inventoryManaged=True)]
    config.equipment.append(equipment_item(EquipmentId.ARROWS))
    start_turns(caster)
    assert caster.post(PATH + "/underwater?playerKey=dm&active=true").is_success
    path = PATH + "/spells/trueStrike/rolls/weapon-attack"
    args = dict(playerKey=ACTOR, equipmentInstanceId="shortbow", choiceIndex=0, turnId=live()[0].encounter.turnId)
    assert caster.post(path, params=args).status_code == 409
    args["targets"] = json.dumps([TARGET])
    assert caster.post(path, params=args | dict(distanceFeet=321)).status_code == 409
    active = live()[0]
    monkeypatch.setattr("random.randint", lambda *_: 1 if feet == 80 else pytest.fail("automatic spell miss rolled dice"))
    checkpoint(monkeypatch, active, lambda: caster.post(path, params=args | dict(distanceFeet=feet)))
    result = active.roll_history[-1].resolution
    assert result.targetSheetId == TARGET and result.roll.attackHit is False
    assert len(result.roll.dice) == (2 if feet == 80 else 0)
    assert not active.selection and not active.pending_rolls
    assert caster.post(path, params=args | dict(distanceFeet=feet)).status_code == 409


@pytest.mark.parametrize("feet", [30, 31])
def test_light(monkeypatch, feet):
    setup()
    bow = replace(equipment_item(EquipmentId.HAND_CROSSBOW), slot=EquipmentSlot.OFF_HAND, inventoryManaged=True)
    room().party.members[0].sheet.equipment.extend([bow, equipment_item(EquipmentId.BOLTS)])
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert attack(21).is_success
    assert client.post(FIRST + "/equipment/dagger/slot?playerKey=player-1&slot=carried").is_success
    assert any(a.id == "lightWeaponAttack" for a in sheet(1).abilities)
    url = FIRST + "/abilities/lightWeaponAttack/rolls/" + bow.id
    args = dict(playerKey=ACTOR, turnId=turn())
    assert client.post(url, params=args).status_code == 409
    args["targets"] = json.dumps([TARGET])
    assert client.post(url, params=args | dict(distanceFeet=121)).status_code == 409
    assert left(ResourceId.BONUS_ACTION) == 1
    active = room()
    checkpoint(monkeypatch, active, lambda: client.post(url, params=args | dict(distanceFeet=feet)))
    assert not left(ResourceId.BONUS_ACTION)
    roll = active.roll_history[-1].resolution.roll
    assert len(roll.dice) == (2 if feet == 30 else 0)
    assert not roll.attackHit and not active.selection


@pytest.mark.parametrize("distance,enemy", [(5, TARGET), (6, "player-3")])
def test_close_enemy(monkeypatch, distance, enemy):
    setup()
    result = attack(distance, reviewSight=True)
    key = result.json()["proposal"]["id"]
    path = BASE + "/proposals/" + key + "/approve?playerKey=dm"
    ruling = dict(targets=[TARGET], targetSight="seen", defenderSeesAttacker=True)
    if distance > 5:
        assert client.post(path, json=dict(**ruling, nearbyEnemy=TARGET)).status_code == 409
    active = room()
    checkpoint(monkeypatch, active, lambda: client.post(path, json=dict(**ruling, nearbyEnemy=enemy)))
    roll = active.roll_history[-1].resolution.roll
    assert roll.disadvantageSources and roll.die == "2d20kl1"
    assert any(part.source == "Nearby enemy" for part in roll.modifierBreakdown)


@pytest.mark.parametrize("observer", ["player-3", TARGET])
def test_readied_enemy(monkeypatch, observer):
    from dnd_board.character_sheet import ConditionType
    setup()
    assert water(False, target=FIRST).is_success
    plan = prepare()
    if observer == TARGET:
        room().condition_overrides[ACTOR] = [ConditionType.INVISIBLE]
        server.save_room_to_disk(room())

    def respond(key):
        return strike(plan, key=key, attackId="dagger", weaponOption="throwStrength",
                      withinFiveFeet=observer == TARGET, distanceFeet=5 if observer == TARGET else 10, nearbyEnemy=observer)
    assert respond(ACTOR).status_code == 409 and left(ResourceId.REACTION)
    active = room()
    checkpoint(monkeypatch, active, lambda: respond("dm"))
    assert active.roll_history[-1].resolution.roll.die == "2d20kl1"
    assert not left(ResourceId.REACTION)
