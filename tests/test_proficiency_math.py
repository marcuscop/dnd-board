"""SRD 5.2.1 proficiency calculations for creatures and D20 Tests."""
from fractions import Fraction

import pytest

from dnd_board.character_sheet import (
    AbilityScores, AbilityType, CharacterClassLevel, ClassType, PartyMember, PartyMemberSheet,
    ProficiencyLevel, SkillType, TokenKind, build_ability_check_roll_payload, build_character_sheet,
    skill_proficiency_bonus,
)
from dnd_board.rules.proficiency import ProficiencyAdjustment, proficiency_bonus_for_cr
from dnd_board.rules.shared.tool_types import ToolType


def test_challenge_rating_proficiency_table():
    for rating in (0, "0", "1/8", "1/4", "1/2", "0.125", 0.125, 0.25, 0.5, Fraction(1, 8)):
        assert proficiency_bonus_for_cr(rating) == 2
    expected = [2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5,
                6, 6, 6, 6, 7, 7, 7, 7, 8, 8, 8, 8, 9, 9]
    for rating, bonus in enumerate(expected, 1):
        assert proficiency_bonus_for_cr(rating) == proficiency_bonus_for_cr(str(rating)) == bonus


@pytest.mark.parametrize("rating", [True, None, -1, "1/0", "1/3", 1.5, 31, "unknown", float("inf"), float("nan")])
def test_invalid_challenge_rating(rating):
    with pytest.raises(ValueError):
        proficiency_bonus_for_cr(rating)


def test_proficiency_adjustments_apply_once_before_rounding():
    double, halve = ProficiencyAdjustment.DOUBLE, ProficiencyAdjustment.HALVE
    assert skill_proficiency_bonus(ProficiencyLevel.NONE, 5, [double]) == 0
    assert skill_proficiency_bonus(ProficiencyLevel.PROFICIENT, 5, [double, double]) == 10
    assert skill_proficiency_bonus(ProficiencyLevel.EXPERTISE, 5, [double]) == 10
    assert skill_proficiency_bonus(ProficiencyLevel.PROFICIENT, 5, [halve, halve]) == 2
    assert skill_proficiency_bonus(ProficiencyLevel.EXPERTISE, 5, [halve, double, halve]) == 5
    assert skill_proficiency_bonus(ProficiencyLevel.PROFICIENT, 5, [halve, double]) == 5


def test_expertise_applies_once_to_passive_and_combined_check():
    member = PartyMember(
        id="hero", name="Hero", owner="player-1", avatarUrl=None, maxHp=20,
        abilityScores=AbilityScores(10, 10, 10, 10, 14, 10),
        sheet=PartyMemberSheet(
            classes=[CharacterClassLevel(ClassType.FIGHTER, 5)],
            proficiencies=["Dice set"], baseSkills={"insight": ProficiencyLevel.EXPERTISE},
        ),
    )
    sheet = build_character_sheet(
        token_id=member.id, kind=TokenKind.CHARACTER, name=member.name, owner=member.owner,
        avatar_url=None, party_member=member, current_hp=None, resource_overrides={},
    )
    skill = next(skill for skill in sheet.skills if skill.name == "insight")
    assert skill.modifier == 8
    assert skill.passive == sheet.passiveChecks["insight"] == 18
    roll = build_ability_check_roll_payload(sheet, member.name, AbilityType.WISDOM, SkillType.INSIGHT, ToolType.DICE_SET)
    assert roll.toolAdvantage and roll.modifier == 8
