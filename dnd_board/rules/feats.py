from __future__ import annotations

from dataclasses import dataclass, field, replace
from enum import Enum, auto

from dnd_board.character_sheet import (
    ActivationTiming,
    AbilityType,
    ArmorCategory,
    AttackAction,
    AttackActionType,
    AttackDamageAbilityModifierMode,
    AttackKind,
    AttackRangeType,
    CharacterClassLevel,
    ClassType,
    CLASS_HIT_DICE,
    ConditionType,
    DamageType,
    DiceType,
    EquipmentItem,
    EquipmentSlot,
    EquipmentType,
    FightingStyleType,
    HIT_DIE_RESOURCES,
    ResourceTracker,
    RollAction,
    RollModifierBreakdown,
    RollModifierType,
    RollResolutionMode,
    SheetAbility,
    SheetFeature,
    SkillType,
    TimeEconomy,
    WeaponCategory,
    WeaponProperty,
    enum_key,
    enum_label,
)
from dnd_board.rules.sources import RuleSource, is_legacy_source, rule_source_label
from dnd_board.rules.equipment import CLASS_ARMOR_TRAINING, CLASS_WEAPON_TRAINING, MULTICLASS_ARMOR_TRAINING, MULTICLASS_WEAPON_TRAINING, EquipmentId, WeaponTrainingCategory, WeaponTrainingProfile, catalog_attack_weapon_training
from dnd_board.rules.species import SpeciesType
from dnd_board.rules.shared.tool_types import MUSICAL_INSTRUMENT_OPTIONS, SELECTABLE_TOOL_TYPES, ToolType
from dnd_board.rules.shared.effects import (
    AbilityScoreAdjustmentChoice,
    AddPendingWeaponDamageDice,
    AmountCalculation,
    AllPredicate,
    AnyPredicate,
    ApplyEffect,
    ApplyEffectOperation,
    ActivatedEffect,
    ChoiceEffect,
    EffectChoice,
    EffectChoiceOption,
    ConditionChangeEffect,
    ConditionOperation,
    AttackRoll,
    AttackRollEffect,
    AttackRollType,
    CalculatedAmount,
    CalculationType,
    CombinedAmount,
    DamageEffect,
    DiceAmount,
    DifficultyClass,
    DifficultyClassType,
    FeatureMechanics,
    HitDieAction,
    EffectDuration,
    EffectDurationType,
    EffectSelectionExclusion,
    EndingCondition,
    EndingConditionType,
    FixedAmount,
    GrantedAction,
    GrantedActionId,
    Interaction,
    InteractionDecision,
    InteractionDecisionType,
    InteractionEffectRecipient,
    InteractionTiming,
    Modifier,
    ModifierOperation,
    ModifierScope,
    MovementEffect,
    MovementType,
    ModifyPendingDamage,
    ModifyRoll,
    OwnerWearsArmorPredicate,
    OwnerWearsArmorCategoryPredicate,
    OwnerWearsHeavyArmorPredicate,
    OwnerAbilityScoreAtLeastPredicate,
    OwnerWieldsExactlyOneOneHandedWeaponPredicate,
    OwnerWieldsWeaponWithPropertyPredicate,
    OwnerWieldsShieldPredicate,
    OwnerWieldsWeaponOrShieldPredicate,
    PendingDamageModificationType,
    PendingDamageIsWeaponDicePredicate,
    PendingDamageDieAtMostPredicate,
    PendingDamageTypePredicate,
    PendingDamageRerollSelection,
    Predicate,
    PromptResponder,
    RerollPendingDamage,
    ReplaceRollOutcome,
    ResolutionEventType,
    RollOutcome,
    RollOutcomePredicate,
    RollModificationType,
    SequenceEffect,
    SavingThrowAbilityPredicate,
    SavingThrow,
    SavingThrowEffect,
    SuccessfulSaveForHalfDamagePredicate,
    SelectionId,
    SelectWeaponEffect,
    SpellDamageTraitChoice,
    SourceAttackKindPredicate,
    SourceAttackTypePredicate,
    SourceAttackCriticalPredicate,
    SourceAttackRangePredicate,
    SourceDamageAbilityModifierPredicate,
    SourceIsAttackPredicate,
    SourceIsSpellPredicate,
    SourceIsOwnerPredicate,
    SourceUsesTimeEconomyPredicate,
    SourceWeaponCategoryPredicate,
    SourceWeaponEquipmentPredicate,
    TargetIsOwnerPredicate,
    TargetHitPointsAtMostPredicate,
    TargetHasConditionPredicate,
    WeaponHasAnyPropertyPredicate,
    WeaponHasPropertyPredicate,
    WithinDistancePredicate,
    WeaponEligibility,
    WeaponAttackModification,
    WeaponDamageTypeReference,
    ThresholdDiceExpression,
    DiceThreshold,
    InstallOngoingEffect,
    OngoingEffect,
    OngoingReplacementPolicy,
)
from dnd_board.rules.encounter import TurnBoundary, TurnOccurrence, TurnParticipantReference, TurnTiming, UsageScope
from dnd_board.rules.shared.resources import ResourceCost, ResourceId, ResourceRecoveryTrigger, RestGrantCount, RestGrantRecipient, RestResourceGrant, ToolProficiencyRequirement


class FeatCategory(Enum):
    ORIGIN = auto()
    GENERAL = auto()
    FIGHTING_STYLE = auto()
    EPIC_BOON = auto()
    DRAGONMARK = auto()
    GREATER_DRAGONMARK = auto()
    PLANAR_PACT = auto()
    GREATER_PLANAR_PACT = auto()
    DARK_GIFT = auto()


class FeatSheetField(Enum):
    ABILITIES = "abilities"
    ABILITY_SCORES = "abilityScores"
    BACKGROUND = "background"
    CHARACTER_CLASS = "characterClass"
    CLASSES = "classes"
    FEATS = "feats"
    FEATURES = "features"
    PROFICIENCIES = "proficiencies"
    RACE = "race"
    SPELLS = "spells"


class FeatFeatureField(Enum):
    DESCRIPTION = "description"
    ID = "id"
    NAME = "name"


class FeatAbilityId(Enum):
    CHARGER = "charger"
    POLEARM_REACTIVE_STRIKE = "polearmReactiveStrike"
    SENTINEL_GUARDIAN = "sentinelGuardian"
    HEALER = "healer"
    LUCKY_ADVANTAGE = "luckyAdvantage"
    LUCKY_DISADVANTAGE = "luckyDisadvantage"
    KEEN_MIND_QUICK_STUDY = "keenMindQuickStudy"
    OBSERVANT_QUICK_SEARCH = "observantQuickSearch"
    TELEKINETIC_SHOVE = "telekineticShove"
    BOON_OF_COMBAT_PROWESS = "boonOfCombatProwess"
    BOON_OF_DIMENSIONAL_TRAVEL = "boonOfDimensionalTravel"
    BOON_OF_FATE = "boonOfFate"
    BOON_OF_RECOVERY = "boonOfRecovery"
    RECOVER_VITALITY = "recoverVitality"
    BOON_OF_SPEED_ESCAPE = "boonOfSpeedEscape"


class FeatOptionId(Enum):
    ELEMENTAL_ADEPT_ACID = auto()
    ELEMENTAL_ADEPT_COLD = auto()
    ELEMENTAL_ADEPT_FIRE = auto()
    ELEMENTAL_ADEPT_LIGHTNING = auto()
    ELEMENTAL_ADEPT_THUNDER = auto()


@dataclass(frozen=True)
class FeatSelectionOption:
    id: FeatOptionId
    damageType: DamageType


class FeatCharacterClassField(Enum):
    LEVEL = "level"


class GeneralFeatType(Enum):
    ACTOR = auto()
    ALERT = auto()
    ARTIFICER_INITIATE = auto()
    ATHLETE = auto()
    BOUNTIFUL_LUCK = auto()
    CHARGER = auto()
    CHEF = auto()
    CROSSBOW_EXPERT = auto()
    CRAFTER = auto()
    CRUSHER = auto()
    DEFENSIVE_DUELIST = auto()
    DRAGON_FEAR = auto()
    DRAGON_HIDE = auto()
    DROW_HIGH_MAGIC = auto()
    DUAL_WIELDER = auto()
    DUNGEON_DELVER = auto()
    DURABLE = auto()
    DWARF_FORTITUDE = auto()
    ELDRITCH_ADEPT = auto()
    ELEMENTAL_ADEPT = auto()
    ELVEN_ACCURACY = auto()
    EMBER_OF_THE_FIRE_GIANT = auto()
    FADE_AWAY = auto()
    FEY_TELEPORTATION = auto()
    FEY_TOUCHED = auto()
    FIGHTING_INITIATE = auto()
    FLAMES_OF_PHLEGETHOS = auto()
    FURY_OF_THE_FROST_GIANT = auto()
    GIFT_OF_THE_CHROMATIC_DRAGON = auto()
    GIFT_OF_THE_GEM_DRAGON = auto()
    GIFT_OF_THE_METALLIC_DRAGON = auto()
    GRAPPLER = auto()
    GREAT_WEAPON_MASTER = auto()
    GUILE_OF_THE_CLOUD_GIANT = auto()
    GUNNER = auto()
    HEALER = auto()
    HEAVILY_ARMORED = auto()
    HEAVY_ARMOR_MASTER = auto()
    INFERNAL_CONSTITUTION = auto()
    INSPIRING_LEADER = auto()
    KEEN_MIND = auto()
    KEENNESS_OF_THE_STONE_GIANT = auto()
    LIGHTLY_ARMORED = auto()
    LINGUIST = auto()
    LUCKY = auto()
    MAGE_SLAYER = auto()
    MAGIC_INITIATE = auto()
    MARTIAL_ADEPT = auto()
    MEDIUM_ARMOR_MASTER = auto()
    METAMAGIC_ADEPT = auto()
    MOBILE = auto()
    MODERATELY_ARMORED = auto()
    MOUNTED_COMBATANT = auto()
    MUSICIAN = auto()
    OBSERVANT = auto()
    ORCISH_FURY = auto()
    PIERCER = auto()
    POISONER = auto()
    POLEARM_MASTER = auto()
    PRODIGY = auto()
    RESILIENT = auto()
    RITUAL_CASTER = auto()
    RUNE_SHAPER = auto()
    SAVAGE_ATTACKER = auto()
    SECOND_CHANCE = auto()
    SENTINEL = auto()
    SHADOW_TOUCHED = auto()
    SHARPSHOOTER = auto()
    SHIELD_MASTER = auto()
    SKILL_EXPERT = auto()
    SKILLED = auto()
    SKULKER = auto()
    SLASHER = auto()
    SOUL_OF_THE_STORM_GIANT = auto()
    SPELL_SNIPER = auto()
    SQUAT_NIMBLENESS = auto()
    STRIKE_OF_THE_GIANTS = auto()
    TAVERN_BRAWLER = auto()
    TELEKINETIC = auto()
    TELEPATHIC = auto()
    TOUGH = auto()
    VIGOR_OF_THE_HILL_GIANT = auto()
    WAR_CASTER = auto()
    WEAPON_MASTER = auto()
    WOOD_ELF_MAGIC = auto()
    ARCANE_ARTIST = "Arcane Artist"
    ARCANE_ELOQUENCE = "Arcane Eloquence"
    ARCANE_INFILTRATOR = "Arcane Infiltrator"
    ARCANE_OMENS = "Arcane Omens"
    ARCANE_OVERLOAD = "Arcane Overload"
    ARCANE_SAFEGUARD = "Arcane Safeguard"
    ARCANE_UNDERTAKER = "Arcane Undertaker"
    FAMILIAR_FRIEND = "Familiar Friend"
    PORTAL_JUMPER = "Portal Jumper"
    TRANSMUTED_ANATOMY = "Transmuted Anatomy"
    SHARP_EYE = "Sharp Eye"
    SURVIVOR = "Survivor"
    CULT_OF_THE_DRAGON_INITIATE = "Cult of the Dragon Initiate"
    EMERALD_ENCLAVE_FLEDGLING = "Emerald Enclave Fledgling"
    HARPER_AGENT = "Harper Agent"
    LORDS_ALLIANCE_AGENT = "Lords' Alliance Agent"
    PURPLE_DRAGON_ROOK = "Purple Dragon Rook"
    SPELLFIRE_SPARK = "Spellfire Spark"
    TYRO_OF_THE_GAUNTLET = "Tyro of the Gauntlet"
    ZHENTARIM_RUFFIAN = "Zhentarim Ruffian"
    CHILD_OF_THE_SUN = "Child of the Sun"
    SHADOWMOOR_HEXER = "Shadowmoor Hexer"
    TIRELESS_REVELER = "Tireless Reveler"
    VAMPIRE_HUNTER = "Vampire Hunter"
    VAMPIRE_S_PLAYTHING = "Vampire's Plaything"
    ABILITY_SCORE_IMPROVEMENT = "Ability Score Improvement"
    MARTIAL_WEAPON_TRAINING = "Martial Weapon Training"
    SHIFTING_COMBATANT = "Shifting Combatant"
    SPEEDY = "Speedy"
    TACTICAL_COMBATANT = "Tactical Combatant"
    COLD_CASTER = "Cold Caster"
    DRAGONSCARRED = "Dragonscarred"
    ENCLAVE_MAGIC = "Enclave Magic"
    FAIRY_TRICKSTER = "Fairy Trickster"
    GENIE_MAGIC = "Genie Magic"
    HARPER_TEAMWORK = "Harper Teamwork"
    LORDLY_RESOLVE = "Lordly Resolve"
    MYTHAL_TOUCHED = "Mythal Touched"
    ORDER_S_RESILIENCE = "Order's Resilience"
    PURPLE_DRAGON_COMMANDANT = "Purple Dragon Commandant"
    SPELLFIRE_ADEPT = "Spellfire Adept"
    STREET_JUSTICE = "Street Justice"
    ZHENTARIM_TACTICS = "Zhentarim Tactics"
    BLOODLUST = "Bloodlust"
    BOMBER = "Bomber"
    CLOYING_MISTS = "Cloying Mists"
    DELICIOUS_PAIN = "Delicious Pain"
    LIGHT_BRINGER = "Light Bringer"
    LOVE_BITES = "Love Bites"
    PUTREFY = "Putrefy"
    REBUKE = "Rebuke"
    TREACHEROUS_ALLURE = "Treacherous Allure"
    VAMPIRE_TOUCHED = "Vampire Touched"
    BOON_OF_COMBAT_PROWESS = "Boon of Combat Prowess"
    BOON_OF_DIMENSIONAL_TRAVEL = "Boon of Dimensional Travel"
    BOON_OF_ENERGY_RESISTANCE = "Boon of Energy Resistance"
    BOON_OF_FATE = "Boon of Fate"
    BOON_OF_FORTITUDE = "Boon of Fortitude"
    BOON_OF_IRRESISTIBLE_OFFENSE = "Boon of Irresistible Offense"
    BOON_OF_RECOVERY = "Boon of Recovery"
    BOON_OF_SKILL = "Boon of Skill"
    BOON_OF_SPEED = "Boon of Speed"
    BOON_OF_SPELL_RECALL = "Boon of Spell Recall"
    BOON_OF_THE_NIGHT_SPIRIT = "Boon of the Night Spirit"
    BOON_OF_TRUESIGHT = "Boon of Truesight"
    BOON_OF_ERUPTING_SPELLPOWER = "Boon of Erupting Spellpower"
    BOON_OF_MAGIC_SCHOOL_MASTERY = "Boon of Magic School Mastery"
    BOON_OF_THE_IRON_MIND = "Boon of the Iron Mind"
    ABJURATION_ADEPT = "Abjuration Adept"
    CONJURATION_ADEPT = "Conjuration Adept"
    DIVINATION_ADEPT = "Divination Adept"
    ELEMENTAL_FAMILIAR = "Elemental Familiar"
    ENCHANTMENT_ADEPT = "Enchantment Adept"
    EVOCATION_ADEPT = "Evocation Adept"
    ILLUSION_ADEPT = "Illusion Adept"
    MAGIC_CONNOISSEUR = "Magic Connoisseur"
    NECROMANCY_ADEPT = "Necromancy Adept"
    OTHERWORLDLY_FAMILIAR = "Otherworldly Familiar"
    SOOTHING_FAMILIAR = "Soothing Familiar"
    SPELL_RESISTANT = "Spell Resistant"
    SPELL_SUBTERFUGE = "Spell Subterfuge"
    TRANSMUTATION_ADEPT = "Transmutation Adept"
    WARLIKE_FAMILIAR = "Warlike Familiar"
    BOON_OF_SIBERYS = "Boon of Siberys"
    BOON_OF_BLOODSHED = "Boon of Bloodshed"
    BOON_OF_BOUNTIFUL_HEALTH = "Boon of Bountiful Health"
    BOON_OF_COMMUNICATION = "Boon of Communication"
    BOON_OF_DESPERATE_RESILIENCE = "Boon of Desperate Resilience"
    BOON_OF_EXQUISITE_RADIANCE = "Boon of Exquisite Radiance"
    BOON_OF_FLUID_FORMS = "Boon of Fluid Forms"
    BOON_OF_FORTUNE_S_FAVOR = "Boon of Fortune's Favor"
    BOON_OF_POISON_MASTERY = "Boon of Poison Mastery"
    BOON_OF_REVELRY = "Boon of Revelry"
    BOON_OF_TERROR = "Boon of Terror"
    BOON_OF_THE_BRIGHT_SUN = "Boon of the Bright Sun"
    BOON_OF_THE_FURIOUS_STORM = "Boon of the Furious Storm"
    BOON_OF_THE_SOUL_DRINKER = "Boon of the Soul Drinker"
    BOON_OF_BLAZING_DAWN = "Boon of Blazing Dawn"
    BOON_OF_LOOMING_SHADOWS = "Boon of Looming Shadows"
    BOON_OF_MISTY_ESCAPE = "Boon of Misty Escape"
    ABERRANT_DRAGONMARK = "Aberrant Dragonmark"
    MARK_OF_DETECTION = "Mark of Detection"
    MARK_OF_FINDING = "Mark of Finding"
    MARK_OF_HANDLING = "Mark of Handling"
    MARK_OF_HEALING = "Mark of Healing"
    MARK_OF_HOSPITALITY = "Mark of Hospitality"
    MARK_OF_MAKING = "Mark of Making"
    MARK_OF_PASSAGE = "Mark of Passage"
    MARK_OF_SCRIBING = "Mark of Scribing"
    MARK_OF_SENTINEL = "Mark of Sentinel"
    MARK_OF_SHADOW = "Mark of Shadow"
    MARK_OF_STORM = "Mark of Storm"
    MARK_OF_WARDING = "Mark of Warding"
    GREATER_ABERRANT_MARK = "Greater Aberrant Mark"
    GREATER_MARK_OF_DETECTION = "Greater Mark of Detection"
    GREATER_MARK_OF_FINDING = "Greater Mark of Finding"
    GREATER_MARK_OF_HANDLING = "Greater Mark of Handling"
    GREATER_MARK_OF_HEALING = "Greater Mark of Healing"
    GREATER_MARK_OF_HOSPITALITY = "Greater Mark of Hospitality"
    GREATER_MARK_OF_MAKING = "Greater Mark of Making"
    GREATER_MARK_OF_PASSAGE = "Greater Mark of Passage"
    GREATER_MARK_OF_SCRIBING = "Greater Mark of Scribing"
    GREATER_MARK_OF_SENTINEL = "Greater Mark of Sentinel"
    GREATER_MARK_OF_SHADOW = "Greater Mark of Shadow"
    GREATER_MARK_OF_STORM = "Greater Mark of Storm"
    GREATER_MARK_OF_WARDING = "Greater Mark of Warding"
    POTENT_DRAGONMARK = "Potent Dragonmark"
    FEY_PACT = "Fey Pact"
    INFERNAL_PACT = "Infernal Pact"
    FEY_SENTINEL = "Fey Sentinel"
    FEY_TORMENTOR = "Fey Tormentor"
    INFERNAL_BULWARK = "Infernal Bulwark"
    INFERNAL_DRAGOON = "Infernal Dragoon"
    ABERRANT_ANATOMY = "Aberrant Anatomy"
    ECHOING_SOUL = "Echoing Soul"
    GATHERED_WHISPERS = "Gathered Whispers"
    LIVING_SHADOW = "Living Shadow"
    MIST_WALKER = "Mist Walker"
    SECOND_SKIN = "Second Skin"
    SYMBIOTIC_BEING = "Symbiotic Being"
    TOUCH_OF_DEATH = "Touch of Death"
    WATCHERS = "Watchers"


