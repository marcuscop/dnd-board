"""SRD 5.2.1 pp. 25–26, 70–72. Pact slots never enter the Spellcasting table."""
from dnd_board.character_sheet import CharacterClassLevel, ClassType, ResourceTracker, TimeEconomy, enum_key
from dnd_board.rules.shared.resources import ResourceId


def pact_pool(classes: list[CharacterClassLevel]) -> ResourceTracker | None:
    level = sum(c.level for c in classes if c.name == ClassType.WARLOCK)
    if not level:
        return None
    count = 1 + sum(level >= threshold for threshold in (2, 11, 17))
    rank = min(5, (level + 1) // 2)
    resource = ResourceId.PACT_MAGIC_SLOTS
    return ResourceTracker(
        enum_key(resource), f"Pact Magic · Level {rank}", count, count, TimeEconomy.SPECIAL,
        "Regain all Pact Magic slots after a Short or Long Rest.", resource,
        source="Warlock", spellSlotLevel=rank,
    )


def spellcasting_classes(classes: list[CharacterClassLevel]) -> list[CharacterClassLevel]:
    return [c for c in classes if c.name != ClassType.WARLOCK]


def invocation_features(config, pool: ResourceTracker):
    """An authored bond identifies a weapon instance, independent of its equipped slot."""
    from dnd_board.character_sheet import (
        AbilityType, ConditionType, CreatureSize, DamageType, DiceType, Invocation, SheetFeature, WeaponCategory,
    )
    from dnd_board.rules.encounter import UsageScope
    from dnd_board.rules.equipment import EQUIPMENT_DEFINITIONS, WeaponTrainingCategory
    from dnd_board.rules.shared.effects import DamageEffect, DiceAmount, FeatureMechanics, WeaponBondRule, WeaponHitBenefit
    from dnd_board.rules.shared.resources import ResourceCost

    choices = config.invocations or []
    weapon = config.pactWeaponId
    if (Invocation.PACT_OF_THE_BLADE not in choices or len(set(choices)) != len(choices)
            or ConditionType.DEAD in (config.conditions or [])):
        return
    yield SheetFeature(
        "pactOfTheBlade", "Pact of the Blade", "Warlock", TimeEconomy.BONUS_ACTION,
        "Conjure a melee weapon in hand or touch a magic weapon to bond. Gain proficiency. "
        "While held it can replace unconsumed material components without a stated cost.",
        mechanics=FeatureMechanics(proficientWeaponId=weapon, weaponBond=WeaponBondRule(
            forms=tuple(key for key, d in EQUIPMENT_DEFINITIONS.items()
                        if d.weaponCategory == WeaponCategory.MELEE
                        and d.weaponTraining in (WeaponTrainingCategory.SIMPLE, WeaponTrainingCategory.MARTIAL)),
            alternateAbility=AbilityType.CHARISMA,
            alternateDamage=(DamageType.NECROTIC, DamageType.PSYCHIC, DamageType.RADIANT),
            distanceFeet=5, separationMinutes=1,
        )),
    )
    level = sum(c.level for c in config.classes if c.name == ClassType.WARLOCK)
    if weapon and level >= 5 and Invocation.ELDRITCH_SMITE in choices:
        dice = 1 + pool.spellSlotLevel
        yield SheetFeature(
            "eldritchSmite", "Eldritch Smite", "Warlock", TimeEconomy.SPECIAL,
            f"Once per turn on a pact weapon hit, add {dice}d8 Force damage. No action or spell declaration.",
            mechanics=FeatureMechanics(weaponHitBenefit=WeaponHitBenefit(
                weapon, ResourceCost(pool.resource), ResourceId.ELDRITCH_SMITE, UsageScope.ONCE_ON_ANY_TURN,
                DamageEffect(DiceAmount(dice, DiceType.D8), DamageType.FORCE), ConditionType.PRONE, CreatureSize.HUGE,
            )),
        )
