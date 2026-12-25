from dataclasses import replace
from unittest.mock import patch

import pytest

from dnd_board.character_sheet import (
    D20TestType, DamageType, DiceType, DieReplacement, RollDamageComponent,
    RollPayload, RollResolutionMode, RollSource, SheetSectionType,
)
from dnd_board.rules.shared.effects import (
    ApplyEffect, EffectAmountInput, EffectNodeId, EffectResolutionInputs,
    FixedAmount, HealingEffect, TemporaryHitPointsEffect,
)
from dnd_board.rules.shared.inspiration import options, reroll
from dnd_board.rules.shared.resources import ResourceId


@pytest.fixture
def roll():
    return RollPayload(
        id="r", sheetId="s", tokenId="t", roller="p",
        source=RollSource(SheetSectionType.DICE_ROLLER, "dice", "roll"),
        sourceLabel="Dice", resolution=RollResolutionMode.NONE, label="Roll",
        iconUrl=None, dice=[5, 17], diceType=DiceType.D20, die="2d20",
        modifier=0, modifierBreakdown=[], total=22, createdAt=1,
    )


@pytest.mark.parametrize("index", [-1, 2, False, 0.5, None])
def test_invalid_choice_consumes_no_randomness(roll, index):
    with patch("random.randint") as draw, pytest.raises(ValueError):
        reroll(roll, index)
    draw.assert_not_called()
    assert options(replace(roll, dice=[])) == []


def test_ad_hoc_d20s_are_summed_and_prior_replacements_remain(roll):
    prior = DieReplacement(3, 5)
    roll.dieReplacements = [prior]
    with patch("random.randint", return_value=1) as draw:
        result = reroll(roll, 1)
    draw.assert_called_once_with(1, 20)
    assert result.total == 6
    assert result.dieReplacements == [prior, DieReplacement(17, 1, ResourceId.HEROIC_INSPIRATION)]
    assert roll.dice == [5, 17] and roll.dieReplacements == [prior]


@pytest.mark.parametrize("formula,index,new,total", [
    ("2d20kh1", 0, 20, 22), ("2d20kh1", 1, 1, 7),
    ("2d20kl1", 1, 2, 4), ("2d20kl1", 0, 19, 19),
])
def test_choose_either_die_and_recompute_save(roll, formula, index, new, total):
    save = replace(roll, die=formula, modifier=2, total=19 if "kh" in formula else 7,
                   d20TestType=D20TestType.SAVING_THROW, testDifficultyClass=15,
                   automaticSaveFailure=False)
    with patch("random.randint", return_value=new):
        result = reroll(save, index)
    assert result.total == total
    assert result.testSucceeded == (total >= 15)
    assert result.dice[1-index] == save.dice[1-index]


@pytest.fixture
def damage(roll):
    a, b, c = [EffectNodeId((i,)) for i in range(3)]
    first = RollDamageComponent(DamageType.FIRE, [2, 2], DiceType.D6, "2d6", 1, [], 5, [a])
    second = RollDamageComponent(DamageType.COLD, [7], DiceType.D8, "d8", 0, [], 7, [b, c])
    inputs = EffectResolutionInputs(amounts=[EffectAmountInput(a, 5), EffectAmountInput(b, 7),
                                              EffectAmountInput(c, 7)])
    return replace(roll, resolution=RollResolutionMode.APPLY_DAMAGE, dice=first.dice,
                   diceType=DiceType.D6, die="2d6+d8", modifier=1, total=12,
                   damageComponents=[first, second], effectInputs=inputs)


def test_damage_mirror_is_one_choice_per_die(damage):
    assert [(o["sides"], o["value"]) for o in options(damage)] == [(6, 2), (6, 2), (8, 7)]
    with patch("random.randint", return_value=4):
        result = reroll(damage, 1)
    assert result.total == 14
    assert result.dice == result.damageComponents[0].dice == [2, 4]
    assert [a.amount for a in result.effectInputs.amounts] == [7, 7, 7]
    assert damage.dice == [2, 2] and damage.damageComponents[0].total == 5


def test_combined_attack_keeps_damage_separate(damage):
    attack = replace(damage, resolution=RollResolutionMode.ATTACK_VS_ARMOR_CLASS,
                     dice=[9], die="d20", diceType=DiceType.D20, total=10)
    assert [o["sides"] for o in options(attack)] == [20, 6, 6, 8]
    with patch("random.randint", return_value=2) as draw:
        result = reroll(attack, 3)
    draw.assert_called_once_with(1, 8)
    assert result.total == 10 and result.dice == [9]
    assert [a.amount for a in result.effectInputs.amounts] == [5, 2, 2]
    assert [p.total for p in result.damageComponents] == [5, 2]
    with patch("random.randint", side_effect=[20, 1]):
        hit = reroll(attack, 0)
        miss = reroll(hit, 0)
    assert hit.criticalHit and hit.total == 21
    assert miss.criticalHit is False and miss.total == 2
    assert hit.damageComponents == miss.damageComponents == attack.damageComponents


@pytest.mark.parametrize("mode,effect", [
    (RollResolutionMode.HEAL_SELF, HealingEffect),
    (RollResolutionMode.APPLY_TEMPORARY_HIT_POINTS, TemporaryHitPointsEffect),
])
def test_pending_amount_matches_new_total(roll, mode, effect):
    healing = replace(roll, resolution=mode, dice=[3], diceType=DiceType.D4, die="d4",
                      modifier=2, total=5, pendingEffect=ApplyEffect(effect(FixedAmount(5))))
    with patch("random.randint", return_value=1):
        result = reroll(healing, 0)
    assert result.pendingEffect == ApplyEffect(effect(FixedAmount(3)))
    assert result.total == 3


