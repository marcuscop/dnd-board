"""Campaign-selected Metamagic and per-cast choices."""
from dataclasses import replace

from dnd_board.character_sheet import (
    CharacterClassLevel, CharacterSheet, ClassType, MetamagicOption, ResourceTracker, SheetFeature,
    SpellEntry, TimeEconomy, enum_key,
)
from dnd_board.rules.shared.effects import FeatureMechanics, ResourceExchange
from dnd_board.rules.shared.resources import ResourceCost, ResourceId, SPELL_SLOT_RESOURCE_IDS

QUICKENED_KEY_PREFIX = "quickened-"


# SRD 5.2.1 p. 66. Slot level, point cost, minimum Sorcerer level.
CREATED_SLOTS = ((1, 2, 2), (2, 3, 3), (3, 5, 5), (4, 6, 7), (5, 7, 9))


def font_of_magic(level: int, pact: ResourceTracker | None = None) -> SheetFeature:
    points = ResourceId.SORCERY_POINTS
    exchanges = [
        ResourceExchange(ResourceCost(slot), points, rank, TimeEconomy.SPECIAL)
        for rank, slot in enumerate(SPELL_SLOT_RESOURCE_IDS, 1)
    ]
    if pact:
        exchanges.append(ResourceExchange(ResourceCost(pact.resource), points, pact.spellSlotLevel, TimeEconomy.SPECIAL))
    exchanges.extend(
        ResourceExchange(ResourceCost(points, cost), SPELL_SLOT_RESOURCE_IDS[rank - 1], 1,
                         TimeEconomy.BONUS_ACTION, extendUntilLongRest=True)
        for rank, cost, minimum in CREATED_SLOTS if level >= minimum
    )
    return SheetFeature(
        "fontOfMagic", "Font of Magic", "Sorcerer", TimeEconomy.SPECIAL,
        "Convert slots to points without an action, or spend points and a Bonus Action "
        "to create a slot until the end of a Long Rest. Neither counts as casting a spell.",
        mechanics=FeatureMechanics(exchanges=tuple(exchanges)),
    )


def metamagic_grants(
    classes: list[CharacterClassLevel], options: list[MetamagicOption] | None,
) -> tuple[list[SheetFeature], list[ResourceTracker]]:
    level = sum(entry.level for entry in classes if entry.name == ClassType.SORCERER)
    if level < 2:
        return [], []
    from dnd_board.rules.pact_magic import pact_pool

    features = [font_of_magic(level, pact_pool(classes))]
    if MetamagicOption.QUICKENED_SPELL in (options or []):
        features.append(SheetFeature(
            "quickenedSpell", "Quickened Spell", "Sorcerer", TimeEconomy.SPECIAL,
            "Spend 2 Sorcery Points to cast an Action spell as a Bonus Action. "
            "You cannot cast a level 1+ spell before or after this casting on the same turn.",
            mechanics=FeatureMechanics(quickeningCost=ResourceCost(ResourceId.SORCERY_POINTS, 2)),
        ))
    resources = [ResourceTracker(
        "sorceryPoints", "Sorcery Points", level, level, TimeEconomy.SPECIAL,
        "Spend on Font of Magic or Metamagic. Regain all expended points on a Long Rest.", ResourceId.SORCERY_POINTS,
        source="Sorcerer",
    )]
    return features, resources


def sorcerer_slots(classes: list[CharacterClassLevel]) -> list[ResourceTracker]:
    # Single-class full casters share the same slot progression. Do not
    # combine a second pool with a multiclass or authored pool.
    if len(classes) != 1 or classes[0].name != ClassType.SORCERER:
        return []
    from dnd_board.rules.classes.wizard.base import WIZARD_LEVELS

    counts = WIZARD_LEVELS[min(classes[0].level, max(WIZARD_LEVELS))].spell_slots
    return [
        ResourceTracker(enum_key(resource), resource.value, count, count, TimeEconomy.SPECIAL,
                        f"Level {level} Sorcerer spell slots.", resource, source="Sorcerer", spellSlotLevel=level)
        for level, (resource, count) in enumerate(zip(SPELL_SLOT_RESOURCE_IDS, counts), 1) if count
    ]


def quickening_cost(sheet: CharacterSheet, spell: SpellEntry) -> ResourceCost | None:
    if spell.castingTime != TimeEconomy.ACTION or spell.castingDuration is not None:
        return None
    return next((f.mechanics.quickeningCost for f in sheet.features
                 if f.mechanics and f.mechanics.quickeningCost), None)


def quickened_variant(sheet: CharacterSheet, spell: SpellEntry) -> SpellEntry:
    cost = quickening_cost(sheet, spell)
    if cost is None:
        raise ValueError("Quickened Spell requires a known option and a spell with a casting time of one Action")
    return replace(spell, castingTime=TimeEconomy.BONUS_ACTION, quickeningCost=cost)
