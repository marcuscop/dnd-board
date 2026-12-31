"""SRD 5.2.1 pp. 25, 28–29, 50–51, 55, 59. Passive martial class features."""
from dnd_board.character_sheet import AbilityType, CharacterClassLevel, ClassType, SheetFeature, TimeEconomy, enum_label
from dnd_board.rules.shared.effects import (
    AmountCalculation, CalculatedAmount, CalculationType, CombinedAmount, FeatureMechanics, FixedAmount,
    SurfaceTravelRule, Modifier, ModifierOperation, OwnerWearsArmorPredicate, OwnerWearsHeavyArmorPredicate, OwnerWieldsShieldPredicate,
)


def unarmored_defense(key: str, source: str, ability: AbilityType, *, shields: bool) -> SheetFeature:
    parts = [
        FixedAmount(10),
        CalculatedAmount(AmountCalculation.SOURCE_ABILITY_MODIFIER, ability=AbilityType.DEXTERITY),
        CalculatedAmount(AmountCalculation.SOURCE_ABILITY_MODIFIER, ability=ability),
    ]
    predicates = [OwnerWearsArmorPredicate(False)]
    if shields:
        parts.append(CalculatedAmount(AmountCalculation.SOURCE_EQUIPPED_SHIELD_ARMOR_CLASS))
    else:
        predicates.append(OwnerWieldsShieldPredicate(False))
    return SheetFeature(
        key, f"Unarmored Defense ({source})", source, TimeEconomy.PASSIVE,
        f"Without armor, use 10 + Dexterity and {ability.name.title()} modifiers. "
        + ("You may use a Shield." if shields else "Requires no Shield."),
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.ARMOR_CLASS, ModifierOperation.BASE_FORMULA,
            predicates=predicates, amount=CombinedAmount(parts),
        )]),
    )


MONK_SPEED = ((2, 10), (6, 15), (10, 20), (14, 25), (18, 30))


def martial_features(classes: list[CharacterClassLevel]) -> list[SheetFeature]:
    features = []
    # Fighter supplies its scaling minimum through the progression table.
    grants = [
        enum_label(kind) for kind in (ClassType.BARBARIAN, ClassType.MONK, ClassType.PALADIN, ClassType.RANGER)
        if sum(c.level for c in classes if c.name == kind) >= 5
    ]
    if grants:
        features.append(SheetFeature(
            "martialExtraAttack", "Extra Attack", ", ".join(grants), TimeEconomy.PASSIVE,
            "You can attack twice per Attack action on your turn. Use the highest count across classes.",
            mechanics=FeatureMechanics(passiveModifiers=[
                Modifier(CalculationType.ATTACKS_PER_ACTION, ModifierOperation.MINIMUM, amount=FixedAmount(2)),
            ]),
        ))
    barbarian = sum(c.level for c in classes if c.name == ClassType.BARBARIAN)
    if barbarian:
        features.append(unarmored_defense("barbarianDefense", "Barbarian", AbilityType.CONSTITUTION, shields=True))
    if barbarian >= 5:
        features.append(SheetFeature(
            "fastMovement", "Fast Movement", "Barbarian", TimeEconomy.PASSIVE,
            "Speed increases by 10 ft while you are not wearing Heavy armor.",
            mechanics=FeatureMechanics(passiveModifiers=[Modifier(
                CalculationType.SPEED, ModifierOperation.ADD,
                predicates=[OwnerWearsHeavyArmorPredicate(False)], amount=FixedAmount(10),
            )]),
        ))
    if barbarian >= 7:
        features.append(SheetFeature(
            "feralInstinct", "Feral Instinct", "Barbarian", TimeEconomy.PASSIVE,
            "Gain Advantage on Initiative rolls.",
            mechanics=FeatureMechanics(passiveModifiers=[
                Modifier(CalculationType.INITIATIVE, ModifierOperation.ADVANTAGE),
            ]),
        ))
    monk = sum(c.level for c in classes if c.name == ClassType.MONK)
    if monk:
        features.append(unarmored_defense("monkDefense", "Monk", AbilityType.WISDOM, shields=False))
    bonus = next((feet for level, feet in reversed(MONK_SPEED) if monk >= level), 0)
    if bonus:
        features.append(SheetFeature(
            "unarmoredMovement", "Unarmored Movement", "Monk", TimeEconomy.PASSIVE,
            f"Speed increases by {bonus} ft while you wear no armor and wield no Shield.",
            mechanics=FeatureMechanics(passiveModifiers=[Modifier(
                CalculationType.SPEED, ModifierOperation.ADD,
                predicates=[OwnerWearsArmorPredicate(False), OwnerWieldsShieldPredicate(False)],
                amount=FixedAmount(bonus),
            )]),
        ))
    if monk >= 4:
        features.append(SheetFeature(
            "slowFall", "Slow Fall", "Monk", TimeEconomy.REACTION,
            f"When you fall, use Resolve fall to reduce fall damage by up to {5 * monk}.",
            mechanics=FeatureMechanics(fallReactionReduction=5 * monk),
        ))
    if monk >= 9:
        features.append(SheetFeature(
            "acrobaticMovement", "Acrobatic Movement", "Monk", TimeEconomy.PASSIVE,
            "While wearing no armor and wielding no Shield, move along vertical surfaces and across liquids "
            "on your turn. Protection from falling ends when the movement stops.",
            mechanics=FeatureMechanics(surfaceTravel=SurfaceTravelRule(
                vertical=True, liquid=True,
                predicates=[OwnerWearsArmorPredicate(False), OwnerWieldsShieldPredicate(False)],
            )),
        ))
    return features