class FeatPrerequisiteType(Enum):
    ABILITY_SCORE = auto()
    ARMOR_PROFICIENCY = auto()
    BACKGROUND = auto()
    CHARACTER_LEVEL = auto()
    CHARACTER_FEATURE = auto()
    FEAT = auto()
    SPECIES = auto()
    SPECIES_SIZE = auto()
    SHIELD_TRAINING = auto()
    SPELLCASTING = auto()
    WEAPON_PROFICIENCY = auto()


class FeatCharacterFeatureType(Enum):
    FIGHTING_STYLE = "Fighting Style Feature"
    PACT_MAGIC = "Pact Magic Feature"
    RUNE_CARVER = "Rune Carver Background"
    SPELLCASTING = "Spellcasting Feature"


class FeatSpeciesSize(Enum):
    SMALL = "Small"


class GiantStrikeType(Enum):
    CLOUD_STRIKE = "Cloud Strike"
    FIRE_STRIKE = "Fire Strike"
    FROST_STRIKE = "Frost Strike"
    HILL_STRIKE = "Hill Strike"
    STONE_STRIKE = "Stone Strike"
    STORM_STRIKE = "Storm Strike"


class BackgroundPrerequisiteType(Enum):
    GIANT_FOUNDLING = "Giant Foundling"


@dataclass(frozen=True)
class FeatPrerequisite:
    prerequisiteType: FeatPrerequisiteType
    minimumLevel: int = 0
    minimumScore: int = 0
    abilities: tuple[AbilityType, ...] = ()
    species: tuple[SpeciesType, ...] = ()
    speciesSizes: tuple[FeatSpeciesSize, ...] = ()
    armorCategories: tuple[ArmorCategory, ...] = ()
    weaponProficiencies: tuple[WeaponTrainingCategory, ...] = ()
    features: tuple[FeatCharacterFeatureType, ...] = ()
    feats: tuple[GeneralFeatType, ...] = ()
    giantStrikes: tuple[GiantStrikeType, ...] = ()
    backgrounds: tuple[BackgroundPrerequisiteType, ...] = ()


@dataclass(frozen=True)
class FeatDefinition:
    featType: FightingStyleType
    category: FeatCategory
    repeatable: bool
    description: str
    mechanics: FeatureMechanics = field(default_factory=FeatureMechanics)
    source: RuleSource = RuleSource.PLAYERS_HANDBOOK_2024


def fighting_style_label(style: FightingStyleType) -> str:
    label = enum_label(style)
    return f"{label} (Legacy)" if is_legacy_source(fighting_style_source(style)) else label


def fighting_style_source(style: FightingStyleType) -> RuleSource:
    definition = FIGHTING_STYLE_FEATS.get(style)
    return definition.source if definition is not None else RuleSource.LEGACY


@dataclass(frozen=True)
class FeatResourceDefinition:
    resource: ResourceId
    maximumUses: FixedAmount | CalculatedAmount
    activation: TimeEconomy
    description: str
    abilityId: FeatAbilityId | None = None


@dataclass(frozen=True)
class FeatSkillChoice:
    candidates: tuple[SkillType, ...]
    promoteExistingProficiency: bool = True
    requiresExistingProficiency: bool = False


@dataclass(frozen=True)
class FeatTrainingChoice:
    skills: tuple[SkillType, ...] = ()
    tools: tuple[ToolType, ...] = ()
    count: int = 3


@dataclass(frozen=True)
class FeatActionDeclaration:
    actionId: FeatAbilityId
    label: str
    activation: TimeEconomy
    description: str


@dataclass(frozen=True)
class GeneralFeatDefinition:
    featType: GeneralFeatType
    source: RuleSource
    category: FeatCategory
    prerequisites: tuple[FeatPrerequisite, ...]
    description: str
    repeatable: bool = False
    mechanics: FeatureMechanics = field(default_factory=FeatureMechanics)
    resources: tuple[FeatResourceDefinition, ...] = ()
    abilityScoreAdjustmentChoice: AbilityScoreAdjustmentChoice | None = None
    selectionOptions: tuple[FeatSelectionOption, ...] = ()
    spellDamageTraitChoice: SpellDamageTraitChoice | None = None
    armorTraining: tuple[ArmorCategory, ...] = ()
    shieldTraining: bool = False
    skillChoice: FeatSkillChoice | None = None
    expertiseChoice: FeatSkillChoice | None = None
    grantedSkills: tuple[SkillType, ...] = ()
    trainingChoice: FeatTrainingChoice | None = None
    weaponTraining: tuple[WeaponTrainingCategory, ...] = ()
    actionDeclarations: tuple[FeatActionDeclaration, ...] = ()
    restGrants: tuple[RestResourceGrant, ...] = ()
    attackGrants: tuple[AttackAction, ...] = ()


def general_feat(
    feat_type: GeneralFeatType,
    source: RuleSource,
    description: str,
    prerequisites: tuple[FeatPrerequisite, ...] = (),
    repeatable: bool = False,
    category: FeatCategory = FeatCategory.GENERAL,
    mechanics: FeatureMechanics | None = None,
    resources: tuple[FeatResourceDefinition, ...] = (),
    ability_score_adjustment_choice: AbilityScoreAdjustmentChoice | None = None,
    selection_options: tuple[FeatSelectionOption, ...] = (),
    spell_damage_trait_choice: SpellDamageTraitChoice | None = None,
    armor_training: tuple[ArmorCategory, ...] = (),
    shield_training: bool = False,
    skill_choice: FeatSkillChoice | None = None,
    expertise_choice: FeatSkillChoice | None = None,
    granted_skills: tuple[SkillType, ...] = (),
    training_choice: FeatTrainingChoice | None = None,
    weapon_training: tuple[WeaponTrainingCategory, ...] = (),
    action_declarations: tuple[FeatActionDeclaration, ...] = (),
    rest_grants: tuple[RestResourceGrant, ...] = (),
    attack_grants: tuple[AttackAction, ...] = (),
) -> GeneralFeatDefinition:
    return GeneralFeatDefinition(
        featType=feat_type,
        source=source,
        category=category,
        prerequisites=prerequisites,
        description=description,
        repeatable=repeatable,
        mechanics=mechanics or FeatureMechanics(),
        resources=resources,
        abilityScoreAdjustmentChoice=ability_score_adjustment_choice,
        selectionOptions=selection_options,
        spellDamageTraitChoice=spell_damage_trait_choice,
        armorTraining=armor_training,
        shieldTraining=shield_training,
        skillChoice=skill_choice,
        expertiseChoice=expertise_choice,
        grantedSkills=granted_skills,
        trainingChoice=training_choice,
        weaponTraining=weapon_training,
        actionDeclarations=action_declarations,
        restGrants=rest_grants,
        attackGrants=attack_grants,
    )


def level_prerequisite(minimum_level: int) -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.CHARACTER_LEVEL, minimumLevel=minimum_level)


def ability_prerequisite(minimum_score: int, *abilities: AbilityType) -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.ABILITY_SCORE, minimumScore=minimum_score, abilities=abilities)


def species_prerequisite(*species: SpeciesType) -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.SPECIES, species=species)


def small_species_prerequisite() -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.SPECIES_SIZE, speciesSizes=(FeatSpeciesSize.SMALL,))


def species_or_size_prerequisite(*species: SpeciesType, sizes: tuple[FeatSpeciesSize, ...]) -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.SPECIES, species=species, speciesSizes=sizes)


def armor_prerequisite(*armor_categories: ArmorCategory) -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.ARMOR_PROFICIENCY, armorCategories=armor_categories)


def shield_prerequisite() -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.SHIELD_TRAINING)


def weapon_prerequisite(*weapon_proficiencies: WeaponTrainingCategory) -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.WEAPON_PROFICIENCY, weaponProficiencies=weapon_proficiencies)


def feature_prerequisite(*features: FeatCharacterFeatureType) -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.CHARACTER_FEATURE, features=features)


def spellcasting_prerequisite() -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.SPELLCASTING, features=(FeatCharacterFeatureType.SPELLCASTING, FeatCharacterFeatureType.PACT_MAGIC))


def feat_prerequisite(feat_type: GeneralFeatType, *giant_strikes: GiantStrikeType) -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.FEAT, feats=(feat_type,), giantStrikes=giant_strikes)


def background_prerequisite(*backgrounds: BackgroundPrerequisiteType) -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.BACKGROUND, backgrounds=backgrounds)


def weapon_or_background_prerequisite(weapon_proficiency: WeaponTrainingCategory, background: BackgroundPrerequisiteType) -> FeatPrerequisite:
    return FeatPrerequisite(FeatPrerequisiteType.WEAPON_PROFICIENCY, weaponProficiencies=(weapon_proficiency,), backgrounds=(background,))


def mage_slayer_mechanics() -> FeatureMechanics:
    return FeatureMechanics(
        passiveModifiers=[Modifier(
            CalculationType.CONCENTRATION_SAVE,
            ModifierOperation.DISADVANTAGE,
            scope=ModifierScope.CAUSED_BY_OWNER,
            description="Creatures damaged by this character have Disadvantage on Concentration saves.",
        )],
        interactions=[
            Interaction(
                trigger=ResolutionEventType.SAVE_ROLLED,
                timing=InteractionTiming.AFTER_EVENT,
                decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM),
                predicates=[
                    SavingThrowAbilityPredicate([AbilityType.INTELLIGENCE, AbilityType.WISDOM, AbilityType.CHARISMA]),
                    RollOutcomePredicate(RollOutcome.FAILURE),
                ],
                operations=[ReplaceRollOutcome(RollOutcome.SUCCESS)],
                resourceCosts=(ResourceCost(ResourceId.MAGE_SLAYER),),
                activation=TimeEconomy.SPECIAL,
            )
        ]
    )


def lucky_mechanics() -> FeatureMechanics:
    prompted = InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM)
    cost = (ResourceCost(ResourceId.LUCK_POINTS),)
    return FeatureMechanics(
        interactions=[
            Interaction(
                trigger=ResolutionEventType.ATTACK_ROLLED,
                timing=InteractionTiming.AFTER_EVENT,
                decision=prompted,
                predicates=[SourceIsOwnerPredicate()],
                operations=[ModifyRoll(RollModificationType.ADVANTAGE)],
                resourceCosts=cost,
                activation=TimeEconomy.SPECIAL,
            ),
            Interaction(
                trigger=ResolutionEventType.ATTACK_ROLLED,
                timing=InteractionTiming.AFTER_EVENT,
                decision=prompted,
                predicates=[TargetIsOwnerPredicate()],
                operations=[ModifyRoll(RollModificationType.DISADVANTAGE)],
                resourceCosts=cost,
                activation=TimeEconomy.SPECIAL,
            ),
            Interaction(
                trigger=ResolutionEventType.SAVE_ROLLED,
                timing=InteractionTiming.AFTER_EVENT,
                decision=prompted,
                predicates=[TargetIsOwnerPredicate()],
                operations=[ModifyRoll(RollModificationType.ADVANTAGE)],
                resourceCosts=cost,
                activation=TimeEconomy.SPECIAL,
            ),
            Interaction(
                trigger=ResolutionEventType.CHECK_ROLLED,
                timing=InteractionTiming.AFTER_EVENT,
                decision=prompted,
                predicates=[SourceIsOwnerPredicate()],
                operations=[ModifyRoll(RollModificationType.ADVANTAGE)],
                resourceCosts=cost,
                activation=TimeEconomy.SPECIAL,
            ),
        ]
    )


def savage_attacker_mechanics() -> FeatureMechanics:
    return FeatureMechanics(interactions=[Interaction(
        trigger=ResolutionEventType.DAMAGE_PENDING,
        timing=InteractionTiming.BEFORE_EVENT,
        decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM),
        predicates=[
            SourceIsOwnerPredicate(),
            SourceIsAttackPredicate(),
            PendingDamageIsWeaponDicePredicate(),
        ],
        operations=[RerollPendingDamage(PendingDamageRerollSelection.HIGHER)],
        activation=TimeEconomy.SPECIAL,
        usageScope=UsageScope.ONCE_ON_ANY_TURN,
        usageResource=ResourceId.SAVAGE_ATTACKER,
    )])


def until_owner_next_turn_effect(
    label: str,
    *modifiers: Modifier,
) -> InstallOngoingEffect:
    return InstallOngoingEffect(OngoingEffect(
        duration=EffectDuration(
            EffectDurationType.UNTIL_START_OF_TURN,
            timing=TurnTiming(
                TurnParticipantReference.OWNER,
                TurnBoundary.START,
                TurnOccurrence.NEXT,
            ),
        ),
        label=label,
        modifiers=list(modifiers),
    ))


def crusher_mechanics() -> FeatureMechanics:
    enhanced_critical = until_owner_next_turn_effect(
        "Crusher: Enhanced Critical",
        Modifier(
            CalculationType.ATTACK_ROLL,
            ModifierOperation.ADVANTAGE,
            scope=ModifierScope.AGAINST_OWNER,
            description="Attacks against this target have Advantage until the start of the Crusher's next turn.",
        ),
    )
    return FeatureMechanics(interactions=[Interaction(
        trigger=ResolutionEventType.DAMAGE_APPLIED,
        timing=InteractionTiming.AFTER_EVENT,
        decision=InteractionDecision(InteractionDecisionType.AUTOMATIC),
        predicates=[
            SourceIsOwnerPredicate(),
            SourceIsAttackPredicate(),
            SourceAttackCriticalPredicate(),
            PendingDamageTypePredicate([DamageType.BLUDGEONING]),
        ],
        operations=[ApplyEffectOperation(enhanced_critical)],
        activation=TimeEconomy.SPECIAL,
    )])


def piercer_mechanics() -> FeatureMechanics:
    prompted = InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM)
    piercing_weapon_damage = [
        SourceIsOwnerPredicate(),
        SourceIsAttackPredicate(),
        PendingDamageIsWeaponDicePredicate(),
        PendingDamageTypePredicate([DamageType.PIERCING]),
    ]
    return FeatureMechanics(interactions=[
        Interaction(
            trigger=ResolutionEventType.DAMAGE_PENDING,
            timing=InteractionTiming.BEFORE_EVENT,
            decision=prompted,
            predicates=piercing_weapon_damage,
            operations=[RerollPendingDamage(PendingDamageRerollSelection.NEW, count=1)],
            activation=TimeEconomy.SPECIAL,
            usageScope=UsageScope.ONCE_ON_ANY_TURN,
            usageResource=ResourceId.PIERCER_PUNCTURE,
        ),
        Interaction(
            trigger=ResolutionEventType.DAMAGE_PENDING,
            timing=InteractionTiming.BEFORE_EVENT,
            decision=prompted,
            predicates=[*piercing_weapon_damage, SourceAttackCriticalPredicate()],
            operations=[AddPendingWeaponDamageDice()],
            activation=TimeEconomy.SPECIAL,
        ),
    ])


def slasher_mechanics() -> FeatureMechanics:
    prompted = InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM)
    slashing_attack = [
        SourceIsOwnerPredicate(),
        SourceIsAttackPredicate(),
        PendingDamageTypePredicate([DamageType.SLASHING]),
    ]
    hamstring = until_owner_next_turn_effect(
        "Slasher: Hamstring",
        Modifier(
            CalculationType.SPEED,
            ModifierOperation.SUBTRACT,
            amount=FixedAmount(10),
            description="Reduce Speed by 10 feet until the start of the Slasher's next turn.",
        ),
    )
    enhanced_critical = until_owner_next_turn_effect(
        "Slasher: Enhanced Critical",
        Modifier(
            CalculationType.ATTACK_ROLL,
            ModifierOperation.DISADVANTAGE,
            description="Attack rolls have Disadvantage until the start of the Slasher's next turn.",
        ),
    )
    return FeatureMechanics(interactions=[
        Interaction(
            trigger=ResolutionEventType.DAMAGE_PENDING,
            timing=InteractionTiming.BEFORE_EVENT,
            decision=prompted,
            predicates=slashing_attack,
            operations=[ApplyEffectOperation(hamstring)],
            activation=TimeEconomy.SPECIAL,
            usageScope=UsageScope.ONCE_ON_ANY_TURN,
            usageResource=ResourceId.SLASHER_HAMSTRING,
        ),
        Interaction(
            trigger=ResolutionEventType.DAMAGE_APPLIED,
            timing=InteractionTiming.AFTER_EVENT,
            decision=InteractionDecision(InteractionDecisionType.AUTOMATIC),
            predicates=[*slashing_attack, SourceAttackCriticalPredicate()],
            operations=[ApplyEffectOperation(enhanced_critical)],
            activation=TimeEconomy.SPECIAL,
        ),
    ])


def cover_bypass_modifiers(*source_predicates: Predicate) -> list[Modifier]:
    return [
        Modifier(
            CalculationType.ATTACK_ROLL,
            ModifierOperation.ADD,
            predicates=[*source_predicates, TargetHasConditionPredicate(condition)],
            amount=FixedAmount(bonus),
            description=f"Ignore the {bonus} AC bonus from {enum_label(condition)}.",
        )
        for condition, bonus in (
            (ConditionType.HALF_COVER, 2),
            (ConditionType.THREE_QUARTERS_COVER, 5),
        )
    ]


def speedy_mechanics() -> FeatureMechanics:
    return FeatureMechanics(passiveModifiers=[
        Modifier(
            CalculationType.SPEED,
            ModifierOperation.ADD,
            amount=FixedAmount(10),
            description="Increase Speed by 10 feet.",
        ),
        Modifier(
            CalculationType.ATTACK_ROLL,
            ModifierOperation.DISADVANTAGE,
            predicates=[
                SourceIsAttackPredicate(),
                SourceAttackKindPredicate(AttackKind.OPPORTUNITY),
            ],
            scope=ModifierScope.AGAINST_OWNER,
            description="Opportunity Attacks against this character have Disadvantage.",
        ),
    ])


def sharpshooter_mechanics() -> FeatureMechanics:
    return FeatureMechanics(passiveModifiers=cover_bypass_modifiers(
        SourceIsAttackPredicate(),
        SourceAttackRangePredicate(AttackRangeType.RANGED),
    ))


def spell_sniper_mechanics() -> FeatureMechanics:
    return FeatureMechanics(passiveModifiers=cover_bypass_modifiers(SourceIsSpellPredicate()))


def defensive_duelist_mechanics() -> FeatureMechanics:
    proficiency_bonus = CalculatedAmount(AmountCalculation.SOURCE_PROFICIENCY_BONUS)
    melee_attack = SourceAttackRangePredicate(AttackRangeType.MELEE)
    ongoing_defense = InstallOngoingEffect(OngoingEffect(
        duration=EffectDuration(
            EffectDurationType.UNTIL_START_OF_TURN,
            timing=TurnTiming(
                TurnParticipantReference.OWNER,
                TurnBoundary.START,
                TurnOccurrence.NEXT,
            ),
        ),
        label="Defensive Duelist",
        modifiers=[Modifier(
            CalculationType.ATTACK_ROLL,
            ModifierOperation.SUBTRACT,
            predicates=[melee_attack],
            amount=proficiency_bonus,
            scope=ModifierScope.AGAINST_OWNER,
            description="Defensive Duelist AC bonus against melee attacks.",
        )],
    ))
    return FeatureMechanics(interactions=[Interaction(
        trigger=ResolutionEventType.ATTACK_ROLLED,
        timing=InteractionTiming.AFTER_EVENT,
        decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM),
        predicates=[
            TargetIsOwnerPredicate(),
            SourceIsAttackPredicate(),
            melee_attack,
            RollOutcomePredicate(RollOutcome.HIT),
            OwnerWieldsWeaponWithPropertyPredicate(WeaponProperty.FINESSE),
        ],
        operations=[
            ModifyRoll(RollModificationType.SUBTRACT, proficiency_bonus),
            ApplyEffectOperation(ongoing_defense, InteractionEffectRecipient.OWNER),
        ],
        activation=TimeEconomy.REACTION,
    )])


