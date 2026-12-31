"""SRD 5.2.1 pp. 50, 90–91, 190. Check equipment at the strike."""
from dataclasses import dataclass, replace

from dnd_board.character_sheet import (
    AbilityType, AttackAction, AttackActionType, AttackKind, TimeEconomy, CharacterSheet, ClassType, DiceType, EquipmentSlot, EquipmentType, MovementAction,
    WeaponCategory, attack_action_with_default_mechanics, attack_equipment_item, enum_label,
    WeaponProperty, ability_modifier, enum_key, worn_armor,
)
from dnd_board.rules.shared.resources import ResourceCost, ResourceId
from dnd_board.rules.shared.effects import (
    DiceAmount, DiceThreshold, ThresholdDiceExpression, WeaponAttackModification,
    WeaponAttackOption, WeaponAttackOptionId as Option,
)
from dnd_board.rules.equipment import WeaponTrainingCategory, WeaponTrainingProfile, equipment_definition


@dataclass(frozen=True)
class StrikeTraining:
    source: ClassType
    ability: AbilityType
    weapons: WeaponTrainingProfile

    def available(self, sheet: CharacterSheet) -> bool:
        if not any(c.name == self.source and c.level >= 1 for c in sheet.classes):
            return False
        conjured = sheet.activeConcentration and sheet.activeConcentration.conjuredWeapon
        if worn_armor(sheet.equipment) or (conjured and conjured.present):
            return False
        for item in sheet.equipment:
            if item.slot not in (EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND, EquipmentSlot.TWO_HANDS):
                continue
            if item.itemType == EquipmentType.SHIELD:
                return False
            if item.itemType == EquipmentType.WEAPON:
                definition = equipment_definition(item.definitionId) if item.definitionId else None
                if (not definition or definition.weaponCategory != WeaponCategory.MELEE
                        or not self.weapons.permits(definition)):
                    return False
        return True


MARTIAL_ARTS = StrikeTraining(
    ClassType.MONK, AbilityType.DEXTERITY,
    WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE,), (WeaponProperty.LIGHT,)),
)


@dataclass(frozen=True)
class StrikeSequence:
    source: str
    training: ClassType
    thresholds: tuple[tuple[int, int], ...]
    costs: tuple[ResourceCost, ...]

    def count(self, sheet: CharacterSheet) -> int:
        level = sum(c.level for c in sheet.classes if c.name == self.training)
        return next((count for minimum, count in reversed(self.thresholds) if level >= minimum), 0)


FLURRY = StrikeSequence("flurryOfBlows", ClassType.MONK, ((2, 2), (10, 3)),
                         (ResourceCost(ResourceId.FOCUS_POINTS),))


def bonus_strike(sheet: CharacterSheet, attack: AttackAction | None = None) -> bool:
    """A single ordinary Unarmed Strike, independent of any Attack action."""
    return (attack is None or ordinary_strike(attack)) and MARTIAL_ARTS.available(sheet)


def ordinary_strike(attack: AttackAction) -> bool:
    return (
        attack.attackType == AttackActionType.UNARMED_STRIKE
        and attack.activation == TimeEconomy.ACTION and attack.attackKind == AttackKind.STANDARD
        and not attack.placeholder and not attack.resourceCosts
        and attack.mechanics == attack_action_with_default_mechanics(replace(attack, mechanics=None)).mechanics
    )


def strike_dcs(sheet: CharacterSheet) -> dict[str, int]:
    abilities = [AbilityType.STRENGTH]
    if MARTIAL_ARTS.available(sheet):
        abilities.append(MARTIAL_ARTS.ability)
    return {enum_key(a): 8 + sheet.proficiencyBonus + ability_modifier(getattr(sheet.abilityScores, enum_key(a)))
            for a in abilities}


def martial_die(level: int) -> DiceType:
    return DiceType.D12 if level >= 17 else DiceType.D10 if level >= 11 else DiceType.D8 if level >= 5 else DiceType.D6


