import json

import pytest

from dnd_board.application.persistence import load_room
from dnd_board.character_builder import AbilityScoreGenerationMethod, ability_scores_from_payload
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, CharacterClassLevel, ClassType, PartyManifest, PartyMemberConfig,
    ability_scores_after_adjustments, clamped_ability_score, typed_json_from_value,
)
from dnd_board.rules.backgrounds import BackgroundType
from dnd_board.rules.feats import GeneralFeatType
from dnd_board.rules.progression import (
    FeatGrant, ProgressionChoiceId, ProgressionGrantRecord, ProgressionGrantSource,
    ProgressionRuleViolation, apply_ability_score_progression_grants, evaluate_progression_rule,
    progression_rule,
)
from dnd_board.rules.shared.effects import AbilityScoreAdjustment, AbilityScoreAdjustmentOperation


@pytest.mark.parametrize("invalid", [0, 31, True, 12.5, None])
def test_score_inputs_reject_invalid_values(invalid):
    with pytest.raises(ValueError):
        clamped_ability_score(invalid)
    with pytest.raises(ValueError):
        AbilityScores(10, 10, 10, 10, 10, invalid)


def test_random_creation_maximum_and_integer_form_inputs():
    scores = dict.fromkeys(("strength", "dexterity", "constitution", "intelligence", "wisdom", "charisma"), "18")
    pool = [18] * 6
    increases = {"dexterity": "2", "wisdom": 1}

    def create():
        return ability_scores_from_payload(
            AbilityScoreGenerationMethod.RANDOM, scores, pool, increases, BackgroundType.WAYFARER,
        )

    assert create() == AbilityScores(18, 20, 18, 18, 19, 18)
    for container, key, invalid in (
        (scores, "dexterity", 18.5), (pool, 0, 18.5), (increases, "wisdom", True), (increases, "dexterity", 2.5),
    ):
        original = container[key]
        container[key] = invalid
        with pytest.raises(ValueError):
            create()
        container[key] = original


def test_ordinary_improvement_and_epic_boon_use_their_own_caps():
    classes = [CharacterClassLevel(ClassType.FIGHTER, 19)]
    asi = ProgressionChoiceId.FIGHTER_ABILITY_SCORE_IMPROVEMENT
    ordinary = progression_rule(asi, classes, {})
    boon = ProgressionGrantRecord(
        ProgressionGrantSource(asi, ClassType.FIGHTER),
        (FeatGrant(ClassType.FIGHTER, 19, GeneralFeatType.BOON_OF_COMBAT_PROWESS),),
    )
    epic = progression_rule(ProgressionChoiceId.FEAT_ABILITY_SCORE_INCREASE, classes, {}, [boon])
    for rule, cap in ((ordinary, 20), (epic, 30)):
        scores = AbilityScores(cap - 1, 10, 10, 10, 10, 10)
        result = evaluate_progression_rule(rule, classes, {}, ["strength"], ability_scores=scores)
        record = ProgressionGrantRecord(result.source, result.grants)
        raised = apply_ability_score_progression_grants(scores, [record])
        assert raised.strength == cap
        with pytest.raises(ProgressionRuleViolation):
            evaluate_progression_rule(rule, classes, {}, ["strength"], ability_scores=raised)
        # A later DM correction can raise a base score above the cap of an old grant.
        exceptional = AbilityScores(24, 10, 10, 10, 10, 10)
        assert apply_ability_score_progression_grants(exceptional, [record]).strength == (24 if cap == 20 else 25)


def test_explicit_replacement_can_still_lower_an_exceptional_score():
    scores = AbilityScores(24, 10, 10, 10, 10, 10)
    replacement = AbilityScoreAdjustment(AbilityType.STRENGTH, 18, AbilityScoreAdjustmentOperation.SET, maximum=20)
    assert ability_scores_after_adjustments(scores, [replacement]).strength == 18
    assert scores.strength == 24


@pytest.mark.parametrize("field", ["abilityScores", "baseAbilityScores"])
def test_legacy_save_preserves_exceptional_and_missing_scores_but_rejects_corruption(tmp_path, field):
    path = tmp_path / "legacy.json"
    scores = AbilityScores(1, 20, 21, 24, 29, 30)
    party = PartyManifest([PartyMemberConfig("hero", "Hero", **{field: scores}), PartyMemberConfig("npc", "NPC")])
    data = {"tokens": [], "party": typed_json_from_value(party)}
    path.write_text(json.dumps(data))
    assert load_room(path).party == party

    saved = data["party"]["fields"]["members"]["items"][0]["fields"][field]
    for invalid in (0, 31, True, 13.9):
        saved["fields"]["strength"] = typed_json_from_value(invalid)
        original = json.dumps(data)
        path.write_text(original)
        with pytest.raises(ValueError, match=field):
            load_room(path)
        assert path.read_text() == original
