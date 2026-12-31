from enum import Enum, IntEnum
from types import SimpleNamespace

import pytest

from dnd_board.character_sheet import (
    AbilityScores, ClassType, enum_key, enum_label, enum_value, typed_json_from_value,
    typed_json_registry, typed_json_to_value,
)
from dnd_board.rules.feats import (
    FIGHTING_STYLE_FEATS, GENERAL_FEATS, FeatCategory, character_species,
)
from dnd_board.rules.progression import feat_choice_definition
from dnd_board.rules.species import SpeciesType
from dnd_board.rules.spells import SPELL_CATALOG, SPELL_METADATA, SpellListType, spell_metadata_for_list


def test_equal_numeric_members_keep_their_own_keys_and_labels():
    class First(IntEnum):
        HIGH_ROLL = 1

    class Second(IntEnum):
        LOW_ROLL = 1

    assert First.HIGH_ROLL == Second.LOW_ROLL
    assert enum_key(First.HIGH_ROLL) == "highRoll"
    assert enum_key(Second.LOW_ROLL) == "lowRoll"
    assert enum_label(First.HIGH_ROLL) == "High Roll"
    assert enum_label(Second.LOW_ROLL) == "Low Roll"
    assert enum_value(Second, "highRoll") is None


def test_enum_aliases_preserve_first_match_and_unknown_values():
    class Choice(Enum):
        FIRST_OPTION = "second-option"
        SECOND_OPTION = "custom name"

    for value in ("firstOption", " FIRST OPTION ", "first_option", "second-option", "second_option"):
        assert enum_value(Choice, value) is Choice.FIRST_OPTION
    assert enum_value(Choice, "secondOption") is Choice.SECOND_OPTION
    assert enum_value(Choice, "custom-name") is Choice.SECOND_OPTION
    for unknown in (None, [], {}, "unrecognized"):
        assert enum_value(Choice, unknown) is None


def test_registry_is_read_only_and_decoding_reads_each_snapshot():
    registry = typed_json_registry()
    with pytest.raises(TypeError):
        registry["AbilityScores"] = str
    first = AbilityScores(10, 11, 12, 13, 14, 15)
    second = AbilityScores(15, 14, 13, 12, 11, 10)
    for scores in (first, second, first):
        node = typed_json_from_value(scores)
        assert typed_json_to_value(node, AbilityScores) == scores
        assert typed_json_to_value(node, AbilityScores) is not typed_json_to_value(node, AbilityScores)


def test_species_tracks_current_exact_label():
    sheet = SimpleNamespace()
    for species in SpeciesType:
        sheet.race = enum_label(species)
        assert character_species(sheet) is species
    for unknown in ("gnome", "Custom", None, []):
        sheet.race = unknown
        assert character_species(sheet) is None


def test_category_index_retains_order_and_current_class_and_level():
    categories = (FeatCategory.FIGHTING_STYLE, FeatCategory.GENERAL)
    expected = tuple(key for key, feat in GENERAL_FEATS.items() if feat.category in categories)
    for cls, level in ((ClassType.FIGHTER, 4), (ClassType.ROGUE, 8)):
        choice = feat_choice_definition(cls, level, categories)
        assert choice.candidates == expected + tuple(FIGHTING_STYLE_FEATS)
        assert (choice.characterClass, choice.classLevel) == (cls, level)
    assert feat_choice_definition(ClassType.FIGHTER, 4, ()).candidates == ()


def test_spell_membership_preserves_order_and_returns_fresh_filtered_lists():
    for spell_list in SpellListType:
        expected = [entry for entry in SPELL_METADATA.values() if spell_list in entry.spellLists]
        result = spell_metadata_for_list(spell_list)
        assert result == expected
        result.clear()
        assert spell_metadata_for_list(spell_list, exact_level=1) == [
            entry for entry in expected if SPELL_CATALOG[entry.spellId].level == 1
        ]
