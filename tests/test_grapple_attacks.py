"""SRD 5.2.1 p. 182. A grapple restricts attacks against other targets."""
from dataclasses import replace

import pytest

from dnd_board.application.resolution_service import runtime_attack_roll_for_effect
from dnd_board.character_sheet import (
    AbilityType, CharacterSheet, ConditionType, Grapple, SpellId, TokenKind,
    attack_roll_with_target_condition_modifiers, build_attack_roll_payload,
    build_character_sheet, build_saving_throw_roll_payload, build_spell_attack_roll_payload,
)
from dnd_board.rules.shared.effects import AttackRoll, AttackRollType, EffectNodeId
from dnd_board.rules.shared.inspiration import reroll
from dnd_board.rules.spells import wizard_spell_entry


def character(token_id: str) -> CharacterSheet:
    return build_character_sheet(
        token_id=token_id, kind=TokenKind.CHARACTER, name=token_id, owner="player",
        avatar_url=None, party_member=None, current_hp=None, resource_overrides={},
    )


@pytest.fixture
def held(monkeypatch):
    faces = iter([17, 4, 2])
    monkeypatch.setattr("dnd_board.character_sheet.random.randint", lambda *_: next(faces))
    return replace(
        character("hero"), conditions=[ConditionType.GRAPPLED],
        grapples=[Grapple(sourceId="guard", targetId="hero", dc=14)],
    )


@pytest.mark.parametrize("spell", [False, True])
def test_grapple_only_penalizes_attack_when_target_is_not_grappler(held, spell):
    if spell:
        attack = build_spell_attack_roll_payload(held, held.owner, wizard_spell_entry(SpellId.FIRE_BOLT))
    else:
        attack = build_attack_roll_payload(held, held.owner, held.attacks[0])
    assert attack.dice == [17]
    guard = attack_roll_with_target_condition_modifiers(attack, character("guard"), held)
    assert guard.dice == [17] and not guard.d20Disadvantage
    other = attack_roll_with_target_condition_modifiers(attack, character("other"), held)
    assert other.disadvantageConditions == [ConditionType.GRAPPLED]
    assert other.dice == [17, 4] and other.total == 4 + other.modifier
    inspired = reroll(other, 0)
    assert inspired.dice == [2, 4] and inspired.total == 2 + inspired.modifier


def test_second_hold_applies_against_first_grappler_and_cancels_advantage(held):
    held.grapples.append(Grapple(sourceId="other", targetId="hero", dc=12))
    attack = build_attack_roll_payload(held, held.owner, held.attacks[0])
    guard = replace(character("guard"), conditions=[ConditionType.BLINDED])
    result = attack_roll_with_target_condition_modifiers(attack, guard, held)
    assert result.d20Advantage and result.d20Disadvantage
    assert result.dice == [17] and result.total == 17 + result.modifier


def test_disadvantage_does_not_stack(held):
    held.conditions.append(ConditionType.POISONED)
    attack = build_attack_roll_payload(held, held.owner, held.attacks[0])
    result = attack_roll_with_target_condition_modifiers(attack, character("other"), held)
    assert set(result.disadvantageConditions) == {ConditionType.GRAPPLED, ConditionType.POISONED}
    assert result.dice == [17, 4] and result.total == 4 + result.modifier


def test_only_active_incoming_holds_apply(held):
    attack = build_attack_roll_payload(held, held.owner, held.attacks[0])
    target = character("other")
    for source in (
        replace(held, suppressedConditions=[ConditionType.GRAPPLED]),
        replace(held, grapples=[]),
        replace(held, grapples=[Grapple(sourceId="hero", targetId="guard", dc=14)]),
    ):
        result = attack_roll_with_target_condition_modifiers(attack, target, source)
        assert result.dice == [17] and not result.d20Disadvantage


def test_triggered_spell_attack_applies_grapple_but_save_does_not(held):
    target = character("other")
    save = build_saving_throw_roll_payload(held, held.owner, AbilityType.DEXTERITY)
    assert attack_roll_with_target_condition_modifiers(save, target, held) is save
    assert save.dice == [17] and not save.d20Disadvantage
    result = runtime_attack_roll_for_effect(
        save, held, target, EffectNodeId((1,)), AttackRoll(AttackRollType.SPELL, AbilityType.INTELLIGENCE),
    )
    assert result.disadvantageConditions == [ConditionType.GRAPPLED]
    assert result.dice == [4, 2] and result.total == 2 + result.modifier
