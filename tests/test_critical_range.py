"""SRD 5.2.1 pp. 7, 16, 49. Score criticals on the retained attack face."""
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.application.resolution_service import runtime_attack_roll_for_effect
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, AttackAction, AttackActionType, AttackRangeType, CharacterClassLevel, ClassType, ConditionType, DiceType,
    PartyManifest, PartyMemberConfig, PartyMemberSheet, SpellId, WeaponProperty, build_attack_roll_payload,
    build_spell_attack_roll_payload,
)
from dnd_board.rules.classes.fighter.base import FighterSubclassType
from dnd_board.rules.shared.character_effects import attack_hits, attack_scores_critical
from dnd_board.rules.shared.effects import AttackRoll, AttackRollType, EffectNodeId
from dnd_board.rules.shared.inspiration import reroll
from dnd_board.rules.spells import wizard_spell_entry


BASE = "/api/rooms/critical-range"


def fighters(level, champion=True, ac=40, ranged=False, reach=False):
    room = server.get_or_create_room("critical-range")
    subclass = FighterSubclassType.CHAMPION if champion else None
    room.party = PartyManifest(members=[
        PartyMemberConfig(id="player-1", name="Attacker", maxHp=30,
            abilityScores=AbilityScores(16, 12, 10, 10, 10, 10),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, level, subclass=subclass)],
                                   attacks=[AttackAction("axe", "Axe", AbilityType.STRENGTH, 1, DiceType.D8,
                                       properties=[WeaponProperty.REACH] if reach else None,
                                       attackRange=AttackRangeType.RANGED if ranged else AttackRangeType.MELEE)])),
        PartyMemberConfig(id="player-2", name="Target", maxHp=30,
            abilityScores=AbilityScores(10, 10, 10, 10, 10, 10), sheet=PartyMemberSheet(armorClass=ac)),
    ])
    server.save_room_to_disk(room)
    server.rooms.clear()
    room = server.get_or_create_room("critical-range")
    return server.token_to_sheet(room.tokens["player-1"], room.id)


@pytest.mark.parametrize("level,champion,face,critical", [
    (3, True, 19, True), (14, True, 18, False), (15, True, 18, True),
    (20, True, 17, False), (20, False, 19, False), (1, False, 20, True),
])
def test_weapon_range_through_resolution_and_reload(monkeypatch, level, champion, face, critical):
    fighters(level, champion)
    client = TestClient(server.app)
    monkeypatch.setattr("random.randint", lambda a, b: face if b == 20 else 4)
    roll = client.post(BASE + "/sheet/player-1/rolls/attack?attackId=axe&playerKey=player-1").json()["roll"]
    result = client.post(f"{BASE}/rolls/{roll['id']}/resolve?targetSheetId=player-2&playerKey=dm").json()["resolution"]
    assert "attackHit" not in roll or roll["attackHit"] is None
    # Against AC 40 only critical hits connect in this fixture.
    assert result["roll"]["attackHit"] is critical
    assert result["hitPointsLost"] == (11 if critical else 0)
    assert result["roll"]["criticalHit"] is critical
    assert result["roll"]["damageComponents"][0]["dice"] == ([4, 4] if critical else [4])
    server.rooms.clear()
    hp = client.get(BASE + "/sheet/player-2?playerKey=dm").json()["sheet"]["hp"]
    assert hp["current"] == (19 if critical else 30)


def test_unarmed_and_spell_scope(monkeypatch):
    source = fighters(15)
    target = server.token_to_sheet(server.rooms["critical-range"].tokens["player-2"], "critical-range")
    monkeypatch.setattr("random.randint", lambda a, b: 18)
    spell = build_spell_attack_roll_payload(source, source.owner, wizard_spell_entry(SpellId.FIRE_BOLT))
    assert not attack_scores_critical(spell) and not attack_hits(spell, 40)
    for kind in (AttackRollType.SPELL, AttackRollType.WEAPON):
        roll = runtime_attack_roll_for_effect(spell, source, target, EffectNodeId((1,)), AttackRoll(kind))
        assert attack_scores_critical(roll) is (kind == AttackRollType.WEAPON)
    unarmed = replace(source.attacks[0], attackType=AttackActionType.UNARMED_STRIKE)
    assert attack_scores_critical(build_attack_roll_payload(source, source.owner, unarmed))


