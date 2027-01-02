"""SRD 5.2.1 pp. 7–9, 89–90, 182, 190. Exercise progression and live roll builders."""
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from dnd_board import server

from dnd_board.application.progression_service import ProgressionServiceError, apply_member_progression_rule
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, AttackAction, AttackActionType, AttackRangeType,
    CharacterClassLevel, ClassType, DamageType, DiceType, EquipmentSlot, FightingStyleType,
    PartyManifest, PartyMember, PartyMemberConfig, PartyMemberSheet, ProficiencyLevel, SkillType,
    SpellId, TokenKind, WeaponProperty, build_ability_check_roll_payload,
    build_attack_roll_payload, build_character_sheet, build_damage_roll_payload,
    build_spell_damage_roll_payload, effective_attack_action, enum_key,
)
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.feats import GeneralFeatType
from dnd_board.rules.inventory import acquire
from dnd_board.rules.progression import (
    FeatGrant, ProgressionChoiceId, ProgressionGrantRecord, ProgressionGrantSource,
)
from dnd_board.rules.spells import wizard_spell_entry


def make_sheet(config, strength=12, dexterity=18):
    member = PartyMember(
        id="hero", name="Hero", owner="player-1", avatarUrl=None, maxHp=20,
        abilityScores=AbilityScores(strength, dexterity, 10, 16, 8, 10), sheet=config,
    )
    return build_character_sheet(
        token_id=member.id, kind=TokenKind.CHARACTER, name=member.name, owner=member.owner,
        avatar_url=None, party_member=member, current_hp=None, resource_overrides={},
    )


def test_expertise_requires_distinct_proficiencies_across_sources():
    member = PartyMemberConfig(
        id="hero", name="Hero", sheet=PartyMemberSheet(
            classes=[CharacterClassLevel(ClassType.ROGUE, 4)],
            baseSkills={key: ProficiencyLevel.PROFICIENT for key in ("stealth", "arcana", "athletics")},
            progressionGrants=[ProgressionGrantRecord(
                ProgressionGrantSource(ProgressionChoiceId.ROGUE_ABILITY_SCORE_IMPROVEMENT, ClassType.ROGUE),
                (FeatGrant(ClassType.ROGUE, 4, GeneralFeatType.SKILL_EXPERT),),
            )],
        ),
    )
    apply_member_progression_rule(member, ProgressionChoiceId.FEAT_EXPERTISE, ["arcana"])
    for invalid in ("arcana", "stealth", "perception"):
        with pytest.raises(ProgressionServiceError) as error:
            apply_member_progression_rule(member, ProgressionChoiceId.ROGUE_EXPERTISE, ["stealth", invalid])
        assert error.value.status_code == 400
    for _ in range(2):
        apply_member_progression_rule(member, ProgressionChoiceId.ROGUE_EXPERTISE, ["stealth", "athletics"])
    sheet = make_sheet(member.sheet)
    for skill in (SkillType.STEALTH, SkillType.ARCANA, SkillType.ATHLETICS):
        assert build_ability_check_roll_payload(sheet, "player-1", AbilityType.DEXTERITY, skill).modifier == 8


def test_promoting_feat_cannot_repeat_expertise():
    member = PartyMemberConfig(
        id="hero", name="Hero", sheet=PartyMemberSheet(
            classes=[CharacterClassLevel(ClassType.ROGUE, 4)],
            baseSkills={"arcana": ProficiencyLevel.EXPERTISE, "history": ProficiencyLevel.PROFICIENT},
            progressionGrants=[ProgressionGrantRecord(
                ProgressionGrantSource(ProgressionChoiceId.ROGUE_ABILITY_SCORE_IMPROVEMENT, ClassType.ROGUE),
                (FeatGrant(ClassType.ROGUE, 4, GeneralFeatType.KEEN_MIND),),
            )],
        ),
    )
    with pytest.raises(ProgressionServiceError):
        apply_member_progression_rule(member, ProgressionChoiceId.FEAT_SKILL_TRAINING, ["arcana"])
    apply_member_progression_rule(member, ProgressionChoiceId.FEAT_SKILL_TRAINING, ["history"])
    assert member.sheet.skills["history"] == ProficiencyLevel.EXPERTISE


@pytest.mark.parametrize("level, ability, dc", [
    (1, AbilityType.INTELLIGENCE, 13), (5, AbilityType.INTELLIGENCE, 14), (17, AbilityType.INTELLIGENCE, 17), (5, AbilityType.WISDOM, 10),
])
def test_spell_save_dc(level, ability, dc):
    spell = wizard_spell_entry(SpellId.BURNING_HANDS, casting_ability=ability)
    sheet = make_sheet(PartyMemberSheet(classes=[CharacterClassLevel(ClassType.WIZARD, level)], spells=[spell]))
    roll = build_spell_damage_roll_payload(sheet, "player-1", spell)
    assert roll.damageSavingThrow == AbilityType.DEXTERITY
    assert roll.damageSaveDc == dc


def test_unarmed_proficiency_is_independent_of_weapon_training():
    strike = AttackAction(
        "strike", "Strike", AbilityType.STRENGTH, 1, DiceType.D4, proficient=False,
        attackType=AttackActionType.UNARMED_STRIKE, damageType=DamageType.BLUDGEONING,
    )
    weapon = replace(strike, id="club", attackType=AttackActionType.STANDARD)
    sheet = make_sheet(PartyMemberSheet(classes=[CharacterClassLevel(ClassType.WIZARD, 5)], attacks=[strike, weapon]))
    assert [action.proficient for action in sheet.attacks] == [True, False]
    assert build_attack_roll_payload(sheet, "player-1", strike).modifier == 4
    assert build_attack_roll_payload(sheet, "player-1", weapon).modifier == 1
    assert build_damage_roll_payload(sheet, "player-1", strike).modifier == 1