def test_death_save_uses_new_natural_even_when_modifier_reaches_dc(roll):
    from dnd_board.rules.dying import DeathSaves, death_save
    from dnd_board.rules.shared.character_effects import resolved_d20

    save = replace(roll, dice=[11], die="d20", modifier=9, total=20,
                   d20TestType=D20TestType.SAVING_THROW, testDifficultyClass=10)
    with patch("random.randint", return_value=1):
        result = reroll(save, 0)
    assert result.total == 10
    assert result.testSucceeded is None
    assert death_save(DeathSaves(), resolved_d20(result), result.total, None).progress.failures == 2


def test_single_damage_roll_updates_shared_inputs(damage):
    single = replace(damage, damageComponents=None, die="2d6", total=5,
                     effectInputs=EffectResolutionInputs(amounts=[
                         EffectAmountInput(EffectNodeId((i,)), 5) for i in range(2)
                     ]))
    with patch("random.randint", return_value=1):
        result = reroll(single, 0)
    assert result.total == 4
    assert [a.amount for a in result.effectInputs.amounts] == [4, 4]


@pytest.mark.parametrize("condition, sign", [("BLESSED", 1), ("BANE", -1)])
def test_inspiration_replaces_signed_save_modifier_without_changing_the_d20(condition, sign):
    from dnd_board.character_sheet import (
        AbilityType, ConditionType, TokenKind, build_character_sheet, build_saving_throw_roll_payload,
    )

    sheet = build_character_sheet(token_id="fighter", name="Fighter", owner="player",
                                  kind=TokenKind.CHARACTER, avatar_url=None, party_member=None,
                                  current_hp=None, resource_overrides={})
    sheet.conditions = [ConditionType[condition], ConditionType.HASTED]
    with patch("random.randint", side_effect=lambda low, high: 2 if high == 4 else 10):
        save = build_saving_throw_roll_payload(sheet, "player", AbilityType.DEXTERITY)
    save.testDifficultyClass = save.total + 1
    assert [(o["sides"], o["value"]) for o in options(save)] == [(20, 10), (20, 10), (4, 2)]
    assert condition.title() in options(save)[2]["label"]
    with patch("random.randint", return_value=4) as draw:
        chosen = reroll(save, 2)
    draw.assert_called_once_with(1, 4)
    assert chosen.dice == save.dice
    assert chosen.modifier == save.modifier + sign * 2
    assert chosen.total == save.total + sign * 2
    assert chosen.testSucceeded == (sign == 1)
    assert next(entry for entry in chosen.modifierBreakdown if entry.dice).value == sign * 4
    assert options(save)[2]["value"] == 2


def test_late_attack_modifier_only_preserves_sign_even_if_original_value_zero(roll):
    from types import SimpleNamespace
    from dnd_board.character_sheet import target_incoming_attack_modifier_breakdown
    from dnd_board.rules.shared.effects import CalculationType, DiceAmount, Modifier, ModifierOperation, ModifierScope

    penalty = Modifier(CalculationType.ATTACK_ROLL, ModifierOperation.SUBTRACT,
                       amount=DiceAmount(2, DiceType.D6, -5), scope=ModifierScope.AGAINST_OWNER)
    effect = SimpleNamespace(sourceLabel="Penalty", effect=SimpleNamespace(modifiers=[penalty]))
    target = SimpleNamespace(conditions=[], suppressedConditions=[], ongoingEffects=[effect])
    with patch("random.randint", side_effect=[2, 3]):
        entries = target_incoming_attack_modifier_breakdown(target)
    assert entries[0].value == 0
    offer = replace(roll, resolution=RollResolutionMode.ATTACK_VS_ARMOR_CLASS, dice=[],
                    modifierBreakdown=entries, total=21, modifier=1, criticalHit=True)
    with patch("random.randint", return_value=6):
        result = reroll(offer, 1)
    assert result.modifierBreakdown[0].dice == [2, 6]
    assert result.modifierBreakdown[0].value == -3
    assert result.criticalHit and result.total == 18 and result.modifier == -2


@pytest.mark.parametrize("attack", [False, True])
def test_component_modifier_updates_only_its_damage_and_bound_amounts(damage, attack):
    from dnd_board.character_sheet import RollModifierBreakdown

    bonus = RollModifierBreakdown("Bonus", 3, dice=[3], diceType=DiceType.D4, subtract=False)
    part = replace(damage.damageComponents[1], modifier=3, modifierBreakdown=[bonus], total=10)
    inputs = replace(damage.effectInputs, amounts=[
        replace(entry, amount=10) if entry.effectNodeId in part.effectNodeIds else entry
        for entry in damage.effectInputs.amounts
    ])
    group = replace(damage, modifier=4, modifierBreakdown=[bonus], total=15, effectInputs=inputs,
                    damageComponents=[damage.damageComponents[0], part])
    if attack:
        group = replace(group, resolution=RollResolutionMode.ATTACK_VS_ARMOR_CLASS,
                        dice=[11], die="d20", diceType=DiceType.D20, modifierBreakdown=[])
    assert len(options(group)) == (5 if attack else 4)
    with patch("random.randint", return_value=1):
        result = reroll(group, len(options(group)) - 1)
    assert result.total == (15 if attack else 13)
    assert result.modifier == (4 if attack else 2)
    assert result.damageComponents[1].modifier == 1
    assert result.damageComponents[1].total == 8
    assert [entry.amount for entry in result.effectInputs.amounts] == [5, 8, 8]
    assert [entry.value for entry in result.modifierBreakdown] == ([] if attack else [1])