def shield_master_mechanics() -> FeatureMechanics:
    bash = SavingThrowEffect(
        SavingThrow(
            AbilityType.STRENGTH,
            DifficultyClass(DifficultyClassType.SOURCE_ABILITY, ability=AbilityType.STRENGTH),
        ),
        onFailure=ChoiceEffect(
            choices=[
                EffectChoice(
                    EffectChoiceOption.PUSH,
                    ApplyEffect(MovementEffect(MovementType.FORCED, 5)),
                ),
                EffectChoice(
                    EffectChoiceOption.PRONE,
                    ApplyEffect(ConditionChangeEffect(ConditionType.PRONE, ConditionOperation.ADD)),
                ),
            ],
            label="Shield Bash",
        ),
    )
    return FeatureMechanics(interactions=[
        Interaction(
            trigger=ResolutionEventType.DAMAGE_PENDING,
            timing=InteractionTiming.BEFORE_EVENT,
            decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM),
            predicates=[
                TargetIsOwnerPredicate(),
                OwnerWieldsShieldPredicate(),
                SuccessfulSaveForHalfDamagePredicate(),
            ],
            operations=[ModifyPendingDamage(PendingDamageModificationType.PREVENT)],
            activation=TimeEconomy.REACTION,
        ),
        Interaction(
            trigger=ResolutionEventType.DAMAGE_PENDING,
            timing=InteractionTiming.BEFORE_EVENT,
            decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM),
            predicates=[
                SourceIsOwnerPredicate(),
                SourceAttackRangePredicate(AttackRangeType.MELEE),
                SourceAttackTypePredicate(AttackActionType.STANDARD),
                SourceUsesTimeEconomyPredicate(TimeEconomy.ACTION),
                PendingDamageIsWeaponDicePredicate(),
                OwnerWieldsShieldPredicate(),
                WithinDistancePredicate(5),
            ],
            operations=[ApplyEffectOperation(bash)],
            activation=TimeEconomy.SPECIAL,
            activationTiming=ActivationTiming.OWN_TURN,
            usageScope=UsageScope.ONCE_ON_OWN_TURN,
            usageResource=ResourceId.SHIELD_MASTER_BASH,
        ),
    ])


def tavern_brawler_mechanics() -> FeatureMechanics:
    unarmed_damage = [
        SourceIsOwnerPredicate(),
        SourceAttackTypePredicate(AttackActionType.UNARMED_STRIKE),
        PendingDamageIsWeaponDicePredicate(),
    ]
    return FeatureMechanics(interactions=[
        Interaction(
            trigger=ResolutionEventType.DAMAGE_PENDING,
            timing=InteractionTiming.BEFORE_EVENT,
            decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM),
            predicates=[*unarmed_damage, PendingDamageDieAtMostPredicate(1)],
            operations=[RerollPendingDamage(PendingDamageRerollSelection.NEW, count=1)],
            activation=TimeEconomy.SPECIAL,
        ),
        Interaction(
            trigger=ResolutionEventType.DAMAGE_PENDING,
            timing=InteractionTiming.BEFORE_EVENT,
            decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM),
            predicates=[*unarmed_damage, SourceUsesTimeEconomyPredicate(TimeEconomy.ACTION)],
            operations=[ApplyEffectOperation(ApplyEffect(MovementEffect(MovementType.FORCED, 5)))],
            activation=TimeEconomy.SPECIAL,
            activationTiming=ActivationTiming.OWN_TURN,
            usageScope=UsageScope.ONCE_ON_OWN_TURN,
            usageResource=ResourceId.TAVERN_BRAWLER_PUSH,
        ),
    ])


def war_caster_mechanics() -> FeatureMechanics:
    return FeatureMechanics(passiveModifiers=[Modifier(
        CalculationType.CONCENTRATION_SAVE,
        ModifierOperation.ADVANTAGE,
        description="Advantage on Constitution saves to maintain Concentration.",
    )])


def charger_mechanics() -> FeatureMechanics:
    return FeatureMechanics(activatedEffects=[ActivatedEffect(
        label="Charge Attack",
        description="After moving at least 10 feet straight toward the target, make a melee attack with 1d8 extra damage.",
        actionId=FeatAbilityId.CHARGER,
        activation=TimeEconomy.ACTION,
        activationTiming=ActivationTiming.OWN_TURN,
        resourceId=ResourceId.CHARGER,
        effect=SelectWeaponEffect(
            SelectionId.WEAPON,
            WeaponEligibility(wielded=False, attackRanges=(AttackRangeType.MELEE,)),
            AttackRollEffect(
                AttackRoll(AttackRollType.WEAPON),
                onHit=ApplyEffect(DamageEffect(DiceAmount(1, DiceType.D8), None)),
                weaponSelection=SelectionId.WEAPON,
            ),
        ),
    )])


def crossbow_expert_mechanics() -> FeatureMechanics:
    crossbows = (EquipmentId.HAND_CROSSBOW, EquipmentId.LIGHT_CROSSBOW, EquipmentId.HEAVY_CROSSBOW)
    return FeatureMechanics(ignoresLoading=crossbows, loadsWithoutFreeHand=crossbows, passiveModifiers=[Modifier(
        CalculationType.DAMAGE_ROLL,
        ModifierOperation.ADD,
        predicates=[
            SourceAttackKindPredicate(AttackKind.TWO_WEAPON_FIGHTING),
            SourceAttackRangePredicate(AttackRangeType.RANGED),
            SourceWeaponCategoryPredicate(WeaponCategory.RANGED),
            WeaponHasPropertyPredicate(WeaponProperty.LIGHT),
            SourceDamageAbilityModifierPredicate((
                AttackDamageAbilityModifierMode.EXCLUDED,
                AttackDamageAbilityModifierMode.NEGATIVE_ONLY,
            )),
        ],
        amount=CalculatedAmount(AmountCalculation.SOURCE_POSITIVE_ABILITY_MODIFIER),
        description="Add the attack ability modifier to the Light crossbow extra attack when positive.",
    )])


def temporary_weapon_action(
    action_id: GrantedActionId,
    label: str,
    description: str,
    mechanics: FeatureMechanics,
    *,
    selection_exclusions: tuple[EffectSelectionExclusion, ...] = (),
    expires_on_other_action: bool = True,
) -> InstallOngoingEffect:
    return InstallOngoingEffect(OngoingEffect(
        duration=EffectDuration(
            EffectDurationType.UNTIL_END_OF_TURN,
            timing=TurnTiming(
                TurnParticipantReference.OWNER,
                TurnBoundary.END,
                TurnOccurrence.THIS,
            ),
        ),
        label=label,
        endingConditions=(
            [EndingCondition(EndingConditionType.OWNER_ACTIVATES_ACTION)]
            if expires_on_other_action
            else []
        ),
        grantedActions=(GrantedAction(
            action_id,
            label,
            TimeEconomy.BONUS_ACTION,
            description,
            mechanics,
            selectionExclusions=selection_exclusions,
        ),),
        replacement=OngoingReplacementPolicy.SAME_SOURCE,
    ))


def dual_wielder_mechanics() -> FeatureMechanics:
    follow_up = FeatureMechanics(activatedEffects=[ActivatedEffect(
        label="Dual Wielder Attack",
        effect=SelectWeaponEffect(
            SelectionId.WEAPON,
            WeaponEligibility(
                attackRanges=(AttackRangeType.MELEE,),
                excludedProperties=(WeaponProperty.TWO_HANDED,),
            ),
            AttackRollEffect(
                AttackRoll(AttackRollType.WEAPON),
                weaponSelection=SelectionId.WEAPON,
                weaponModification=WeaponAttackModification(
                    attackKind=AttackKind.TWO_WEAPON_FIGHTING,
                    damageAbilityModifier=AttackDamageAbilityModifierMode.NEGATIVE_ONLY,
                ),
            ),
        ),
    )])
    grant = temporary_weapon_action(
        GrantedActionId.DUAL_WIELDER,
        "Dual Wielder Attack",
        "After attacking with a Light weapon, make one Bonus Action attack with a different melee weapon that lacks Two-Handed.",
        follow_up,
        selection_exclusions=(EffectSelectionExclusion(SelectionId.WEAPON, SelectionId.TRIGGER_WEAPON),),
        expires_on_other_action=False,
    )
    return FeatureMechanics(interactions=[Interaction(
        trigger=ResolutionEventType.ATTACK_ROLLED,
        timing=InteractionTiming.AFTER_EVENT,
        decision=InteractionDecision(InteractionDecisionType.AUTOMATIC),
        predicates=[
            SourceIsOwnerPredicate(),
            SourceIsAttackPredicate(),
            SourceUsesTimeEconomyPredicate(TimeEconomy.ACTION),
            WeaponHasPropertyPredicate(WeaponProperty.LIGHT),
        ],
        operations=[ApplyEffectOperation(
            grant,
            InteractionEffectRecipient.OWNER,
            bindSourceAttackTo=SelectionId.TRIGGER_WEAPON,
        )],
        activation=TimeEconomy.SPECIAL,
        activationTiming=ActivationTiming.OWN_TURN,
    )])


def polearm_eligibility() -> WeaponEligibility:
    return WeaponEligibility(alternatives=(
        WeaponEligibility(equipmentIds=(EquipmentId.QUARTERSTAFF, EquipmentId.SPEAR)),
        WeaponEligibility(properties=(WeaponProperty.HEAVY, WeaponProperty.REACH)),
    ))


def polearm_master_mechanics() -> FeatureMechanics:
    pole_strike = FeatureMechanics(activatedEffects=[ActivatedEffect(
        label="Pole Strike",
        effect=SelectWeaponEffect(
            SelectionId.WEAPON,
            polearm_eligibility(),
            AttackRollEffect(
                AttackRoll(AttackRollType.WEAPON),
                weaponSelection=SelectionId.WEAPON,
                weaponModification=WeaponAttackModification(
                    damageDice=ThresholdDiceExpression((DiceThreshold(1, DiceAmount(1, DiceType.D4)),)),
                    damageType=WeaponDamageTypeReference.FIXED,
                    fixedDamageType=DamageType.BLUDGEONING,
                ),
            ),
        ),
    )])
    pole_strike_grant = temporary_weapon_action(
        GrantedActionId.POLE_STRIKE,
        "Pole Strike",
        "After attacking with a qualifying polearm, make a Bonus Action attack with its opposite end for 1d4 Bludgeoning damage.",
        pole_strike,
    )
    reactive_strike = ActivatedEffect(
        label="Reactive Strike",
        description="When a creature enters your reach, use your Reaction to make a melee attack with the qualifying polearm.",
        actionId=FeatAbilityId.POLEARM_REACTIVE_STRIKE,
        activation=TimeEconomy.REACTION,
        effect=SelectWeaponEffect(
            SelectionId.WEAPON,
            polearm_eligibility(),
            AttackRollEffect(AttackRoll(AttackRollType.WEAPON), weaponSelection=SelectionId.WEAPON),
        ),
    )
    return FeatureMechanics(
        activatedEffects=[reactive_strike],
        interactions=[Interaction(
            trigger=ResolutionEventType.ATTACK_ROLLED,
            timing=InteractionTiming.AFTER_EVENT,
            decision=InteractionDecision(InteractionDecisionType.AUTOMATIC),
            predicates=[
                SourceIsOwnerPredicate(),
                SourceIsAttackPredicate(),
                SourceUsesTimeEconomyPredicate(TimeEconomy.ACTION),
                AnyPredicate((
                    SourceWeaponEquipmentPredicate((EquipmentId.QUARTERSTAFF, EquipmentId.SPEAR)),
                    AllPredicate((
                        WeaponHasPropertyPredicate(WeaponProperty.HEAVY),
                        WeaponHasPropertyPredicate(WeaponProperty.REACH),
                    )),
                )),
            ],
            operations=[ApplyEffectOperation(
                pole_strike_grant,
                InteractionEffectRecipient.OWNER,
                bindSourceAttackTo=SelectionId.WEAPON,
            )],
            activation=TimeEconomy.SPECIAL,
            activationTiming=ActivationTiming.OWN_TURN,
        )],
    )


def sentinel_mechanics() -> FeatureMechanics:
    halt = InstallOngoingEffect(OngoingEffect(
        duration=EffectDuration(
            EffectDurationType.UNTIL_END_OF_TURN,
            timing=TurnTiming(TurnParticipantReference.TARGET, TurnBoundary.END, TurnOccurrence.THIS),
        ),
        label="Sentinel: Halt",
        modifiers=[Modifier(
            CalculationType.SPEED,
            ModifierOperation.SET,
            amount=FixedAmount(0),
            description="Speed is 0 for the rest of the current turn.",
        )],
        replacement=OngoingReplacementPolicy.SAME_SOURCE,
    ))
    guardian = ActivatedEffect(
        label="Guardian",
        description="When a nearby creature Disengages or attacks someone else, use your Reaction to make an Opportunity Attack; a hit sets its Speed to 0 for the rest of the turn.",
        actionId=FeatAbilityId.SENTINEL_GUARDIAN,
        activation=TimeEconomy.REACTION,
        effect=SelectWeaponEffect(
            SelectionId.WEAPON,
            WeaponEligibility(attackRanges=(AttackRangeType.MELEE,)),
            AttackRollEffect(
                AttackRoll(AttackRollType.WEAPON),
                weaponSelection=SelectionId.WEAPON,
                weaponModification=WeaponAttackModification(attackKind=AttackKind.OPPORTUNITY),
                onHit=halt,
            ),
        ),
    )
    return FeatureMechanics(activatedEffects=[guardian])


def great_weapon_master_mechanics() -> FeatureMechanics:
    hew_attack = FeatureMechanics(activatedEffects=[ActivatedEffect(
        label="Hew Attack",
        effect=SelectWeaponEffect(
            SelectionId.WEAPON,
            WeaponEligibility(wielded=False, attackRanges=(AttackRangeType.MELEE,)),
            AttackRollEffect(
                AttackRoll(AttackRollType.WEAPON),
                weaponSelection=SelectionId.WEAPON,
            ),
        ),
    )])
    hew_grant = InstallOngoingEffect(OngoingEffect(
        duration=EffectDuration(
            EffectDurationType.UNTIL_END_OF_TURN,
            timing=TurnTiming(
                TurnParticipantReference.OWNER,
                TurnBoundary.END,
                TurnOccurrence.THIS,
            ),
        ),
        label="Hew",
        endingConditions=[EndingCondition(EndingConditionType.OWNER_ACTIVATES_ACTION)],
        grantedActions=(GrantedAction(
            GrantedActionId.HEW,
            "Hew Attack",
            TimeEconomy.BONUS_ACTION,
            "After a qualifying melee Critical Hit or reducing a creature to 0 HP, attack once with the same weapon.",
            hew_attack,
        ),),
        replacement=OngoingReplacementPolicy.SAME_SOURCE,
    ))
    return FeatureMechanics(interactions=[Interaction(
        trigger=ResolutionEventType.DAMAGE_PENDING,
        timing=InteractionTiming.BEFORE_EVENT,
        decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM),
        predicates=[
            SourceIsOwnerPredicate(),
            SourceIsAttackPredicate(),
            SourceUsesTimeEconomyPredicate(TimeEconomy.ACTION),
            WeaponHasPropertyPredicate(WeaponProperty.HEAVY),
        ],
        operations=[ModifyPendingDamage(
            PendingDamageModificationType.INCREASE,
            amount=CalculatedAmount(AmountCalculation.SOURCE_PROFICIENCY_BONUS),
        )],
        activation=TimeEconomy.SPECIAL,
        activationTiming=ActivationTiming.OWN_TURN,
    ), Interaction(
        trigger=ResolutionEventType.DAMAGE_APPLIED,
        timing=InteractionTiming.AFTER_EVENT,
        decision=InteractionDecision(InteractionDecisionType.AUTOMATIC),
        predicates=[
            SourceIsOwnerPredicate(),
            SourceIsAttackPredicate(),
            SourceAttackRangePredicate(AttackRangeType.MELEE),
            AnyPredicate((
                SourceAttackCriticalPredicate(),
                TargetHitPointsAtMostPredicate(0),
            )),
        ],
        operations=[ApplyEffectOperation(
            hew_grant,
            InteractionEffectRecipient.OWNER,
            bindSourceAttackTo=SelectionId.WEAPON,
        )],
        activation=TimeEconomy.SPECIAL,
        activationTiming=ActivationTiming.OWN_TURN,
    )])


def heavy_armor_master_mechanics() -> FeatureMechanics:
    return FeatureMechanics(passiveModifiers=[Modifier(
        CalculationType.DAMAGE_TAKEN,
        ModifierOperation.SUBTRACT,
        predicates=[
            SourceIsAttackPredicate(),
            PendingDamageTypePredicate([
                DamageType.BLUDGEONING,
                DamageType.PIERCING,
                DamageType.SLASHING,
            ]),
            OwnerWearsHeavyArmorPredicate(),
        ],
        amount=CalculatedAmount(AmountCalculation.SOURCE_PROFICIENCY_BONUS),
        description="Reduce physical attack damage by Proficiency Bonus while wearing Heavy armor.",
    )])


def medium_armor_master_mechanics() -> FeatureMechanics:
    return FeatureMechanics(passiveModifiers=[Modifier(
        CalculationType.ARMOR_CLASS,
        ModifierOperation.ADD,
        predicates=[
            OwnerWearsArmorCategoryPredicate(ArmorCategory.MEDIUM),
            OwnerAbilityScoreAtLeastPredicate(AbilityType.DEXTERITY, 16),
        ],
        amount=FixedAmount(1),
        description="Increase the Medium armor Dexterity contribution cap from 2 to 3.",
    )])


