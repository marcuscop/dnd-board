"""SRD 5.2.1 pp. 7–8. Combine DM circumstances, conditions and passive rules."""
from dataclasses import replace

import pytest

from dnd_board.character_sheet import (
    AbilityScores, AbilityType, CharacterClassLevel, CircumstanceMode, ClassType, ConditionType,
    D20Circumstance, D20TestType, PartyMember, PartyMemberSheet, SpellId, TokenKind,
    attack_roll_with_target_condition_modifiers, build_ability_check_roll_payload,
    build_attack_roll_payload, build_character_sheet, build_death_saving_throw_roll_payload,
    build_saving_throw_roll_payload, build_spell_attack_roll_payload, serialize_dataclass,
)
from dnd_board.rules.feats import general_feat_feature
from dnd_board.rules.spells import wizard_spell_entry


@pytest.fixture
def fighter():
    member = PartyMember(
        id="hero", name="Hero", owner="player-1", avatarUrl=None, maxHp=32,
        abilityScores=AbilityScores(16, 10, 14, 12, 10, 10),
        sheet=PartyMemberSheet(
            classes=[CharacterClassLevel(ClassType.FIGHTER, 4)],
            feats=[general_feat_feature("durable")],
        ),
    )
    return build_character_sheet(
        token_id=member.id, kind=TokenKind.CHARACTER, name=member.name, owner=member.owner,
        avatar_url=None, party_member=member, current_hp=None, resource_overrides={},
    )


def draws(monkeypatch, *faces):
    values = iter(faces)
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda *_: next(values))


@pytest.mark.parametrize("mode, selected", [(CircumstanceMode.ADVANTAGE, 16), (CircumstanceMode.DISADVANTAGE, 4)])
def test_scope_and_selected_face(fighter, monkeypatch, mode, selected):
    fighter.circumstance = D20Circumstance(D20TestType.ABILITY_CHECK, mode)
    draws(monkeypatch, 11, 4, 16)
    unrelated = build_saving_throw_roll_payload(fighter, fighter.owner, AbilityType.WISDOM)
    assert unrelated.dice == [11] and unrelated.circumstance is None
    check = build_ability_check_roll_payload(fighter, fighter.owner, AbilityType.STRENGTH)
    assert check.dice == [4, 16] and check.total == selected + check.modifier
    assert serialize_dataclass(check)["circumstance"]["test"] == "abilityCheck"


@pytest.mark.parametrize("mode, faces", [(CircumstanceMode.ADVANTAGE, [3, 17]), (CircumstanceMode.DISADVANTAGE, [3])])
def test_passive_death_save_advantage_does_not_stack(fighter, monkeypatch, mode, faces):
    fighter.circumstance = D20Circumstance(D20TestType.SAVING_THROW, mode)
    draws(monkeypatch, *faces)
    save = build_death_saving_throw_roll_payload(fighter, fighter.owner)
    assert save.dice == faces and save.total == max(faces)
    assert save.d20Advantage and save.d20Disadvantage == (len(faces) == 1)


def test_save_disadvantage_cancels_haste(fighter, monkeypatch):
    fighter.circumstance = D20Circumstance(D20TestType.SAVING_THROW, CircumstanceMode.DISADVANTAGE)
    fighter.conditions = [ConditionType.HASTED]
    draws(monkeypatch, 7)
    save = build_saving_throw_roll_payload(fighter, fighter.owner, AbilityType.DEXTERITY)
    assert save.die == "d20" and save.dice == [7]
    assert save.d20Advantage and save.d20Disadvantage


@pytest.mark.parametrize("spell", [False, True])
def test_targeting_preserves_circumstance_and_original_dice(fighter, monkeypatch, spell):
    fighter.circumstance = D20Circumstance(D20TestType.ATTACK_ROLL, CircumstanceMode.ADVANTAGE)
    draws(monkeypatch, 5, 18)
    if spell:
        attack = build_spell_attack_roll_payload(fighter, fighter.owner, wizard_spell_entry(SpellId.FIRE_BOLT))
    else:
        attack = build_attack_roll_payload(fighter, fighter.owner, fighter.attacks[0])
    assert attack.dice == [5, 18]
    fighter.circumstance = None
    blind = replace(fighter, id="enemy", tokenId="enemy", conditions=[ConditionType.BLINDED])
    same = attack_roll_with_target_condition_modifiers(attack, blind, fighter)
    assert same.dice == [5, 18] and same.total == 18 + same.modifier
    both = replace(blind, conditions=[ConditionType.BLINDED, ConditionType.INVISIBLE])
    canceled = attack_roll_with_target_condition_modifiers(attack, both, fighter)
    assert canceled.dice == [5] and canceled.total == 5 + canceled.modifier
    assert canceled.circumstance == attack.circumstance and canceled.d20Advantage and canceled.d20Disadvantage


def test_late_reaction_preserved_when_recalculating_target(fighter, monkeypatch):
    draws(monkeypatch, 9)
    attack = build_attack_roll_payload(fighter, fighter.owner, fighter.attacks[0])
    reaction = replace(attack, d20Disadvantage=True, dice=[9, 2], die="2d20kl1", total=2 + attack.modifier)
    target = replace(fighter, id="enemy", tokenId="enemy", conditions=[ConditionType.BLINDED])
    canceled = attack_roll_with_target_condition_modifiers(reaction, target, fighter)
    assert canceled.dice == [9] and canceled.total == 9 + attack.modifier
    assert canceled.d20Advantage and canceled.d20Disadvantage
