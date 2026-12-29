"""Independent 2024 general feat selection expectations, separate from effect coverage."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from dnd_board.character_sheet import AbilityScores, AbilityType, ArmorCategory, CharacterClassLevel, ClassType
from dnd_board.rules.feats import (
    GENERAL_FEATS, FeatCharacterFeatureType, FeatCategory, feature_prerequisite, GeneralFeatType, ability_prerequisite, armor_prerequisite,
    general_feat_prerequisites_met, level_prerequisite, shield_prerequisite, spellcasting_prerequisite,
)
from dnd_board.rules.sources import RuleSource

EXPECTED = json.loads((Path(__file__).resolve().parents[1] / "coverage/general-feats.json").read_text())


def test_general_feat_inventory():
    core = {key.name for key, feat in GENERAL_FEATS.items() if feat.source == RuleSource.PLAYERS_HANDBOOK_2024
            and feat.category == FeatCategory.GENERAL}
    assert len(EXPECTED) == 43
    assert core == set(EXPECTED)


@pytest.mark.parametrize("key", EXPECTED)
def test_general_feat_selection(key):
    expected = EXPECTED[key]
    feat = GENERAL_FEATS[GeneralFeatType[key]]
    requirements = [level_prerequisite(4)]
    if "minimum13" in expected:
        requirements.append(ability_prerequisite(13, *(AbilityType[name] for name in expected["minimum13"])))
    gate = expected.get("requires")
    if gate == "SPELLCASTING":
        requirements.append(spellcasting_prerequisite())
    elif gate == "SHIELD":
        requirements.append(shield_prerequisite())
    elif gate:
        requirements.append(armor_prerequisite(ArmorCategory[gate]))
    assert feat.prerequisites == tuple(requirements)
    boost = feat.abilityScoreAdjustmentChoice
    assert {a.name for a in boost.candidates} == set(expected["increase"])
    assert boost.maximum == 20
    assert boost.points == (2 if key == "ABILITY_SCORE_IMPROVEMENT" else 1)


@pytest.mark.parametrize("key", [k for k, v in EXPECTED.items() if "minimum13" in v])
def test_any_qualifying_ability_satisfies_threshold(key):
    feat = GeneralFeatType[key]
    for ability in EXPECTED[key]["minimum13"]:
        sheet = SimpleNamespace(classes=[CharacterClassLevel(ClassType.FIGHTER, 4)],
                                abilityScores=AbilityScores(12, 12, 12, 12, 12, 12))
        assert not general_feat_prerequisites_met(feat, sheet)
        setattr(sheet.abilityScores, ability.lower(), 13)
        assert general_feat_prerequisites_met(feat, sheet)
        sheet.classes = [CharacterClassLevel(ClassType.FIGHTER, 3)]
        assert not general_feat_prerequisites_met(feat, sheet)


def test_capped_feat_does_not_block_the_next_choice():
    from dnd_board.character_sheet import PartyMemberConfig, PartyMemberSheet
    from dnd_board.rules.shared.progression_definitions import ProgressionChoiceId
    from dnd_board.application.progression_service import apply_member_progression_rule
    from dnd_board.rules.progression import progression_choices

    classes = [CharacterClassLevel(ClassType.FIGHTER, 6)]
    member = PartyMemberConfig(id="player-1", name="Scout", maxHp=50,
        abilityScores=AbilityScores(20, 13, 20, 10, 10, 10), sheet=PartyMemberSheet(classes=classes))
    for feat in ("durable", "athlete"):
        apply_member_progression_rule(member, ProgressionChoiceId.FIGHTER_ABILITY_SCORE_IMPROVEMENT, ["feat:" + feat])
    choices = progression_choices(classes, [], {}, feats=member.sheet.feats, feat_eligibility_sheet=member,
                                  progression_grants=member.sheet.progressionGrants)
    choice = next(c for c in choices if c.id == "featAbilityScoreIncrease")
    assert [option.value for option in choice.options] == ["dexterity"]
    apply_member_progression_rule(member, ProgressionChoiceId.FEAT_ABILITY_SCORE_INCREASE, ["dexterity"])
    assert member.abilityScores.constitution == 20
    assert member.abilityScores.dexterity == 14


def test_other_core_categories():
    from dnd_board.rules.feats import FIGHTING_STYLE_FEATS

    groups = json.loads((Path(__file__).resolve().parents[1] / "coverage/feat-categories.json").read_text())
    assert {name: len(keys) for name, keys in groups.items()} == {"Origin": 10, "Epic Boon": 12, "Fighting Style": 10}
    for name, keys in groups.items():
        category = FeatCategory[name.upper().replace(" ", "_")]
        registry = FIGHTING_STYLE_FEATS if category == FeatCategory.FIGHTING_STYLE else GENERAL_FEATS
        actual = {k.name for k, v in registry.items() if v.source == RuleSource.PLAYERS_HANDBOOK_2024
                  and v.category == category}
        assert sorted(keys) == sorted(actual)
    for key in groups["Epic Boon"]:
        feat = GENERAL_FEATS[GeneralFeatType[key]]
        requirements = (level_prerequisite(19),)
        if key == "BOON_OF_SPELL_RECALL":
            requirements += (feature_prerequisite(FeatCharacterFeatureType.SPELLCASTING),)
        assert feat.prerequisites == requirements
        adjustment = feat.abilityScoreAdjustmentChoice
        assert adjustment.points == 1 and adjustment.maximum == 30
        expected = {
            "BOON_OF_IRRESISTIBLE_OFFENSE": {AbilityType.STRENGTH, AbilityType.DEXTERITY},
            "BOON_OF_SPELL_RECALL": {AbilityType.INTELLIGENCE, AbilityType.WISDOM, AbilityType.CHARISMA},
        }.get(key, set(AbilityType))
        assert set(adjustment.candidates) == expected


def test_boon_recovery_timing_and_persistence():
    from fastapi.testclient import TestClient
    from dnd_board import server
    from dnd_board.character_sheet import PartyManifest, PartyMemberConfig, PartyMemberSheet
    from dnd_board.rules.feats import general_feat_feature

    room = server.get_or_create_room("boon-training")
    room.party = PartyManifest(members=[
        PartyMemberConfig(id=f"player-{i}", name=f"Hero {i}", maxHp=120,
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 19)],
                feats=[general_feat_feature(k) for k in ("boonOfRecovery", "boonOfCombatProwess", "boonOfFate")]))
        for i in (1, 2)
    ])
    spent = {"boonOfCombatProwess": 0, "boonOfFate": 0, "boonOfRecovery": 0, "recoverVitality": 4}
    room.resource_uses = {m.id: dict(spent) for m in room.party.members}
    server.save_room_to_disk(room)
    server.rooms.clear()
    client = TestClient(server.app)
    base = "/api/rooms/boon-training"

    def resources(i):
        sheet = client.get(f"{base}/sheet/player-{i}?playerKey=dm").json()["sheet"]
        return {r["id"]: r["currentUses"] for r in sheet["resources"] if r["id"] in spent}

    assert resources(1) == spent
    assert client.post(base + "/encounter/initiative?playerKey=dm", json=["player-1", "player-2"]).is_success
    server.rooms.clear()
    assert resources(1) == resources(2) == {**spent, "boonOfFate": 1}
    order = [{"participantId": "player-1", "initiative": 16}, {"participantId": "player-2", "initiative": 9}]
    assert client.post(base + "/encounter?playerKey=dm", json=order).is_success
    server.rooms.clear()
    assert resources(1) == {**spent, "boonOfFate": 1, "boonOfCombatProwess": 1}
    assert resources(2) == {**spent, "boonOfFate": 1}
    assert client.delete(base + "/encounter?playerKey=dm").is_success
    assert client.post(base + "/sheet/rest?playerKey=dm&rest=long").is_success
    server.rooms.clear()
    assert resources(1)["recoverVitality"] == 10
    assert resources(1)["boonOfRecovery"] == 1


def test_spell_recall_requires_spellcasting_not_just_access_to_spells():
    from dnd_board.rules.classes.fighter.base import FighterSubclassType
    from dnd_board.rules.classes.rogue.base import RogueSubclassType

    def eligible(*classes):
        sheet = SimpleNamespace(classes=list(classes), spells=["Light"])
        return general_feat_prerequisites_met(GeneralFeatType.BOON_OF_SPELL_RECALL, sheet)

    assert not eligible(CharacterClassLevel(ClassType.WIZARD, 18))
    assert not eligible(CharacterClassLevel(ClassType.FIGHTER, 19))
    assert not eligible(CharacterClassLevel(ClassType.WARLOCK, 19))
    assert eligible(CharacterClassLevel(ClassType.WARLOCK, 18), CharacterClassLevel(ClassType.WIZARD, 1))
    assert eligible(CharacterClassLevel(ClassType.FIGHTER, 19, FighterSubclassType.ELDRITCH_KNIGHT))
    assert eligible(CharacterClassLevel(ClassType.ROGUE, 19, RogueSubclassType.ARCANE_TRICKSTER))


def test_spell_recall_allows_explicit_spellcasting_grants_only():
    sheet = SimpleNamespace(
        classes=[CharacterClassLevel(ClassType.FIGHTER, 19)],
        features=[SimpleNamespace(id="other", name="Training", description="Requires Spellcasting Feature")],
    )
    feat = GeneralFeatType.BOON_OF_SPELL_RECALL
    assert not general_feat_prerequisites_met(feat, sheet)
    sheet.features = [SimpleNamespace(id="spellcasting", name="Arcane Training")]
    assert general_feat_prerequisites_met(feat, sheet)
    sheet.features = [SimpleNamespace(id="custom", name="Spellcasting Feature")]
    assert general_feat_prerequisites_met(feat, sheet)