GENERAL_FEATS: dict[GeneralFeatType, GeneralFeatDefinition] = {
    GeneralFeatType.ACTOR: general_feat(
        GeneralFeatType.ACTOR, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Charisma. Improve impersonation and mimic voices or sounds.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.CHARISMA),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.CHARISMA,)),
    ),
    GeneralFeatType.ALERT: general_feat(
        GeneralFeatType.ALERT,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "Add your Proficiency Bonus to Initiative. Immediately after rolling Initiative, you can swap it with one willing, non-Incapacitated ally in the same combat.",
        category=FeatCategory.ORIGIN,
        mechanics=FeatureMechanics(initiativeSwap=True, passiveModifiers=[Modifier(
            CalculationType.INITIATIVE,
            ModifierOperation.ADD,
            amount=CalculatedAmount(AmountCalculation.SOURCE_PROFICIENCY_BONUS),
            description="Add Proficiency Bonus to Initiative.",
        )]),
    ),
    GeneralFeatType.ARTIFICER_INITIATE: general_feat(GeneralFeatType.ARTIFICER_INITIATE, RuleSource.TASHAS_CAULDRON_OF_EVERYTHING, "Learn artificer magic and one artisan tool proficiency."),
    GeneralFeatType.ATHLETE: general_feat(
        GeneralFeatType.ATHLETE, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity. Improve climbing, standing from Prone and running jumps.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.STRENGTH, AbilityType.DEXTERITY),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY,)),
    ),
    GeneralFeatType.BOUNTIFUL_LUCK: general_feat(GeneralFeatType.BOUNTIFUL_LUCK, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "Let a nearby ally reroll a 1 on a d20.", (species_prerequisite(SpeciesType.HALFLING),)),
    GeneralFeatType.CHARGER: general_feat(
        GeneralFeatType.CHARGER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity. Dash 10 feet farther; after moving 10 feet straight toward a target, add 1d8 damage to one melee Attack-action hit on your turn or push the target 10 feet.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.STRENGTH, AbilityType.DEXTERITY)),
        mechanics=charger_mechanics(),
        resources=(FeatResourceDefinition(
            ResourceId.CHARGER,
            FixedAmount(1),
            TimeEconomy.ACTION,
            "Use Charge Attack after moving at least 10 feet straight toward the target.",
        ),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY)),
    ),
    GeneralFeatType.CHEF: general_feat(
        GeneralFeatType.CHEF, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Constitution or Wisdom. Gain training with Cook’s Utensils and prepare restorative food and treats.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.CONSTITUTION, AbilityType.WISDOM,)),
    ),
    GeneralFeatType.CROSSBOW_EXPERT: general_feat(
        GeneralFeatType.CROSSBOW_EXPERT,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Dexterity. Ignore Loading for crossbows, load them without a free hand, avoid close-range disadvantage, and add your ability modifier to a Light crossbow's extra attack.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.DEXTERITY)),
        mechanics=crossbow_expert_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.DEXTERITY,)),
    ),
    GeneralFeatType.CRAFTER: general_feat(GeneralFeatType.CRAFTER, RuleSource.PLAYERS_HANDBOOK_2024, "Gain proficiency with three Artisan's Tools and craft mundane items faster.", category=FeatCategory.ORIGIN),
    GeneralFeatType.CRUSHER: general_feat(
        GeneralFeatType.CRUSHER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Constitution. Once per turn, move a qualifying creature hit by Bludgeoning damage 5 feet; Bludgeoning Critical Hits grant Advantage on attacks against it until your next turn.",
        (level_prerequisite(4),),
        mechanics=crusher_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.CONSTITUTION)),
    ),
    GeneralFeatType.DEFENSIVE_DUELIST: general_feat(
        GeneralFeatType.DEFENSIVE_DUELIST,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Dexterity. While holding a Finesse weapon, use a Reaction when a melee attack hits you to add your Proficiency Bonus to AC against that attack and other melee attacks until your next turn.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.DEXTERITY)),
        mechanics=defensive_duelist_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.DEXTERITY,)),
    ),
    GeneralFeatType.DRAGON_FEAR: general_feat(GeneralFeatType.DRAGON_FEAR, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "+1 Strength, Constitution, or Charisma; turn Breath Weapon into fear.", (species_prerequisite(SpeciesType.DRAGONBORN),)),
    GeneralFeatType.DRAGON_HIDE: general_feat(GeneralFeatType.DRAGON_HIDE, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "+1 Strength, Constitution, or Charisma; gain natural armor and claws.", (species_prerequisite(SpeciesType.DRAGONBORN),)),
    GeneralFeatType.DROW_HIGH_MAGIC: general_feat(GeneralFeatType.DROW_HIGH_MAGIC, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "Gain drow innate spells.", (species_prerequisite(SpeciesType.ELF),)),
    GeneralFeatType.DUAL_WIELDER: general_feat(
        GeneralFeatType.DUAL_WIELDER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity. After attacking with a Light weapon, make a Bonus Action attack with a different one-handed melee weapon; draw or stow two weapons together.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.STRENGTH, AbilityType.DEXTERITY)),
        mechanics=dual_wielder_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY)),
    ),
    GeneralFeatType.DUNGEON_DELVER: general_feat(GeneralFeatType.DUNGEON_DELVER, RuleSource.PLAYERS_HANDBOOK_2014, "Improve trap detection, trap saves, and dungeon exploration."),
    GeneralFeatType.DURABLE: general_feat(
        GeneralFeatType.DURABLE,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Constitution. Advantage on Death Saving Throws. As a Bonus Action, spend one Hit Die and regain Hit Points equal to the die rolled.",
        (level_prerequisite(4),),
        mechanics=FeatureMechanics(
            passiveModifiers=[Modifier(
                CalculationType.DEATH_SAVING_THROW,
                ModifierOperation.ADVANTAGE,
                description="Advantage on Death Saving Throws.",
            )],
            hitDieActions=[HitDieAction(
                actionId=GrantedActionId.DURABLE,
                activation=TimeEconomy.BONUS_ACTION,
                description="Spend one Hit Die to regain Hit Points equal to the die rolled.",
            )],
        ),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.CONSTITUTION,)),
    ),
    GeneralFeatType.DWARF_FORTITUDE: general_feat(GeneralFeatType.DWARF_FORTITUDE, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "+1 Constitution; spend a Hit Die when taking the Dodge action.", (species_prerequisite(SpeciesType.DWARF),)),
    GeneralFeatType.ELDRITCH_ADEPT: general_feat(GeneralFeatType.ELDRITCH_ADEPT, RuleSource.TASHAS_CAULDRON_OF_EVERYTHING, "Learn one Eldritch Invocation.", (spellcasting_prerequisite(),)),
    GeneralFeatType.ELEMENTAL_ADEPT: general_feat(
        GeneralFeatType.ELEMENTAL_ADEPT,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Intelligence, Wisdom, or Charisma. Choose Acid, Cold, Fire, Lightning, or Thunder; your spells ignore resistance to that type and may treat 1s on its damage dice as 2s.",
        (level_prerequisite(4), spellcasting_prerequisite()),
        repeatable=True,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.INTELLIGENCE, AbilityType.WISDOM, AbilityType.CHARISMA)),
        selection_options=(
            FeatSelectionOption(FeatOptionId.ELEMENTAL_ADEPT_ACID, DamageType.ACID),
            FeatSelectionOption(FeatOptionId.ELEMENTAL_ADEPT_COLD, DamageType.COLD),
            FeatSelectionOption(FeatOptionId.ELEMENTAL_ADEPT_FIRE, DamageType.FIRE),
            FeatSelectionOption(FeatOptionId.ELEMENTAL_ADEPT_LIGHTNING, DamageType.LIGHTNING),
            FeatSelectionOption(FeatOptionId.ELEMENTAL_ADEPT_THUNDER, DamageType.THUNDER),
        ),
        spell_damage_trait_choice=SpellDamageTraitChoice(
            (DamageType.ACID, DamageType.COLD, DamageType.FIRE, DamageType.LIGHTNING, DamageType.THUNDER),
            minimumDieResult=2,
            ignoresResistance=True,
        ),
    ),
    GeneralFeatType.ELVEN_ACCURACY: general_feat(GeneralFeatType.ELVEN_ACCURACY, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "+1 Dexterity, Intelligence, Wisdom, or Charisma; improve advantaged attack rolls.", (species_prerequisite(SpeciesType.ELF),)),
    GeneralFeatType.EMBER_OF_THE_FIRE_GIANT: general_feat(GeneralFeatType.EMBER_OF_THE_FIRE_GIANT, RuleSource.GLORY_OF_THE_GIANTS, "+1 Strength, Constitution, or Wisdom; fire resistance and fire-blind burst.", (level_prerequisite(4), feat_prerequisite(GeneralFeatType.STRIKE_OF_THE_GIANTS, GiantStrikeType.FIRE_STRIKE))),
    GeneralFeatType.FADE_AWAY: general_feat(GeneralFeatType.FADE_AWAY, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "+1 Dexterity or Intelligence; turn invisible after taking damage.", (species_prerequisite(SpeciesType.GNOME),)),
    GeneralFeatType.FEY_TELEPORTATION: general_feat(GeneralFeatType.FEY_TELEPORTATION, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "+1 Intelligence or Charisma; gain Sylvan and misty step.", (species_prerequisite(SpeciesType.ELF),)),
    GeneralFeatType.FEY_TOUCHED: general_feat(
        GeneralFeatType.FEY_TOUCHED, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Intelligence or Wisdom or Charisma. Learn Misty Step and a level 1 Divination or Enchantment spell.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.INTELLIGENCE, AbilityType.WISDOM, AbilityType.CHARISMA,)),
    ),
    GeneralFeatType.FIGHTING_INITIATE: general_feat(GeneralFeatType.FIGHTING_INITIATE, RuleSource.TASHAS_CAULDRON_OF_EVERYTHING, "Learn one Fighting Style option from the fighter class.", (weapon_prerequisite(WeaponTrainingCategory.MARTIAL),)),
    GeneralFeatType.FLAMES_OF_PHLEGETHOS: general_feat(GeneralFeatType.FLAMES_OF_PHLEGETHOS, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "+1 Intelligence or Charisma; improve fire spells and fiery retaliation.", (species_prerequisite(SpeciesType.TIEFLING),)),
    GeneralFeatType.FURY_OF_THE_FROST_GIANT: general_feat(GeneralFeatType.FURY_OF_THE_FROST_GIANT, RuleSource.GLORY_OF_THE_GIANTS, "+1 Strength, Constitution, or Wisdom; cold resistance and frost retaliation.", (level_prerequisite(4), feat_prerequisite(GeneralFeatType.STRIKE_OF_THE_GIANTS, GiantStrikeType.FROST_STRIKE))),
    GeneralFeatType.GIFT_OF_THE_CHROMATIC_DRAGON: general_feat(GeneralFeatType.GIFT_OF_THE_CHROMATIC_DRAGON, RuleSource.FIZBANS_TREASURY_OF_DRAGONS, "Add elemental weapon damage and gain reactive elemental resistance."),
    GeneralFeatType.GIFT_OF_THE_GEM_DRAGON: general_feat(GeneralFeatType.GIFT_OF_THE_GEM_DRAGON, RuleSource.FIZBANS_TREASURY_OF_DRAGONS, "+1 Intelligence, Wisdom, or Charisma; telekinetic retaliation."),
    GeneralFeatType.GIFT_OF_THE_METALLIC_DRAGON: general_feat(GeneralFeatType.GIFT_OF_THE_METALLIC_DRAGON, RuleSource.FIZBANS_TREASURY_OF_DRAGONS, "Learn cure wounds and protect with a reactive AC bonus."),
    GeneralFeatType.GRAPPLER: general_feat(
        GeneralFeatType.GRAPPLER, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity. On your turn, one unarmed hit during the Attack action can deal damage and attempt a grapple. Gain Advantage on attacks against creatures you grapple and move creatures your size or smaller without the grapple movement penalty.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.STRENGTH, AbilityType.DEXTERITY),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY,)),
    ),
    GeneralFeatType.GREAT_WEAPON_MASTER: general_feat(
        GeneralFeatType.GREAT_WEAPON_MASTER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength. On your turn, add your Proficiency Bonus to Heavy-weapon Attack-action hit damage. After a melee Critical Hit or reducing a creature to 0 HP, attack with the same weapon as a Bonus Action.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.STRENGTH)),
        mechanics=great_weapon_master_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH,)),
    ),
    GeneralFeatType.GUILE_OF_THE_CLOUD_GIANT: general_feat(GeneralFeatType.GUILE_OF_THE_CLOUD_GIANT, RuleSource.GLORY_OF_THE_GIANTS, "+1 Strength, Constitution, or Wisdom; reduce damage and teleport.", (level_prerequisite(4), feat_prerequisite(GeneralFeatType.STRIKE_OF_THE_GIANTS, GiantStrikeType.CLOUD_STRIKE))),
    GeneralFeatType.GUNNER: general_feat(GeneralFeatType.GUNNER, RuleSource.TASHAS_CAULDRON_OF_EVERYTHING, "+1 Dexterity; firearm proficiency and improved firearm attacks."),
    GeneralFeatType.HEALER: general_feat(GeneralFeatType.HEALER, RuleSource.PLAYERS_HANDBOOK_2024, "Use a healer's kit to stabilize or restore hit points.", category=FeatCategory.ORIGIN),
    GeneralFeatType.HEAVILY_ARMORED: general_feat(
        GeneralFeatType.HEAVILY_ARMORED,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Constitution or Strength; gain Heavy armor training.",
        (level_prerequisite(4), armor_prerequisite(ArmorCategory.MEDIUM)),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.CONSTITUTION, AbilityType.STRENGTH)),
        armor_training=(ArmorCategory.HEAVY,),
    ),
    GeneralFeatType.HEAVY_ARMOR_MASTER: general_feat(
        GeneralFeatType.HEAVY_ARMOR_MASTER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Constitution or Strength. While wearing Heavy armor, reduce Bludgeoning, Piercing, and Slashing damage from attacks by your Proficiency Bonus.",
        (level_prerequisite(4), armor_prerequisite(ArmorCategory.HEAVY)),
        mechanics=heavy_armor_master_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.CONSTITUTION, AbilityType.STRENGTH)),
    ),
    GeneralFeatType.INFERNAL_CONSTITUTION: general_feat(GeneralFeatType.INFERNAL_CONSTITUTION, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "+1 Constitution; gain cold and poison resilience.", (species_prerequisite(SpeciesType.TIEFLING),)),
    GeneralFeatType.INSPIRING_LEADER: general_feat(
        GeneralFeatType.INSPIRING_LEADER, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Wisdom or Charisma. Provide temporary Hit Points to a group at the end of a Short or Long Rest.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.WISDOM, AbilityType.CHARISMA),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.WISDOM, AbilityType.CHARISMA,)),
    ),
    GeneralFeatType.KEEN_MIND: general_feat(
        GeneralFeatType.KEEN_MIND,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Intelligence. Gain proficiency or Expertise in one lore skill, and take the Study action as a Bonus Action.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.INTELLIGENCE)),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.INTELLIGENCE,)),
        skill_choice=FeatSkillChoice((SkillType.ARCANA, SkillType.HISTORY, SkillType.INVESTIGATION, SkillType.NATURE, SkillType.RELIGION)),
        action_declarations=(FeatActionDeclaration(
            FeatAbilityId.KEEN_MIND_QUICK_STUDY,
            "Quick Study",
            TimeEconomy.BONUS_ACTION,
            "Take the Study action as a Bonus Action.",
        ),),
    ),
    GeneralFeatType.KEENNESS_OF_THE_STONE_GIANT: general_feat(GeneralFeatType.KEENNESS_OF_THE_STONE_GIANT, RuleSource.GLORY_OF_THE_GIANTS, "+1 Strength, Constitution, or Wisdom; darkvision and stone strike.", (level_prerequisite(4), feat_prerequisite(GeneralFeatType.STRIKE_OF_THE_GIANTS, GiantStrikeType.STONE_STRIKE))),
    GeneralFeatType.LIGHTLY_ARMORED: general_feat(
        GeneralFeatType.LIGHTLY_ARMORED,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity; gain Light armor and Shield training.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY)),
        armor_training=(ArmorCategory.LIGHT,),
        shield_training=True,
    ),
    GeneralFeatType.LINGUIST: general_feat(GeneralFeatType.LINGUIST, RuleSource.PLAYERS_HANDBOOK_2014, "+1 Intelligence; learn languages and make ciphers."),
    GeneralFeatType.LUCKY: general_feat(
        GeneralFeatType.LUCKY,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "Gain Luck Points equal to your Proficiency Bonus. Spend 1 to gain Advantage on your D20 Test or impose Disadvantage on an attack roll against you; regain all Luck Points on a Long Rest.",
        category=FeatCategory.ORIGIN,
        mechanics=lucky_mechanics(),
        resources=(FeatResourceDefinition(
            ResourceId.LUCK_POINTS,
            CalculatedAmount(AmountCalculation.SOURCE_PROFICIENCY_BONUS),
            TimeEconomy.SPECIAL,
            "Spend Luck Points to gain Advantage on a D20 Test or impose Disadvantage on an attack roll against you.",
        ),),
    ),
    GeneralFeatType.MAGE_SLAYER: general_feat(
        GeneralFeatType.MAGE_SLAYER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity; disrupt Concentration and turn one failed Intelligence, Wisdom, or Charisma save into a success per Short or Long Rest.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY)),
        mechanics=mage_slayer_mechanics(),
        resources=(FeatResourceDefinition(
            ResourceId.MAGE_SLAYER,
            FixedAmount(1),
            TimeEconomy.SPECIAL,
            "Turn a failed Intelligence, Wisdom, or Charisma saving throw into a success.",
        ),),
    ),
    GeneralFeatType.MAGIC_INITIATE: general_feat(GeneralFeatType.MAGIC_INITIATE, RuleSource.PLAYERS_HANDBOOK_2024, "Learn two cantrips and one 1st-level spell from a class list.", category=FeatCategory.ORIGIN),
    GeneralFeatType.MARTIAL_ADEPT: general_feat(GeneralFeatType.MARTIAL_ADEPT, RuleSource.PLAYERS_HANDBOOK_2014, "Learn Battle Master maneuvers and gain a superiority die."),
    GeneralFeatType.MEDIUM_ARMOR_MASTER: general_feat(
        GeneralFeatType.MEDIUM_ARMOR_MASTER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity. While wearing Medium armor with Dexterity 16+, add up to +3 Dexterity to AC instead of +2.",
        (level_prerequisite(4), armor_prerequisite(ArmorCategory.MEDIUM)),
        mechanics=medium_armor_master_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY)),
    ),
    GeneralFeatType.METAMAGIC_ADEPT: general_feat(GeneralFeatType.METAMAGIC_ADEPT, RuleSource.TASHAS_CAULDRON_OF_EVERYTHING, "Learn metamagic and gain sorcery points.", (spellcasting_prerequisite(),)),
    GeneralFeatType.MOBILE: general_feat(GeneralFeatType.MOBILE, RuleSource.PLAYERS_HANDBOOK_2014, "Increase speed and improve difficult-terrain dashes and skirmishing."),
    GeneralFeatType.MODERATELY_ARMORED: general_feat(
        GeneralFeatType.MODERATELY_ARMORED,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity; gain Medium armor training.",
        (level_prerequisite(4), armor_prerequisite(ArmorCategory.LIGHT)),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY)),
        armor_training=(ArmorCategory.MEDIUM,),
    ),
    GeneralFeatType.MOUNTED_COMBATANT: general_feat(
        GeneralFeatType.MOUNTED_COMBATANT, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity or Wisdom. Improve mounted attacks and protect your mount.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY, AbilityType.WISDOM,)),
    ),
    GeneralFeatType.MUSICIAN: general_feat(
        GeneralFeatType.MUSICIAN,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "Gain proficiency with three Musical Instruments and grant Heroic Inspiration to up to your Proficiency Bonus in allies after a Short or Long Rest.",
        category=FeatCategory.ORIGIN,
        training_choice=FeatTrainingChoice(tools=MUSICAL_INSTRUMENT_OPTIONS),
        rest_grants=(RestResourceGrant(
            ResourceId.HEROIC_INSPIRATION,
            (ResourceRecoveryTrigger.SHORT_REST, ResourceRecoveryTrigger.LONG_REST),
            RestGrantRecipient.ALLY,
            RestGrantCount.PROFICIENCY_BONUS,
            requirements=(ToolProficiencyRequirement(MUSICAL_INSTRUMENT_OPTIONS),),
            requiresHearing=True,
            instructions="Play an instrument you’re proficient with. Choose only allies who can hear your performance.",
        ),),
    ),
    GeneralFeatType.OBSERVANT: general_feat(
        GeneralFeatType.OBSERVANT,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Intelligence or Wisdom. Gain proficiency or Expertise in Insight, Investigation, or Perception, and take the Search action as a Bonus Action.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.INTELLIGENCE, AbilityType.WISDOM)),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.INTELLIGENCE, AbilityType.WISDOM)),
        skill_choice=FeatSkillChoice((SkillType.INSIGHT, SkillType.INVESTIGATION, SkillType.PERCEPTION)),
        action_declarations=(FeatActionDeclaration(
            FeatAbilityId.OBSERVANT_QUICK_SEARCH,
            "Quick Search",
            TimeEconomy.BONUS_ACTION,
            "Take the Search action as a Bonus Action.",
        ),),
    ),
    GeneralFeatType.ORCISH_FURY: general_feat(GeneralFeatType.ORCISH_FURY, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "+1 Strength or Constitution; add weapon damage and retaliate after endurance.", (species_prerequisite(SpeciesType.ORC),)),
    GeneralFeatType.PIERCER: general_feat(
        GeneralFeatType.PIERCER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity. Once per turn, reroll one Piercing attack damage die and use the new roll; on a Piercing Critical Hit, roll one additional damage die.",
        (level_prerequisite(4),),
        mechanics=piercer_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY)),
    ),
    GeneralFeatType.POISONER: general_feat(
        GeneralFeatType.POISONER, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Dexterity or Intelligence. Gain training with the Poisoner’s Kit, brew poison and overcome poison resistance.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.DEXTERITY, AbilityType.INTELLIGENCE,)),
    ),
    GeneralFeatType.POLEARM_MASTER: general_feat(
        GeneralFeatType.POLEARM_MASTER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity. Follow a qualifying polearm Attack action with a d4 Bonus Action strike, and make a Reactive Strike when a creature enters your reach.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.STRENGTH, AbilityType.DEXTERITY)),
        mechanics=polearm_master_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY)),
    ),
    GeneralFeatType.PRODIGY: general_feat(GeneralFeatType.PRODIGY, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "Gain a skill, tool, language, and expertise.", (species_prerequisite(SpeciesType.HUMAN, SpeciesType.ORC, SpeciesType.ELF),)),
    GeneralFeatType.RESILIENT: general_feat(
        GeneralFeatType.RESILIENT,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 in an ability without saving throw proficiency; gain proficiency in that ability's saves.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(
            tuple(AbilityType),
            requiresUnproficientSave=True,
            grantsSavingThrowProficiency=True,
        ),
    ),
    GeneralFeatType.RITUAL_CASTER: general_feat(
        GeneralFeatType.RITUAL_CASTER, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Intelligence or Wisdom or Charisma. Learn level 1 Ritual spells and use Quick Ritual.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.INTELLIGENCE, AbilityType.WISDOM, AbilityType.CHARISMA),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.INTELLIGENCE, AbilityType.WISDOM, AbilityType.CHARISMA,)),
    ),
    GeneralFeatType.RUNE_SHAPER: general_feat(GeneralFeatType.RUNE_SHAPER, RuleSource.GLORY_OF_THE_GIANTS, "Learn rune magic spells.", (feature_prerequisite(FeatCharacterFeatureType.SPELLCASTING, FeatCharacterFeatureType.RUNE_CARVER),)),
    GeneralFeatType.SAVAGE_ATTACKER: general_feat(
        GeneralFeatType.SAVAGE_ATTACKER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "Once per turn when you hit with a weapon, roll the weapon's damage dice twice and use either roll.",
        category=FeatCategory.ORIGIN,
        mechanics=savage_attacker_mechanics(),
    ),
    GeneralFeatType.SECOND_CHANCE: general_feat(GeneralFeatType.SECOND_CHANCE, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "+1 Dexterity, Constitution, or Charisma; force an attacker to reroll.", (species_prerequisite(SpeciesType.HALFLING),)),
    GeneralFeatType.SENTINEL: general_feat(
        GeneralFeatType.SENTINEL,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity. React when a nearby creature Disengages or attacks another target; an Opportunity Attack hit sets its Speed to 0 for the rest of the turn.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.STRENGTH, AbilityType.DEXTERITY)),
        mechanics=sentinel_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY)),
    ),
    GeneralFeatType.SHADOW_TOUCHED: general_feat(
        GeneralFeatType.SHADOW_TOUCHED, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Intelligence or Wisdom or Charisma. Learn Invisibility and a level 1 Illusion or Necromancy spell.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.INTELLIGENCE, AbilityType.WISDOM, AbilityType.CHARISMA,)),
    ),
    GeneralFeatType.SHARPSHOOTER: general_feat(
        GeneralFeatType.SHARPSHOOTER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Dexterity. Ranged weapon attacks ignore Half and Three-Quarters Cover, and Ranged weapons avoid Disadvantage from nearby enemies and long range.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.DEXTERITY)),
        mechanics=sharpshooter_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.DEXTERITY,)),
    ),
    GeneralFeatType.SHIELD_MASTER: general_feat(
        GeneralFeatType.SHIELD_MASTER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength. With an equipped Shield, bash after a Melee weapon hit during the Attack action, or take a Reaction to negate damage on a successful Dexterity save for half damage.",
        (level_prerequisite(4), shield_prerequisite()),
        mechanics=shield_master_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH,)),
    ),
    GeneralFeatType.SKILL_EXPERT: general_feat(
        GeneralFeatType.SKILL_EXPERT,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to one ability score. Gain one skill proficiency and Expertise in one proficient skill.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType)),
        skill_choice=FeatSkillChoice(tuple(SkillType), promoteExistingProficiency=False),
        expertise_choice=FeatSkillChoice(tuple(SkillType), requiresExistingProficiency=True),
    ),
    GeneralFeatType.SKILLED: general_feat(
        GeneralFeatType.SKILLED,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "Gain proficiency in any combination of three skills or tools.",
        category=FeatCategory.ORIGIN,
        repeatable=True,
        training_choice=FeatTrainingChoice(skills=tuple(SkillType), tools=SELECTABLE_TOOL_TYPES),
    ),
    GeneralFeatType.SKULKER: general_feat(
        GeneralFeatType.SKULKER, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Dexterity. Gain Blindsight at 10 feet, improve hiding in battle and stay hidden after missed attacks.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.DEXTERITY),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.DEXTERITY,)),
    ),
    GeneralFeatType.SLASHER: general_feat(
        GeneralFeatType.SLASHER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity. Once per turn, reduce the Speed of a creature hit by Slashing damage by 10 feet; Slashing Critical Hits impose Disadvantage on its attacks until your next turn.",
        (level_prerequisite(4),),
        mechanics=slasher_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY)),
    ),
    GeneralFeatType.SOUL_OF_THE_STORM_GIANT: general_feat(GeneralFeatType.SOUL_OF_THE_STORM_GIANT, RuleSource.GLORY_OF_THE_GIANTS, "+1 Strength, Constitution, or Wisdom; lightning/thunder resilience and storm aura.", (level_prerequisite(4), feat_prerequisite(GeneralFeatType.STRIKE_OF_THE_GIANTS, GiantStrikeType.STORM_STRIKE))),
    GeneralFeatType.SPELL_SNIPER: general_feat(
        GeneralFeatType.SPELL_SNIPER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Intelligence, Wisdom, or Charisma. Spell attacks ignore Half and Three-Quarters Cover, avoid nearby-enemy Disadvantage, and gain 60 feet of range when their normal range is at least 10 feet.",
        (level_prerequisite(4), spellcasting_prerequisite()),
        mechanics=spell_sniper_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((
            AbilityType.INTELLIGENCE,
            AbilityType.WISDOM,
            AbilityType.CHARISMA,
        )),
    ),
    GeneralFeatType.SQUAT_NIMBLENESS: general_feat(GeneralFeatType.SQUAT_NIMBLENESS, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "+1 Strength or Dexterity; improve speed and escape checks.", (species_or_size_prerequisite(SpeciesType.DWARF, sizes=(FeatSpeciesSize.SMALL,)),)),
    GeneralFeatType.STRIKE_OF_THE_GIANTS: general_feat(GeneralFeatType.STRIKE_OF_THE_GIANTS, RuleSource.GLORY_OF_THE_GIANTS, "Choose a giant strike option for extra weapon damage and riders.", (weapon_or_background_prerequisite(WeaponTrainingCategory.MARTIAL, BackgroundPrerequisiteType.GIANT_FOUNDLING),)),
    GeneralFeatType.TAVERN_BRAWLER: general_feat(
        GeneralFeatType.TAVERN_BRAWLER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "Unarmed Strike can deal 1d4 + Strength Bludgeoning damage. Reroll an Unarmed Strike damage die that shows 1 and use the new roll. Gain improvised weapon proficiency, and once per turn push a creature 5 feet after hitting it with an Unarmed Strike during your Attack action.",
        category=FeatCategory.ORIGIN,
        mechanics=tavern_brawler_mechanics(),
        weapon_training=(WeaponTrainingCategory.IMPROVISED,),
        attack_grants=(AttackAction(
            id=enum_key(AttackActionType.UNARMED_STRIKE),
            name=enum_label(AttackActionType.UNARMED_STRIKE),
            ability=AbilityType.STRENGTH,
            damageDiceCount=1,
            damageDiceType=DiceType.D4,
            damageType=DamageType.BLUDGEONING,
            attackType=AttackActionType.UNARMED_STRIKE,
            properties=[],
        ),),
    ),
    GeneralFeatType.TELEKINETIC: general_feat(
        GeneralFeatType.TELEKINETIC, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Intelligence or Wisdom or Charisma. Improve Mage Hand and shove telekinetically.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.INTELLIGENCE, AbilityType.WISDOM, AbilityType.CHARISMA,)),
    ),
    GeneralFeatType.TELEPATHIC: general_feat(
        GeneralFeatType.TELEPATHIC, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Intelligence or Wisdom or Charisma. Speak telepathically and cast Detect Thoughts.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.INTELLIGENCE, AbilityType.WISDOM, AbilityType.CHARISMA,)),
    ),
    GeneralFeatType.TOUGH: general_feat(
        GeneralFeatType.TOUGH,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "Increase hit point maximum by 2 per level.",
        category=FeatCategory.ORIGIN,
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.MAXIMUM_HIT_POINTS,
            ModifierOperation.ADD,
            amount=CalculatedAmount(
                AmountCalculation.SOURCE_CHARACTER_LEVEL,
                multiplier=2,
            ),
            description="Increase maximum hit points by 2 per character level.",
        )]),
    ),
    GeneralFeatType.VIGOR_OF_THE_HILL_GIANT: general_feat(GeneralFeatType.VIGOR_OF_THE_HILL_GIANT, RuleSource.GLORY_OF_THE_GIANTS, "+1 Strength, Constitution, or Wisdom; improve prone resistance and Hit Dice healing.", (level_prerequisite(4), feat_prerequisite(GeneralFeatType.STRIKE_OF_THE_GIANTS, GiantStrikeType.HILL_STRIKE))),
    GeneralFeatType.WAR_CASTER: general_feat(
        GeneralFeatType.WAR_CASTER,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Intelligence, Wisdom, or Charisma; gain Advantage on Concentration saves, perform Somatic components with occupied hands, and cast certain spells as opportunity attacks.",
        (level_prerequisite(4), spellcasting_prerequisite()),
        mechanics=war_caster_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((
            AbilityType.INTELLIGENCE,
            AbilityType.WISDOM,
            AbilityType.CHARISMA,
        )),
    ),
    GeneralFeatType.WEAPON_MASTER: general_feat(
        GeneralFeatType.WEAPON_MASTER, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity. Use the mastery property of one weapon type with which you are proficient. You can change the type after a Long Rest.",
        (level_prerequisite(4),),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY,)),
    ),
    GeneralFeatType.WOOD_ELF_MAGIC: general_feat(GeneralFeatType.WOOD_ELF_MAGIC, RuleSource.XANATHARS_GUIDE_TO_EVERYTHING, "Learn druid magic and wood elf spells.", (species_prerequisite(SpeciesType.ELF),)),
}

