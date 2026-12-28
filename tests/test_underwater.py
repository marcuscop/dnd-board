"""Underwater recipients and environmental resistance, SRD 5.2.1 pp. 16–17."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import AbilityType, AttackAction, DamageType as D, DiceType, damage_after_defenses
from test_cast_payment import checkpoint
from test_unarmed_actions import BASE, client, party, room, sheet

TARGET = BASE + "/sheet/player-2"


def water(active=True, key="dm", target=TARGET):
    return client.post(target + "/underwater", params=dict(playerKey=key, active=active))


def test_submersion(monkeypatch):
    assert not sheet().underwater
    assert water(key="player-2").status_code == 403
    assert water(target=BASE + "/sheet/missing").status_code == 404
    assert not room().events
    checkpoint(monkeypatch, room(), water)
    assert sheet().underwater and not sheet(1).underwater
    assert water().status_code == 409 and len(room().events) == 1
    assert "Underwater" in client.get(BASE + "/events?playerKey=player-1").text
    assert not sheet().damageResistances
    checkpoint(monkeypatch, room(), lambda: water(False))
    assert not room().underwater and not sheet().underwater
    assert damage_after_defenses(9, D.FIRE, sheet()) == 9


def test_private_asset():
    room().tokens["hidden"] = replace(room().tokens["player-1"], id="hidden", kind=server.TokenKind.ASSET, owner="dm")
    target = BASE + "/sheet/hidden"
    assert water(target=target).is_success
    assert water(False, "player-1", target).status_code == 404
    assert "Underwater" not in client.get(BASE + "/events?playerKey=player-1").text
    assert "Underwater" in client.get(BASE + "/events?playerKey=dm").text


def test_order():
    assert water().is_success
    target = sheet()
    assert damage_after_defenses(9, D.FIRE, target) == 4
    assert damage_after_defenses(9, D.COLD, target) == 9
    assert damage_after_defenses(9, D.FIRE, target, 2) == 3
    assert damage_after_defenses(9, D.FIRE, target, ignores_resistance=True) == 9
    target.damageVulnerabilities = [D.FIRE]
    assert damage_after_defenses(9, D.FIRE, target) == 8
    target.damageImmunities = [D.FIRE]
    assert damage_after_defenses(9, D.FIRE, target) == 0


@pytest.mark.parametrize("keep", [False, True])
def test_defense_edit(keep):
    assert water().is_success
    path = TARGET + "/defenses/resistance/fire?playerKey=dm&active="
    assert client.post(path + "true").is_success
    assert damage_after_defenses(9, D.FIRE, sheet()) == 4
    if not keep:
        assert client.post(path + "false").is_success
        assert damage_after_defenses(9, D.FIRE, sheet()) == 4
    assert water(False).is_success
    server.rooms.clear()
    assert damage_after_defenses(9, D.FIRE, sheet()) == (4 if keep else 9)


def test_recipient_at_resolution(monkeypatch):
    room().party.members[0].sheet.attacks = [
        AttackAction("fire", "Fire", AbilityType.DEXTERITY, 1, DiceType.D10, damageType=D.FIRE)
    ]
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 9)
    roll = client.post(BASE + "/sheet/player-1/rolls/damage?playerKey=player-1&attackId=fire").json()["roll"]
    assert water().is_success
    result = client.post(BASE + "/rolls/" + roll["id"] + "/resolve?playerKey=dm&targetSheetId=player-2")
    resolution = result.json()["resolution"]
    assert resolution["targetHp"]["current"] == 26
    assert "Fire resistance" in resolution["outcome"]


@pytest.mark.parametrize("face,loss", [(5, 3), (20, 1)])
def test_save_spell(monkeypatch, face, loss):
    from test_shield import setup, WARD, guard, incoming

    caster = setup(monkeypatch, face=face)
    assert caster.post(WARD + "/underwater?playerKey=dm&active=true").is_success
    incoming(caster, "burningHands")
    assert guard().hp.current == 20 - loss


def test_pending_hit(monkeypatch):
    from test_shield import setup, WARD, guard, incoming, prompt_url

    caster = setup(monkeypatch, face=16)
    assert caster.post(WARD + "/underwater?playerKey=dm&active=true").is_success
    incoming(caster)
    prompt = prompt_url()
    assert caster.post(WARD + "/underwater?playerKey=dm&active=false").status_code == 409
    assert guard().underwater and prompt_url() == prompt
    assert caster.post(prompt + "shield-2").is_success
    assert guard().hp.current == 18


def test_level_change(monkeypatch):
    assert water().is_success
    checkpoint(monkeypatch, room(), lambda: client.post(TARGET + "/level?playerKey=dm&delta=-1"))
    assert sheet().underwater and damage_after_defenses(9, D.FIRE, sheet()) == 4


@pytest.mark.parametrize("weapon,swim,impeded", [
    ("club", False, True), ("club", True, False), ("dagger", False, False),
    ("unarmedStrike", False, False),
])
def test_melee(weapon, swim, impeded):
    from dnd_board.character_sheet import EquipmentSlot, MovementRate, SpeedMode

    config = room().party.members[1].sheet
    for item in config.equipment:
        item.inventoryManaged = True
        item.slot = EquipmentSlot.MAIN_HAND if item.id == weapon else EquipmentSlot.CARRIED
    if swim:
        config.specialSpeeds = [MovementRate(SpeedMode.SWIM, 20)]
    server.save_room_to_disk(room())
    assert water().is_success
    server.rooms.clear()
    path = TARGET + "/rolls/attack?playerKey=player-2&attackId=" + weapon
    roll = client.post(path).json()["roll"]
    assert bool(roll.get("d20Disadvantage")) == impeded
    assert len(roll["dice"]) == (2 if impeded else 1)
    if impeded:
        assert roll["disadvantageSources"] == ["underwater"]
        assert water(False).is_success
        assert not client.post(path).json()["roll"].get("d20Disadvantage")


@pytest.mark.parametrize("prone", [False, True])
def test_opportunity(prone):
    from test_opportunity import condition, react, start

    room().party.members[1].sheet.equipment[0].inventoryManaged = True
    server.save_room_to_disk(room())
    assert water().is_success
    start()
    if prone:
        assert condition("prone").is_success
    result = react(attackId="club").json()["resolution"]["roll"]
    assert result["d20Disadvantage"] and result["disadvantageSources"] == ["underwater"]
    assert bool(result.get("d20Advantage")) == prone
    assert len(result["dice"]) == (1 if prone else 2)


@pytest.mark.parametrize("components", [False, True])
def test_save_before_defenses(components):
    from dnd_board.character_sheet import (
        RollDamageComponent, SpellSaveOutcome, build_damage_roll_payload, resolved_damage_total_and_outcome,
    )

    assert water().is_success
    target = sheet()
    target.damageVulnerabilities = [D.FIRE]
    fire = RollDamageComponent(D.FIRE, [6], DiceType.D6, "d6", 0, [], 6)
    roll = replace(build_damage_roll_payload(sheet(1), "player-1", sheet(1).attacks[0]),
                   damageType=D.FIRE, total=6, damageSaveSucceeded=True, damageSaveOutcome=SpellSaveOutcome.HALF_DAMAGE,
                   damageComponents=[fire] if components else None)
    total, outcome = resolved_damage_total_and_outcome(roll, target)
    assert total == 2 and all(term in outcome for term in ("Fire", "resistance", "vulnerability"))
