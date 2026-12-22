"""Paladin spell access needed by the on-hit casting window."""
from dataclasses import replace

from dnd_board.character_sheet import (
    CharacterClassLevel, ClassType, ResourceTracker, RestType, SpellEntry, SpellId, SpellSource,
    TimeEconomy, enum_key,
)
from dnd_board.rules.shared.resources import ResourceId, SPELL_SLOT_RESOURCE_IDS
from dnd_board.rules.spells import paladin_spell_entry


def paladin_grants(
    classes: list[CharacterClassLevel], spells: list[SpellEntry], resources: list[ResourceTracker],
) -> tuple[list[SpellEntry], list[ResourceTracker]]:
    level = sum(c.level for c in classes if c.name == ClassType.PALADIN)
    if level < 1:
        return spells, []
    grants = []
    if len(classes) == 1 and not any(r.spellSlotLevel for r in resources):
        # Use the shared full-caster progression at half level rounded up.
        from dnd_board.rules.classes.wizard.base import WIZARD_LEVELS

        counts = WIZARD_LEVELS[min(10, (level + 1) // 2)].spell_slots
        grants.extend(
            ResourceTracker(enum_key(resource), resource.value, count, count, TimeEconomy.SPECIAL,
                            f"Level {slot} Paladin spell slots.", resource, source="Paladin", spellSlotLevel=slot)
            for slot, (resource, count) in enumerate(zip(SPELL_SLOT_RESOURCE_IDS, counts), 1) if count
        )
    if level < 2:
        return spells, grants

    resource = ResourceId.PALADINS_SMITE
    grants.append(ResourceTracker(
        enum_key(resource), resource.value, 1, 1, TimeEconomy.BONUS_ACTION,
        "Cast Divine Smite once without spending a slot. Recharges on a Long Rest.", resource, source="Paladin",
    ))
    prepared = paladin_spell_entry(SpellId.DIVINE_SMITE)
    prepared.status = replace(prepared.status, resourceId=resource, reset=RestType.LONG_REST)
    # Replace an earlier manual Paladin preparation. Preserve independent grants.
    retained = [s for s in spells if not (
        s.id == prepared.id and s.source in (None, SpellSource.PALADIN)
        and s.resourceId in (None, resource)
    )]
    return [*retained, prepared], grants