SUPPLEMENTAL_2024_FEATS: dict[GeneralFeatType, GeneralFeatDefinition] = {
    GeneralFeatType.SHARP_EYE: general_feat(GeneralFeatType.SHARP_EYE, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Sharp Eye 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.SURVIVOR: general_feat(GeneralFeatType.SURVIVOR, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Survivor 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.CULT_OF_THE_DRAGON_INITIATE: general_feat(GeneralFeatType.CULT_OF_THE_DRAGON_INITIATE, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Cult of the Dragon Initiate 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.EMERALD_ENCLAVE_FLEDGLING: general_feat(GeneralFeatType.EMERALD_ENCLAVE_FLEDGLING, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Emerald Enclave Fledgling 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.HARPER_AGENT: general_feat(GeneralFeatType.HARPER_AGENT, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Harper Agent 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.LORDS_ALLIANCE_AGENT: general_feat(GeneralFeatType.LORDS_ALLIANCE_AGENT, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, "Lords' Alliance Agent 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.", category=FeatCategory.ORIGIN),
    GeneralFeatType.PURPLE_DRAGON_ROOK: general_feat(GeneralFeatType.PURPLE_DRAGON_ROOK, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Purple Dragon Rook 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.SPELLFIRE_SPARK: general_feat(GeneralFeatType.SPELLFIRE_SPARK, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Spellfire Spark 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.TYRO_OF_THE_GAUNTLET: general_feat(GeneralFeatType.TYRO_OF_THE_GAUNTLET, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Tyro of the Gauntlet 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.ZHENTARIM_RUFFIAN: general_feat(GeneralFeatType.ZHENTARIM_RUFFIAN, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Zhentarim Ruffian 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.CHILD_OF_THE_SUN: general_feat(GeneralFeatType.CHILD_OF_THE_SUN, RuleSource.DND_BEYOND_DROPS_2026, 'Child of the Sun 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.SHADOWMOOR_HEXER: general_feat(GeneralFeatType.SHADOWMOOR_HEXER, RuleSource.DND_BEYOND_DROPS_2026, 'Shadowmoor Hexer 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.TIRELESS_REVELER: general_feat(GeneralFeatType.TIRELESS_REVELER, RuleSource.DND_BEYOND_DROPS_2026, 'Tireless Reveler 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.VAMPIRE_HUNTER: general_feat(GeneralFeatType.VAMPIRE_HUNTER, RuleSource.DND_BEYOND_DROPS_2026, 'Vampire Hunter 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.ORIGIN),
    GeneralFeatType.VAMPIRE_S_PLAYTHING: general_feat(GeneralFeatType.VAMPIRE_S_PLAYTHING, RuleSource.DND_BEYOND_DROPS_2026, "Vampire's Plaything 2024 Origin feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.", category=FeatCategory.ORIGIN),
    GeneralFeatType.ABILITY_SCORE_IMPROVEMENT: general_feat(
        GeneralFeatType.ABILITY_SCORE_IMPROVEMENT,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "Increase one ability score by 2 or two ability scores by 1, to a maximum of 20.",
        (level_prerequisite(4),),
        category=FeatCategory.GENERAL,
        repeatable=True,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType), points=2),
    ),
    GeneralFeatType.MARTIAL_WEAPON_TRAINING: general_feat(
        GeneralFeatType.MARTIAL_WEAPON_TRAINING,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Strength or Dexterity and proficiency with Martial weapons.",
        (level_prerequisite(4),),
        category=FeatCategory.GENERAL,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY)),
        weapon_training=(WeaponTrainingCategory.MARTIAL,),
    ),
    GeneralFeatType.SHIFTING_COMBATANT: general_feat(GeneralFeatType.SHIFTING_COMBATANT, RuleSource.DND_BEYOND_DROPS_2026, 'Shifting Combatant 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.SPEEDY: general_feat(
        GeneralFeatType.SPEEDY,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 Dexterity or Constitution. Increase Speed by 10 feet, ignore Difficult Terrain after Dashing, and impose Disadvantage on Opportunity Attacks against you.",
        (level_prerequisite(4), ability_prerequisite(13, AbilityType.DEXTERITY, AbilityType.CONSTITUTION)),
        category=FeatCategory.GENERAL,
        mechanics=speedy_mechanics(),
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.DEXTERITY, AbilityType.CONSTITUTION)),
    ),
    GeneralFeatType.TACTICAL_COMBATANT: general_feat(GeneralFeatType.TACTICAL_COMBATANT, RuleSource.DND_BEYOND_DROPS_2026, 'Tactical Combatant 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.COLD_CASTER: general_feat(GeneralFeatType.COLD_CASTER, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Cold Caster 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.DRAGONSCARRED: general_feat(GeneralFeatType.DRAGONSCARRED, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Dragonscarred 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.ENCLAVE_MAGIC: general_feat(GeneralFeatType.ENCLAVE_MAGIC, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Enclave Magic 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.FAIRY_TRICKSTER: general_feat(GeneralFeatType.FAIRY_TRICKSTER, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Fairy Trickster 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.GENIE_MAGIC: general_feat(GeneralFeatType.GENIE_MAGIC, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Genie Magic 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.HARPER_TEAMWORK: general_feat(GeneralFeatType.HARPER_TEAMWORK, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Harper Teamwork 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.LORDLY_RESOLVE: general_feat(GeneralFeatType.LORDLY_RESOLVE, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Lordly Resolve 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.MYTHAL_TOUCHED: general_feat(GeneralFeatType.MYTHAL_TOUCHED, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Mythal Touched 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.ORDER_S_RESILIENCE: general_feat(GeneralFeatType.ORDER_S_RESILIENCE, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, "Order's Resilience 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.PURPLE_DRAGON_COMMANDANT: general_feat(GeneralFeatType.PURPLE_DRAGON_COMMANDANT, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Purple Dragon Commandant 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.SPELLFIRE_ADEPT: general_feat(GeneralFeatType.SPELLFIRE_ADEPT, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Spellfire Adept 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.STREET_JUSTICE: general_feat(GeneralFeatType.STREET_JUSTICE, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Street Justice 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.ZHENTARIM_TACTICS: general_feat(GeneralFeatType.ZHENTARIM_TACTICS, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Zhentarim Tactics 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.BLOODLUST: general_feat(GeneralFeatType.BLOODLUST, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Bloodlust 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.BOMBER: general_feat(GeneralFeatType.BOMBER, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Bomber 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.CLOYING_MISTS: general_feat(GeneralFeatType.CLOYING_MISTS, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Cloying Mists 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.DELICIOUS_PAIN: general_feat(GeneralFeatType.DELICIOUS_PAIN, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Delicious Pain 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.LIGHT_BRINGER: general_feat(GeneralFeatType.LIGHT_BRINGER, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Light Bringer 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.LOVE_BITES: general_feat(GeneralFeatType.LOVE_BITES, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Love Bites 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.PUTREFY: general_feat(GeneralFeatType.PUTREFY, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Putrefy 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.REBUKE: general_feat(GeneralFeatType.REBUKE, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Rebuke 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.TREACHEROUS_ALLURE: general_feat(GeneralFeatType.TREACHEROUS_ALLURE, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Treacherous Allure 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.VAMPIRE_TOUCHED: general_feat(GeneralFeatType.VAMPIRE_TOUCHED, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Vampire Touched 2024 General feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.BOON_OF_COMBAT_PROWESS: general_feat(
        GeneralFeatType.BOON_OF_COMBAT_PROWESS, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to one ability score, up to 30. The table can convert a missed attack into a hit once before your next turn.",
        (level_prerequisite(19),),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType), maximum=30),
        resources=(FeatResourceDefinition(ResourceId.BOON_OF_COMBAT_PROWESS, FixedAmount(1), TimeEconomy.SPECIAL, "Turn one missed attack into a hit before your next turn.", abilityId=FeatAbilityId.BOON_OF_COMBAT_PROWESS),),
    ),
    GeneralFeatType.BOON_OF_DIMENSIONAL_TRAVEL: general_feat(
        GeneralFeatType.BOON_OF_DIMENSIONAL_TRAVEL, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to one ability score, up to 30. After an Attack or Magic action, the table can move you up to 30 feet to an unoccupied space you see.",
        (level_prerequisite(19),),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType), maximum=30),
        action_declarations=(FeatActionDeclaration(
            FeatAbilityId.BOON_OF_DIMENSIONAL_TRAVEL, "Blink Steps", TimeEconomy.SPECIAL,
            "After Attack or Magic, teleport up to 30 feet to a visible unoccupied space.",
        ),),
    ),
    GeneralFeatType.BOON_OF_ENERGY_RESISTANCE: general_feat(
        GeneralFeatType.BOON_OF_ENERGY_RESISTANCE, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to one ability score, up to 30. Choose two eligible resistances with the DM. Resolve damage redirection as a Reaction at the table.",
        (level_prerequisite(19),),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType), maximum=30),
    ),
    GeneralFeatType.BOON_OF_FATE: general_feat(
        GeneralFeatType.BOON_OF_FATE, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to one ability score, up to 30. When you or a creature within 60 feet succeeds or fails on a D20 Test, add or subtract 2d4 at the table. Refresh when you roll Initiative or finish a Short or Long Rest.",
        (level_prerequisite(19),),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType), maximum=30),
        resources=(FeatResourceDefinition(ResourceId.BOON_OF_FATE, FixedAmount(1), TimeEconomy.SPECIAL, "Add or subtract 2d4 after a D20 Test within 60 feet.", abilityId=FeatAbilityId.BOON_OF_FATE),),
    ),
    GeneralFeatType.BOON_OF_FORTITUDE: general_feat(
        GeneralFeatType.BOON_OF_FORTITUDE, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to one ability score, up to 30. Gain 40 maximum HP. The table can add your Constitution modifier to healing once before your next turn.",
        (level_prerequisite(19),),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType), maximum=30),
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.MAXIMUM_HIT_POINTS,
            ModifierOperation.ADD,
            amount=FixedAmount(40),
            description="Increase maximum hit points by 40.",
        )]),
    ),
    GeneralFeatType.BOON_OF_IRRESISTIBLE_OFFENSE: general_feat(
        GeneralFeatType.BOON_OF_IRRESISTIBLE_OFFENSE, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to Strength or Dexterity, up to 30. At the table, ignore resistance to physical weapon damage and resolve extra damage on a natural 20.",
        (level_prerequisite(19),),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.STRENGTH, AbilityType.DEXTERITY), maximum=30),
    ),
    GeneralFeatType.BOON_OF_RECOVERY: general_feat(
        GeneralFeatType.BOON_OF_RECOVERY, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to one ability score, up to 30. Track Last Stand separately from ten healing dice. Resolve healing with the DM. Both refresh on a Long Rest.",
        (level_prerequisite(19),),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType), maximum=30),
        resources=(
            FeatResourceDefinition(ResourceId.BOON_OF_RECOVERY, FixedAmount(1), TimeEconomy.SPECIAL,
                                   "Last Stand at zero HP. Remain at 1 HP and heal half your maximum HP.", abilityId=FeatAbilityId.BOON_OF_RECOVERY),
            FeatResourceDefinition(ResourceId.RECOVER_VITALITY, FixedAmount(10), TimeEconomy.BONUS_ACTION,
                                   "Spend d10s and heal their total.", abilityId=FeatAbilityId.RECOVER_VITALITY),
        ),
    ),
    GeneralFeatType.BOON_OF_SKILL: general_feat(
        GeneralFeatType.BOON_OF_SKILL,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to one ability score, to a maximum of 30. Gain proficiency in every skill and Expertise in one skill of your choice.",
        (level_prerequisite(19),),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType), maximum=30),
        granted_skills=tuple(SkillType),
        expertise_choice=FeatSkillChoice(tuple(SkillType), requiresExistingProficiency=True),
    ),
    GeneralFeatType.BOON_OF_SPEED: general_feat(
        GeneralFeatType.BOON_OF_SPEED,
        RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to one ability score, to a maximum of 30. Speed increases by 30 feet. As a Bonus Action, Disengage and end Grappled on yourself.",
        (level_prerequisite(19),),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType), maximum=30),
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.SPEED,
            ModifierOperation.ADD,
            amount=FixedAmount(30),
            description="Increase Speed by 30 feet.",
        )]),
        action_declarations=(FeatActionDeclaration(
            FeatAbilityId.BOON_OF_SPEED_ESCAPE,
            "Escape Artist",
            TimeEconomy.BONUS_ACTION,
            "Take the Disengage action and end Grappled on yourself.",
        ),),
    ),
    GeneralFeatType.BOON_OF_SPELL_RECALL: general_feat(
        GeneralFeatType.BOON_OF_SPELL_RECALL, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to Intelligence, Wisdom or Charisma, up to 30. When casting with a level 1–4 slot, roll a d4. A match preserves the slot.",
        (level_prerequisite(19), feature_prerequisite(FeatCharacterFeatureType.SPELLCASTING)),
        mechanics=FeatureMechanics(preserveSlotOnMatchingDie=DiceType.D4),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice((AbilityType.INTELLIGENCE, AbilityType.WISDOM, AbilityType.CHARISMA), maximum=30),
    ),
    GeneralFeatType.BOON_OF_THE_NIGHT_SPIRIT: general_feat(
        GeneralFeatType.BOON_OF_THE_NIGHT_SPIRIT, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to one ability score, up to 30. The table manages invisibility and damage resistance in dim light or darkness.",
        (level_prerequisite(19),),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType), maximum=30),
    ),
    GeneralFeatType.BOON_OF_TRUESIGHT: general_feat(
        GeneralFeatType.BOON_OF_TRUESIGHT, RuleSource.PLAYERS_HANDBOOK_2024,
        "+1 to one ability score, up to 30. You have Truesight out to 60 feet. The table decides visibility.",
        (level_prerequisite(19),),
        category=FeatCategory.EPIC_BOON,
        ability_score_adjustment_choice=AbilityScoreAdjustmentChoice(tuple(AbilityType), maximum=30),
    ),
    GeneralFeatType.BOON_OF_SIBERYS: general_feat(GeneralFeatType.BOON_OF_SIBERYS, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Boon of Siberys 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_BLOODSHED: general_feat(GeneralFeatType.BOON_OF_BLOODSHED, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of Bloodshed 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_BOUNTIFUL_HEALTH: general_feat(GeneralFeatType.BOON_OF_BOUNTIFUL_HEALTH, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of Bountiful Health 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_COMMUNICATION: general_feat(GeneralFeatType.BOON_OF_COMMUNICATION, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of Communication 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_DESPERATE_RESILIENCE: general_feat(GeneralFeatType.BOON_OF_DESPERATE_RESILIENCE, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of Desperate Resilience 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_EXQUISITE_RADIANCE: general_feat(GeneralFeatType.BOON_OF_EXQUISITE_RADIANCE, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of Exquisite Radiance 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_FLUID_FORMS: general_feat(GeneralFeatType.BOON_OF_FLUID_FORMS, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of Fluid Forms 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_FORTUNE_S_FAVOR: general_feat(GeneralFeatType.BOON_OF_FORTUNE_S_FAVOR, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, "Boon of Fortune's Favor 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.", (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_POISON_MASTERY: general_feat(GeneralFeatType.BOON_OF_POISON_MASTERY, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of Poison Mastery 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_REVELRY: general_feat(GeneralFeatType.BOON_OF_REVELRY, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of Revelry 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_TERROR: general_feat(GeneralFeatType.BOON_OF_TERROR, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of Terror 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_THE_BRIGHT_SUN: general_feat(GeneralFeatType.BOON_OF_THE_BRIGHT_SUN, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of the Bright Sun 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_THE_FURIOUS_STORM: general_feat(GeneralFeatType.BOON_OF_THE_FURIOUS_STORM, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of the Furious Storm 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_THE_SOUL_DRINKER: general_feat(GeneralFeatType.BOON_OF_THE_SOUL_DRINKER, RuleSource.FORGOTTEN_REALMS_HEROES_OF_FAERUN_2024, 'Boon of the Soul Drinker 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_BLAZING_DAWN: general_feat(GeneralFeatType.BOON_OF_BLAZING_DAWN, RuleSource.DND_BEYOND_DROPS_2026, 'Boon of Blazing Dawn 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_LOOMING_SHADOWS: general_feat(GeneralFeatType.BOON_OF_LOOMING_SHADOWS, RuleSource.DND_BEYOND_DROPS_2026, 'Boon of Looming Shadows 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_MISTY_ESCAPE: general_feat(GeneralFeatType.BOON_OF_MISTY_ESCAPE, RuleSource.DND_BEYOND_DROPS_2026, 'Boon of Misty Escape 2024 Epic Boon feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.ABERRANT_DRAGONMARK: general_feat(GeneralFeatType.ABERRANT_DRAGONMARK, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Aberrant Dragonmark 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_DETECTION: general_feat(GeneralFeatType.MARK_OF_DETECTION, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Detection 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_FINDING: general_feat(GeneralFeatType.MARK_OF_FINDING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Finding 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_HANDLING: general_feat(GeneralFeatType.MARK_OF_HANDLING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Handling 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_HEALING: general_feat(GeneralFeatType.MARK_OF_HEALING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Healing 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_HOSPITALITY: general_feat(GeneralFeatType.MARK_OF_HOSPITALITY, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Hospitality 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_MAKING: general_feat(GeneralFeatType.MARK_OF_MAKING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Making 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_PASSAGE: general_feat(GeneralFeatType.MARK_OF_PASSAGE, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Passage 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_SCRIBING: general_feat(GeneralFeatType.MARK_OF_SCRIBING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Scribing 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_SENTINEL: general_feat(GeneralFeatType.MARK_OF_SENTINEL, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Sentinel 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_SHADOW: general_feat(GeneralFeatType.MARK_OF_SHADOW, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Shadow 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_STORM: general_feat(GeneralFeatType.MARK_OF_STORM, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Storm 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.MARK_OF_WARDING: general_feat(GeneralFeatType.MARK_OF_WARDING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Mark of Warding 2024 Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DRAGONMARK),
    GeneralFeatType.GREATER_ABERRANT_MARK: general_feat(GeneralFeatType.GREATER_ABERRANT_MARK, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Aberrant Mark 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_DETECTION: general_feat(GeneralFeatType.GREATER_MARK_OF_DETECTION, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Detection 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_FINDING: general_feat(GeneralFeatType.GREATER_MARK_OF_FINDING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Finding 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_HANDLING: general_feat(GeneralFeatType.GREATER_MARK_OF_HANDLING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Handling 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_HEALING: general_feat(GeneralFeatType.GREATER_MARK_OF_HEALING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Healing 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_HOSPITALITY: general_feat(GeneralFeatType.GREATER_MARK_OF_HOSPITALITY, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Hospitality 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_MAKING: general_feat(GeneralFeatType.GREATER_MARK_OF_MAKING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Making 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_PASSAGE: general_feat(GeneralFeatType.GREATER_MARK_OF_PASSAGE, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Passage 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_SCRIBING: general_feat(GeneralFeatType.GREATER_MARK_OF_SCRIBING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Scribing 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_SENTINEL: general_feat(GeneralFeatType.GREATER_MARK_OF_SENTINEL, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Sentinel 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_SHADOW: general_feat(GeneralFeatType.GREATER_MARK_OF_SHADOW, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Shadow 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_STORM: general_feat(GeneralFeatType.GREATER_MARK_OF_STORM, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Storm 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.GREATER_MARK_OF_WARDING: general_feat(GeneralFeatType.GREATER_MARK_OF_WARDING, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Greater Mark of Warding 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.POTENT_DRAGONMARK: general_feat(GeneralFeatType.POTENT_DRAGONMARK, RuleSource.EBERRON_FORGE_OF_THE_ARTIFICER_2024, 'Potent Dragonmark 2024 Greater Dragonmark feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_DRAGONMARK),
    GeneralFeatType.FEY_PACT: general_feat(GeneralFeatType.FEY_PACT, RuleSource.DND_BEYOND_DROPS_2026, 'Fey Pact 2024 Planar Pact feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.PLANAR_PACT),
    GeneralFeatType.INFERNAL_PACT: general_feat(GeneralFeatType.INFERNAL_PACT, RuleSource.DND_BEYOND_DROPS_2026, 'Infernal Pact 2024 Planar Pact feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.PLANAR_PACT),
    GeneralFeatType.FEY_SENTINEL: general_feat(GeneralFeatType.FEY_SENTINEL, RuleSource.DND_BEYOND_DROPS_2026, 'Fey Sentinel 2024 Greater Planar Pact feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_PLANAR_PACT),
    GeneralFeatType.FEY_TORMENTOR: general_feat(GeneralFeatType.FEY_TORMENTOR, RuleSource.DND_BEYOND_DROPS_2026, 'Fey Tormentor 2024 Greater Planar Pact feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_PLANAR_PACT),
    GeneralFeatType.INFERNAL_BULWARK: general_feat(GeneralFeatType.INFERNAL_BULWARK, RuleSource.DND_BEYOND_DROPS_2026, 'Infernal Bulwark 2024 Greater Planar Pact feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_PLANAR_PACT),
    GeneralFeatType.INFERNAL_DRAGOON: general_feat(GeneralFeatType.INFERNAL_DRAGOON, RuleSource.DND_BEYOND_DROPS_2026, 'Infernal Dragoon 2024 Greater Planar Pact feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.GREATER_PLANAR_PACT),
    GeneralFeatType.ABERRANT_ANATOMY: general_feat(GeneralFeatType.ABERRANT_ANATOMY, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Aberrant Anatomy 2024 Dark Gift feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DARK_GIFT),
    GeneralFeatType.ECHOING_SOUL: general_feat(GeneralFeatType.ECHOING_SOUL, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Echoing Soul 2024 Dark Gift feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DARK_GIFT),
    GeneralFeatType.GATHERED_WHISPERS: general_feat(GeneralFeatType.GATHERED_WHISPERS, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Gathered Whispers 2024 Dark Gift feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DARK_GIFT),
    GeneralFeatType.LIVING_SHADOW: general_feat(GeneralFeatType.LIVING_SHADOW, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Living Shadow 2024 Dark Gift feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DARK_GIFT),
    GeneralFeatType.MIST_WALKER: general_feat(GeneralFeatType.MIST_WALKER, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Mist Walker 2024 Dark Gift feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DARK_GIFT),
    GeneralFeatType.SECOND_SKIN: general_feat(GeneralFeatType.SECOND_SKIN, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Second Skin 2024 Dark Gift feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DARK_GIFT),
    GeneralFeatType.SYMBIOTIC_BEING: general_feat(GeneralFeatType.SYMBIOTIC_BEING, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Symbiotic Being 2024 Dark Gift feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DARK_GIFT),
    GeneralFeatType.TOUCH_OF_DEATH: general_feat(GeneralFeatType.TOUCH_OF_DEATH, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Touch of Death 2024 Dark Gift feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DARK_GIFT),
    GeneralFeatType.WATCHERS: general_feat(GeneralFeatType.WATCHERS, RuleSource.RAVENLOFT_THE_HORRORS_WITHIN_2024, 'Watchers 2024 Dark Gift feat. Mechanical choices and special-case automation are pending; use the linked source text for table play details.', category=FeatCategory.DARK_GIFT),
}

GENERAL_FEATS.update(SUPPLEMENTAL_2024_FEATS)

ARCANA_UNLEASHED_FEATS: dict[GeneralFeatType, GeneralFeatDefinition] = {
    GeneralFeatType.ARCANE_ARTIST: general_feat(GeneralFeatType.ARCANE_ARTIST, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", category=FeatCategory.ORIGIN),
    GeneralFeatType.ARCANE_ELOQUENCE: general_feat(GeneralFeatType.ARCANE_ELOQUENCE, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", category=FeatCategory.ORIGIN),
    GeneralFeatType.ARCANE_INFILTRATOR: general_feat(GeneralFeatType.ARCANE_INFILTRATOR, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", category=FeatCategory.ORIGIN),
    GeneralFeatType.ARCANE_OMENS: general_feat(GeneralFeatType.ARCANE_OMENS, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", category=FeatCategory.ORIGIN),
    GeneralFeatType.ARCANE_OVERLOAD: general_feat(GeneralFeatType.ARCANE_OVERLOAD, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", category=FeatCategory.ORIGIN),
    GeneralFeatType.ARCANE_SAFEGUARD: general_feat(GeneralFeatType.ARCANE_SAFEGUARD, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", category=FeatCategory.ORIGIN),
    GeneralFeatType.ARCANE_UNDERTAKER: general_feat(GeneralFeatType.ARCANE_UNDERTAKER, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", category=FeatCategory.ORIGIN),
    GeneralFeatType.FAMILIAR_FRIEND: general_feat(GeneralFeatType.FAMILIAR_FRIEND, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", category=FeatCategory.ORIGIN),
    GeneralFeatType.PORTAL_JUMPER: general_feat(GeneralFeatType.PORTAL_JUMPER, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", category=FeatCategory.ORIGIN),
    GeneralFeatType.TRANSMUTED_ANATOMY: general_feat(GeneralFeatType.TRANSMUTED_ANATOMY, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", category=FeatCategory.ORIGIN),
    GeneralFeatType.ABJURATION_ADEPT: general_feat(GeneralFeatType.ABJURATION_ADEPT, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.CONJURATION_ADEPT: general_feat(GeneralFeatType.CONJURATION_ADEPT, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.DIVINATION_ADEPT: general_feat(GeneralFeatType.DIVINATION_ADEPT, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.ELEMENTAL_FAMILIAR: general_feat(GeneralFeatType.ELEMENTAL_FAMILIAR, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.ENCHANTMENT_ADEPT: general_feat(GeneralFeatType.ENCHANTMENT_ADEPT, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.EVOCATION_ADEPT: general_feat(GeneralFeatType.EVOCATION_ADEPT, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.ILLUSION_ADEPT: general_feat(GeneralFeatType.ILLUSION_ADEPT, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.MAGIC_CONNOISSEUR: general_feat(GeneralFeatType.MAGIC_CONNOISSEUR, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.NECROMANCY_ADEPT: general_feat(GeneralFeatType.NECROMANCY_ADEPT, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.OTHERWORLDLY_FAMILIAR: general_feat(GeneralFeatType.OTHERWORLDLY_FAMILIAR, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.SOOTHING_FAMILIAR: general_feat(GeneralFeatType.SOOTHING_FAMILIAR, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.SPELL_RESISTANT: general_feat(GeneralFeatType.SPELL_RESISTANT, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.SPELL_SUBTERFUGE: general_feat(GeneralFeatType.SPELL_SUBTERFUGE, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.TRANSMUTATION_ADEPT: general_feat(GeneralFeatType.TRANSMUTATION_ADEPT, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.WARLIKE_FAMILIAR: general_feat(GeneralFeatType.WARLIKE_FAMILIAR, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(4),), category=FeatCategory.GENERAL),
    GeneralFeatType.BOON_OF_ERUPTING_SPELLPOWER: general_feat(GeneralFeatType.BOON_OF_ERUPTING_SPELLPOWER, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_MAGIC_SCHOOL_MASTERY: general_feat(GeneralFeatType.BOON_OF_MAGIC_SCHOOL_MASTERY, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
    GeneralFeatType.BOON_OF_THE_IRON_MIND: general_feat(GeneralFeatType.BOON_OF_THE_IRON_MIND, RuleSource.ARCANA_UNLEASHED, "Mechanics pending; use the source text for table play.", (level_prerequisite(19),), category=FeatCategory.EPIC_BOON),
}

GENERAL_FEATS.update(ARCANA_UNLEASHED_FEATS)


def general_feat_category(feat_type: GeneralFeatType) -> FeatCategory:
    return GENERAL_FEATS[feat_type].category


FIGHTING_STYLE_FEATS: dict[FightingStyleType, FeatDefinition] = {
    FightingStyleType.ARCANE_WARRIOR: FeatDefinition(
        featType=FightingStyleType.ARCANE_WARRIOR,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="Mechanics pending; use the Arcana Unleashed source text for table play.",
        source=RuleSource.ARCANA_UNLEASHED,
    ),
    FightingStyleType.ARCHERY: FeatDefinition(
        featType=FightingStyleType.ARCHERY,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="Gain a +2 bonus to attack rolls you make with ranged weapons.",
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.ATTACK_ROLL,
            ModifierOperation.ADD,
            predicates=[
                SourceAttackRangePredicate(AttackRangeType.RANGED),
                SourceWeaponCategoryPredicate(WeaponCategory.RANGED),
            ],
            amount=FixedAmount(2),
            description="Ranged weapon attack bonus.",
        )]),
    ),
    FightingStyleType.BLIND_FIGHTING: FeatDefinition(
        featType=FightingStyleType.BLIND_FIGHTING,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="You have blindsight with a range of 10 feet, letting you effectively see anything in range that is not behind total cover.",
    ),
    FightingStyleType.CLOSE_QUARTERS_SHOOTER: FeatDefinition(
        featType=FightingStyleType.CLOSE_QUARTERS_SHOOTER,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="Ranged attacks do not have Disadvantage within 5 feet of a hostile creature, ignore half and three-quarters cover within 30 feet, and gain a +1 attack bonus.",
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.ATTACK_ROLL,
            ModifierOperation.ADD,
            predicates=[SourceAttackRangePredicate(AttackRangeType.RANGED)],
            amount=FixedAmount(1),
            description="Ranged attack bonus.",
        )]),
        source=RuleSource.LEGACY,
    ),
    FightingStyleType.DEFENSE: FeatDefinition(
        featType=FightingStyleType.DEFENSE,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="While wearing armor, gain a +1 bonus to Armor Class.",
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.ARMOR_CLASS,
            ModifierOperation.ADD,
            predicates=[OwnerWearsArmorPredicate()],
            amount=FixedAmount(1),
        )]),
    ),
    FightingStyleType.DUELING: FeatDefinition(
        featType=FightingStyleType.DUELING,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="When wielding a melee weapon in one hand and no other weapons, gain a +2 bonus to damage rolls with that weapon.",
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.DAMAGE_ROLL,
            ModifierOperation.ADD,
            predicates=[
                SourceAttackRangePredicate(AttackRangeType.MELEE),
                OwnerWieldsExactlyOneOneHandedWeaponPredicate(),
            ],
            amount=FixedAmount(2),
            description="Eligible one-handed melee weapon damage bonus.",
        )]),
    ),
    FightingStyleType.GREAT_WEAPON_FIGHTING: FeatDefinition(
        featType=FightingStyleType.GREAT_WEAPON_FIGHTING,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="When rolling damage with an eligible two-handed or versatile melee weapon, treat any 1 or 2 on a damage die as a 3.",
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.DAMAGE_ROLL,
            ModifierOperation.MINIMUM,
            predicates=[
                SourceAttackRangePredicate(AttackRangeType.MELEE),
                WeaponHasAnyPropertyPredicate([WeaponProperty.TWO_HANDED, WeaponProperty.VERSATILE]),
            ],
            amount=FixedAmount(3),
            description="Treat each weapon damage die roll of 1 or 2 as 3.",
        )]),
    ),
    FightingStyleType.MARINER: FeatDefinition(
        featType=FightingStyleType.MARINER,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="While not wearing heavy armor or using a shield, gain a swimming speed and climbing speed equal to your Speed, and gain a +1 bonus to Armor Class.",
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.ARMOR_CLASS,
            ModifierOperation.ADD,
            predicates=[OwnerWearsHeavyArmorPredicate(False), OwnerWieldsShieldPredicate(False)],
            amount=FixedAmount(1),
        )]),
        source=RuleSource.LEGACY,
    ),
    FightingStyleType.PACK_FIGHTING: FeatDefinition(
        featType=FightingStyleType.PACK_FIGHTING,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="When you make a melee attack with a weapon or Unarmed Strike against a creature, gain +1 damage if at least one non-incapacitated ally is within 5 feet of it; +2 if such an ally also has this feat.",
        source=RuleSource.DND_BEYOND_DROPS_2026,
    ),
    FightingStyleType.PRONE_FIGHTING: FeatDefinition(
        featType=FightingStyleType.PRONE_FIGHTING,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="When you have the Prone condition, you do not have Disadvantage on attack rolls from being Prone, and attack rolls against you do not have Advantage from you being Prone.",
        source=RuleSource.DND_BEYOND_DROPS_2026,
    ),
    FightingStyleType.PROTECTION: FeatDefinition(
        featType=FightingStyleType.PROTECTION,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="Use a Reaction while wielding a shield to impose Disadvantage when a creature you can see attacks another target within 5 feet of you.",
        mechanics=FeatureMechanics(interactions=[Interaction(
            trigger=ResolutionEventType.ATTACK_ROLLED,
            timing=InteractionTiming.AFTER_EVENT,
            decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM),
            predicates=[
                SourceIsAttackPredicate(),
                TargetIsOwnerPredicate(False),
                OwnerWieldsShieldPredicate(),
                WithinDistancePredicate(5),
            ],
            operations=[ModifyRoll(RollModificationType.DISADVANTAGE)],
            activation=TimeEconomy.REACTION,
        )]),
    ),
    FightingStyleType.SUPERIOR_TECHNIQUE: FeatDefinition(
        featType=FightingStyleType.SUPERIOR_TECHNIQUE,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="Learn one Battle Master maneuver and gain one superiority die, which is a d6 unless added to Battle Master superiority dice from another source. The die fuels your maneuver and returns when you finish a short or long rest. Maneuver save DC is 8 + Proficiency Bonus + Strength or Dexterity modifier.",
        source=RuleSource.LEGACY,
    ),
    FightingStyleType.THROWN_WEAPON_FIGHTING: FeatDefinition(
        featType=FightingStyleType.THROWN_WEAPON_FIGHTING,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="You can draw a thrown weapon as part of the attack, and gain a +2 damage bonus when you hit with a ranged attack using a thrown weapon.",
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.DAMAGE_ROLL,
            ModifierOperation.ADD,
            predicates=[
                SourceAttackRangePredicate(AttackRangeType.RANGED),
                WeaponHasPropertyPredicate(WeaponProperty.THROWN),
            ],
            amount=FixedAmount(2),
            description="Thrown weapon ranged attack damage bonus.",
        )]),
    ),
    FightingStyleType.TUNNEL_FIGHTER: FeatDefinition(
        featType=FightingStyleType.TUNNEL_FIGHTER,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="Use a Bonus Action to enter a defensive stance until the start of your next turn, enabling extra opportunity control.",
        source=RuleSource.LEGACY,
    ),
    FightingStyleType.INTERCEPTION: FeatDefinition(
        featType=FightingStyleType.INTERCEPTION,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="Use a Reaction to reduce damage to a nearby target by 1d10 plus your Proficiency Bonus.",
        mechanics=FeatureMechanics(interactions=[Interaction(
            trigger=ResolutionEventType.DAMAGE_PENDING,
            timing=InteractionTiming.BEFORE_EVENT,
            decision=InteractionDecision(InteractionDecisionType.PROMPT, PromptResponder.OWNER_OR_DM),
            predicates=[
                SourceIsAttackPredicate(),
                TargetIsOwnerPredicate(False),
                OwnerWieldsWeaponOrShieldPredicate(),
                WithinDistancePredicate(5),
            ],
            operations=[ModifyPendingDamage(
                PendingDamageModificationType.REDUCE,
                amount=CombinedAmount([
                    DiceAmount(1, DiceType.D10),
                    CalculatedAmount(AmountCalculation.SOURCE_PROFICIENCY_BONUS),
                ]),
            )],
            activation=TimeEconomy.REACTION,
        )]),
    ),
    FightingStyleType.TWO_WEAPON_FIGHTING: FeatDefinition(
        featType=FightingStyleType.TWO_WEAPON_FIGHTING,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="When making the extra attack from a Light weapon, add your ability modifier to the damage if it is not already included.",
        mechanics=FeatureMechanics(passiveModifiers=[Modifier(
            CalculationType.DAMAGE_ROLL,
            ModifierOperation.ADD,
            predicates=[
                SourceAttackKindPredicate(AttackKind.TWO_WEAPON_FIGHTING),
                SourceDamageAbilityModifierPredicate((mode,)),
            ],
            amount=CalculatedAmount(amount),
            description="Add the missing attack ability modifier to two-weapon fighting damage.",
        ) for mode, amount in (
            (AttackDamageAbilityModifierMode.EXCLUDED, AmountCalculation.SOURCE_ABILITY_MODIFIER),
            (AttackDamageAbilityModifierMode.NEGATIVE_ONLY, AmountCalculation.SOURCE_POSITIVE_ABILITY_MODIFIER),
        )]),
    ),
    FightingStyleType.UNARMED_FIGHTING: FeatDefinition(
        featType=FightingStyleType.UNARMED_FIGHTING,
        category=FeatCategory.FIGHTING_STYLE,
        repeatable=False,
        description="Your Unarmed Strikes deal improved damage; you can also deal 1d4 damage to a creature grappled by you.",
        mechanics=FeatureMechanics(activatedEffects=[ApplyEffect(DamageEffect(
            DiceAmount(1, DiceType.D4),
            DamageType.BLUDGEONING,
        ))]),
    ),
}


def selected_fighting_styles(classes: list[CharacterClassLevel]) -> list[FightingStyleType]:
    styles: list[FightingStyleType] = []
    for character_class in classes:
        for fighting_style in character_class.fightingStyles or []:
            if fighting_style not in styles:
                styles.append(fighting_style)
        if character_class.fightingStyle is not None and character_class.fightingStyle not in styles:
            styles.append(character_class.fightingStyle)
    return styles


def fighting_style_features(classes: list[CharacterClassLevel]):
    from dnd_board.character_sheet import SheetFeature

    features: list[SheetFeature] = []
    for style in selected_fighting_styles(classes):
        definition = FIGHTING_STYLE_FEATS.get(style)
        if definition is None:
            continue
        features.append(
            SheetFeature(
                id=enum_key(style),
                name=fighting_style_label(style),
                source=enum_label(FeatCategory.FIGHTING_STYLE),
                activation=TimeEconomy.PASSIVE,
                description=f"{definition.description} Source: {rule_source_label(definition.source)}.",
                mechanics=definition.mechanics,
            )
        )
    return features


def general_feat_feature(feat_key: str):
    feat_type = parse_general_feat(feat_key)
    if feat_type is None:
        return None
    definition = GENERAL_FEATS[feat_type]
    prerequisite = feat_prerequisite_description(definition.prerequisites)
    return SheetFeature(
        id=enum_key(feat_type),
        name=enum_label(feat_type),
        source=rule_source_label(definition.source),
        activation=TimeEconomy.PASSIVE,
        description=f"{definition.description}{prerequisite}",
        mechanics=definition.mechanics,
    )


def hydrated_feat(feature: SheetFeature, sheet) -> SheetFeature:
    """Refresh only known catalog snapshots, preserving DM-authored overrides."""
    if feature.id == enum_key(GeneralFeatType.ALERT):
        current = general_feat_feature(feature.id)
        previous = replace(current.mechanics, initiativeSwap=False)
        if feature.mechanics in (None, FeatureMechanics(), previous) and feature == replace(current, mechanics=feature.mechanics):
            return current
    feat = GeneralFeatType.BOON_OF_SPELL_RECALL
    if feature.id != enum_key(feat) or feature.mechanics not in (None, FeatureMechanics()):
        return feature
    current = general_feat_feature(feature.id)
    previous = replace(
        current, mechanics=feature.mechanics,
        description=("+1 to Intelligence, Wisdom or Charisma, up to 30. For a slot of level 1 through 4, "
                     "roll a d4. Have the DM restore the slot on a match. Prerequisite: Level 19+."),
    )
    if feature == previous and general_feat_prerequisites_met(feat, sheet):
        return current
    return feature


def feat_prerequisite_description(prerequisites: tuple[FeatPrerequisite, ...]) -> str:
    if not prerequisites:
        return ""
    return f" Prerequisite: {', '.join(feat_prerequisite_label(prerequisite) for prerequisite in prerequisites)}."


def feat_prerequisite_label(prerequisite: FeatPrerequisite) -> str:
    if prerequisite.prerequisiteType == FeatPrerequisiteType.CHARACTER_LEVEL:
        return f"Level {prerequisite.minimumLevel}+"
    if prerequisite.prerequisiteType == FeatPrerequisiteType.ABILITY_SCORE:
        abilities = " or ".join(enum_label(ability) for ability in prerequisite.abilities)
        return f"{abilities} {prerequisite.minimumScore}+"
    if prerequisite.prerequisiteType == FeatPrerequisiteType.SPECIES:
        parts = [enum_label(species) for species in prerequisite.species]
        parts.extend(enum_label(size) for size in prerequisite.speciesSizes)
        return " or ".join(parts)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.SPECIES_SIZE:
        return " or ".join(enum_label(size) for size in prerequisite.speciesSizes)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.ARMOR_PROFICIENCY:
        return "Proficiency with " + " or ".join(f"{enum_label(category)} armor" for category in prerequisite.armorCategories)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.SHIELD_TRAINING:
        return "Shield Training"
    if prerequisite.prerequisiteType == FeatPrerequisiteType.WEAPON_PROFICIENCY:
        parts = [f"{enum_label(proficiency)} Weapon" for proficiency in prerequisite.weaponProficiencies]
        parts.extend(enum_label(background) for background in prerequisite.backgrounds)
        return " or ".join(parts)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.CHARACTER_FEATURE:
        return " or ".join(enum_label(feature) for feature in prerequisite.features)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.SPELLCASTING:
        return "Spellcasting or Pact Magic"
    if prerequisite.prerequisiteType == FeatPrerequisiteType.FEAT:
        feat_labels = [enum_label(feat) for feat in prerequisite.feats]
        strike_labels = [enum_label(strike) for strike in prerequisite.giantStrikes]
        return " ".join([*feat_labels, *strike_labels])
    if prerequisite.prerequisiteType == FeatPrerequisiteType.BACKGROUND:
        return " or ".join(enum_label(background) for background in prerequisite.backgrounds)
    return ""


def general_feat_prerequisites_met(feat_type: GeneralFeatType, sheet) -> bool:
    return all(feat_prerequisite_met(prerequisite, sheet) for prerequisite in GENERAL_FEATS[feat_type].prerequisites)


def feat_prerequisite_met(prerequisite: FeatPrerequisite, sheet) -> bool:
    if prerequisite.prerequisiteType == FeatPrerequisiteType.CHARACTER_LEVEL:
        return character_level(sheet) >= prerequisite.minimumLevel
    if prerequisite.prerequisiteType == FeatPrerequisiteType.ABILITY_SCORE:
        return any(ability_score(sheet, ability) >= prerequisite.minimumScore for ability in prerequisite.abilities)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.SPECIES:
        return character_species(sheet) in prerequisite.species or character_size(sheet) in prerequisite.speciesSizes
    if prerequisite.prerequisiteType == FeatPrerequisiteType.SPECIES_SIZE:
        return character_size(sheet) in prerequisite.speciesSizes
    if prerequisite.prerequisiteType == FeatPrerequisiteType.ARMOR_PROFICIENCY:
        return any(has_armor_proficiency(sheet, category) for category in prerequisite.armorCategories)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.SHIELD_TRAINING:
        return has_shield_training(sheet)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.WEAPON_PROFICIENCY:
        return any(has_weapon_proficiency(sheet, proficiency) for proficiency in prerequisite.weaponProficiencies) or any(enum_label(background) == sheet_background(sheet) for background in prerequisite.backgrounds)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.CHARACTER_FEATURE:
        return any(has_spellcasting_feature(sheet) if feature == FeatCharacterFeatureType.SPELLCASTING
                   else has_character_feature(sheet, feature) for feature in prerequisite.features)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.SPELLCASTING:
        return bool(sheet_value(sheet, FeatSheetField.SPELLS, None)) or any(has_character_feature(sheet, feature) for feature in prerequisite.features)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.FEAT:
        return any(has_general_feat(sheet, feat) for feat in prerequisite.feats)
    if prerequisite.prerequisiteType == FeatPrerequisiteType.BACKGROUND:
        return any(enum_label(background) == sheet_background(sheet) for background in prerequisite.backgrounds)
    return False


def character_level(sheet) -> int:
    return sum(character_class.level for character_class in sheet_value(sheet, FeatSheetField.CLASSES, []) or []) or sheet_character_class_level(sheet)


def sheet_character_class_level(sheet) -> int:
    character_class = sheet_value(sheet, FeatSheetField.CHARACTER_CLASS, None)
    return getattr(character_class, FeatCharacterClassField.LEVEL.value, 0)


_SPECIES_BY_LABEL = {enum_label(species): species for species in SpeciesType}


def character_species(sheet) -> SpeciesType | None:
    race = sheet_value(sheet, FeatSheetField.RACE, "")
    return _SPECIES_BY_LABEL.get(race) if isinstance(race, str) else None


SMALL_SPECIES = {SpeciesType.GNOME, SpeciesType.HALFLING, SpeciesType.FAERIE}


def character_size(sheet) -> FeatSpeciesSize | None:
    return FeatSpeciesSize.SMALL if character_species(sheet) in SMALL_SPECIES else None


def has_armor_proficiency(sheet, category: ArmorCategory) -> bool:
    armor, _ = effective_armor_training(
        sheet_value(sheet, FeatSheetField.CLASSES, []) or [],
        sheet_value(sheet, FeatSheetField.FEATS, []) or [],
        sheet_proficiencies(sheet),
    )
    return category in armor


def has_shield_training(sheet) -> bool:
    _, shields = effective_armor_training(
        sheet_value(sheet, FeatSheetField.CLASSES, []) or [],
        sheet_value(sheet, FeatSheetField.FEATS, []) or [],
        sheet_proficiencies(sheet),
    )
    return shields


def effective_armor_training(
    classes: list[CharacterClassLevel],
    feats,
    proficiencies: list[str],
) -> tuple[set[ArmorCategory], bool]:
    armor = {
        category for category in ArmorCategory
        if any(proficiency.casefold() == f"{enum_label(category)} armor".casefold() for proficiency in proficiencies)
    }
    shields = any(proficiency.casefold() in {"shield", "shields"} for proficiency in proficiencies)
    for index, character_class in enumerate(classes):
        class_armor, class_shields = (CLASS_ARMOR_TRAINING if index == 0 else MULTICLASS_ARMOR_TRAINING).get(
            character_class.name, ((), False)
        )
        armor.update(class_armor)
        shields |= class_shields
    for feat_type in selected_general_feat_types(feats):
        definition = GENERAL_FEATS[feat_type]
        armor.update(definition.armorTraining)
        shields |= definition.shieldTraining
    return armor, shields


def effective_equipment_proficiencies(
    classes: list[CharacterClassLevel], feats, proficiencies: list[str]
) -> list[str]:
    armor, shields = effective_armor_training(classes, feats, proficiencies)
    derived = [f"{enum_label(category)} armor" for category in ArmorCategory if category in armor]
    if shields:
        derived.append("Shields")
    weapon_training = effective_weapon_training(classes, feats)
    derived.extend(f"{category.value} weapons" for category in weapon_training.categories)
    if weapon_training.martialPropertiesAny and WeaponTrainingCategory.MARTIAL not in weapon_training.categories:
        properties = " or ".join(enum_label(prop) for prop in weapon_training.martialPropertiesAny)
        derived.append(f"Martial weapons with {properties}")
    return list(dict.fromkeys([*proficiencies, *derived]))


def effective_weapon_training(classes: list[CharacterClassLevel], feats) -> WeaponTrainingProfile:
    categories: list[WeaponTrainingCategory] = []
    properties: list[WeaponProperty] = []
    for index, class_level in enumerate(classes):
        profile = (CLASS_WEAPON_TRAINING if index == 0 else MULTICLASS_WEAPON_TRAINING)[class_level.name]
        categories.extend(profile.categories)
        properties.extend(profile.martialPropertiesAny)
    for feat_type in selected_general_feat_types(feats):
        categories.extend(GENERAL_FEATS[feat_type].weaponTraining)
    return WeaponTrainingProfile(tuple(dict.fromkeys(categories)), tuple(dict.fromkeys(properties)))


def catalog_weapon_proficiency(sheet, attack) -> bool | None:
    return catalog_attack_weapon_training(
        sheet.equipment, attack.id, effective_weapon_training(sheet.classes, sheet.features)
    )


def has_weapon_proficiency(sheet, proficiency: WeaponTrainingCategory) -> bool:
    return effective_weapon_training(sheet.classes, sheet.features).permits_category(proficiency)


def has_spellcasting_feature(sheet) -> bool:
    from dnd_board.rules.classes.fighter.base import FighterSubclassType
    from dnd_board.rules.classes.rogue.base import RogueSubclassType

    # Explicit grants count. A feature can mention Spellcasting in its
    # prerequisites or description without granting it.
    feature = FeatCharacterFeatureType.SPELLCASTING
    key = enum_key(feature)
    names = {key, enum_label(feature).casefold()}
    for field in (FeatSheetField.FEATURES, FeatSheetField.ABILITIES):
        for entry in sheet_value(sheet, field, []) or []:
            if (feature_text(entry, FeatFeatureField.ID) == key
                    or feature_text(entry, FeatFeatureField.NAME).casefold() in names):
                return True

    # Pact Magic or a spell granted by a feat alone does not grant Spellcasting.
    classes = sheet_value(sheet, FeatSheetField.CLASSES, []) or []
    return any(
        (entry.level >= 1 and entry.name in {
            ClassType.ARTIFICER, ClassType.BARD, ClassType.CLERIC, ClassType.DRUID,
            ClassType.PALADIN, ClassType.RANGER, ClassType.SORCERER, ClassType.WIZARD,
        }) or (entry.level >= 3 and (entry.name, entry.subclass) in {
            (ClassType.FIGHTER, FighterSubclassType.ELDRITCH_KNIGHT),
            (ClassType.ROGUE, RogueSubclassType.ARCANE_TRICKSTER),
        })
        for entry in classes
    )


def has_character_feature(sheet, feature: FeatCharacterFeatureType) -> bool:
    label = enum_label(feature).lower()
    feature_lists = [sheet_value(sheet, FeatSheetField.FEATURES, []) or [], sheet_value(sheet, FeatSheetField.ABILITIES, []) or []]
    return any(label in feature_text(item, FeatFeatureField.NAME).lower() or label in feature_text(item, FeatFeatureField.DESCRIPTION).lower() for items in feature_lists for item in items)


def has_general_feat(sheet, feat_type: GeneralFeatType) -> bool:
    key = enum_key(feat_type)
    return any(feature_text(feat, FeatFeatureField.ID) == key for feat in sheet_value(sheet, FeatSheetField.FEATURES, []) or []) or any(feature_text(feat, FeatFeatureField.ID) == key for feat in sheet_value(sheet, FeatSheetField.FEATS, []) or [])


def selected_general_feat_keys(feats) -> list[str]:
    keys: list[str] = []
    for feat in feats or []:
        feat_type = parse_general_feat(feature_text(feat, FeatFeatureField.ID))
        if feat_type is not None:
            key = enum_key(feat_type)
            if key not in keys:
                keys.append(key)
    return keys


def selected_general_feat_types(feats) -> set[GeneralFeatType]:
    selected: set[GeneralFeatType] = set()
    for feat in feats or []:
        feat_type = parse_general_feat(feature_text(feat, FeatFeatureField.ID))
        if feat_type is not None:
            selected.add(feat_type)
    return selected


def ability_score(sheet, ability: AbilityType) -> int:
    ability_scores = sheet_value(sheet, FeatSheetField.ABILITY_SCORES, None)
    if ability_scores is None:
        return 0
    return getattr(ability_scores, enum_key(ability), 0)


def sheet_background(sheet) -> str:
    return sheet_value(sheet, FeatSheetField.BACKGROUND, "")


def sheet_proficiencies(sheet) -> list[str]:
    return sheet_value(sheet, FeatSheetField.PROFICIENCIES, []) or []


def sheet_value(sheet, field: FeatSheetField, default):
    return getattr(sheet, field.value, default)


def feature_text(feature, field: FeatFeatureField) -> str:
    return getattr(feature, field.value, "")


def normalize_feat_key(value: str) -> str:
    return value.strip().replace("-", "").replace("_", "").replace(" ", "").lower()


# Preserve the first match in enum order, including legacy names and labels.
_GENERAL_FEAT_KEYS: dict[str, GeneralFeatType] = {}
for _feat in GeneralFeatType:
    for _alias in (_feat.name, enum_key(_feat), enum_label(_feat)):
        _GENERAL_FEAT_KEYS.setdefault(normalize_feat_key(_alias), _feat)


def parse_general_feat(value: str) -> GeneralFeatType | None:
    return _GENERAL_FEAT_KEYS.get(normalize_feat_key(value))


def feat_resources(classes: list[CharacterClassLevel], feats=None, proficiency_bonus: int = 2) -> list[ResourceTracker]:
    total_level = sum(character_class.level for character_class in classes)
    return [
        ResourceTracker(
            id=enum_key(resource.resource),
            name=enum_label(feat_type),
            currentUses=maximum,
            maxUses=maximum,
            activation=resource.activation,
            description=resource.description,
            resource=resource.resource,
        )
        for feat_type in selected_general_feat_types(feats)
        for resource in GENERAL_FEATS[feat_type].resources
        for maximum in [feat_resource_maximum(resource, total_level, proficiency_bonus)]
    ]


def feat_resource_maximum(
    resource: FeatResourceDefinition,
    total_level: int,
    proficiency_bonus: int,
) -> int:
    if isinstance(resource.maximumUses, FixedAmount):
        return resource.maximumUses.value
    if resource.maximumUses.calculation == AmountCalculation.SOURCE_PROFICIENCY_BONUS:
        return proficiency_bonus * resource.maximumUses.multiplier
    if resource.maximumUses.calculation == AmountCalculation.SOURCE_CHARACTER_LEVEL:
        return total_level * resource.maximumUses.multiplier
    raise ValueError(f"Unsupported feat resource capacity: {resource.maximumUses.calculation.name}")


def feat_abilities(
    classes: list[CharacterClassLevel],
    feats=None,
) -> list[SheetAbility]:
    abilities: list[SheetAbility] = []
    selected_feats = selected_general_feat_types(feats)
    available_hit_dice = {CLASS_HIT_DICE[character_class.name] for character_class in classes}
    for feat_type in selected_feats:
        definition = GENERAL_FEATS[feat_type]
        for action in definition.mechanics.hitDieActions:
            abilities.append(SheetAbility(
                id=enum_key(action.actionId),
                name=enum_label(feat_type),
                source=enum_label(definition.category),
                activation=action.activation,
                description=action.description,
                rollActions=[
                    RollAction(
                        id=resource_id,
                        name=resource_id,
                        diceCount=1,
                        diceType=DiceType(die_size),
                        modifier=action.modifier,
                        resolution=action.resolution,
                        activation=action.activation,
                        activationTiming=action.activationTiming,
                        resourceCosts=(ResourceCost(resource_id),),
                    )
                    for die_size, resource_id in HIT_DIE_RESOURCES.items()
                    if die_size in available_hit_dice
                ],
            ))
    for feat in selected_feats:
        for resource in GENERAL_FEATS[feat].resources:
            if resource.abilityId is not None:
                abilities.append(SheetAbility(
                    id=resource.abilityId.value,
                    name=resource.resource.value,
                    source=enum_label(general_feat_category(feat)),
                    activation=resource.activation,
                    description=resource.description,
                    resourceId=resource.resource,
                ))
    feat_ability_specs = [
        (GeneralFeatType.HEALER, FeatAbilityId.HEALER, TimeEconomy.ACTION, None, "Use a Healer's Kit to restore hit points or stabilize a creature."),
        (GeneralFeatType.LUCKY, FeatAbilityId.LUCKY_ADVANTAGE, TimeEconomy.SPECIAL, ResourceId.LUCK_POINTS, "Spend 1 Luck Point to gain Advantage on a D20 Test."),
        (GeneralFeatType.LUCKY, FeatAbilityId.LUCKY_DISADVANTAGE, TimeEconomy.REACTION, ResourceId.LUCK_POINTS, "Spend 1 Luck Point to impose Disadvantage on an attack roll against you."),
        (GeneralFeatType.TELEKINETIC, FeatAbilityId.TELEKINETIC_SHOVE, TimeEconomy.BONUS_ACTION, None, "Telekinetically shove one creature you can see within 30 feet."),
    ]
    for feat_type, ability_id, activation, resource_id, description in feat_ability_specs:
        if feat_type not in selected_feats:
            continue
        abilities.append(SheetAbility(
            id=ability_id.value,
            name=enum_label(feat_type),
            source=enum_label(general_feat_category(feat_type)),
            activation=activation,
            description=description,
            resourceId=resource_id,
        ))
    for feat_type in selected_feats:
        definition = GENERAL_FEATS[feat_type]
        for action in definition.actionDeclarations:
            abilities.append(SheetAbility(
                id=action.actionId.value,
                name=action.label,
                source=enum_label(feat_type),
                activation=action.activation,
                description=action.description,
            ))
        for effect in definition.mechanics.activatedEffects:
            if not isinstance(effect, ActivatedEffect) or effect.actionId is None or effect.activation is None:
                continue
            abilities.append(SheetAbility(
                id=enum_key(effect.actionId),
                name=effect.label or enum_label(feat_type),
                source=enum_label(feat_type),
                activation=effect.activation,
                description=effect.description or definition.description,
                resourceId=effect.resourceId,
                mechanics=FeatureMechanics(activatedEffects=[effect]),
            ))
    for style in selected_fighting_styles(classes):
        definition = FIGHTING_STYLE_FEATS.get(style)
        if definition is None:
            continue
        if style == FightingStyleType.UNARMED_FIGHTING:
            abilities.append(SheetAbility(
                id=enum_key(style),
                name=enum_label(style),
                source=enum_label(FeatCategory.FIGHTING_STYLE),
                activation=TimeEconomy.SPECIAL,
                description="Roll 1d4 damage for the grapple rider when appropriate.",
                rollActions=[RollAction(
                    id=style,
                    name=style,
                    diceCount=1,
                    diceType=DiceType.D4,
                    resolution=RollResolutionMode.APPLY_DAMAGE,
                    damageType=DamageType.BLUDGEONING,
                    mechanics=definition.mechanics,
                )],
                mechanics=definition.mechanics,
            ))
        elif style == FightingStyleType.TUNNEL_FIGHTER:
            abilities.append(SheetAbility(
                id=enum_key(style),
                name=enum_label(style),
                source=enum_label(FeatCategory.FIGHTING_STYLE),
                activation=TimeEconomy.BONUS_ACTION,
                description="Enter a defensive stance until your next turn: opportunity attacks do not use your Reaction, and you can use your Reaction to attack a creature that moves more than 5 feet within your reach.",
            ))
    return abilities


def feat_hit_point_bonus(feats, total_level: int) -> int:
    return sum(
        resolved_character_modifier_amount(modifier, total_level)
        for definition, modifier in selected_general_feat_modifiers(
            feats,
            CalculationType.MAXIMUM_HIT_POINTS,
        )
    )


def feat_hit_point_bonus_per_level(feats) -> int:
    return sum(
        modifier.amount.multiplier
        for _definition, modifier in selected_general_feat_modifiers(
            feats,
            CalculationType.MAXIMUM_HIT_POINTS,
        )
        if isinstance(modifier.amount, CalculatedAmount)
        and modifier.amount.calculation == AmountCalculation.SOURCE_CHARACTER_LEVEL
    )


def feat_static_hit_point_bonus(feats) -> int:
    return sum(
        modifier.amount.value
        for _definition, modifier in selected_general_feat_modifiers(
            feats,
            CalculationType.MAXIMUM_HIT_POINTS,
        )
        if isinstance(modifier.amount, FixedAmount)
    )


def feat_speed_bonus(feats) -> int:
    selected_feats = selected_general_feat_types(feats)
    bonus = sum(
        resolved_character_modifier_amount(modifier, 0)
        for _definition, modifier in selected_general_feat_modifiers(
            feats,
            CalculationType.SPEED,
        )
    )
    if GeneralFeatType.MOBILE in selected_feats:
        bonus += 10
    return bonus


def selected_general_feat_modifiers(
    feats,
    calculation: CalculationType,
) -> list[tuple[GeneralFeatDefinition, Modifier]]:
    return [
        (definition, modifier)
        for feat_type in selected_general_feat_types(feats)
        if (definition := GENERAL_FEATS.get(feat_type)) is not None
        for modifier in definition.mechanics.passiveModifiers
        if modifier.calculation == calculation
    ]


def resolved_character_modifier_amount(modifier: Modifier, total_level: int) -> int:
    if isinstance(modifier.amount, FixedAmount):
        return modifier.amount.value
    if (
        isinstance(modifier.amount, CalculatedAmount)
        and modifier.amount.calculation == AmountCalculation.SOURCE_CHARACTER_LEVEL
    ):
        return total_level * modifier.amount.multiplier
    return 0


def feat_initiative_bonus(feats, proficiency_bonus: int) -> int:
    return sum(
        proficiency_bonus * modifier.amount.multiplier
        for _definition, modifier in selected_general_feat_modifiers(
            feats,
            CalculationType.INITIATIVE,
        )
        if modifier.operation == ModifierOperation.ADD
        and isinstance(modifier.amount, CalculatedAmount)
        and modifier.amount.calculation == AmountCalculation.SOURCE_PROFICIENCY_BONUS
    )


def armor_class_bonus(classes: list[CharacterClassLevel], equipment: list[EquipmentItem]) -> int:
    return sum(
        modifier_fixed_amount(modifier)
        for _definition, modifier in fighting_style_modifiers(classes, CalculationType.ARMOR_CLASS)
        if modifier.operation == ModifierOperation.ADD
        and fighting_style_modifier_applies(modifier, equipment, None)
    )


def attack_roll_modifiers(classes: list[CharacterClassLevel], action: AttackAction) -> list[RollModifierBreakdown]:
    return [
        RollModifierBreakdown(
            source=enum_label(definition.featType),
            value=modifier_fixed_amount(modifier),
            description=modifier.description,
        )
        for definition, modifier in fighting_style_modifiers(classes, CalculationType.ATTACK_ROLL)
        if modifier.operation == ModifierOperation.ADD
        and fighting_style_modifier_applies(modifier, [], action)
    ]


def damage_roll_modifiers(classes: list[CharacterClassLevel], feats, equipment: list[EquipmentItem], action: AttackAction, ability_modifier_value: int) -> list[RollModifierBreakdown]:
    parts = []
    for definition, modifier in [
        *fighting_style_modifiers(classes, CalculationType.DAMAGE_ROLL),
        *selected_general_feat_modifiers(feats, CalculationType.DAMAGE_ROLL),
    ]:
        if modifier.operation != ModifierOperation.ADD or not fighting_style_modifier_applies(modifier, equipment, action):
            continue
        parts.append(RollModifierBreakdown(
            source=enum_label(definition.featType),
            value=modifier_amount(modifier, ability_modifier_value),
            description=modifier.description,
        ))
        # Once restored, the attack ability is no longer missing for subsequent riders.
        if any(isinstance(p, SourceDamageAbilityModifierPredicate) for p in modifier.predicates):
            action = replace(action, damageAbilityModifier=AttackDamageAbilityModifierMode.INCLUDED)
    return parts


def great_weapon_fighting_applies(classes: list[CharacterClassLevel], action: AttackAction) -> bool:
    return any(
        modifier.operation == ModifierOperation.MINIMUM
        and modifier_fixed_amount(modifier) == 3
        and fighting_style_modifier_applies(modifier, [], action)
        for _definition, modifier in fighting_style_modifiers(classes, CalculationType.DAMAGE_ROLL)
    )


def selected_fighting_style_definitions(classes: list[CharacterClassLevel]) -> list[FeatDefinition]:
    return [definition for style in selected_fighting_styles(classes) if (definition := FIGHTING_STYLE_FEATS.get(style)) is not None]


def fighting_style_modifiers(
    classes: list[CharacterClassLevel],
    calculation: CalculationType,
) -> list[tuple[FeatDefinition, Modifier]]:
    return [
        (definition, modifier)
        for definition in selected_fighting_style_definitions(classes)
        for modifier in definition.mechanics.passiveModifiers
        if modifier.calculation == calculation
    ]


def modifier_fixed_amount(modifier: Modifier) -> int:
    return modifier.amount.value if isinstance(modifier.amount, FixedAmount) else 0


def modifier_amount(modifier: Modifier, ability_modifier_value: int) -> int:
    if isinstance(modifier.amount, CalculatedAmount):
        if modifier.amount.calculation == AmountCalculation.SOURCE_ABILITY_MODIFIER:
            return ability_modifier_value
        if modifier.amount.calculation == AmountCalculation.SOURCE_POSITIVE_ABILITY_MODIFIER:
            return max(0, ability_modifier_value)
    return modifier_fixed_amount(modifier)


def fighting_style_modifier_applies(
    modifier: Modifier,
    equipment: list[EquipmentItem],
    action: AttackAction | None,
) -> bool:
    for predicate in modifier.predicates:
        if isinstance(predicate, SourceAttackRangePredicate):
            if action is None or action.attackRange != predicate.attackRange:
                return False
        elif isinstance(predicate, SourceWeaponCategoryPredicate):
            if action is None or action.weaponCategory != predicate.weaponCategory:
                return False
        elif isinstance(predicate, SourceAttackKindPredicate):
            if action is None or action.attackKind != predicate.attackKind:
                return False
        elif isinstance(predicate, SourceDamageAbilityModifierPredicate):
            if action is None or action.damageAbilityModifier not in predicate.modes:
                return False
        elif isinstance(predicate, WeaponHasPropertyPredicate):
            if action is None or predicate.property not in weapon_properties(action):
                return False
        elif isinstance(predicate, WeaponHasAnyPropertyPredicate):
            if action is None or not set(predicate.properties).intersection(weapon_properties(action)):
                return False
        elif isinstance(predicate, OwnerWearsArmorPredicate):
            if is_wearing_armor(equipment) != predicate.expected:
                return False
        elif isinstance(predicate, OwnerWearsHeavyArmorPredicate):
            if is_wearing_heavy_armor(equipment) != predicate.expected:
                return False
        elif isinstance(predicate, OwnerWieldsShieldPredicate):
            if is_wielding_shield(equipment) != predicate.expected:
                return False
        elif isinstance(predicate, OwnerWieldsExactlyOneOneHandedWeaponPredicate):
            if action is not None and action.attackType == AttackActionType.UNARMED_STRIKE:
                return False
            if not is_wielding_exactly_one_one_handed_weapon(equipment):
                return False
        else:
            return False
    return True


def feat_attacks(classes: list[CharacterClassLevel], equipment: list[EquipmentItem], attacks: list[AttackAction], feats=None) -> list[AttackAction]:
    styles = selected_fighting_styles(classes)
    next_attacks = list(attacks)
    attack_types = {attack.attackType for attack in next_attacks}
    if FightingStyleType.UNARMED_FIGHTING in styles and AttackActionType.UNARMED_STRIKE not in attack_types:
        next_attacks.append(
            AttackAction(
                id=enum_key(AttackActionType.UNARMED_STRIKE),
                name=enum_label(AttackActionType.UNARMED_STRIKE),
                ability=AbilityType.STRENGTH,
                damageDiceCount=1,
                damageDiceType=DiceType.D8 if has_empty_hands_for_unarmed_fighting(equipment) else DiceType.D6,
                damageType=DamageType.BLUDGEONING,
                attackRange=AttackRangeType.MELEE,
                weaponCategory=WeaponCategory.MELEE,
                attackType=AttackActionType.UNARMED_STRIKE,
                properties=[],
            )
        )
    if FightingStyleType.THROWN_WEAPON_FIGHTING in styles and AttackActionType.THROWN_WEAPON not in attack_types:
        next_attacks.append(
            AttackAction(
                id=enum_key(AttackActionType.THROWN_WEAPON),
                name=enum_label(AttackActionType.THROWN_WEAPON),
                ability=AbilityType.STRENGTH,
                damageDiceCount=1,
                damageDiceType=DiceType.D6,
                damageType=DamageType.SLASHING,
                attackRange=AttackRangeType.RANGED,
                weaponCategory=WeaponCategory.MELEE,
                attackType=AttackActionType.THROWN_WEAPON,
                properties=[WeaponProperty.THROWN],
            )
        )
    for feat_type in selected_general_feat_types(feats):
        for grant in GENERAL_FEATS[feat_type].attackGrants:
            if any(attack.attackType == grant.attackType for attack in next_attacks):
                continue
            next_attacks.append(replace(grant))
    return next_attacks


def is_wearing_armor(equipment: list[EquipmentItem]) -> bool:
    return any(item.itemType == EquipmentType.ARMOR and item.slot == EquipmentSlot.ARMOR for item in equipment)


def is_wearing_heavy_armor(equipment: list[EquipmentItem]) -> bool:
    return any(item.itemType == EquipmentType.ARMOR and item.slot == EquipmentSlot.ARMOR and item.armorCategory == ArmorCategory.HEAVY for item in equipment)


def is_wielding_shield(equipment: list[EquipmentItem]) -> bool:
    return any(item.itemType == EquipmentType.SHIELD and item.slot in {EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND} for item in equipment)


def wielded_weapons(equipment: list[EquipmentItem]) -> list[EquipmentItem]:
    return [item for item in equipment if item.itemType == EquipmentType.WEAPON and item.slot in {EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND, EquipmentSlot.TWO_HANDS}]


def is_wielding_exactly_one_one_handed_weapon(equipment: list[EquipmentItem]) -> bool:
    weapons = wielded_weapons(equipment)
    return len(weapons) == 1 and weapons[0].slot in {EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND}


def has_empty_hands_for_unarmed_fighting(equipment: list[EquipmentItem]) -> bool:
    return not wielded_weapons(equipment) and not is_wielding_shield(equipment)


def weapon_properties(action: AttackAction) -> set[WeaponProperty]:
    return set(action.properties or [])


def is_ranged_weapon_attack(action: AttackAction) -> bool:
    return action.weaponCategory == WeaponCategory.RANGED and action.attackRange == AttackRangeType.RANGED


def is_ranged_attack(action: AttackAction) -> bool:
    return action.attackRange == AttackRangeType.RANGED


def is_thrown_weapon_attack(action: AttackAction) -> bool:
    return action.attackRange == AttackRangeType.RANGED and WeaponProperty.THROWN in weapon_properties(action)


def is_melee_weapon_attack(action: AttackAction) -> bool:
    return action.attackRange == AttackRangeType.MELEE and action.damageType in {DamageType.BLUDGEONING, DamageType.PIERCING, DamageType.SLASHING}


def is_one_handed_melee_weapon_attack(action: AttackAction) -> bool:
    return is_melee_weapon_attack(action) and WeaponProperty.TWO_HANDED not in weapon_properties(action)


def is_two_handed_or_versatile_melee_weapon_attack(action: AttackAction) -> bool:
    return is_melee_weapon_attack(action) and bool(weapon_properties(action) & {WeaponProperty.TWO_HANDED, WeaponProperty.VERSATILE})
