"""SRD 5.2.1 pp. 15, 90–91, 190. Check the attack actually chosen."""
import json
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentSlot, WeaponProperty
from dnd_board.rules.equipment import EQUIPMENT_DEFINITIONS, EquipmentId as Weapon, equipment_item
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, condition, start, turn
from test_opportunity import react, remaining
from test_ready_attack import ACTOR, TARGET, left, prepare, strike
from test_unarmed_actions import BASE, client, party, room, sheet


def equip(weapon=Weapon.GLAIVE, index=0):
    slot = EquipmentSlot.MAIN_HAND if weapon in (Weapon.WHIP, Weapon.CLUB) else EquipmentSlot.TWO_HANDS
    room().party.members[index].sheet.equipment = [
        replace(equipment_item(weapon), slot=slot, inventoryManaged=True)]
    server.save_room_to_disk(room())


def attack(key, feet=None, target=TARGET):
    args = dict(playerKey=ACTOR, attackId=key)
    if room().encounter:
        args["turnId"] = turn()
    if target:
        args["targets"] = json.dumps([target])
    if feet is not None:
        args["distanceFeet"] = feet
    return client.post(FIRST + "/rolls/attack", params=args)


def test_inventory():
    assert {key for key, item in EQUIPMENT_DEFINITIONS.items() if WeaponProperty.REACH in (item.properties or ())} == {
        Weapon.GLAIVE, Weapon.HALBERD, Weapon.LANCE, Weapon.PIKE, Weapon.WHIP}


@pytest.mark.parametrize("weapon,key,limit", [
    (Weapon.CLUB, "club", 5), (Weapon.GLAIVE, "unarmedStrike", 5), (Weapon.WHIP, "whip", 10),
    (Weapon.GLAIVE, "glaive", 10), (Weapon.HALBERD, "halberd", 10),
    (Weapon.LANCE, "lance", 10), (Weapon.PIKE, "pike", 10),
])
def test_limit(monkeypatch, weapon, key, limit):
    equip(weapon)
    start()
    assert attack(key, -1).status_code == attack(key, limit + 1).status_code == 409
    assert attack(key, limit, target=None).status_code == 409
    assert left(ResourceId.ACTION) == 1 and not room().pending_rolls
    active = room()
    checkpoint(monkeypatch, active, lambda: attack(key, limit))
    result = active.roll_history[-1].resolution
    assert result.targetSheetId == TARGET and result.roll.reachFeet == limit
    assert result.roll.withinFiveFeet == (limit == 5) and not left(ResourceId.ACTION)


@pytest.mark.parametrize("feet,die", [(5, "2d20kh1"), (6, "2d20kl1"), (10, "2d20kl1")])
def test_prone(feet, die):
    equip()
    assert condition("prone", actor=2).is_success
    proposal = attack("glaive", feet).json()["proposal"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={}).is_success
    assert room().roll_history[-1].resolution.roll.die == die


def test_review(monkeypatch):
    equip()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    p = attack("glaive", 10).json()["proposal"]
    assert p["reachFeet"] == 10 and p["distanceFeet"] == 10
    url = BASE + "/proposals/" + p["id"] + "/approve?playerKey=dm"
    for invalid in (dict(targets=["player-3"]), dict(distanceFeet=11), dict(withinFiveFeet=True)):
        assert client.post(url, json=invalid).status_code == 409
    active = room()
    checkpoint(monkeypatch, active, lambda: client.post(url, json=dict(targets=["player-3"], distanceFeet=5)))
    result = active.roll_history[-1].resolution
    assert result.targetSheetId == "player-3" and result.roll.withinFiveFeet


def test_card(monkeypatch):
    equip()
    card = attack("unarmedStrike", target=None).json()["roll"]
    url = BASE + "/rolls/" + card["id"] + "/resolve?playerKey=dm&targetSheetId=" + TARGET
    assert client.post(url + "&withinFiveFeet=false").status_code == 409
    assert client.post(url + "&distanceFeet=6").status_code == 409
    checkpoint(monkeypatch, room(), lambda: client.post(url + "&distanceFeet=5"))


@pytest.mark.parametrize("action", ["grapple", "prone", "push"])
def test_control(action):
    equip(Weapon.WHIP)
    body = dict(action=action, target=TARGET, distanceFeet=6)
    url = FIRST + "/unarmed?playerKey=" + ACTOR
    assert client.post(url, json=body).status_code == 409 and not room().pending_save
    assert client.post(url, json=body | dict(distanceFeet=5)).is_success and room().pending_save


def test_ready(monkeypatch):
    equip()
    plan = prepare()
    def respond(feet):
        return strike(plan, attackId="glaive", withinFiveFeet=False, distanceFeet=feet)
    assert respond(11).status_code == respond(5).status_code == 409
    assert sheet(1).readied and left(ResourceId.REACTION)
    checkpoint(monkeypatch, room(), lambda: respond(10))
    assert not left(ResourceId.REACTION)


def test_opportunity(monkeypatch):
    equip(index=1)
    start()
    assert react(distanceFeet=6).status_code == 409
    assert react(attackId="glaive", leaves=False, distanceFeet=5).status_code == 409
    def swing(feet):
        return react(attackId="glaive", withinFiveFeet=False, distanceFeet=feet)
    assert swing(11).status_code == 409 and remaining()
    checkpoint(monkeypatch, room(), lambda: swing(10))
    assert not remaining()
