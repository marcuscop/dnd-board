"""SRD 5.2.1 pp. 15, 190. The standard Unarmed Strike has no damage die."""
import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, AttackAction, AttackActionType, CharacterClassLevel, ClassType, ConditionType,
    DamageType, DiceType, EquipmentSlot, FightingStyleType, PartyManifest, PartyMemberConfig,
    PartyMemberSheet, attack_roll_with_critical_damage, build_combined_attack_roll_payload,
    build_damage_roll_payload,
)
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.shared.inspiration import options


BASE = "/api/rooms/unarmed-training"


def fighter(strength, attacks=None):
    room = server.get_or_create_room("unarmed-training")
    club = equipment_item(EquipmentId.CLUB)
    club.slot = EquipmentSlot.MAIN_HAND
    config = PartyMemberSheet(
        classes=[CharacterClassLevel(ClassType.FIGHTER, 5, fightingStyle=FightingStyleType.DUELING)],
        attacks=attacks, equipment=[club],
    )
    room.party = PartyManifest(members=[
        PartyMemberConfig(id="player-1", name="Brawler", abilityScores=AbilityScores(strength, 18, 10, 10, 10, 10),
                          maxHp=20, sheet=config),
        PartyMemberConfig(id="player-2", name="Target", abilityScores=AbilityScores(10, 10, 10, 10, 10, 10), maxHp=20),
    ])
    server.save_room_to_disk(room)
    server.rooms.clear()
    room = server.get_or_create_room("unarmed-training")
    return server.token_to_sheet(room.tokens["player-1"], room.id)


@pytest.mark.parametrize("strength,hit,damage", [(16, 6, 4), (10, 3, 1), (8, 2, 0), (4, 0, 0)])
def test_standard_unarmed_damage_without_dice(monkeypatch, strength, hit, damage):
    sheet = fighter(strength)
    strike, = [a for a in sheet.attacks if a.attackType == AttackActionType.UNARMED_STRIKE]
    assert strike.damageDie == "1" and strike.damageType == DamageType.BLUDGEONING
    calls = []
    monkeypatch.setattr("random.randint", lambda low, high: calls.append(high) or high)
    direct = build_damage_roll_payload(sheet, sheet.owner, strike)
    assert direct.total == damage and direct.dice == [] and options(direct) == []
    attack = build_combined_attack_roll_payload(sheet, sheet.owner, strike)
    assert attack.modifier == hit and len(options(attack)) == 1
    critical = attack_roll_with_critical_damage(attack)
    assert critical.criticalHit
    component, = critical.damageComponents
    assert component.total == damage and component.dice == [] and component.die == "Fixed"
    assert calls == [20]


@pytest.mark.parametrize("conditions,hp", [([], 16), ([ConditionType.ENLARGED], 8)])
def test_unarmed_critical_applies_flat_damage_after_reload(monkeypatch, conditions, hp):
    fighter(16)
    server.get_or_create_room("unarmed-training").condition_overrides["player-1"] = conditions
    client = TestClient(server.app)
    monkeypatch.setattr("random.randint", lambda low, high: high)
    url = BASE + "/sheet/player-1/rolls/attack?attackId=unarmedStrike&playerKey="
    assert client.post(url + "player-2").status_code == 403
    roll = client.post(url + "player-1").json()["roll"]
    response = client.post(BASE + "/rolls/" + roll["id"] + "/resolve?playerKey=dm&targetSheetId=player-2")
    assert response.is_success, response.text
    assert response.json()["resolution"]["targetHp"]["current"] == hp
    server.rooms.clear()
    assert client.get(BASE + "/sheet/player-2?playerKey=dm").json()["sheet"]["hp"]["current"] == hp


def test_explicit_unarmed_attack_keeps_its_own_ability_and_die():
    override = AttackAction("special", "Special", AbilityType.DEXTERITY, 1, DiceType.D6,
                            attackType=AttackActionType.UNARMED_STRIKE, damageType=DamageType.BLUDGEONING)
    sheet = fighter(10, [override])
    strike, = sheet.attacks
    assert strike.id == "special" and strike.ability == AbilityType.DEXTERITY and strike.damageDie == "1d6"


def test_critical_doubles_bonus_damage_dice_on_a_fixed_strike(monkeypatch):
    from dnd_board.application.resolution_service import _offer_critical_damage
    from dnd_board.rules.shared.inspiration import reroll

    sheet = fighter(16)
    sheet.conditions = [ConditionType.ENLARGED]
    strike, = [a for a in sheet.attacks if a.attackType == AttackActionType.UNARMED_STRIKE]
    monkeypatch.setattr("random.randint", lambda low, high: high)
    attack = build_combined_attack_roll_payload(sheet, sheet.owner, strike)
    assert attack.damageComponents[0].total == 8
    critical = attack_roll_with_critical_damage(attack)
    assert critical.damageComponents[0].total == critical.effectInputs.amounts[0].amount == 12
    offer = _offer_critical_damage(sheet, attack, critical)
    _, choice = next(offer)
    assert [option["sides"] for option in options(choice)] == [4]
    monkeypatch.setattr("random.randint", lambda low, high: low)
    with pytest.raises(StopIteration) as done:
        offer.send(reroll(choice, 0))
    result = done.value.value
    part, = result.damageComponents
    assert part.total == result.effectInputs.amounts[0].amount == 9
    assert [entry.dice for entry in part.modifierBreakdown if entry.dice] == [[4], [1]]


def test_negative_strength_floor_is_recomputed_for_bonus_dice_and_rerolls(monkeypatch):
    from dnd_board.application.resolution_service import _offer_critical_damage
    from dnd_board.rules.shared.inspiration import reroll

    sheet = fighter(2)  # raw base damage 1 - 4 = -3
    sheet.conditions = [ConditionType.ENLARGED]
    strike, = [a for a in sheet.attacks if a.attackType == AttackActionType.UNARMED_STRIKE]
    monkeypatch.setattr("random.randint", lambda low, high: high if high == 20 else low)
    direct = build_damage_roll_payload(sheet, sheet.owner, strike)
    attack = build_combined_attack_roll_payload(sheet, sheet.owner, strike)
    assert direct.total == attack.damageComponents[0].total == 0
    monkeypatch.setattr("random.randint", lambda low, high: high)
    assert reroll(direct, 0).total == 1
    changed = reroll(attack, 1)
    assert changed.damageComponents[0].total == changed.effectInputs.amounts[0].amount == 1
    critical = attack_roll_with_critical_damage(attack)
    assert critical.damageComponents[0].total == critical.effectInputs.amounts[0].amount == 2
    offer = _offer_critical_damage(sheet, attack, critical)
    _, choice = next(offer)
    assert len(options(choice)) == 1
    monkeypatch.setattr("random.randint", lambda low, high: low)
    with pytest.raises(StopIteration) as done:
        offer.send(reroll(choice, 0))
    final = done.value.value
    assert final.damageComponents[0].total == final.effectInputs.amounts[0].amount == 0
    assert sum(mod.value for mod in final.damageComponents[0].modifierBreakdown) == 0
