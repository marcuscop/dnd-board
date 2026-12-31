from dataclasses import replace

from dnd_board.character_sheet import AbilityType, ClassType, SpellId, SpellSource, enum_key, enum_label
from dnd_board.rules.feats import GeneralFeatType, normalize_feat_key, parse_general_feat
from dnd_board.rules.progression import _spell_choice_definitions, spell_choice_candidates
from dnd_board.rules.shared.progression_definitions import (
    SelectionReplacementPolicy, SpellChoiceDefinition, SpellCollection, SpellConstraint, SpellPool,
)
from dnd_board.rules.spells import SPELL_CATALOG, class_spell_entries


def test_feat_lookup_preserves_first_match_and_aliases():
    expected = {}
    for feat in GeneralFeatType:
        for alias in (feat.name, enum_key(feat), enum_label(feat)):
            key = normalize_feat_key(alias)
            expected.setdefault(key, feat)
            assert parse_general_feat(alias) == expected[key]
            assert parse_general_feat(f"  {alias.swapcase().replace('_', '-')}  ") == expected[key]
    assert parse_general_feat("custom-DM-feature") is None


def test_spell_options_borrow_definitions_but_grants_are_independent():
    shield = SPELL_CATALOG[SpellId.SHIELD]
    custom = replace(shield, description="Custom shield")
    choice = SpellChoiceDefinition(
        pool=SpellPool.CLASS_SPELL_LIST, poolClass=ClassType.WIZARD,
        count=1, constraints=(SpellConstraint.NON_CANTRIP,), maximumSpellLevel=1,
        destination=SpellCollection.KNOWN, source=SpellSource.WIZARD,
        castingAbility=AbilityType.CHARISMA, replacement=SelectionReplacementPolicy.SAME_SOURCE,
        supplementalSpells=(SpellId.SHIELD,), supplementalSpellEntries=(custom,),
    )
    options = _spell_choice_definitions(choice, [])
    expected = class_spell_entries(
        ClassType.WIZARD, source=choice.source, casting_ability=choice.castingAbility, maximum_level=1,
    )
    assert [s.id for s in options] == [s.id for s in expected if s.level == 1]
    assert all(s is (custom if s.id == shield.id else SPELL_CATALOG[s.id]) for s in options)

    def grant():
        return next(s for s in spell_choice_candidates(choice, [], []) if s.id == shield.id)

    first, second = grant(), grant()
    assert first.description == custom.description
    assert first.status.castingAbility == choice.castingAbility
    assert first.status.source == choice.source
    assert first.components is not second.components and first.components is not custom.components
    assert first.mechanics is not second.mechanics and first.mechanics is not custom.mechanics