def strike_options(sheet: CharacterSheet, attacks: list[AttackAction]) -> list[AttackAction]:
    if not MARTIAL_ARTS.available(sheet):
        return attacks
    die = martial_die(sum(c.level for c in sheet.classes if c.name == MARTIAL_ARTS.source))
    # Resolve class progression here. Shared damage thresholds use total level.
    dice = ThresholdDiceExpression((DiceThreshold(1, DiceAmount(1, die)),))
    return [_options(sheet, attack, dice) for attack in attacks]


def _options(sheet: CharacterSheet, attack: AttackAction, dice: ThresholdDiceExpression) -> AttackAction:
    if attack.attackType != AttackActionType.UNARMED_STRIKE and not attack_equipment_item(sheet, attack):
        return attack
    if attack.attackType == AttackActionType.TORCH or attack.ability not in (AbilityType.STRENGTH, AbilityType.DEXTERITY):
        return attack
    # Rebuilding a weapon's damage must never discard bespoke effects or a spell's choices.
    if attack.mechanics != attack_action_with_default_mechanics(replace(attack, mechanics=None)).mechanics:
        return attack
    options = list(attack.weaponAttackOptions or ())
    if any(o.id not in (Option.STRENGTH, Option.DEXTERITY, Option.THROW_STRENGTH, Option.THROW_DEXTERITY)
           for o in options):
        return attack
    if not options:
        key = Option.STRENGTH if attack.ability == AbilityType.STRENGTH else Option.DEXTERITY
        options.append(WeaponAttackOption(key, enum_label(attack.ability), WeaponAttackModification(fixedAbility=attack.ability)))
    for original in tuple(options):
        if original.modification.fixedAbility != AbilityType.STRENGTH:
            continue
        throwing = original.id == Option.THROW_STRENGTH
        key = Option.THROW_DEXTERITY if throwing else Option.DEXTERITY
        if not any(o.id == key for o in options):
            options.append(WeaponAttackOption(key, ("Throw · " if throwing else "") + "Dexterity",
                                              replace(original.modification, fixedAbility=MARTIAL_ARTS.ability)))
    die = dice.thresholds[0].dice.diceType
    replacements = [
        WeaponAttackOption(Option["MARTIAL_" + option.id.name],
                           f"{option.label} · Martial Arts 1d{die.value}",
                           replace(option.modification, damageDice=dice))
        for option in options
    ]
    return replace(attack, weaponAttackOptions=options + replacements)


@dataclass(frozen=True)
class DefenseOption:
    label: str
    costs: tuple[ResourceCost, ...] = ()
    dodge: bool = False
    temporary_die: DiceType | None = None
    activation: TimeEconomy = TimeEconomy.BONUS_ACTION
    movement: MovementAction = MovementAction.DISENGAGE


@dataclass(frozen=True)
class PatientDefense:
    focus: int
    free: DefenseOption
    focused: DefenseOption


def patient_defense(sheet: CharacterSheet) -> PatientDefense | None:
    level = sum(c.level for c in sheet.classes if c.name == ClassType.MONK)
    if level < 2:
        return None
    cost = ResourceCost(ResourceId.FOCUS_POINTS)
    focus = next((r.currentUses for r in sheet.resources if r.resource == cost.resource), 0)
    die = martial_die(level) if level >= 10 else None
    label = "Patient Defense · Bonus Action · Disengage"
    paid = label + " + Dodge · 1 Focus" + (f" · 2d{die.value} temporary HP" if die else "")
    return PatientDefense(focus, DefenseOption(label), DefenseOption(paid, (cost,), dodge=True, temporary_die=die))


@dataclass(frozen=True)
class DashOption:
    costs: tuple[ResourceCost, ...] = ()
    disengage: bool = False
    jump_multiplier: int = 1
    passenger: bool = False
    activation: TimeEconomy = TimeEconomy.BONUS_ACTION


def step_of_the_wind(sheet: CharacterSheet, focused: bool) -> DashOption | None:
    level = sum(c.level for c in sheet.classes if c.name == ClassType.MONK)
    if level < 2:
        return None
    if not focused:
        return DashOption()
    return DashOption((ResourceCost(ResourceId.FOCUS_POINTS),), disengage=True,
                      jump_multiplier=2, passenger=level >= 10)
