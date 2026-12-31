"""SRD 5.2.1 pp. 16, 50, 90–91, 185, 190."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityType, AttackActionType, AttackRangeType, CharacterClassLevel, ClassType,
    EquipmentSlot, attack_roll_with_critical_damage, build_combined_attack_roll_payload,
    effective_attack_action, enum_key,
)
from dnd_board.rules.equipment import EquipmentId as Id, equipment_item
from test_cast_payment import checkpoint
from test_dodge import FIRST, start
from test_martial_dc import monk
from test_opportunity import react, remaining
from test_ready_attack import prepare, retry, strike
from test_unarmed_actions import BASE, client, party, room, sheet


def equip(key, slot=EquipmentSlot.MAIN_HAND, i=1):
    item = equipment_item(key)
    item.slot = slot
    item.inventoryManaged = True
    room().party.members[i-1].sheet.equipment = [item]
    server.save_room_to_disk(room())
    return item.id


def attack(actor, key="unarmedStrike"):
    return next(a for a in actor.attacks if a.id == key)


def roll(option, key="unarmedStrike", path="attack", **extra):
    return client.post(FIRST+"/rolls/"+path, params=dict(
        playerKey="player-1", attackId=key, weaponOption=option, **extra))


@pytest.mark.parametrize("level,die", [(1,6),(4,6),(5,8),(10,8),(11,10),(16,10),(17,12)])
def test_progression(level, die, monkeypatch):
    monk()
    config = room().party.members[0].sheet
    config.classes = [CharacterClassLevel(ClassType.MONK, level), CharacterClassLevel(ClassType.FIGHTER, 1)]
    server.save_room_to_disk(room())
    actor = sheet(1)
    monkeypatch.setattr("random.randint", lambda low, high: high)
    for option, mod, base in [("strength",1,1), ("dexterity",4,1),
                              ("martialStrength",1,die), ("martialDexterity",4,die)]:
        result = build_combined_attack_roll_payload(actor, actor.owner, attack(actor), option)
        assert result.modifier == actor.proficiencyBonus + mod
        damage, = result.damageComponents
        assert damage.total == base + mod
        assert damage.dice == ([] if base == 1 else [die])
        critical = attack_roll_with_critical_damage(result)
        assert critical.damageComponents[0].total == (1 if base == 1 else 2*die) + mod


@pytest.mark.parametrize("item,slot,normal", [
    (Id.QUARTERSTAFF, EquipmentSlot.TWO_HANDS, 8), (Id.GREATCLUB, EquipmentSlot.TWO_HANDS, 8),
    (Id.SCIMITAR, EquipmentSlot.MAIN_HAND, 6), (Id.DAGGER, EquipmentSlot.OFF_HAND, 4),
])
def test_weapon(item, slot, normal, monkeypatch):
    monk()
    key = equip(item, slot)
    actor = sheet(1)
    weapon = attack(actor, key)
    assert effective_attack_action(actor, weapon, "dexterity").damageDiceType.value == normal
    assert len({o.id for o in weapon.weaponAttackOptions}) == len(weapon.weaponAttackOptions)
    monkeypatch.setattr("random.randint", lambda low, high: high)
    damage = roll("martialDexterity", key, "damage").json()["roll"]
    assert damage["total"] == 10 and damage["dice"] == [6]
    assert damage["damageType"] == enum_key(weapon.damageType)


def test_thrown():
    monk()
    key = equip(Id.SPEAR)
    actor = sheet(1)
    option = "martialThrowDexterity"
    result = effective_attack_action(actor, attack(actor, key), option)
    assert result.ability == AbilityType.DEXTERITY and result.attackRange == AttackRangeType.RANGED
    assert result.attackType == AttackActionType.THROWN_WEAPON
    view = client.get(FIRST+"?playerKey=player-1").json()["sheet"]
    weapon = next(a for a in view["attacks"] if a["id"] == key)
    assert option in {o["id"] for o in weapon["readyOptions"]}
    assert option not in {o["id"] for o in weapon["opportunityOptions"]}


@pytest.mark.parametrize("item", [Id.HAND_CROSSBOW, Id.RAPIER, Id.SENTINEL_SHIELD])
def test_denied(item):
    assert roll("martialStrength").status_code == 400
    monk()
    key = equip(item)
    assert roll("martialDexterity").status_code == 400
    assert roll("dexterity", path="damage").status_code == 400
    if item != Id.SENTINEL_SHIELD:
        assert roll("martialStrength", key).status_code == 400
    assert not room().pending_rolls


def test_approval(monkeypatch):
    monk()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = roll("martialDexterity", targets='["player-2"]').json()["proposal"]
    assert "Dexterity · Martial Arts 1d6" in proposal["label"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    equip(Id.RAPIER)
    approve = lambda: client.post(url, json={})
    assert approve().status_code in (400,409) and not room().pending_rolls
    equip(Id.CLUB)
    monkeypatch.setattr("random.randint", lambda a,b: 15 if b == 20 else 3)
    checkpoint(monkeypatch, room(), approve)
    assert room().hit_points["player-2"] == 23


@pytest.mark.parametrize("ready", [True, False])
def test_reaction(monkeypatch, ready):
    monk(1 if ready else 2)
    monkeypatch.setattr("random.randint", lambda a,b: 15 if b == 20 else 2)
    if ready:
        plan = prepare()
        retry(monkeypatch, lambda: strike(plan, attackId="unarmedStrike", weaponOption="martialDexterity"))
        assert not sheet(1).readied
    else:
        start()
        checkpoint(monkeypatch, room(), lambda: react(weaponOption="martialDexterity"))
        assert not remaining()
    assert room().hit_points["player-2" if ready else "player-1"] == 24


def test_bond(monkeypatch):
    import test_weapon_bonds as bonds
    user = bonds.setup(monkeypatch)
    bonds.config().classes.append(CharacterClassLevel(ClassType.MONK, 1))
    assert bonds.change(user).is_success
    key = bonds.config().pactWeaponId
    view = user.get(bonds.PATH + "?playerKey=player-1").json()["sheet"]
    options = next(a for a in view["attacks"] if a["id"] == key)["weaponAttackOptions"]
    choice = "bond-throw-charisma-radiant-die6"
    assert next(o for o in options if o["id"] == choice)["damageDie"] == "1d6"
    result = bonds.attack(user, key, choice)
    assert result["attackRange"] == "ranged" and result["damageType"] == "radiant"


@pytest.mark.parametrize("path", ["attack", "damage", "inspiration", "resolve"])
def test_direct(monkeypatch, path):
    monk()
    start()
    stamp = room().encounter.turnId
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 2)
    if path == "inspiration":
        room().resource_uses.setdefault("player-1", {})["heroicInspiration"] = 1
        server.save_room_to_disk(room())
        assert roll("martialDexterity", turnId=stamp).is_success
        url = BASE + "/inspiration/" + room().pending_inspiration.id + "?dieIndex=1&playerKey=player-1"
        attempt = lambda: client.post(url)
    elif path == "resolve":
        result = roll("martialDexterity", turnId=stamp).json()["roll"]
        url = BASE + "/rolls/" + result["id"] + "/resolve?playerKey=dm&targetSheetId=player-2"
        attempt = lambda: client.post(url)
    else:
        attempt = lambda: roll("martialDexterity", path=path, turnId=stamp)
    checkpoint(monkeypatch, room(), attempt)
    if path == "resolve":
        assert room().hit_points["player-2"] == 24