def test_retained_face_and_inspiration(monkeypatch):
    source = fighters(3)
    roll = build_attack_roll_payload(source, source.owner, source.attacks[0])
    pair = replace(roll, dice=[19, 1], die="2d20kl1", total=100)
    assert not attack_hits(pair, 1)
    assert attack_scores_critical(replace(pair, die="2d20kh1"))
    monkeypatch.setattr("random.randint", lambda a, b: 19)
    changed = reroll(pair, 1)
    assert changed.criticalHit and attack_hits(changed, 40)
    monkeypatch.setattr("random.randint", lambda a, b: 12)
    assert not reroll(changed, 0).criticalHit


@pytest.mark.parametrize("condition,close,face,ac,expected", [
    (ConditionType.PARALYZED, True, 10, 10, 19),
    (ConditionType.UNCONSCIOUS, True, 10, 10, 19),
    (ConditionType.UNCONSCIOUS, False, 10, 10, 23),
    (ConditionType.STUNNED, True, 10, 10, 23),
    (ConditionType.PARALYZED, True, 10, 40, 30),
    (ConditionType.PARALYZED, True, 1, 1, 30),
])
def test_close_range_converts_hits_only(monkeypatch, condition, close, face, ac, expected):
    fighters(1, False, ac, ranged=True)
    room = server.rooms["critical-range"]
    room.condition_overrides["player-2"] = [condition]
    client = TestClient(server.app)
    target = client.get(BASE + "/sheet/player-2?playerKey=dm").json()["sheet"]
    assert target["criticalOnCloseHit"] is (condition != ConditionType.STUNNED)
    monkeypatch.setattr("random.randint", lambda a, b: face if b == 20 else 4)
    roll = client.post(BASE + "/sheet/player-1/rolls/attack?attackId=axe&playerKey=player-1").json()["roll"]
    result = client.post(f"{BASE}/rolls/{roll['id']}/resolve?targetSheetId=player-2&playerKey=dm&withinFiveFeet={close}").json()["resolution"]
    assert result["targetHp"]["current"] == expected
    assert result["roll"]["criticalHit"] is (expected == 19)


def test_close_hit_at_zero_and_preserved_card(monkeypatch):
    fighters(1, False, 10, reach=True)
    client = TestClient(server.app)
    assert client.post(BASE + "/sheet/player-2/hp?playerKey=dm", json={"current": 0}).is_success
    monkeypatch.setattr("random.randint", lambda a, b: 14 if b == 20 else 2)
    roll = client.post(BASE + "/sheet/player-1/rolls/attack?attackId=axe&playerKey=player-1").json()["roll"]
    url = f"{BASE}/rolls/{roll['id']}/resolve?targetSheetId=player-2&playerKey=dm"
    assert client.post(url + "&preserveRoll=true&withinFiveFeet=true").json()["resolution"]["roll"]["criticalHit"]
    assert client.get(BASE + "/sheet/player-2?playerKey=dm").json()["sheet"]["deathSaves"]["failures"] == 2
    assert client.post(url).status_code == 409
    assert not client.post(url + "&withinFiveFeet=false").json()["resolution"]["roll"]["criticalHit"]
    server.rooms.clear()
    assert "dead" in client.get(BASE + "/sheet/player-2?playerKey=dm").json()["sheet"]["conditions"]


@pytest.mark.parametrize("face,close,failures", [(20, False, 2), (12, True, 2), (12, False, 1)])
def test_nested_damage_at_zero(monkeypatch, face, close, failures):
    from dnd_board.character_sheet import DamageType, RollResolutionMode, roll_payload_to_dict
    from dnd_board.rules.shared.effects import ApplyEffect, AttackRollEffect, DamageEffect, DiceAmount

    source = fighters(3, True, 10)
    client = TestClient(server.app)
    assert client.post(BASE + "/sheet/player-2/hp?playerKey=dm", json={"current": 0}).is_success
    trigger = replace(
        build_attack_roll_payload(source, source.owner, source.attacks[0]),
        resolution=RollResolutionMode.NONE, dice=[], die="", total=0,
        pendingEffect=AttackRollEffect(AttackRoll(AttackRollType.SPELL, AbilityType.INTELLIGENCE),
            onHit=ApplyEffect(DamageEffect(DiceAmount(1, DiceType.D4), DamageType.FIRE))),
    )
    assert roll_payload_to_dict(trigger)["containsAttack"]
    server.rooms["critical-range"].pending_rolls[server.roll_queue_key(trigger)] = trigger
    monkeypatch.setattr("random.randint", lambda a, b: face if b == 20 else 2)
    url = f"{BASE}/rolls/{trigger.id}/resolve?targetSheetId=player-2&playerKey=dm&withinFiveFeet={close}"
    resolution = client.post(url).json()["resolution"]
    assert resolution["responseRolls"][0]["criticalHit"] is (failures == 2)
    server.rooms.clear()
    assert client.get(BASE + "/sheet/player-2?playerKey=dm").json()["sheet"]["deathSaves"]["failures"] == failures


