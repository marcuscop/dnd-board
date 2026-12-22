"""Ordinary Spellcasting capacity. SRD 5.2.1 pp. 25–26 and decision 026."""
from dataclasses import replace

from dnd_board.character_sheet import (
    CharacterClassLevel, ClassType, ResourceTracker, TimeEconomy, enum_key, enum_label, sanitize_identifier,
)
from dnd_board.rules.classes.fighter.base import FighterSubclassType
from dnd_board.rules.classes.rogue.base import RogueSubclassType
from dnd_board.rules.classes.wizard.base import WIZARD_LEVELS
from dnd_board.rules.shared.resources import SPELL_SLOT_RESOURCE_IDS

FULL_CASTERS = {ClassType.BARD, ClassType.CLERIC, ClassType.DRUID, ClassType.SORCERER, ClassType.WIZARD}
HALF_CASTERS = {ClassType.PALADIN, ClassType.RANGER}
THIRD_CASTERS = {
    ClassType.FIGHTER: FighterSubclassType.ELDRITCH_KNIGHT,
    ClassType.ROGUE: RogueSubclassType.ARCANE_TRICKSTER,
}


def spellcasting_levels(classes: list[CharacterClassLevel]) -> dict[ClassType, int]:
    """Only classes granting Spellcasting participate. Combine split class rows before rounding."""
    levels = {}
    for entry in classes:
        if entry.level > 0:
            levels[entry.name] = levels.get(entry.name, 0) + entry.level
    return {
        kind: level for kind, level in levels.items()
        if kind in FULL_CASTERS or kind in HALF_CASTERS or (
            kind in THIRD_CASTERS and level >= 3
            and any(c.name == kind and c.subclass == THIRD_CASTERS[kind] for c in classes)
        )
    }


def combined_level(levels: dict[ClassType, int]) -> int:
    full = sum(level for kind, level in levels.items() if kind in FULL_CASTERS)
    half = sum((level + 1) // 2 for kind, level in levels.items() if kind in HALF_CASTERS)
    third = sum(level // 3 for kind, level in levels.items() if kind in THIRD_CASTERS)
    return full + half + third


def ordinary_slots(classes: list[CharacterClassLevel], overrides: dict[str, int]) -> list[ResourceTracker]:
    levels = spellcasting_levels(classes)
    if not levels:
        return []
    legacy = {}
    if ClassType.ROGUE in levels:
        from dnd_board.rules.classes.rogue.archetypes import rogue_subclass_resources

        rogue = CharacterClassLevel(ClassType.ROGUE, levels[ClassType.ROGUE], RogueSubclassType.ARCANE_TRICKSTER)
        slots = [r for r in rogue_subclass_resources([rogue], None) if r.spellSlotLevel]
        if len(levels) == 1:
            return slots
        # Before shared pools, Arcane Trickster used subclass-specific save keys.
        legacy = {r.resource: overrides[r.id] for r in slots if r.id in overrides}
    if len(levels) == 1 and ClassType.FIGHTER in levels:
        from dnd_board.rules.classes.fighter.archetypes import fighter_subclass_resources

        fighter = CharacterClassLevel(ClassType.FIGHTER, levels[ClassType.FIGHTER], FighterSubclassType.ELDRITCH_KNIGHT)
        return [r for r in fighter_subclass_resources([fighter], None) if r.spellSlotLevel]

    source = enum_label(next(iter(levels))) if len(levels) == 1 else "Multiclass"
    counts = WIZARD_LEVELS[min(combined_level(levels), max(WIZARD_LEVELS))].spell_slots
    return [
        ResourceTracker(enum_key(resource), resource.value, legacy.get(resource, count), count,
                        TimeEconomy.SPECIAL, f"Level {rank} {source} spell slots.", resource,
                        source=source, spellSlotLevel=rank)
        for rank, (resource, count) in enumerate(zip(SPELL_SLOT_RESOURCE_IDS, counts), 1) if count
    ]


def with_ordinary_slots(
    classes: list[CharacterClassLevel], authored: list[ResourceTracker],
    defaults: list[ResourceTracker], overrides: dict[str, int],
) -> list[ResourceTracker]:
    # An authored slot list defines the entire pool, even if some ranks are absent.
    if any(r.resource in SPELL_SLOT_RESOURCE_IDS for r in authored):
        return authored
    resources = [*authored, *(r for r in defaults if r.resource not in SPELL_SLOT_RESOURCE_IDS)]
    # The sheet API normalizes IDs. Reserve custom names before projecting shared
    # slots so neither a legacy alias nor a new slot can spend another tracker.
    reserved = {sanitize_identifier(r.id) for r in authored}
    available = {k: v for k, v in overrides.items() if sanitize_identifier(k) not in reserved}
    for slot in ordinary_slots(classes, available):
        if sanitize_identifier(slot.id) in reserved:
            index = 1
            while sanitize_identifier(f"slot-{index}-{slot.id}") in reserved:
                index += 1
            slot = replace(slot, id=f"slot-{index}-{slot.id}")
        resources.append(slot)
    return resources