@pytest.mark.parametrize("strength, dexterity, ability", [
    (18, 10, AbilityType.STRENGTH), (10, 18, AbilityType.DEXTERITY),
])
def test_inventory_finesse_attack_and_damage(strength, dexterity, ability):
    dagger = replace(equipment_item(EquipmentId.DAGGER), inventoryManaged=True, slot=EquipmentSlot.MAIN_HAND)
    sheet = make_sheet(PartyMemberSheet(
        classes=[CharacterClassLevel(ClassType.FIGHTER, 5)], equipment=[dagger],
    ), strength, dexterity)
    attack = next(action for action in sheet.attacks if action.id == dagger.id)
    assert WeaponProperty.FINESSE in attack.properties and attack.ability == ability
    assert build_attack_roll_payload(sheet, "player-1", attack).modifier == 7
    assert build_damage_roll_payload(sheet, "player-1", attack).modifier == 4


def test_thrown_melee_weapon_keeps_strength_at_range():
    fighter = CharacterClassLevel(ClassType.FIGHTER, 5, fightingStyle=FightingStyleType.THROWN_WEAPON_FIGHTING)
    sheet = make_sheet(PartyMemberSheet(classes=[fighter]))
    attack = next(action for action in sheet.attacks if action.attackType == AttackActionType.THROWN_WEAPON)
    assert attack.attackRange == AttackRangeType.RANGED and WeaponProperty.THROWN in attack.properties
    assert build_attack_roll_payload(sheet, "player-1", attack).modifier == 4
    assert build_damage_roll_payload(sheet, "player-1", attack).modifier == 3  # Strength + style


def test_dagger_choices_survive_projection_and_apply_to_both_rolls():
    room = server.get_or_create_room("dagger-training")
    fighter = CharacterClassLevel(ClassType.FIGHTER, 5, fightingStyle=FightingStyleType.THROWN_WEAPON_FIGHTING)
    config = PartyMemberSheet(classes=[fighter])
    dagger = acquire(config, EquipmentId.DAGGER, 1)
    dagger.slot = EquipmentSlot.MAIN_HAND
    room.party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Fighter", maxHp=30, sheet=config,
        abilityScores=AbilityScores(12, 18, 10, 10, 10, 10),
    )])
    server.save_room_to_disk(room)
    server.rooms.clear()
    client = TestClient(server.app)
    url = "/api/rooms/dagger-training/sheet/player-1"
    params = {"playerKey": "player-1"}
    attacks = client.get(url, params=params).json()["sheet"]["attacks"]
    attack, = [entry for entry in attacks if entry["id"] == dagger.id]
    expected = {"dexterity": (7, 4), "strength": (4, 1), "throwDexterity": (7, 6), "throwStrength": (4, 3)}
    assert [option["id"] for option in attack["weaponAttackOptions"]] == list(expected)
    for option, (hit, damage) in expected.items():
        ranged = dict(targets='["player-1"]', distanceFeet=0) if option.startswith("throw") else {}
        response = client.post(f"{url}/rolls/attack", params=dict(params, attackId=dagger.id, weaponOption=option, **ranged))
        assert response.status_code == 200, response.text
        roll = response.json()["roll"]
        assert roll["source"]["sourceId"] == dagger.id
        assert roll["modifier"] == hit and roll["damageComponents"][0]["modifier"] == damage
    invalid = client.post(f"{url}/rolls/attack", params=dict(params, attackId=dagger.id, weaponOption="spellcastingAbility"))
    assert invalid.status_code == 400


def test_javelin_uses_strength_in_both_modes():
    javelin = replace(equipment_item(EquipmentId.JAVELIN), inventoryManaged=True, slot=EquipmentSlot.MAIN_HAND)
    sheet = make_sheet(PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 5)], equipment=[javelin]))
    action = next(attack for attack in sheet.attacks if attack.id == javelin.id)
    assert [enum_key(option.id) for option in action.weaponAttackOptions] == ["strength", "throwStrength"]
    thrown = effective_attack_action(sheet, action, "throwStrength")
    assert thrown.attackRange == AttackRangeType.RANGED and thrown.attackType == AttackActionType.THROWN_WEAPON
    assert action.attackRange == AttackRangeType.MELEE
    for option in ("strength", "throwStrength"):
        assert build_attack_roll_payload(sheet, "player-1", action, option).modifier == 4
        assert build_damage_roll_payload(sheet, "player-1", action, option).modifier == 1


def test_inventory_shortbow_uses_dexterity_even_when_strength_is_higher():
    bow = replace(equipment_item(EquipmentId.SHORTBOW), inventoryManaged=True, slot=EquipmentSlot.TWO_HANDS)
    sheet = make_sheet(PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 5)], equipment=[bow]), 18, 12)
    action = next(attack for attack in sheet.attacks if attack.id == bow.id)
    assert action.weaponAttackOptions is None and action.ability == AbilityType.DEXTERITY
    assert build_attack_roll_payload(sheet, "player-1", action).modifier == 4
    assert build_damage_roll_payload(sheet, "player-1", action).modifier == 1