@pytest.mark.parametrize("two_attacks,start_hp,close,failures", [
    (False, 0, False, 2), (True, 0, False, None), (True, 3, False, 1), (True, 3, True, 2),
])
def test_damage_components_share_a_hit_but_separate_attacks_do_not(monkeypatch, two_attacks, start_hp, close, failures):
    from dnd_board.character_sheet import DamageType, RollResolutionMode
    from dnd_board.rules.shared.effects import (
        ApplyEffect, AttackRollEffect, DamageEffect, DiceAmount, SequenceEffect,
    )

    source = fighters(1, False, 10)
    client = TestClient(server.app)
    assert client.post(BASE + "/sheet/player-2/hp?playerKey=dm", json={"current": start_hp}).is_success

    def attack(*types):
        effects = [ApplyEffect(DamageEffect(DiceAmount(1, DiceType.D4), kind)) for kind in types]
        return AttackRollEffect(AttackRoll(AttackRollType.SPELL, AbilityType.INTELLIGENCE),
                                onHit=SequenceEffect(effects))

    fire, cold = DamageType.FIRE, DamageType.COLD
    trigger = replace(
        build_attack_roll_payload(source, source.owner, source.attacks[0]),
        resolution=RollResolutionMode.NONE, dice=[], die="", total=0,
        pendingEffect=SequenceEffect([attack(fire), attack(cold)]) if two_attacks else attack(fire, cold),
    )
    server.rooms["critical-range"].pending_rolls[server.roll_queue_key(trigger)] = trigger
    # At range, Prone cancels Unconscious Advantage on each attack.
    faces = iter([20, 15, 14] if close else [20, 15])
    monkeypatch.setattr("random.randint", lambda a, b: next(faces) if b == 20 else 3)
    result = client.post(f"{BASE}/rolls/{trigger.id}/resolve?targetSheetId=player-2&playerKey=dm&withinFiveFeet={close}").json()["resolution"]
    assert [r["criticalHit"] for r in result["responseRolls"]] == ([True, close] if two_attacks else [True])
    if two_attacks:
        assert result["responseRolls"][1]["dice"] == ([15, 14] if close else [15])
    server.rooms.clear()
    target = client.get(BASE + "/sheet/player-2?playerKey=dm").json()["sheet"]
    if failures is None:
        assert "dead" in target["conditions"]
    else:
        assert target["deathSaves"]["failures"] == failures


@pytest.mark.parametrize("face,save,used", [(1, 1, [1]), (1, 20, []), (15, 1, [0, 1]), (15, 20, [0])])
def test_damage_display_follows_executed_attack_and_save_branches(monkeypatch, face, save, used):
    from dnd_board.character_sheet import build_spell_damage_roll_payload

    source = fighters(3, False, ac=10)
    faces = iter([face, save])
    monkeypatch.setattr("random.randint", lambda a, b: next(faces) if b == 20 else 2)
    roll = build_spell_damage_roll_payload(source, source.owner, wizard_spell_entry(SpellId.ICE_KNIFE),
                                           effect_index=0, spell_slot_level=1)
    server.rooms["critical-range"].pending_rolls[server.roll_queue_key(roll)] = roll
    result = TestClient(server.app).post(
        f"{BASE}/rolls/{roll.id}/resolve?targetSheetId=player-2&playerKey=dm"
    ).json()["resolution"]
    assert result["roll"]["attackHit"] is (face == 15)
    assert result["roll"]["resolvedDamageIndices"] == used
    assert result["hitPointsLost"] == sum(result["roll"]["damageComponents"][i]["total"] for i in used)
