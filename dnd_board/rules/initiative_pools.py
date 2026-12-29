"""SRD 5.2.1 pp. 28–33, 41–43, 49–52. Track the owner's uses independently of ongoing effects."""
from dnd_board.character_sheet import (
    AbilityScores, CharacterClassLevel, ClassType, ResourceTracker, SheetAbility,
    TimeEconomy, ability_modifier, enum_key, sanitize_identifier,
)
from dnd_board.rules.shared.resources import (
    RESOURCE_DEFINITIONS, ResourceId, ResourceRecovery, ResourceRecoveryTrigger,
)


def initiative_pools(
    classes: list[CharacterClassLevel], scores: AbilityScores, configured: list[ResourceTracker],
) -> tuple[list[SheetAbility], list[ResourceTracker]]:
    abilities = []
    pools = []
    reserved = {sanitize_identifier(r.id) for r in configured}

    def grant(resource: ResourceId, source: str, maximum: int, description: str,
              *extra: ResourceRecovery) -> None:
        # An authored tracker replaces the class default, including its recovery policy.
        authored = next((r for r in configured if r.resource == resource), None)
        if authored:
            if not authored.rollActions:
                abilities.append(SheetAbility(
                    authored.id, authored.name, authored.source or source, authored.activation,
                    authored.description, resourceId=resource,
                ))
            return
        key = enum_key(resource)
        index = 0
        while sanitize_identifier(key) in reserved:
            index += 1
            key = f"pool-{index}-{enum_key(resource)}"
        pools.append(ResourceTracker(
            key, resource.value, maximum, maximum, TimeEconomy.SPECIAL, description, resource,
            source=source, recoveries=RESOURCE_DEFINITIONS[resource].recoveries + extra,
        ))
        abilities.append(SheetAbility(
            key, resource.value, source, TimeEconomy.SPECIAL, description, resourceId=resource,
        ))

    bard = sum(c.level for c in classes if c.name == ClassType.BARD)
    if bard:
        extra = []
        description = "Track uses granted at the table. A Long Rest restores all uses."
        if bard >= 5:
            extra.append(ResourceRecovery(ResourceRecoveryTrigger.SHORT_REST))
            description += " Font of Inspiration also restores all uses on a Short Rest."
        if bard >= 18:
            extra.append(ResourceRecovery(ResourceRecoveryTrigger.INITIATIVE, restoreTo=2))
            description += " Superior Inspiration restores spent uses to two on rolling Initiative, up to capacity."
        grant(ResourceId.BARDIC_INSPIRATION, "Bard", max(1, ability_modifier(scores.charisma)), description, *extra)

    druid = sum(c.level for c in classes if c.name == ClassType.DRUID)
    if druid >= 2:
        extra = []
        description = "Track uses spent at the table. A Short Rest restores one use and a Long Rest restores all."
        if druid >= 20:
            extra.append(ResourceRecovery(ResourceRecoveryTrigger.INITIATIVE, restoreTo=1))
            description += " Evergreen Wild Shape restores one use on rolling Initiative when empty."
        grant(ResourceId.WILD_SHAPE, "Druid", 2 + (druid >= 6) + (druid >= 17), description, *extra)
    barbarian = sum(c.level for c in classes if c.name == ClassType.BARBARIAN)
    if barbarian:
        uses = 2 + sum(barbarian >= threshold for threshold in (3, 6, 12, 17))
        grant(ResourceId.RAGE, "Barbarian", uses,
              "Track uses spent at the table. A Short Rest restores one use and a Long Rest restores all.")

    monk = sum(c.level for c in classes if c.name == ClassType.MONK)
    if monk >= 2:
        grant(ResourceId.FOCUS_POINTS, "Monk", monk,
              "Track points spent at the table. A Short or Long Rest restores all points.")
    return abilities, pools
