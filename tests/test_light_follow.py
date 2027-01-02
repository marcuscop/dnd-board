"""Light follow-ups, SRD 5.2.1 pp. 16, 50, 89–91."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import AbilityScores, EquipmentSlot as Slot
from dnd_board.rules.equipment import EquipmentId as Id, equipment_item
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, start, turn
from test_martial_dc import monk
from test_unarmed_actions import BASE, client, party, room, sheet


def open_attack(monkeypatch, reverse=False, negative=False):
    monk()
    actor = room().party.members[0]
    if negative:
        actor.abilityScores = AbilityScores(12, 6, 10, 10, 14, 10)
    club, dagger = equipment_item(Id.CLUB), equipment_item(Id.DAGGER)
    club.slot, dagger.slot = (Slot.OFF_HAND, Slot.MAIN_HAND) if reverse else (Slot.MAIN_HAND, Slot.OFF_HAND)
    club.inventoryManaged = dagger.inventoryManaged = True
    actor.sheet.equipment = [club, dagger]
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda a,b: 1)
    result = client.post(FIRST + "/rolls/attack", params=dict(playerKey="player-1", attackId=club.id,
                         turnId=turn(), targets='["player-2"]'))
    assert result.is_success, result.text
    assert room().hit_points.get("player-2", 30) == 30
    monkeypatch.setattr("random.randint", lambda a,b: 15 if b == 20 else b)


def follow(option="martialDexterity", key="dagger", **kwargs):
    return client.post(FIRST + "/abilities/lightWeaponAttack/rolls/" + key,
                       params=dict(playerKey="player-1", turnId=turn(), **({"weaponOption": option} if option else {}), **kwargs))


@pytest.mark.parametrize("option,bonus,die,negative", [
    ("strength", 1, 4, False), ("dexterity", 4, 4, False), ("martialStrength", 1, 6, False),
    ("martialDexterity", 4, 6, False), ("martialThrowDexterity", -2, 6, True),
])
def test_roll(monkeypatch, option, bonus, die, negative):
    open_attack(monkeypatch, reverse=negative, negative=negative)
    ranged = dict(targets='["player-2"]', distanceFeet=10) if "Throw" in option else {}
    result = follow(option, **ranged)
    assert result.is_success, result.text
    roll = result.json()["roll"]
    assert roll["modifier"] == sheet(1).proficiencyBonus + bonus
    damage, = roll["damageComponents"]
    assert damage["dice"] == [die] and damage["total"] == die + min(0, bonus)
    if "Throw" in option:
        assert roll["attackRange"] == "ranged"
    assert follow(option, **ranged).status_code == 409


def test_eligibility(monkeypatch):
    open_attack(monkeypatch)
    assert follow(key="club").status_code == 404
    assert follow(key="unarmedStrike").status_code == 404
    assert follow("forged").status_code == 400
    assert advance().is_success
    assert advance().is_success
    assert follow().status_code == 404


@pytest.mark.parametrize("path", ["direct", "approval", "resolve", "inspiration"])
def test_checkpoint(monkeypatch, path):
    open_attack(monkeypatch)
    target = dict(targets='["player-3"]')
    if path == "approval":
        assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
        proposal = follow(**target).json()["proposal"]
        assert "Dexterity · Martial Arts 1d6" in proposal["label"]
        url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
        attempt = lambda: client.post(url, json={})
    elif path == "resolve":
        result = follow().json()["roll"]
        url = BASE + "/rolls/" + result["id"] + "/resolve?playerKey=dm&targetSheetId=player-3"
        attempt = lambda: client.post(url)
    elif path == "inspiration":
        room().resource_uses.setdefault("player-1", {})["heroicInspiration"] = 1
        server.save_room_to_disk(room())
        assert follow(**target).is_success
        url = BASE + "/inspiration/" + room().pending_inspiration.id + "?dieIndex=1&playerKey=player-1"
        attempt = lambda: client.post(url)
    else:
        attempt = lambda: follow(**target)
    checkpoint(monkeypatch, room(), attempt)
    assert room().hit_points["player-3"] == 24


@pytest.mark.parametrize("style,negative,die,expected", [
    (True, False, 6, 16), (True, True, 6, 10), (False, True, 1, 0), (False, True, 6, 10)
])
def test_critical(monkeypatch, style, negative, die, expected):
    from dnd_board.character_sheet import FightingStyleType
    open_attack(monkeypatch, negative=negative)
    if style:
        room().party.members[0].sheet.classes[0].fightingStyle = FightingStyleType.TWO_WEAPON_FIGHTING
        server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda a,b: 20 if b == 20 else die)
    result = follow(targets='["player-2"]')
    assert result.is_success, result.text
    assert room().hit_points.get("player-2", 30) == 30 - expected


def test_submerged_throw(monkeypatch):
    from test_underwater import water
    open_attack(monkeypatch)
    assert water(target=FIRST).is_success
    shot = lambda **kw: follow("martialThrowDexterity", targets='["player-2"]', **kw)
    assert shot().status_code == 409
    assert shot(distanceFeet=61).status_code == 409
    assert shot(distanceFeet=21).is_success
    assert room().hit_points.get("player-2", 30) == 30
    from dnd_board.rules.encounter import participant_state
    from dnd_board.rules.shared.resources import ResourceId
    actor = participant_state(room().encounter, "player-1")
    assert next(r.current for r in actor.resources if r.resource == ResourceId.BONUS_ACTION) == 0


def test_no_regrant(monkeypatch):
    open_attack(monkeypatch)
    assert follow(targets='["player-2"]').is_success
    view = client.get(FIRST + "?playerKey=player-1").json()["sheet"]
    for ability in view["abilities"]:
        if ability["id"] == "lightWeaponAttack":
            assert all(control["attackId"] != "club" for control in ability["controls"])


def test_two_clubs(monkeypatch):
    open_attack(monkeypatch)
    second = equipment_item(Id.CLUB)
    second.id, second.inventoryManaged, second.slot = "second-club", True, Slot.OFF_HAND
    room().party.members[0].sheet.equipment[1] = second
    server.save_room_to_disk(room())
    assert follow(key="club").status_code == 404
    assert follow(key=second.id).is_success


def test_bond(monkeypatch):
    from dnd_board.character_sheet import CharacterClassLevel, ClassType, Invocation
    open_attack(monkeypatch)
    actor = room().party.members[0].sheet
    actor.classes.append(CharacterClassLevel(ClassType.WARLOCK, 1))
    actor.invocations = [Invocation.PACT_OF_THE_BLADE]
    actor.pactWeaponId = "dagger"
    server.save_room_to_disk(room())
    assert follow("bond-throw-charisma-radiant-die8").status_code == 409
    result = follow("bond-throw-charisma-radiant-die6", targets='["player-2"]', distanceFeet=60)
    assert result.is_success, result.text
    roll = result.json()["roll"]
    assert roll["attackRange"] == "ranged" and roll["damageType"] == "radiant"
    assert roll["disadvantageSources"] == ["longRange"]
    assert roll["damageComponents"][0]["total"] == 6


def test_stale_approval(monkeypatch):
    open_attack(monkeypatch)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = follow(targets='["player-2"]').json()["proposal"]
    room().party.members[0].sheet.classes[-1].level = 5
    server.save_room_to_disk(room())
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={}).status_code == 409
    assert proposal["id"] in room().proposals


@pytest.mark.parametrize("weapon,option,style,total", [
    (Id.HAND_CROSSBOW, None, True, 10),
    (Id.DAGGER, "martialThrowDexterity", True, 10),
    (Id.DAGGER, "martialThrowDexterity", False, 6),
])
def test_missing_modifier(monkeypatch, weapon, option, style, total):
    from dnd_board.character_sheet import FightingStyleType, enum_key
    from dnd_board.rules.feats import GeneralFeatType, general_feat_feature
    open_attack(monkeypatch)
    actor = room().party.members[0].sheet
    if style:
        actor.classes[0].fightingStyle = FightingStyleType.TWO_WEAPON_FIGHTING
    actor.feats = [general_feat_feature(enum_key(GeneralFeatType.CROSSBOW_EXPERT))]
    item = equipment_item(weapon)
    item.inventoryManaged, item.slot = True, Slot.OFF_HAND
    actor.equipment[-1] = item
    if weapon == Id.HAND_CROSSBOW:
        actor.equipment.append(equipment_item(Id.BOLTS))
    server.save_room_to_disk(room())
    damage, = follow(option, key=item.id, targets='["player-2"]', distanceFeet=10).json()["roll"]["damageComponents"]
    assert damage["total"] == total
