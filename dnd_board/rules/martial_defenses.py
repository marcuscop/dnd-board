"""SRD 5.2.1 pp. 25, 28–29, 50. Separate formulas share the normal AC selector."""
from dnd_board.character_sheet import AbilityType, CharacterClassLevel, ClassType, SheetFeature, TimeEconomy
from dnd_board.rules.shared.effects import (
    AmountCalculation, CalculatedAmount, CalculationType, CombinedAmount, FeatureMechanics, FixedAmount,
    Modifier, ModifierOperation, OwnerWearsArmorPredicate, OwnerWieldsShieldPredicate,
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


def martial_features(classes: list[CharacterClassLevel]) -> list[SheetFeature]:
    features = []
    barbarian = sum(c.level for c in classes if c.name == ClassType.BARBARIAN)
    if barbarian:
        features.append(unarmored_defense("barbarianDefense", "Barbarian", AbilityType.CONSTITUTION, shields=True))
    if barbarian >= 7:
        features.append(SheetFeature(
            "feralInstinct", "Feral Instinct", "Barbarian", TimeEconomy.PASSIVE,
            "Gain Advantage on Initiative rolls.",
            mechanics=FeatureMechanics(passiveModifiers=[
                Modifier(CalculationType.INITIATIVE, ModifierOperation.ADVANTAGE),
            ]),
        ))
    if any(c.name == ClassType.MONK and c.level >= 1 for c in classes):
        features.append(unarmored_defense("monkDefense", "Monk", AbilityType.WISDOM, shields=False))
    return features
