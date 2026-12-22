"""Half-caster spell slots and always-prepared signature spells."""
from dataclasses import replace

from dnd_board.character_sheet import (
    CharacterClassLevel, ClassType, ResourceTracker, RestType, SpellEntry, SpellId,
    TimeEconomy, enum_key,
)
from dnd_board.rules.shared.resources import ResourceId, SPELL_SLOT_RESOURCE_IDS
from dnd_board.rules.spells import paladin_spell_entry, ranger_spell_entry


def half_caster_grants(
    classes: list[CharacterClassLevel], spells: list[SpellEntry], resources: list[ResourceTracker],
) -> tuple[list[SpellEntry], list[ResourceTracker]]:
    grants = []
    for kind in (ClassType.PALADIN, ClassType.RANGER):
        level = sum(c.level for c in classes if c.name == kind)
        if level:
            spells, extra = _class_grants(kind, level, spells, len(classes) == 1, resources)
            grants.extend(extra)
    return spells, grants


def _class_grants(kind, level, spells, single_class, resources):
    grants = []
    name = "Ranger" if kind == ClassType.RANGER else "Paladin"
    if single_class and not any(r.spellSlotLevel for r in resources):
        # Use the shared full-caster progression at half level rounded up.
        from dnd_board.rules.classes.wizard.base import WIZARD_LEVELS

        counts = WIZARD_LEVELS[min(10, (level + 1) // 2)].spell_slots
        grants.extend(
            ResourceTracker(enum_key(resource), resource.value, count, count, TimeEconomy.SPECIAL,
                            f"Level {slot} {name} spell slots.", resource, source=name, spellSlotLevel=slot)
            for slot, (resource, count) in enumerate(zip(SPELL_SLOT_RESOURCE_IDS, counts), 1) if count
        )
    if kind == ClassType.RANGER:
        resource = ResourceId.FAVORED_ENEMY
        uses = min(6, 2 + (level - 1) // 4)
        prepared = ranger_spell_entry(SpellId.HUNTER_S_MARK)
    elif level >= 2:
        resource = ResourceId.PALADINS_SMITE
        uses = 1
        prepared = paladin_spell_entry(SpellId.DIVINE_SMITE)
    else:
        return spells, grants
    grants.append(ResourceTracker(
        enum_key(resource), resource.value, uses, uses, TimeEconomy.BONUS_ACTION,
        f"Cast {prepared.id.value} without spending a slot. Recharges on a Long Rest.", resource, source=name,
    ))
    prepared.status = replace(prepared.status, resourceId=resource, reset=RestType.LONG_REST)
    prepared.resourceCosts = ()  # Payment is selected at cast time, including the free option.
    # Replace an earlier manual preparation. Preserve independent grants.
    retained = [s for s in spells if not (
        s.id == prepared.id and s.source in (None, prepared.source)
        and s.resourceId in (None, resource)
    )]
    return [*retained, prepared], grants
