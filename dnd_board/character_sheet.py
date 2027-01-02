from __future__ import annotations

import random
from collections.abc import Mapping
from dataclasses import dataclass, field, fields, is_dataclass, replace
from enum import Enum, auto
from functools import cache, lru_cache
from time import time_ns
from types import MappingProxyType, SimpleNamespace, UnionType
from typing import TYPE_CHECKING, Any, Iterable, Union, get_args, get_origin, get_type_hints

from dnd_board.rules.shared.check_senses import CheckSenses
from dnd_board.rules.dying import DeathSaves, DyingResult, Knockout
from dnd_board.rules.proficiency import ProficiencyAdjustment, adjusted_proficiency
from dnd_board.rules.shared.tool_types import SELECTABLE_TOOL_TYPES, ToolType
from dnd_board.rules.shared.resources import RESOURCE_DEFINITIONS, ProactiveRerollPolicy, ResourceCost, ResourceId, ResourceKey, ResourceKind, ResourceRecovery, ResourceState, ResourceUpdate

if TYPE_CHECKING:
    from dnd_board.rules.shared.effects import AbilityScoreAdjustment, ActiveOngoingEffect, ActiveScheduledEffect, AppliedEffectResult, CalculationType, DiceAmount, EffectNode, EffectNodeId, EffectResolutionInputs, FeatureMechanics, Interaction, Modifier, ModifierOperation, SpellDamageTrait, WeaponAttackOption
    from dnd_board.rules.shared.character_effects import ResolvedCharacterEffect
    from dnd_board.rules.equipment import EquipmentId
    from dnd_board.rules.progression import ProgressionGrantRecord


class Cover(str, Enum):
    CLEAR = "clear"
    HALF = "half"
    THREE_QUARTERS = "threeQuarters"
    TOTAL = "total"


class TokenKind(Enum):
    CHARACTER = auto()
    ASSET = auto()


class RollResolutionMode(Enum):
    NONE = auto()
    ATTACK_VS_ARMOR_CLASS = auto()
    APPLY_DAMAGE = auto()
    HEAL_SELF = auto()
    APPLY_TEMPORARY_HIT_POINTS = auto()
    APPLY_TO_SELF = auto()


class RollLogEntryType(Enum):
    ROLL_CREATED = auto()
    ROLL_RESOLVED = auto()
    ROLL_BLOCKED = auto()


class ResolutionInterceptorType(Enum):
    HIT_DEFENSE = auto()
    HIT_SPELL = auto()
    EFFECT_CHOICE = auto()
    CANCEL_ACTION = auto()
    REROLL_SAVING_THROW = auto()
    REPLACE_ROLL_OUTCOME = auto()
    MODIFY_PENDING_DAMAGE = auto()
    REROLL_PENDING_DAMAGE = auto()
    MODIFY_ROLL = auto()
    PREVENT_CONDITION = auto()
    MODIFY_ACTION = auto()
    APPLY_EFFECT = auto()
    SCHEDULE_EFFECT = auto()


class ResolutionInterceptorTrigger(Enum):
    TARGETED = auto()
    AFTER_HIT = auto()
    BEFORE_EFFECT_CHOICE = auto()
    BEFORE_SPELL_RESOLVES = auto()
    BEFORE_ATTACK_RESOLVES = auto()
    BEFORE_FAILED_SAVE_FINALIZES = auto()
    BEFORE_DAMAGE_APPLIED = auto()
    BEFORE_CONDITION_APPLIED = auto()
    BEFORE_TURN_BOUNDARY = auto()
    BEFORE_D20_TEST_FINALIZES = auto()


class ResolutionPromptContinuation(Enum):
    RESOLVE_AGAINST_TARGET = auto()
    STORE_ROLL = auto()


class RollModifierType(Enum):
    NONE = auto()
    CLASS_LEVEL = auto()
    PROFICIENCY_BONUS = auto()
    ABILITY_MODIFIER = auto()


class SheetSectionType(Enum):
    ATTACKS = auto()
    RESOURCES = auto()
    FEATURES = auto()
    ABILITIES = auto()
    ABILITY_SCORES = auto()
    SPELLS = auto()
    DICE_ROLLER = auto()


class ProgressionChoiceType(Enum):
    HIT_POINTS = auto()
    ABILITY_SCORE_IMPROVEMENT = auto()
    FEAT_ABILITY_SCORE_INCREASE = auto()
    FEAT = auto()
    SKILL_PROFICIENCIES = auto()
    EXPERTISE = auto()
    SUBCLASS = auto()
    FIGHTING_STYLE = auto()
    BATTLE_MASTER_MANEUVERS = auto()
    ARCANE_SHOTS = auto()
    RUNES = auto()
    SPELLS = auto()


class AbilityRollType(Enum):
    CHECK = auto()
    SAVE = auto()
    DEATH_SAVE = auto()


class D20TestType(Enum):
    ATTACK_ROLL = auto()
    ABILITY_CHECK = auto()
    SAVING_THROW = auto()
    INITIATIVE = auto()


class CircumstanceMode(Enum):
    ADVANTAGE = auto()
    DISADVANTAGE = auto()


@dataclass(frozen=True)
class D20Circumstance:
    test: D20TestType
    mode: CircumstanceMode


class D20DisadvantageSource(Enum):
    STRONG_WIND = "Strong Wind"
    SANDSTORM = "Desert sandstorm"
    PRECIPITATION = "Heavy precipitation"
    LIGHTLY_OBSCURED = "Lightly Obscured"
    HEAT_ARMOR = "Armor in extreme heat"
    HOSTILE = "Hostile"
    TRAVEL_PACE = "Travel pace"
    SURPRISE = "Surprise"
    UNTRAINED_ARMOR = "Untrained armor"
    HEAVY_WEAPON = "Heavy weapon"
    UNDERWATER = "Underwater"
    LONG_RANGE = "Long range"


class UIStringFormatter:
    @staticmethod
    def clean_name(identifier: str) -> str:
        return " ".join(word.capitalize() for word in identifier.replace("_", " ").split())

    @staticmethod
    def lower_camel(identifier: str) -> str:
        words = identifier.lower().split("_")
        return words[0] + "".join(word.capitalize() for word in words[1:])


def api_field(method: Any) -> property:
    method.__api_field__ = True
    return property(method)


# Distinct StrEnum and IntEnum classes can have equal values but different names.
@lru_cache(maxsize=None, typed=True)
def enum_key(member: Enum) -> str:
    return UIStringFormatter.lower_camel(member.name)


@lru_cache(maxsize=None, typed=True)
def enum_label(member: Enum) -> str:
    if isinstance(member.value, str):
        return member.value
    return UIStringFormatter.clean_name(member.name)


def text_list_label(values: list[str]) -> str:
    if len(values) <= 1:
        return values[0] if values else ""
    return f"{', '.join(values[:-1])}, and {values[-1]}"


class TypedJsonPrimitiveType(Enum):
    NONE = "None"
    STRING = "str"
    INTEGER = "int"
    FLOAT = "float"
    BOOLEAN = "bool"
    LIST = "list"
    TUPLE = "tuple"
    DICTIONARY = "dict"


class AbilityType(Enum):
    STRENGTH = auto()
    DEXTERITY = auto()
    CONSTITUTION = auto()
    INTELLIGENCE = auto()
    WISDOM = auto()
    CHARISMA = auto()


class SkillType(Enum):
    ATHLETICS = auto()
    ACROBATICS = auto()
    SLEIGHT_OF_HAND = auto()
    STEALTH = auto()
    ARCANA = auto()
    HISTORY = auto()
    INVESTIGATION = auto()
    NATURE = auto()
    RELIGION = auto()
    ANIMAL_HANDLING = auto()
    INSIGHT = auto()
    MEDICINE = auto()
    PERCEPTION = auto()
    SURVIVAL = auto()
    DECEPTION = auto()
    INTIMIDATION = auto()
    PERFORMANCE = auto()
    PERSUASION = auto()


class DamageType(Enum):
    ACID = auto()
    BLUDGEONING = auto()
    COLD = auto()
    FIRE = auto()
    FORCE = auto()
    LIGHTNING = auto()
    NECROTIC = auto()
    PIERCING = auto()
    POISON = auto()
    PSYCHIC = auto()
    RADIANT = auto()
    SLASHING = auto()
    THUNDER = auto()


class CreatureType(Enum):
    ABERRATION = auto()
    BEAST = auto()
    CELESTIAL = auto()
    CONSTRUCT = auto()
    DRAGON = auto()
    ELEMENTAL = auto()
    FEY = auto()
    FIEND = auto()
    GIANT = auto()
    HUMANOID = auto()
    MONSTROSITY = auto()
    OOZE = auto()
    PLANT = auto()
    UNDEAD = auto()


class SpellSchool(Enum):
    ABJURATION = auto()
    CONJURATION = auto()
    DIVINATION = auto()
    ENCHANTMENT = auto()
    EVOCATION = auto()
    ILLUSION = auto()
    NECROMANCY = auto()
    TRANSMUTATION = auto()


class SpellComponent(Enum):
    VERBAL = auto()
    SOMATIC = auto()
    MATERIAL = auto()


class SpellId(Enum):
    ABSORB_ELEMENTS = "Absorb Elements"
    ACID_SPLASH = "Acid Splash"
    AID = "Aid"
    ALARM = "Alarm"
    ALTER_SELF = "Alter Self"
    ALUSTRIEL_S_MOONCLOAK = "Alustriel's Mooncloak"
    ANIMAL_FRIENDSHIP = "Animal Friendship"
    ANIMAL_MESSENGER = "Animal Messenger"
    ANIMAL_SHAPES = "Animal Shapes"
    ANIMATE_DEAD = "Animate Dead"
    ANIMATE_OBJECTS = "Animate Objects"
    ANTILIFE_SHELL = "Antilife Shell"
    ANTIMAGIC_FIELD = "Antimagic Field"
    ANTIPATHY_SYMPATHY = "Antipathy/Sympathy"
    ARCANE_EYE = "Arcane Eye"
    ARCANE_GATE = "Arcane Gate"
    ARCANE_LOCK = "Arcane Lock"
    ARCANE_VIGOR = "Arcane Vigor"
    ARMOR_OF_AGATHYS = "Armor of Agathys"
    ARMS_OF_HADAR = "Arms of Hadar"
    ASTRAL_FLOOD = "Astral Flood"
    ASTRAL_PROJECTION = "Astral Projection"
    AUGURY = "Augury"
    AURA_OF_LIFE = "Aura of Life"
    AURA_OF_PURITY = "Aura of Purity"
    AURA_OF_VITALITY = "Aura of Vitality"
    AWAKEN = "Awaken"
    BACKLASH = "Backlash"
    BANE = "Bane"
    BANISHING_SMITE = "Banishing Smite"
    BANISHMENT = "Banishment"
    BARKSKIN = "Barkskin"
    BEACON_OF_HOPE = "Beacon Of Hope"
    BEAST_SENSE = "Beast Sense"
    BEFUDDLEMENT = "Befuddlement"
    BESTOW_CURSE = "Bestow Curse"
    BIGBY_S_HAND = "Bigby's Hand"
    BLADE_BARRIER = "Blade Barrier"
    BLADE_OF_DISASTER = "Blade Of Disaster"
    BLADE_WARD = "Blade Ward"
    BLESS = "Bless"
    BLIGHT = "Blight"
    BLINDING_SMITE = "Blinding Smite"
    BLINDNESS_DEAFNESS = "Blindness/Deafness"
    BLINK = "Blink"
    BLUR = "Blur"
    BOOMING_BLADE = "Booming Blade"
    BURNING_HANDS = "Burning Hands"
    BUZZING_BEE = "Buzzing Bee"
    CACOPHONIC_SHIELD = "Cacophonic Shield"
    CALL_LIGHTNING = "Call Lightning"
    CALM_EMOTIONS = "Calm Emotions"
    CHAIN_LIGHTNING = "Chain Lightning"
    CHARM_MONSTER = "Charm Monster"
    CHARM_PERSON = "Charm Person"
    CHILL_TOUCH = "Chill Touch"
    CHROMATIC_ORB = "Chromatic Orb"
    CIRCLE_OF_DEATH = "Circle Of Death"
    CIRCLE_OF_POWER = "Circle Of Power"
    CLAIRVOYANCE = "Clairvoyance"
    CLONE = "Clone"
    CLOUDKILL = "Cloudkill"
    CLOUD_OF_DAGGERS = "Cloud Of Daggers"
    COLOR_SPRAY = "Color Spray"
    COMMAND = "Command"
    COMMUNE = "Commune"
    COMMUNE_WITH_NATURE = "Commune With Nature"
    COMPELLED_DUEL = "Compelled Duel"
    COMPREHEND_LANGUAGES = "Comprehend Languages"
    COMPULSION = "Compulsion"
    CONE_OF_COLD = "Cone Of Cold"
    CONFUSION = "Confusion"
    CONJURE_ANIMALS = "Conjure Animals"
    CONJURE_BARRAGE = "Conjure Barrage"
    CONJURE_CELESTIAL = "Conjure Celestial"
    CONJURE_CONSTRUCTS = "Conjure Constructs"
    CONJURE_ELEMENTAL = "Conjure Elemental"
    CONJURE_FEY = "Conjure Fey"
    CONJURE_MINOR_ELEMENTALS = "Conjure Minor Elementals"
    CONJURE_VOLLEY = "Conjure Volley"
    CONJURE_WOODLAND_BEINGS = "Conjure Woodland Beings"
    CONTACT_OTHER_PLANE = "Contact Other Plane"
    CONTAGION = "Contagion"
    CONTINGENCY = "Contingency"
    CONTINUAL_FLAME = "Continual Flame"
    CONTROL_WATER = "Control Water"
    CONTROL_WEATHER = "Control Weather"
    CORDON_OF_ARROWS = "Cordon Of Arrows"
    COUNTERSPELL = "Counterspell"
    CREATE_FOOD_AND_WATER = "Create Food And Water"
    CREATE_OR_DESTROY_WATER = "Create or Destroy Water"
    CREATE_UNDEAD = "Create Undead"
    CREATION = "Creation"
    CROWN_OF_MADNESS = "Crown Of Madness"
    CRUSADER_S_MANTLE = "Crusader's Mantle"
    CURE_WOUNDS = "Cure Wounds"
    DANCING_LIGHTS = "Dancing Lights"
    DARKNESS = "Darkness"
    DARKVISION = "Darkvision"
    DAYLIGHT = "Daylight"
    DEATH_ARMOR = "Death Armor"
    DEATH_WARD = "Death Ward"
    DELAYED_BLAST_FIREBALL = "Delayed Blast Fireball"
    DEMIPLANE = "Demiplane"
    DERYAN_S_HELPFUL_HOMUNCULI = "Deryan's Helpful Homunculi"
    DESTRUCTIVE_WAVE = "Destructive Wave"
    DETECT_EVIL_AND_GOOD = "Detect Evil and Good"
    DETECT_MAGIC = "Detect Magic"
    DETECT_POISON_AND_DISEASE = "Detect Poison and Disease"
    DETECT_THOUGHTS = "Detect Thoughts"
    DIMENSION_DOOR = "Dimension Door"
    DIRGE = "Dirge"
    DISGUISE_SELF = "Disguise Self"
    DISINTEGRATE = "Disintegrate"
    DISPEL_EVIL_AND_GOOD = "Dispel Evil and Good"
    DISPEL_MAGIC = "Dispel Magic"
    DISSONANT_WHISPERS = "Dissonant Whispers"
    DIVINATION = "Divination"
    DIVINE_FAVOR = "Divine Favor"
    DIVINE_SMITE = "Divine Smite"
    DIVINE_WORD = "Divine Word"
    DOMINATE_BEAST = "Dominate Beast"
    DOMINATE_MONSTER = "Dominate Monster"
    DOMINATE_PERSON = "Dominate Person"
    DOOMTIDE = "Doomtide"
    DRAGON_S_BREATH = "Dragon's Breath"
    DRAWMIJ_S_INSTANT_SUMMONS = "Drawmij's Instant Summons"
    DREAM = "Dream"
    DRUIDCRAFT = "Druidcraft"
    EARTHQUAKE = "Earthquake"
    ELDRITCH_BLAST = "Eldritch Blast"
    ELEMENTALISM = "Elementalism"
    ELEMENTAL_WEAPON = "Elemental Weapon"
    ELMINSTER_S_EFFULGENT_SPHERES = "Elminster's Effulgent Spheres"
    ELMINSTER_S_ELUSION = "Elminster's Elusion"
    ENHANCE_ABILITY = "Enhance Ability"
    ENLARGE_REDUCE = "Enlarge/Reduce"
    ENSNARING_STRIKE = "Ensnaring Strike"
    ENTANGLE = "Entangle"
    ENTHRALL = "Enthrall"
    ETHEREALNESS = "Etherealness"
    EVARD_S_BLACK_TENTACLES = "Evard's Black Tentacles"
    EXPEDITIOUS_RETREAT = "Expeditious Retreat"
    EYEBITE = "Eyebite"
    FABRICATE = "Fabricate"
    FAERIE_FIRE = "Faerie Fire"
    FALSE_LIFE = "False Life"
    FEAR = "Fear"
    FEATHER_FALL = "Feather Fall"
    FEIGN_DEATH = "Feign Death"
    FIND_FAMILIAR = "Find Familiar"
    FIND_STEED = "Find Steed"
    FIND_THE_PATH = "Find the Path"
    FIND_TRAPS = "Find Traps"
    FINGER_OF_DEATH = "Finger of Death"
    FIREBALL = "Fireball"
    FIRE_BOLT = "Fire Bolt"
    FIRE_SHIELD = "Fire Shield"
    FIRE_STORM = "Fire Storm"
    FLAME_BLADE = "Flame Blade"
    FLAME_STRIKE = "Flame Strike"
    FLAMING_SPHERE = "Flaming Sphere"
    FLESH_TO_STONE = "Flesh to Stone"
    FLY = "Fly"
    FOG_CLOUD = "Fog Cloud"
    FORBIDDANCE = "Forbiddance"
    FORCECAGE = "Forcecage"
    FORESIGHT = "Foresight"
    FOUNT_OF_MOONLIGHT = "Fount of Moonlight"
    FREEDOM_OF_MOVEMENT = "Freedom of Movement"
    FRIENDS = "Friends"
    GASEOUS_FORM = "Gaseous Form"
    GATE = "Gate"
    GEAS = "Geas"
    GENTLE_REPOSE = "Gentle Repose"
    GIANT_INSECT = "Giant Insect"
    GLIBNESS = "Glibness"
    GLOBE_OF_INVULNERABILITY = "Globe of Invulnerability"
    GLYPH_OF_WARDING = "Glyph of Warding"
    GOODBERRY = "Goodberry"
    GRASPING_VINE = "Grasping Vine"
    GREASE = "Grease"
    GREATER_INVISIBILITY = "Greater Invisibility"
    GREATER_RESTORATION = "Greater Restoration"
    GREEN_FLAME_BLADE = "Green-Flame Blade"
    GUARDIAN_OF_FAITH = "Guardian of Faith"
    GUARDS_AND_WARDS = "Guards and Wards"
    GUIDANCE = "Guidance"
    GUIDING_BOLT = "Guiding Bolt"
    GUST_OF_WIND = "Gust of Wind"
    HAIL_OF_THORNS = "Hail of Thorns"
    HALLOW = "Hallow"
    HALLUCINATORY_TERRAIN = "Hallucinatory Terrain"
    HARM = "Harm"
    HASTE = "Haste"
    HEAL = "Heal"
    HEALING_WORD = "Healing Word"
    HEAT_METAL = "Heat Metal"
    HELLISH_REBUKE = "Hellish Rebuke"
    HEROES_FEAST = "Heroes' Feast"
    HEROISM = "Heroism"
    HEX = "Hex"
    HOLD_MONSTER = "Hold Monster"
    HOLD_PERSON = "Hold Person"
    HOLY_AURA = "Holy Aura"
    HOLY_STAR_OF_MYSTRA = "Holy Star of Mystra"
    HOMUNCULUS_SERVANT = "Homunculus Servant"
    HUNGER_OF_HADAR = "Hunger of Hadar"
    HUNTER_S_MARK = "Hunter's Mark"
    HYPNOTIC_PATTERN = "Hypnotic Pattern"
    ICE_KNIFE = "Ice Knife"
    ICE_STORM = "Ice Storm"
    IDENTIFY = "Identify"
    ILLUSORY_SCRIPT = "Illusory Script"
    IMPRISONMENT = "Imprisonment"
    INCENDIARY_CLOUD = "Incendiary Cloud"
    INFLICT_WOUNDS = "Inflict Wounds"
    INSECT_PLAGUE = "Insect Plague"
    INSIDIOUS_RHYTHM = "Insidious Rhythm"
    INVISIBILITY = "Invisibility"
    JALLARZI_S_STORM_OF_RADIANCE = "Jallarzi's Storm of Radiance"
    JUMP = "Jump"
    KNOCK = "Knock"
    LAERAL_S_SILVER_LANCE = "Laeral's Silver Lance"
    LEGEND_LORE = "Legend Lore"
    LEOMUND_S_LAMENTABLE_BELABORMENT = "Leomund's Lamentable Belaborment"
    LEOMUND_S_SECRET_CHEST = "Leomund's Secret Chest"
    LEOMUND_S_TINY_HUT = "Leomund's Tiny Hut"
    LESSER_RESTORATION = "Lesser Restoration"
    LEVITATE = "Levitate"
    LIGHT = "Light"
    LIGHTNING_ARROW = "Lightning Arrow"
    LIGHTNING_BOLT = "Lightning Bolt"
    LOCATE_ANIMALS_OR_PLANTS = "Locate Animals or Plants"
    LOCATE_CREATURE = "Locate Creature"
    LOCATE_OBJECT = "Locate Object"
    LONGSTRIDER = "Longstrider"
    MAGE_ARMOR = "Mage Armor"
    MAGE_HAND = "Mage Hand"
    MAGIC_CIRCLE = "Magic Circle"
    MAGIC_JAR = "Magic Jar"
    MAGIC_MISSILE = "Magic Missile"
    MAGIC_MOUTH = "Magic Mouth"
    MAGIC_WEAPON = "Magic Weapon"
    MAJOR_IMAGE = "Major Image"
    MASS_CURE_WOUNDS = "Mass Cure Wounds"
    MASS_HEAL = "Mass Heal"
    MASS_HEALING_WORD = "Mass Healing Word"
    MASS_SUGGESTION = "Mass Suggestion"
    MAZE = "Maze"
    MELD_INTO_STONE = "Meld into Stone"
    MELF_S_ACID_ARROW = "Melf's Acid Arrow"
    MENDING = "Mending"
    MESSAGE = "Message"
    METEOR_SWARM = "Meteor Swarm"
    MIND_BLANK = "Mind Blank"
    MIND_SLIVER = "Mind Sliver"
    MIND_SPIKE = "Mind Spike"
    MINOR_ILLUSION = "Minor Illusion"
    MIRAGE_ARCANE = "Mirage Arcane"
    MIRROR_IMAGE = "Mirror Image"
    MISLEAD = "Mislead"
    MISTY_STEP = "Misty Step"
    MODIFY_MEMORY = "Modify Memory"
    MOONBEAM = "Moonbeam"
    MORDENKAINEN_S_FAITHFUL_HOUND = "Mordenkainen's Faithful Hound"
    MORDENKAINEN_S_MAGNIFICENT_MANSION = "Mordenkainen's Magnificent Mansion"
    MORDENKAINEN_S_PRIVATE_SANCTUM = "Mordenkainen's Private Sanctum"
    MORDENKAINEN_S_SWORD = "Mordenkainen's Sword"
    MOVE_EARTH = "Move Earth"
    NONDETECTION = "Nondetection"
    NYSTUL_S_MAGIC_AURA = "Nystul's Magic Aura"
    OTILUKE_S_FREEZING_SPHERE = "Otiluke's Freezing Sphere"
    OTILUKE_S_RESILIENT_SPHERE = "Otiluke's Resilient Sphere"
    OTTO_S_IRRESISTIBLE_DANCE = "Otto's Irresistible Dance"
    PASSWALL = "Passwall"
    PASS_WITHOUT_TRACE = "Pass without Trace"
    PHANTASMAL_FORCE = "Phantasmal Force"
    PHANTASMAL_KILLER = "Phantasmal Killer"
    PHANTOM_STEED = "Phantom Steed"
    PLANAR_ALLY = "Planar Ally"
    PLANAR_BINDING = "Planar Binding"
    PLANE_SHIFT = "Plane Shift"
    PLANT_GROWTH = "Plant Growth"
    POISON_SPRAY = "Poison Spray"
    POLYMORPH = "Polymorph"
    POWER_WORD_FORTIFY = "Power Word Fortify"
    POWER_WORD_HEAL = "Power Word Heal"
    POWER_WORD_KILL = "Power Word Kill"
    POWER_WORD_STUN = "Power Word Stun"
    PRAYER_OF_HEALING = "Prayer of Healing"
    PRESTIDIGITATION = "Prestidigitation"
    PRISMATIC_SPRAY = "Prismatic Spray"
    PRISMATIC_WALL = "Prismatic Wall"
    PRODUCE_FLAME = "Produce Flame"
    PROGRAMMED_ILLUSION = "Programmed Illusion"
    PROJECT_IMAGE = "Project Image"
    PROTECTION_FROM_ENERGY = "Protection from Energy"
    PROTECTION_FROM_EVIL_AND_GOOD = "Protection from Evil and Good"
    PROTECTION_FROM_POISON = "Protection from Poison"
    PURIFY_FOOD_AND_DRINK = "Purify Food and Drink"
    RAISE_DEAD = "Raise Dead"
    RARY_S_TELEPATHIC_BOND = "Rary's Telepathic Bond"
    RAY_OF_ENFEEBLEMENT = "Ray of Enfeeblement"
    RAY_OF_FROST = "Ray of Frost"
    RAY_OF_SICKNESS = "Ray of Sickness"
    REGENERATE = "Regenerate"
    REINCARNATE = "Reincarnate"
    REMOVE_CURSE = "Remove Curse"
    RESISTANCE = "Resistance"
    RESURRECTION = "Resurrection"
    REVERSE_GRAVITY = "Reverse Gravity"
    REVIVIFY = "Revivify"
    ROPE_TRICK = "Rope Trick"
    SACRED_FLAME = "Sacred Flame"
    SANCTUARY = "Sanctuary"
    SCORCHING_RAY = "Scorching Ray"
    SCRYING = "Scrying"
    SEARING_ORB = "Searing Orb"
    SEARING_SMITE = "Searing Smite"
    SEEMING = "Seeming"
    SEE_INVISIBILITY = "See Invisibility"
    SENDING = "Sending"
    SEQUESTER = "Sequester"
    SHAPECHANGE = "Shapechange"
    SHATTER = "Shatter"
    SHIELD = "Shield"
    SHIELD_OF_FAITH = "Shield of Faith"
    SHILLELAGH = "Shillelagh"
    SHINING_SMITE = "Shining Smite"
    SHOCKING_GRASP = "Shocking Grasp"
    SILENCE = "Silence"
    SILENT_IMAGE = "Silent Image"
    SIMBUL_S_SYNOSTODWEOMER = "Simbul's Synostodweomer"
    SIMULACRUM = "Simulacrum"
    SLEEP = "Sleep"
    SLEET_STORM = "Sleet Storm"
    SLOW = "Slow"
    SONGAL_S_ELEMENTAL_SUFFUSION = "Songal's Elemental Suffusion"
    SORCEROUS_BURST = "Sorcerous Burst"
    SPARE_THE_DYING = "Spare the Dying"
    SPEAK_WITH_ANIMALS = "Speak with Animals"
    SPEAK_WITH_DEAD = "Speak with Dead"
    SPEAK_WITH_PLANTS = "Speak with Plants"
    SPELLFIRE_FLARE = "Spellfire Flare"
    SPELLFIRE_STORM = "Spellfire Storm"
    SPIDER_CLIMB = "Spider Climb"
    SPIKE_GROWTH = "Spike Growth"
    SPIRITUAL_WEAPON = "Spiritual Weapon"
    SPIRIT_GUARDIANS = "Spirit Guardians"
    STAGGERING_SMITE = "Staggering Smite"
    STARRY_WISP = "Starry Wisp"
    STEEL_WIND_STRIKE = "Steel Wind Strike"
    STICKS_TO_SNAKES = "Sticks to Snakes"
    STINKING_CLOUD = "Stinking Cloud"
    STONESKIN = "Stoneskin"
    STONE_SHAPE = "Stone Shape"
    STORM_OF_VENGEANCE = "Storm of Vengeance"
    SUGGESTION = "Suggestion"
    SUMMON_ABERRATION = "Summon Aberration"
    SUMMON_BEAST = "Summon Beast"
    SUMMON_CELESTIAL = "Summon Celestial"
    SUMMON_CONSTRUCT = "Summon Construct"
    SUMMON_DRAGON = "Summon Dragon"
    SUMMON_ELEMENTAL = "Summon Elemental"
    SUMMON_FEY = "Summon Fey"
    SUMMON_FIEND = "Summon Fiend"
    SUMMON_UNDEAD = "Summon Undead"
    SUNBEAM = "Sunbeam"
    SUNBURST = "Sunburst"
    SWIFT_QUIVER = "Swift Quiver"
    SYLUNE_S_VIPER = "Sylune's Viper"
    SYMBOL = "Symbol"
    SYNAPTIC_STATIC = "Synaptic Static"
    TASHA_S_BUBBLING_CAULDRON = "Tasha's Bubbling Cauldron"
    TASHA_S_HIDEOUS_LAUGHTER = "Tasha's Hideous Laughter"
    TELEKINESIS = "Telekinesis"
    TELEPATHY = "Telepathy"
    TELEPORT = "Teleport"
    TELEPORTATION_CIRCLE = "Teleportation Circle"
    TENSER_S_FLOATING_DISK = "Tenser's Floating Disk"
    THAUMATURGY = "Thaumaturgy"
    THORN_WHIP = "Thorn Whip"
    THUNDERCLAP = "Thunderclap"
    THUNDEROUS_SMITE = "Thunderous Smite"
    THUNDERWAVE = "Thunderwave"
    TIME_STOP = "Time Stop"
    TOLL_THE_DEAD = "Toll the Dead"
    TONGUES = "Tongues"
    TORTOISE_SHELL = "Tortoise Shell"
    TRANSPORT_VIA_PLANTS = "Transport via Plants"
    TREE_STRIDE = "Tree Stride"
    TRUE_POLYMORPH = "True Polymorph"
    TRUE_RESURRECTION = "True Resurrection"
    TRUE_SEEING = "True Seeing"
    TRUE_STRIKE = "True Strike"
    TSUNAMI = "Tsunami"
    UNSEEN_SERVANT = "Unseen Servant"
    VAMPIRIC_TOUCH = "Vampiric Touch"
    VICIOUS_MOCKERY = "Vicious Mockery"
    VITRIOLIC_SPHERE = "Vitriolic Sphere"
    VOID_STAR = "Void Star"
    WALL_OF_FIRE = "Wall of Fire"
    WALL_OF_FORCE = "Wall of Force"
    WALL_OF_ICE = "Wall of Ice"
    WALL_OF_STONE = "Wall of Stone"
    WALL_OF_THORNS = "Wall of Thorns"
    WARDAWAY = "Wardaway"
    WARDING_BOND = "Warding Bond"
    WARDING_WIND = "Warding Wind"
    WATER_BREATHING = "Water Breathing"
    WATER_WALK = "Water Walk"
    WEB = "Web"
    WEIRD = "Weird"
    WIND_WALK = "Wind Walk"
    WIND_WALL = "Wind Wall"
    WISH = "Wish"
    WITCH_BOLT = "Witch Bolt"
    WORD_OF_RADIANCE = "Word of Radiance"
    WORD_OF_RECALL = "Word of Recall"
    WRATHFUL_SMITE = "Wrathful Smite"
    YOLANDE_S_REGAL_PRESENCE = "Yolande's Regal Presence"
    ZONE_OF_TRUTH = "Zone of Truth"



class SpellSource(Enum):
    ARCANE_TRICKSTER = "Arcane Trickster"
    ARTIFICER = "Artificer"
    BARD = "Bard"
    CLERIC = "Cleric"
    DRUID = "Druid"
    ELDRITCH_KNIGHT = "Eldritch Knight"
    MAGIC_INITIATE = "Magic Initiate"
    MONSTER_HUNTER = "Monster Hunter"
    PALADIN = "Paladin"
    PHANTOM = "Phantom"
    PSI_WARRIOR = "Psi Warrior"
    RANGER = "Ranger"
    SCION_OF_THE_THREE = "Scion of the Three"
    SORCERER = "Sorcerer"
    WARLOCK = "Warlock"
    WIZARD = "Wizard"


class SpellRangeType(Enum):
    SELF = auto()
    TOUCH = auto()
    DISTANCE = auto()
    SIGHT = auto()
    UNLIMITED = auto()
    SPECIAL = auto()


class SpellAreaShape(Enum):
    NONE = auto()
    RADIUS = auto()
    CONE = auto()
    CUBE = auto()
    LINE = auto()
    CYLINDER = auto()


class SpellDurationUnit(Enum):
    INSTANTANEOUS = auto()
    ROUND = auto()
    MINUTE = auto()
    HOUR = auto()
    DAY = auto()
    UNTIL_DISPELLED = auto()
    SPECIAL = auto()


class SpellAttackType(Enum):
    NONE = auto()
    MELEE_SPELL_ATTACK = auto()
    RANGED_SPELL_ATTACK = auto()


class SpellEffectTrigger(Enum):
    ON_CAST = auto()
    ON_HIT = auto()
    ON_FAILED_SAVE = auto()
    ON_SUCCESSFUL_SAVE = auto()
    START_OF_TURN = auto()
    END_OF_TURN = auto()
    ENTERS_AREA = auto()
    REPEAT_SAVE = auto()
    SPECIAL = auto()


class SpellEffectTarget(Enum):
    SELF = auto()
    TARGET = auto()
    AREA = auto()
    CREATURES_CHOSEN = auto()
    OBJECT = auto()
    SPECIAL = auto()


class SpellSaveOutcome(Enum):
    NONE = auto()
    NEGATES = auto()
    HALF_DAMAGE = auto()
    PARTIAL = auto()
    SPECIAL = auto()


class SpellScalingType(Enum):
    NONE = auto()
    CANTRIP_LEVEL = auto()
    SPELL_SLOT_LEVEL = auto()
    CASTER_LEVEL = auto()
    SPECIAL = auto()


@dataclass(frozen=True)
class SpellNoArea:
    shape: SpellAreaShape = SpellAreaShape.NONE


@dataclass(frozen=True)
class SpellRadiusArea:
    radiusFeet: int
    shape: SpellAreaShape = SpellAreaShape.RADIUS

    @api_field
    def diameterFeet(self) -> int:
        return self.radiusFeet * 2


@dataclass(frozen=True)
class SpellConeArea:
    lengthFeet: int
    shape: SpellAreaShape = SpellAreaShape.CONE


@dataclass(frozen=True)
class SpellCubeArea:
    sizeFeet: int
    shape: SpellAreaShape = SpellAreaShape.CUBE


@dataclass(frozen=True)
class SpellLineArea:
    lengthFeet: int
    widthFeet: int
    shape: SpellAreaShape = SpellAreaShape.LINE


@dataclass(frozen=True)
class SpellCylinderArea:
    radiusFeet: int
    heightFeet: int
    shape: SpellAreaShape = SpellAreaShape.CYLINDER

    @api_field
    def diameterFeet(self) -> int:
        return self.radiusFeet * 2


SpellArea = SpellNoArea | SpellRadiusArea | SpellConeArea | SpellCubeArea | SpellLineArea | SpellCylinderArea


@dataclass(frozen=True)
class ReactionGroup:
    maximum: int
    trigger: str
    recipients: str
    requirements: str


@dataclass(frozen=True)
class SpellTargeting:
    rangeType: SpellRangeType
    distanceFeet: int = 0
    area: SpellArea = SpellNoArea()
    attackNote: str | None = None
    reactionGroup: ReactionGroup | None = None
    willingTouchesPerLevel: int = 0

    @api_field
    def summary(self) -> str:
        range_label = spell_target_range_label(self)
        area_label = spell_area_label(self.area)
        return f"{range_label}, {area_label}" if area_label else range_label


@dataclass(frozen=True)
class SpellDuration:
    unit: SpellDurationUnit
    amount: int = 0
    maximum: bool = False

    @api_field
    def summary(self) -> str:
        if self.unit == SpellDurationUnit.INSTANTANEOUS:
            return "Instantaneous"
        if self.unit == SpellDurationUnit.UNTIL_DISPELLED:
            return "Until dispelled"
        if self.unit == SpellDurationUnit.SPECIAL:
            return "Special"
        unit = enum_label(self.unit).lower()
        plural = "s" if self.amount != 1 else ""
        prefix = "Up to " if self.maximum else ""
        return f"{prefix}{self.amount} {unit}{plural}"


class ConditionType(Enum):
    BANE = auto()
    BANISHED = auto()
    BARKSKIN = auto()
    BLINDED = auto()
    BLADE_WARD = auto()
    BLESSED = auto()
    BLURRED = auto()
    CALM_EMOTIONS_IMMUNITY = auto()
    CALM_EMOTIONS_INDIFFERENT = auto()
    CHARMED = auto()
    COMMAND_APPROACH = auto()
    COMMAND_DROP = auto()
    COMMAND_FLEE = auto()
    COMMAND_GROVEL = auto()
    COMMAND_HALT = auto()
    DEAD = auto()
    DEAFENED = auto()
    ENHANCE_ABILITY_CHARISMA = auto()
    ENHANCE_ABILITY_DEXTERITY = auto()
    ENHANCE_ABILITY_INTELLIGENCE = auto()
    ENHANCE_ABILITY_STRENGTH = auto()
    ENHANCE_ABILITY_WISDOM = auto()
    ENLARGED = auto()
    EXHAUSTION = auto()
    EXPEDITIOUS_RETREAT = auto()
    FAERIE_FIRE = auto()
    FEATHER_FALL = auto()
    FULL_COVER = auto()
    FLYING = auto()
    FRIGHTENED = auto()
    GRAPPLED = auto()
    GUIDANCE = auto()
    HALF_COVER = auto()
    HASTED = auto()
    HEAVILY_OBSCURED = auto()
    HEROISM = auto()
    INCAPACITATED = auto()
    INVISIBLE = auto()
    JUMP = auto()
    DARKVISION = auto()
    LEVITATING = auto()
    LONGSTRIDER = auto()
    MAGE_ARMOR = auto()
    PARALYZED = auto()
    PETRIFIED = auto()
    PHANTASMAL_KILLER = auto()
    PASS_WITHOUT_TRACE = auto()
    POISONED = auto()
    PRONE = auto()
    PROTECTION_FROM_POISON = auto()
    RAY_OF_ENFEEBLEMENT = auto()
    REDUCED = auto()
    RESISTANT_ACID = auto()
    RESISTANT_BLUDGEONING = auto()
    RESISTANT_COLD = auto()
    RESISTANT_FIRE = auto()
    RESISTANT_FORCE = auto()
    RESISTANT_LIGHTNING = auto()
    RESISTANT_NECROTIC = auto()
    RESISTANT_PIERCING = auto()
    RESISTANT_POISON = auto()
    RESISTANT_PSYCHIC = auto()
    RESISTANT_RADIANT = auto()
    RESISTANT_SLASHING = auto()
    RESISTANT_THUNDER = auto()
    RESISTANCE_ACID = auto()
    RESISTANCE_BLUDGEONING = auto()
    RESISTANCE_COLD = auto()
    RESISTANCE_FIRE = auto()
    RESISTANCE_FORCE = auto()
    RESISTANCE_LIGHTNING = auto()
    RESISTANCE_NECROTIC = auto()
    RESISTANCE_PIERCING = auto()
    RESISTANCE_POISON = auto()
    RESISTANCE_PSYCHIC = auto()
    RESISTANCE_RADIANT = auto()
    RESISTANCE_SLASHING = auto()
    RESISTANCE_THUNDER = auto()
    RESTRAINED = auto()
    SHIELDED = auto()
    SHIELD_OF_FAITH = auto()
    SLOWED = auto()
    STABLE = auto()
    STUNNED = auto()
    SYNAPTIC_STATIC = auto()
    THREE_QUARTERS_COVER = auto()
    UNCONSCIOUS = auto()
    SEE_INVISIBILITY = auto()
    WARDING_BOND = auto()
    ZONE_OF_TRUTH = auto()


class ConditionDuration(Enum):
    MANUAL = auto()
    UNTIL_SHORT_REST = auto()
    UNTIL_LONG_REST = auto()


class RollModifierEffectTarget(Enum):
    INITIATIVE = auto()
    ABILITY_CHECK = auto()
    ATTACK_ROLL = auto()
    DAMAGE_ROLL = auto()
    SAVING_THROW = auto()
    CONCENTRATION_SAVE = auto()
    ARMOR_CLASS = auto()


class WeaponProperty(Enum):
    AMMUNITION = auto()
    FINESSE = auto()
    HEAVY = auto()
    LIGHT = auto()
    LOADING = auto()
    REACH = auto()
    THROWN = auto()
    TWO_HANDED = auto()
    VERSATILE = auto()


class AttackRangeType(Enum):
    MELEE = auto()
    RANGED = auto()


class WeaponCategory(Enum):
    IMPROVISED = auto()
    MELEE = auto()
    RANGED = auto()


class CurrencyUnit(Enum):
    CP = "CP"
    SP = "SP"
    GP = "GP"


@dataclass(frozen=True)
class Money:
    quantity: int = 0
    unit: CurrencyUnit = CurrencyUnit.GP

    @property
    def label(self) -> str:
        return f"{self.quantity} {self.unit.value}"


@dataclass
class Purse:
    copper: int = 0
    silver: int = 0
    gold: int = 0


class EquipmentType(Enum):
    ARMOR = auto()
    GEAR = auto()
    SHIELD = auto()
    WEAPON = auto()


class EquipmentSlot(Enum):
    CARRIED = auto()
    MAIN_HAND = auto()
    OFF_HAND = auto()
    TWO_HANDS = auto()
    ARMOR = auto()
    HEAD = auto()
    FINGER = auto()
    FEET = auto()


class ArmorCategory(Enum):
    LIGHT = auto()
    MEDIUM = auto()
    HEAVY = auto()


class AttackDamageAbilityModifierMode(Enum):
    INCLUDED = auto()
    EXCLUDED = auto()
    NEGATIVE_ONLY = auto()


class AttackKind(Enum):
    STANDARD = auto()
    TWO_WEAPON_FIGHTING = auto()
    OPPORTUNITY = auto()
    READIED = auto()


class AttackActionType(Enum):
    STANDARD = auto()
    UNARMED_STRIKE = auto()
    THROWN_WEAPON = auto()
    TORCH = auto()


class DiceType(Enum):
    D4 = 4
    D6 = 6
    D8 = 8
    D10 = 10
    D12 = 12
    D20 = 20


class MovementAction(Enum):
    DASH = "dash"
    DISENGAGE = "disengage"


class SpeedMode(Enum):
    SPEED = "speed"
    BURROW = "burrow"
    CLIMB = "climb"
    FLY = "fly"
    SWIM = "swim"


@dataclass(frozen=True)
class MovementRate:
    mode: SpeedMode
    feet: int


@dataclass(frozen=True)
class FixedJump:
    source: ResourceId
    distance: int
    cost: int
    available: bool = True


@dataclass(frozen=True)
class SpeedBonus:
    source: str
    feet: int
    active: bool


class ReadyResponse(Enum):
    ATTACK = "attack"
    MOVE = "move"
    DODGE = "dodge"
    DASH = "dash"
    DISENGAGE = "disengage"


@dataclass(frozen=True)
class ReadiedAction:
    id: str
    trigger: str
    response: ReadyResponse


class TimeEconomy(Enum):
    ACTION = auto()
    BONUS_ACTION = auto()
    REACTION = auto()
    MOVEMENT = auto()
    PASSIVE = auto()
    SPECIAL = auto()


class ActivationTiming(Enum):
    UNRESTRICTED = auto()
    OWN_TURN = auto()
    REACTION_WINDOW = auto()


class ProficiencyLevel(Enum):
    NONE = auto()
    PROFICIENT = auto()
    EXPERTISE = auto()


class RestType(Enum):
    NONE = auto()
    SHORT_REST = auto()
    LONG_REST = auto()


class DamageComponentKind(Enum):
    OTHER = auto()
    WEAPON_DICE = auto()


@dataclass(frozen=True)
class RollDamageComponent:
    damageType: DamageType
    dice: list[int]
    diceType: DiceType
    die: str
    modifier: int
    modifierBreakdown: list[RollModifierBreakdown]
    total: int
    effectNodeIds: list[EffectNodeId] = field(default_factory=list)
    kind: DamageComponentKind = DamageComponentKind.OTHER


@dataclass(frozen=True)
class SpellSavingThrow:
    ability: AbilityType
    outcome: SpellSaveOutcome = SpellSaveOutcome.NEGATES
    repeat: SpellEffectTrigger | None = None
    disadvantageCreatureTypes: list[CreatureType] | None = None
    forcedFailureCreatureTypes: list[CreatureType] | None = None


@dataclass(frozen=True)
class SpellScaling:
    scalingType: SpellScalingType
    additionalDice: DiceAmount | None = None
    additionalStaticBonus: int = 0
    additionalInstances: int = 0
    interval: int = 1
    description: str = ""


class ClassType(Enum):
    ADVENTURER = auto()
    ARTIFICER = auto()
    BARD = auto()
    CLERIC = auto()
    CREATURE = auto()
    DRUID = auto()
    FIGHTER = auto()
    PALADIN = auto()
    RANGER = auto()
    ROGUE = auto()
    SORCERER = auto()
    WARLOCK = auto()
    WIZARD = auto()
    BARBARIAN = auto()
    MONK = auto()


CLASS_HIT_DICE: dict[ClassType, int] = {
    ClassType.ADVENTURER: 8,
    ClassType.ARTIFICER: 8,
    ClassType.BARBARIAN: 12,
    ClassType.MONK: 8,
    ClassType.BARD: 8,
    ClassType.CLERIC: 8,
    ClassType.CREATURE: 8,
    ClassType.DRUID: 8,
    ClassType.FIGHTER: 10,
    ClassType.PALADIN: 10,
    ClassType.RANGER: 10,
    ClassType.ROGUE: 8,
    ClassType.SORCERER: 6,
    ClassType.WARLOCK: 8,
    ClassType.WIZARD: 6,
}


class Invocation(Enum):
    PACT_OF_THE_BLADE = auto()
    ELDRITCH_SMITE = auto()


class CreatureSize(Enum):
    TINY = auto()
    SMALL = auto()
    MEDIUM = auto()
    LARGE = auto()
    HUGE = auto()
    GARGANTUAN = auto()


class MetamagicOption(Enum):
    QUICKENED_SPELL = "Quickened Spell"


class ClassOptionKind(Enum):
    MANEUVER = "maneuver"
    ARCANE_SHOT = "arcaneShot"
    RUNE = "rune"


class FightingStyleType(Enum):
    ARCHERY = auto()
    BLIND_FIGHTING = auto()
    CLOSE_QUARTERS_SHOOTER = auto()
    DEFENSE = auto()
    DUELING = auto()
    GREAT_WEAPON_FIGHTING = auto()
    INTERCEPTION = auto()
    MARINER = auto()
    PACK_FIGHTING = auto()
    PRONE_FIGHTING = auto()
    PROTECTION = auto()
    SUPERIOR_TECHNIQUE = auto()
    THROWN_WEAPON_FIGHTING = auto()
    TUNNEL_FIGHTER = auto()
    TWO_WEAPON_FIGHTING = auto()
    UNARMED_FIGHTING = auto()
    ARCANE_WARRIOR = auto()


class BattleMasterManeuverType(Enum):
    AMBUSH = auto()
    BAIT_AND_SWITCH = auto()
    BRACE = auto()
    COMMANDERS_STRIKE = auto()
    COMMANDING_PRESENCE = auto()
    DISARMING_ATTACK = auto()
    DISTRACTING_STRIKE = auto()
    EVASIVE_FOOTWORK = auto()
    FEINTING_ATTACK = auto()
    GOADING_ATTACK = auto()
    GRAPPLING_STRIKE = auto()
    LUNGING_ATTACK = auto()
    MANEUVERING_ATTACK = auto()
    MENACING_ATTACK = auto()
    PARRY = auto()
    PRECISION_ATTACK = auto()
    PUSHING_ATTACK = auto()
    QUICK_TOSS = auto()
    RALLY = auto()
    RIPOSTE = auto()
    SWEEPING_ATTACK = auto()
    TACTICAL_ASSESSMENT = auto()
    TRIP_ATTACK = auto()


class ArcaneShotType(Enum):
    BANISHING_ARROW = auto()
    BEGUILING_ARROW = auto()
    BURSTING_ARROW = auto()
    ENFEEBLING_ARROW = auto()
    GRASPING_ARROW = auto()
    PIERCING_ARROW = auto()
    SEEKING_ARROW = auto()
    SHADOW_ARROW = auto()


class RuneType(Enum):
    CLOUD_RUNE = auto()
    FIRE_RUNE = auto()
    FROST_RUNE = auto()
    STONE_RUNE = auto()
    HILL_RUNE = auto()
    STORM_RUNE = auto()


@dataclass
class AbilityScores:
    strength: int
    dexterity: int
    constitution: int
    intelligence: int
    wisdom: int
    charisma: int

    def __post_init__(self) -> None:
        for field in fields(self):
            score = getattr(self, field.name)
            if type(score) is not int or not 1 <= score <= 30:
                raise ValueError(f"{field.name} must be an integer between 1 and 30")


@dataclass
class HitPoints:
    current: int
    max: int
    temporary: int


@dataclass
class AttackAction:
    id: str
    name: str
    ability: AbilityType
    damageDiceCount: int
    damageDiceType: DiceType
    proficient: bool = True
    damageType: DamageType = DamageType.SLASHING
    toHitBonus: int = 0
    damageBonus: int = 0
    activation: TimeEconomy = TimeEconomy.ACTION
    attackRange: AttackRangeType = AttackRangeType.MELEE
    weaponCategory: WeaponCategory = WeaponCategory.MELEE
    damageAbilityModifier: AttackDamageAbilityModifierMode = AttackDamageAbilityModifierMode.INCLUDED
    attackKind: AttackKind = AttackKind.STANDARD
    attackType: AttackActionType = AttackActionType.STANDARD
    properties: list[WeaponProperty] | None = None
    activeSpellConditions: list[SpellId] | None = None
    mechanics: FeatureMechanics | None = None
    resourceCosts: tuple[ResourceCost, ...] = ()
    weaponAttackOptions: list[WeaponAttackOption] | None = None
    activationInstances: int = 1
    placeholder: bool = False

    @api_field
    def damageDie(self) -> str:
        return damage_die_formula(self)


@dataclass
class RollAction:
    id: Enum
    name: Enum
    diceCount: int
    diceType: DiceType
    modifier: RollModifierType = RollModifierType.NONE
    modifierAbility: AbilityType | None = None
    staticModifier: int = 0
    resolution: RollResolutionMode = RollResolutionMode.NONE
    description: str | None = None
    activation: TimeEconomy | None = None
    source: str | None = None
    damageType: DamageType | None = None
    mechanics: FeatureMechanics | None = None
    resourceCosts: tuple[ResourceCost, ...] = ()
    activationTiming: ActivationTiming = ActivationTiming.UNRESTRICTED

    @api_field
    def dice(self) -> str:
        return dice_formula(self.diceCount, self.diceType)


@dataclass(frozen=True)
class CheckBonus:
    source: str
    value: int
    description: str
    advantage: bool = False

    @property
    def label(self):
        return f"{self.source} Advantage" if self.advantage else f"{self.source} {self.value:+d}"


@dataclass
class RollModifierBreakdown:
    source: str
    value: int
    description: str = ""
    dice: list[int] | None = None
    diceType: DiceType | None = None
    subtract: bool | None = None
    minimumDieResult: int | None = None
    minimumDamage: int | None = None


@dataclass(frozen=True)
class DieReplacement:
    original: int
    replacement: int
    sourceResource: ResourceId | None = None


@dataclass
class RollSource:
    section: SheetSectionType
    sourceId: str
    actionId: str


@dataclass(frozen=True)
class ClassOptionSelection:
    kind: ClassOptionKind
    option: BattleMasterManeuverType | ArcaneShotType | RuneType

    def __post_init__(self) -> None:
        option_type = {
            ClassOptionKind.MANEUVER: BattleMasterManeuverType,
            ClassOptionKind.ARCANE_SHOT: ArcaneShotType,
            ClassOptionKind.RUNE: RuneType,
        }[self.kind]
        if not isinstance(self.option, option_type):
            raise ValueError("Class option does not match its kind")


@dataclass
class CharacterClassLevel:
    name: ClassType
    level: int
    subclass: Enum | None = None
    fightingStyle: FightingStyleType | None = None
    fightingStyles: list[FightingStyleType] | None = None
    classOptions: list[ClassOptionSelection] | None = None

    def selected_options(self, kind: ClassOptionKind) -> list[BattleMasterManeuverType | ArcaneShotType | RuneType]:
        return [
            selection.option
            for selection in self.classOptions or []
            if selection.kind == kind
        ]


@dataclass
class SkillBonus:
    name: str
    ability: AbilityType
    proficiency: ProficiencyLevel
    modifier: int
    passive: int | None


@dataclass
class SavingThrowBonus:
    ability: AbilityType
    proficient: bool
    modifier: int


@dataclass
class ProgressionChoiceOption:
    value: str
    label: str


@dataclass
class ProgressionChoice:
    id: str
    choiceType: ProgressionChoiceType
    label: str
    description: str
    minimum: int
    maximum: int
    selected: list[str]
    options: list[ProgressionChoiceOption]
    sourceClass: ClassType | None = None
    sourceLevel: int | None = None


@dataclass
class ResourceTracker:
    id: str
    name: str
    currentUses: int
    maxUses: int
    activation: TimeEconomy
    description: str
    resource: ResourceId
    rollActions: list[RollAction] | None = None
    source: str | None = None
    spellSlotLevel: int | None = None
    mechanics: FeatureMechanics | None = None
    kind: ResourceKind = ResourceKind.FEATURE_USE
    recoveries: tuple[ResourceRecovery, ...] | None = None

    def __post_init__(self) -> None:
        definition = RESOURCE_DEFINITIONS[self.resource]
        self.kind = definition.key.kind
        if self.recoveries is None:
            self.recoveries = definition.recoveries

    @api_field
    def key(self) -> ResourceKey:
        return ResourceKey(self.resource, self.kind)

    @api_field
    def state(self) -> ResourceState:
        return ResourceState(self.resource, self.currentUses, self.maxUses)

    @api_field
    def proactiveReroll(self) -> ProactiveRerollPolicy | None:
        return RESOURCE_DEFINITIONS[self.resource].proactiveReroll


@dataclass
class SheetAbility:
    id: str
    name: str
    source: str
    activation: TimeEconomy
    description: str
    resourceId: ResourceId | None = None
    rollActions: list[RollAction] | None = None
    mechanics: FeatureMechanics | None = None


@dataclass
class SheetFeature:
    id: str
    name: str
    source: str
    activation: TimeEconomy
    description: str
    rollActions: list[RollAction] | None = None
    mechanics: FeatureMechanics | None = None


@dataclass(frozen=True)
class SpellStatus:
    source: SpellSource | None = None
    castingAbility: AbilityType | None = None
    resourceId: ResourceId | None = None
    reset: RestType = RestType.NONE


@dataclass(frozen=True)
class TableSpellEffect:
    summary: str
    material: str = ""


@dataclass
class SpellEntry:
    id: SpellId
    name: SpellId
    level: int
    school: SpellSchool
    castingTime: TimeEconomy
    targeting: SpellTargeting
    duration: SpellDuration
    components: list[SpellComponent]
    description: str
    concentration: bool = False
    ritual: bool = False
    castingDuration: SpellDuration | None = None
    status: SpellStatus = field(default_factory=SpellStatus)
    mechanics: FeatureMechanics | None = None
    resourceCosts: tuple[ResourceCost, ...] | None = None
    quickeningCost: ResourceCost | None = None
    tableEffect: TableSpellEffect | None = None

    @api_field
    def castingTimeLabel(self) -> str:
        if self.castingDuration is not None:
            return self.castingDuration.summary
        return enum_label(self.castingTime)

    @api_field
    def source(self) -> SpellSource | None:
        return self.status.source

    @api_field
    def sourceLabel(self) -> str:
        return enum_label(self.status.source) if self.status.source is not None else ""

    @api_field
    def castingAbility(self) -> AbilityType | None:
        return self.status.castingAbility

    @api_field
    def castingAbilityLabel(self) -> str:
        return enum_label(self.status.castingAbility) if self.status.castingAbility is not None else ""

    @api_field
    def resourceId(self) -> ResourceId | None:
        return self.status.resourceId

    @api_field
    def reset(self) -> RestType:
        return self.status.reset

    @api_field
    def resetLabel(self) -> str:
        return enum_label(self.status.reset)


@dataclass(frozen=True)
class ScrapState:
    seconds: int
    revision: str


@dataclass(frozen=True)
class LampState:
    seconds: int = 0
    lit: bool = False
    lowered: bool = False
    revision: str = ""


@dataclass
class EquipmentItem:
    id: str
    name: str
    definitionId: EquipmentId | None = None
    equipped: bool = False
    quantity: int = 1
    weight: float = 0.0
    notes: str = ""
    itemType: EquipmentType = EquipmentType.GEAR
    slot: EquipmentSlot = EquipmentSlot.CARRIED
    armorCategory: ArmorCategory | None = None
    armorClass: int = 0
    armorClassBonus: int = 0
    charges: int | None = None
    inventoryManaged: bool = False
    lamp: LampState | None = None
    scrap: ScrapState | None = None
    magicWeapon: bool = False
    attunedTo: str | None = None
    conjuredBy: str | None = None


@dataclass
class PartyMemberSheet:
    race: str | None = None
    background: str | None = None
    alignment: str | None = None
    classes: list[CharacterClassLevel] | None = None
    metamagic: list[MetamagicOption] | None = None
    invocations: list[Invocation] | None = None
    pactWeaponId: str | None = None
    creatureSize: CreatureSize | None = None
    conditionImmunities: list[ConditionType] | None = None
    armorClass: int | None = None
    speed: int | None = None
    specialSpeeds: list[MovementRate] = field(default_factory=list)
    proficiencyBonus: int | None = None
    baseSkills: dict[str, ProficiencyLevel] | None = None
    progressionGrants: list[ProgressionGrantRecord] | None = None
    savingThrowProficiencies: list[AbilityType] | None = None
    proficiencies: list[str] | None = None
    feats: list[SheetFeature] | None = None
    traits: list[SheetFeature] | None = None
    features: list[SheetFeature] | None = None
    resources: list[ResourceTracker] | None = None
    spells: list[SpellEntry] | None = None
    spellbook: list[SpellEntry] | None = None
    conditions: list[ConditionType] | None = None
    creatureTypes: list[CreatureType] | None = None
    damageResistances: list[DamageType] | None = None
    damageVulnerabilities: list[DamageType] | None = None
    damageImmunities: list[DamageType] | None = None
    attacks: list[AttackAction] | None = None
    equipment: list[EquipmentItem] | None = None
    ammunitionSpent: dict[str, int] = field(default_factory=dict)
    ammunitionFight: str | None = None
    purse: Purse | None = None
    askBeforeSave: bool = False

    @property
    def skills(self) -> dict[str, ProficiencyLevel]:
        from dnd_board.rules.progression import apply_progression_grants

        return apply_progression_grants(self.baseSkills or {}, self.progressionGrants or [])


@dataclass
class PartyMemberConfig:
    id: str
    name: str
    image: str | None = None
    maxHp: int | None = None
    baseMaxHp: int | None = None
    manualMaxHpAdjustment: int = 0
    abilityScores: AbilityScores | None = None
    baseAbilityScores: AbilityScores | None = None
    sheet: PartyMemberSheet | None = None


@dataclass
class PartyManifest:
    members: list[PartyMemberConfig]


@dataclass
class CharacterClass:
    name: ClassType
    level: int


@dataclass
class ConjuredWeapon:
    castKey: str
    preparation: SpellStatus
    ability: AbilityType
    level: int
    remaining: int
    startedAt: int
    present: bool = True
    revision: int = 0


@dataclass(frozen=True)
class ArcaneHand:
    maximum: int
    current: int
    interposing: bool = False
    cover: bool = False
    victim: str | None = None
    escapeDC: int = 0


@dataclass(frozen=True)
class HandHold:
    caster: str
    name: str
    startedAt: int
    revision: int
    dc: int


@dataclass
class RepeatedAttack:
    castKey: str
    preparation: SpellStatus
    ability: AbilityType
    level: int
    startedAt: int
    castTurn: str | None
    remaining: int
    moveFeet: int
    revision: int = 0
    relocation: str = ""
    hand: ArcaneHand | None = None
    # Map each victim to whether either source is in line of sight.
    feyFear: dict[str, bool] = field(default_factory=dict)


@dataclass
class SustainedArea:
    castKey: str
    level: int
    storm: bool
    remaining: int
    startedAt: int
    strikes: int = 1


@dataclass
class MovementSpell:
    actions: tuple[MovementAction, ...]
    remaining: int
    level: int
    startedAt: int
    compelledCondition: ConditionType | None = None
    castId: str | None = None
    saveDc: int | None = None


@dataclass
class TurnProtection:
    targets: list[str]
    immunity: ConditionType
    temporary: int
    remaining: int
    level: int
    startedAt: int


@dataclass
class HeldSpell:
    id: str
    trigger: str
    preparation: SpellStatus
    ability: AbilityType
    level: int
    limit: int
    protection: TurnProtection | None = None
    remaining: int = 1
    rangeFeet: int = 0
    darts: bool = False
    melee: bool = False


@dataclass
class ActiveConcentrationStatus:
    spellId: SpellId
    spellName: str
    markedTargetId: str | None = None
    markHours: int | None = None
    canMoveMark: bool | None = None
    ritualActionsLeft: int | None = None
    ritualTurn: str | None = None
    protection: TurnProtection | None = None
    area: SustainedArea | None = None
    conjuredWeapon: ConjuredWeapon | None = None
    repeatedAttack: RepeatedAttack | None = None
    markSeconds: int | None = None
    movementSpell: MovementSpell | None = None


@dataclass
class ActiveConcentrationUpdate:
    sheetId: str
    activeConcentration: ActiveConcentrationStatus | None = None


@dataclass(frozen=True)
class ArmorClassOption:
    key: str
    label: str
    total: int


@dataclass(frozen=True)
class Flurry:
    key: str
    strike: int
    total: int
    focus: int


@dataclass(frozen=True)
class SpellParts:
    castKey: str
    effectIndex: int
    slotLevel: int
    choiceIndex: int
    remaining: tuple[int, ...]
    pactSlot: bool = False


@dataclass(frozen=True)
class Grapple:
    sourceId: str
    targetId: str
    dc: int


@dataclass(frozen=True)
class PrintedInitiative:
    modifier: int
    score: int


@dataclass(frozen=True)
class GroundView:
    id: str
    revision: str
    location: str
    lit: bool
    inside: bool
    hit: bool
    anchor: str | None
    remaining: int
    canAdvance: bool
    heavyRain: bool = False
    strongWind: bool = False


@dataclass(frozen=True)
class DamageCoating:
    revision: str
    anchor: str
    turns: int
    label: str
    damageType: DamageType
    bonus: int

    def outcome(self) -> str:
        return f" · {self.label} +{self.bonus} {enum_label(self.damageType)} before defenses"


@dataclass(frozen=True)
class DailyIntake:
    revision: str = "initial"
    days: int = 0
    foodless: int = 0
    malnutrition: int = 0
    dehydration: int = 0
    fed: bool = False
    hydrated: bool = False
    size: str = ""

    @property
    def protected(self) -> int:
        return self.malnutrition + self.dehydration


class Precipitation(Enum):
    CLEAR = "Clear"
    RAIN = "Heavy rain"
    SNOW = "Heavy snow"


class LoadMode(Enum):
    CARRY = "carry"
    DRAG = "drag"
    LIFT = "lift"
    PUSH = "push"


@dataclass(frozen=True)
class LoadState:
    revision: str = "initial"
    mode: LoadMode | None = None
    size: CreatureSize | None = None
    pounds: float = 0.0


@dataclass(frozen=True)
class TimedSource:
    rounds: int
    castId: str = ""
    caster: str = ""
    name: str = ""


@dataclass(frozen=True)
class TimedCast:
    castId: str
    name: str
    rounds: int
    recipients: tuple[str, ...]
    blocked: bool


@dataclass(frozen=True)
class DelayedImpact:
    id: str
    distance: int
    remaining: int
    liquid: bool
    reduction: int


@dataclass(frozen=True)
class Descent:
    condition: ConditionType | None
    rate: int
    rounds: int
    remaining: int = 0
    liquid: bool = False
    sources: tuple[TimedSource, ...] = ()
    reduction: int = 0
    distance: int = 0
    routeId: str = ""
    worn: tuple[str, ...] = ()
    chosenRate: int | None = None

    def impact(self):
        return DelayedImpact(self.routeId or "legacy", self.distance, self.remaining, self.liquid, self.reduction)


@dataclass(frozen=True)
class WeatherState:
    revision: str = "initial"
    precipitation: Precipitation = Precipitation.CLEAR
    strongWind: bool = False
    sandstorm: bool = False
    fog: bool = False
    aloft: bool = False

    @property
    def extinguishes(self):
        return self.strongWind or self.precipitation == Precipitation.RAIN

    @property
    def perception_penalty(self):
        if self.sandstorm:
            return D20DisadvantageSource.SANDSTORM
        if self.precipitation != Precipitation.CLEAR:
            return D20DisadvantageSource.PRECIPITATION
        return None


@dataclass(frozen=True)
class IceState:
    revision: str = "initial"
    present: bool = False
    entered: str | None = None


@dataclass(frozen=True)
class TemperatureExposure:
    revision: str = "initial"
    minutes: int = 0
    fahrenheit: float | None = None


@dataclass(frozen=True)
class WaterExposure:
    revision: str
    deep: int = 0
    frigid: int = 0
    immersed: bool = False


@dataclass(frozen=True)
class BreathState:
    revision: str
    remaining: int
    levels: int = 0
    lastRound: str | None = None


@dataclass(frozen=True)
class Hidden:
    dc: int
    revision: str


@dataclass
class CharacterSheet:
    id: str
    tokenId: str
    kind: TokenKind
    name: str
    owner: str
    avatarUrl: str | None
    characterClass: CharacterClass
    classes: list[CharacterClassLevel]
    race: str
    background: str
    alignment: str
    proficiencyBonus: int
    hp: HitPoints
    abilityScores: AbilityScores
    abilityModifiers: dict[str, int]
    armorClass: int
    initiativeBonus: int
    speed: int
    savingThrows: list[SavingThrowBonus]
    skills: list[SkillBonus]
    passiveChecks: dict[str, int]
    pendingChoices: list[ProgressionChoice]
    resources: list[ResourceTracker]
    abilities: list[SheetAbility]
    features: list[SheetFeature]
    spells: list[SpellEntry]
    spellbook: list[SpellEntry]
    proficiencies: list[str]
    conditions: list[ConditionType]
    exhaustionLevel: int
    creatureTypes: list[CreatureType]
    damageResistances: list[DamageType]
    damageVulnerabilities: list[DamageType]
    damageImmunities: list[DamageType]
    attacks: list[AttackAction]
    equipment: list[EquipmentItem]
    ammunitionSpent: dict[str, int] = field(default_factory=dict)
    ammunitionFight: str | None = None
    creatureSize: CreatureSize | None = None
    conditionImmunities: list[ConditionType] = field(default_factory=list)
    dodging: bool = False
    hitDefense: ConditionType | None = None
    directionalCover: Cover | None = None
    healingBlocked: bool = False
    opportunityBlocked: bool = False
    feyFearSources: dict[str, bool] = field(default_factory=dict)
    heldSpell: HeldSpell | None = None
    readied: tuple[ReadiedAction, ...] = ()
    dashes: tuple[MovementRate, ...] = ()
    disengaged: bool = False
    speedBonuses: list[SpeedBonus] = field(default_factory=list)
    surfaceSteps: tuple[str, ...] = ()
    jumpMultiplier: int = 1
    fixedJumps: tuple[FixedJump, ...] = ()
    compulsoryDash: bool = False
    traveled: bool = False
    escapeSources: tuple[str, ...] = ()
    escapeCast: str | None = None
    escapeNeedsDm: bool = False
    passengerId: str | None = None
    travelingWith: str | None = None
    movementSpent: int = 0
    cannotStand: bool = False
    flightLoss: str | None = None
    descent: Descent | None = None
    descentRates: tuple[int, ...] = ()
    delayedImpact: DelayedImpact | None = None
    timedCasts: tuple[TimedCast, ...] = ()
    entryConditionAllowsReaction: bool = False
    specialSpeeds: list[MovementRate] = field(default_factory=list)
    protections: list[str] = field(default_factory=list)
    temporaryOffer: int | None = None
    purse: Purse = field(default_factory=Purse)
    activeConcentration: ActiveConcentrationStatus | None = None
    ongoingEffects: list[ActiveOngoingEffect] = field(default_factory=list)
    suppressedConditions: list[ConditionType] = field(default_factory=list)
    spellDamageTraits: list[SpellDamageTrait] = field(default_factory=list)
    deathSaves: DeathSaves | None = None
    knockout: Knockout | None = None
    intake: DailyIntake | None = None
    weather: WeatherState | None = None
    load: LoadState | None = None
    travelChecks: dict | None = None
    unaware: bool = False
    obscuredPassive: int | None = None
    hearingPassive: int | None = None

    @api_field
    def blinded(self) -> bool:
        return (ConditionType.BLINDED in self.conditions
                and ConditionType.BLINDED not in self.suppressedConditions
                and ConditionType.BLINDED not in self.conditionImmunities)

    @api_field
    def deafened(self) -> bool:
        return (ConditionType.DEAFENED in self.conditions
                and ConditionType.DEAFENED not in self.suppressedConditions
                and ConditionType.DEAFENED not in self.conditionImmunities)

    ice: IceState | None = None
    temperature: TemperatureExposure | None = None
    exposure: WaterExposure | None = None
    burning: str | None = None
    groundOil: tuple[GroundView, ...] = ()
    fastHands: bool = False
    coating: DamageCoating | None = None
    breathing: BreathState | None = None
    footwear: dict[str, str] | None = None
    stowedFootwear: list[dict[str, str]] = field(default_factory=list)
    naturalSleep: bool = False
    voiceBlocked: bool = False
    hidden: Hidden | None = None
    underwater: bool = False
    tradeOpen: bool | None = None
    challengeRating: str | None = None
    printedInitiative: PrintedInitiative | None = None
    initiativeProficiency: int = 0
    armorOptions: list[ArmorClassOption] = field(default_factory=list)
    armorPreference: str | None = None
    armorBonus: int = 0
    grapples: list[Grapple] = field(default_factory=list)
    handHolds: list[HandHold] = field(default_factory=list)
    flurry: Flurry | None = None
    spellParts: list[SpellParts] = field(default_factory=list)
    askBeforeSave: bool = False
    circumstance: D20Circumstance | None = None

    @property
    def knockoutResting(self) -> bool | None:
        return self.knockout.resting if self.knockout else None

    @property
    def trained_tools(self) -> set[ToolType]:
        # Both builder and progression store proficiency labels on the sheet.
        labels = {label.strip().casefold().replace("’", "'") for label in self.proficiencies}
        return {tool for tool in SELECTABLE_TOOL_TYPES if tool.value.casefold() in labels}

    @api_field
    def hiddenInvisible(self) -> bool:
        return (bool(self.hidden) and ConditionType.INVISIBLE not in self.conditionImmunities
                and ConditionType.INVISIBLE not in self.suppressedConditions)

    @api_field
    def bonusHide(self) -> str | None:
        return next((f.name for f in self.features if f.mechanics and f.mechanics.bonusHide), None)

    @api_field
    def hideBehindLarger(self) -> bool:
        from dnd_board.rules.feats import character_species
        from dnd_board.rules.species import species_definition

        species = character_species(self)
        return bool(species and any(t.hideBehindLarger for t in species_definition(species).traits))

    @api_field
    def bonusMovementActions(self) -> list[MovementAction]:
        actions = [action for feature in self.features if feature.mechanics
                   for action in feature.mechanics.bonusMovementActions]
        if self.activeConcentration and self.activeConcentration.movementSpell:
            actions.extend(self.activeConcentration.movementSpell.actions)
        return list(dict.fromkeys(actions))

    @api_field
    def checkTools(self) -> list[dict[str, Any]]:
        from dnd_board.rules.equipment import SAMPLE_TOOLS
        from dnd_board.rules.tools import tool_definition, utilize_actions

        trained = self.trained_tools
        return [dict(id=enum_key(tool), name=tool.value, trained=tool in trained,
                     ability=tool_definition(tool).ability, tasks=utilize_actions(tool), requiresSample=tool in SAMPLE_TOOLS)
                for tool in SELECTABLE_TOOL_TYPES]


@dataclass
class RollPayload:
    id: str
    sheetId: str
    tokenId: str
    roller: str
    source: RollSource
    sourceLabel: str
    resolution: RollResolutionMode
    label: str
    iconUrl: str | None
    dice: list[int]
    diceType: DiceType
    die: str
    modifier: int
    modifierBreakdown: list[RollModifierBreakdown]
    total: int
    createdAt: int
    blockedByDefense: ConditionType | None = None
    casterOnly: bool = False
    advantageConditions: list[ConditionType] | None = None
    disadvantageConditions: list[ConditionType] | None = None
    disadvantageSources: list[D20DisadvantageSource] | None = None
    sourceConditions: list[ConditionType] | None = None
    damageType: DamageType | None = None
    damageComponents: list[RollDamageComponent] | None = None
    damageSavingThrow: AbilityType | None = None
    damageSaveDc: int | None = None
    damageSaveOutcome: SpellSaveOutcome | None = None
    damageSaveSucceeded: bool | None = None
    damageSaveDisadvantageCreatureTypes: list[CreatureType] | None = None
    damageSaveForcedFailureCreatureTypes: list[CreatureType] | None = None
    targetCreatureTypes: list[CreatureType] | None = None
    resourcesSpent: list[ResourceUpdate] | None = None
    boundAttackId: str | None = None
    # A pending attack can use a different mode from the weapon's sheet default.
    attackAbility: AbilityType | None = None
    attackRange: AttackRangeType | None = None
    attackType: AttackActionType | None = None
    attackKind: AttackKind | None = None
    attackActivation: TimeEconomy | None = None
    pendingEffect: EffectNode | None = None
    effectInputs: EffectResolutionInputs | None = None
    criticalHit: bool | None = None
    # Only set on a resolved attack, after reactions and target modifiers.
    attackHit: bool | None = None
    automaticMiss: bool = False
    resolvedDamageIndices: list[int] | None = None
    criticalMinimum: int = 20
    defenderSeesAttacker: bool | None = None
    targetSight: str | None = None
    improvisedAttack: AttackAction | None = None
    reachFeet: int | None = None
    nearbyEnemy: bool = False
    cover: Cover | None = None
    ignoresSaveCover: bool = False
    areaOrigin: bool = False
    withinFiveFeet: bool = False
    criticalOnHit: bool = False
    d20TestType: D20TestType | None = None
    circumstance: D20Circumstance | None = None
    # Retain both sources when they cancel. A later reaction cannot break that tie.
    d20Advantage: bool | None = None
    d20Disadvantage: bool | None = None
    proactiveResource: ResourceId | None = None
    testDifficultyClass: int | None = None
    dieReplacements: list[DieReplacement] | None = None
    flaskThrower: str | None = None
    flaskItem: EquipmentId | None = None
    exposureAfterSave: WaterExposure | None = None
    ridingSave: bool | None = None
    fallFeet: int | None = None
    liquidFirst: bool = False
    singleAssignment: bool | None = None
    timedRounds: int | None = None
    jumpLandingSpent: int | None = None
    jumpSource: ResourceId | None = None
    utilizeTask: bool = False
    ignitePatch: str | None = None
    usedFootwear: bool = False
    usedCheckBonus: bool = False
    sampleInquiry: bool = False
    footwearWearer: str | None = None
    footwearName: str | None = None
    scrapName: str | None = None
    firstAidTarget: str | None = None
    checkSkill: SkillType | None = None
    checkTool: ToolType | None = None
    attackHelp: bool = False
    inspirationAtTarget: bool = False
    toolAdvantage: bool | None = None
    automaticCheckFailure: bool | None = None
    automaticSaveFailure: bool | None = None
    voluntarySaveFailure: bool | None = None
    areaStrike: int | None = None
    conjuredStrike: bool | None = None
    repeatedAttack: bool | None = None  # False for the attack on casting, True for later uses.

    def queue_key(self) -> tuple[str, str, str, str]:
        # Each paid timed casting remains assignable until resolved, dismissed or expired.
        action = self.id if self.timedRounds else self.source.actionId
        return self.tokenId, enum_key(self.source.section), self.source.sourceId, action

    @api_field
    def containsAttack(self) -> bool:
        from dnd_board.rules.shared.character_effects import first_attack_roll_effect

        return (self.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS
                or first_attack_roll_effect(self.pendingEffect) is not None)

    @api_field
    def testSucceeded(self) -> bool | None:
        # The final total can change after a reroll or an interrupt. Death saves
        # and older saves without captured condition state resolve separately.
        if self.d20TestType == D20TestType.SAVING_THROW:
            if self.voluntarySaveFailure:
                return False
            if self.automaticSaveFailure is None:
                return None
            if self.automaticSaveFailure:
                return False
        elif self.d20TestType != D20TestType.ABILITY_CHECK:
            return None
        elif self.automaticCheckFailure:
            return False
        return self.total >= self.testDifficultyClass if self.testDifficultyClass is not None else None


@dataclass
class CharacterStateUpdate:
    sheetId: str
    tokenId: str
    hp: HitPoints | None = None
    dyingResult: DyingResult | None = None
    conditions: list[ConditionType] | None = None
    damageResistances: list[DamageType] | None = None
    damageVulnerabilities: list[DamageType] | None = None
    damageImmunities: list[DamageType] | None = None
    appliedEffects: list[AppliedEffectResult] | None = None
    scheduledEffects: list[ActiveScheduledEffect] | None = None
    ongoingEffects: list[ActiveOngoingEffect] | None = None
    suppressedConditions: list[ConditionType] | None = None


@dataclass
class RollResolution:
    id: str
    roll: RollPayload
    targetSheetId: str
    targetTokenId: str
    targetName: str
    targetArmorClass: int
    targetHp: HitPoints
    targetConditions: list[ConditionType]
    outcome: str
    createdAt: int
    responseRolls: list[RollPayload] | None = None
    concentrationUpdates: list[ActiveConcentrationUpdate] | None = None
    sheetUpdates: list[CharacterStateUpdate] | None = None
    damageTaken: int = 0
    hitPointsLost: int | None = None


@dataclass(frozen=True)
class EffectChoicePromptOption:
    id: str
    label: str


@dataclass
class InterruptSlot:
    id: str
    level: int
    dc: int
    pact: bool | None = None


@dataclass
class ResolutionInterceptorPrompt:
    id: str
    interceptorType: ResolutionInterceptorType
    trigger: ResolutionInterceptorTrigger
    sourceRoll: RollPayload
    pendingRoll: RollPayload
    targetSheetId: str
    targetTokenId: str
    targetName: str
    ownerSheetId: str
    ownerTokenId: str
    ownerName: str
    ownerPlayerKey: str
    label: str
    description: str
    useLabel: str
    declineLabel: str
    createdAt: int
    interaction: Interaction | None
    ignoredInterceptors: list[str] = field(default_factory=list)
    responseRolls: list[RollPayload] | None = None
    effectExecutionId: int | None = None
    continuation: ResolutionPromptContinuation = ResolutionPromptContinuation.RESOLVE_AGAINST_TARGET
    choiceOptions: list[EffectChoicePromptOption] | None = None
    weaponBenefit: bool = False
    interruptSlots: list[InterruptSlot] | None = None


@dataclass
class RollLogEntry:
    id: str
    entryType: RollLogEntryType
    createdAt: int
    roll: RollPayload
    resolution: RollResolution | None = None
    cardCleared: bool | None = None


@dataclass
class PartyMember:
    id: str
    name: str
    owner: str
    avatarUrl: str | None
    abilityScores: AbilityScores | None = None
    maxHp: int | None = None
    sheet: PartyMemberSheet | None = None


ABILITY_NAMES = [
    AbilityType.STRENGTH,
    AbilityType.DEXTERITY,
    AbilityType.CONSTITUTION,
    AbilityType.INTELLIGENCE,
    AbilityType.WISDOM,
    AbilityType.CHARISMA,
]
SKILL_ABILITIES = {
    enum_key(SkillType.ATHLETICS): AbilityType.STRENGTH,
    enum_key(SkillType.ACROBATICS): AbilityType.DEXTERITY,
    enum_key(SkillType.SLEIGHT_OF_HAND): AbilityType.DEXTERITY,
    enum_key(SkillType.STEALTH): AbilityType.DEXTERITY,
    enum_key(SkillType.ARCANA): AbilityType.INTELLIGENCE,
    enum_key(SkillType.HISTORY): AbilityType.INTELLIGENCE,
    enum_key(SkillType.INVESTIGATION): AbilityType.INTELLIGENCE,
    enum_key(SkillType.NATURE): AbilityType.INTELLIGENCE,
    enum_key(SkillType.RELIGION): AbilityType.INTELLIGENCE,
    enum_key(SkillType.ANIMAL_HANDLING): AbilityType.WISDOM,
    enum_key(SkillType.INSIGHT): AbilityType.WISDOM,
    enum_key(SkillType.MEDICINE): AbilityType.WISDOM,
    enum_key(SkillType.PERCEPTION): AbilityType.WISDOM,
    enum_key(SkillType.SURVIVAL): AbilityType.WISDOM,
    enum_key(SkillType.DECEPTION): AbilityType.CHARISMA,
    enum_key(SkillType.INTIMIDATION): AbilityType.CHARISMA,
    enum_key(SkillType.PERFORMANCE): AbilityType.CHARISMA,
    enum_key(SkillType.PERSUASION): AbilityType.CHARISMA,
}

TYPE_KEY = "$type"
FIELDS_KEY = "fields"
ITEMS_KEY = "items"
VALUE_KEY = "value"


def build_character_sheet(
    *,
    token_id: str,
    kind: TokenKind,
    name: str,
    owner: str,
    avatar_url: str | None,
    party_member: PartyMember | None,
    current_hp: int | None,
    resource_overrides: dict[str, int],
    long_rest_capacity: dict[ResourceId, int] | None = None,
    equipment_slot_overrides: dict[str, EquipmentSlot] | None = None,
    challenge_rating: str | None = None,
    npc_stat_seed: str | None = None,
    printed_initiative: PrintedInitiative | None = None,
) -> CharacterSheet:
    if kind != TokenKind.ASSET:
        printed_initiative = None
    seed = npc_stat_seed if kind == TokenKind.ASSET and npc_stat_seed else token_id
    ability_scores = party_member.abilityScores if party_member and party_member.abilityScores else generated_ability_scores(seed)
    max_hp = party_member.maxHp if party_member and party_member.maxHp is not None else generated_max_hp(seed, ability_scores)
    dexterity_modifier = ability_modifier(ability_scores.dexterity)
    sheet_config = party_member.sheet if party_member else None
    classes = sheet_config.classes if sheet_config and sheet_config.classes else [CharacterClassLevel(name=ClassType.ADVENTURER if kind == TokenKind.CHARACTER else ClassType.CREATURE, level=1)]
    total_level = sum(character_class.level for character_class in classes) or 1
    primary_class = classes[0]
    proficiency_bonus = sheet_config.proficiencyBonus if sheet_config and sheet_config.proficiencyBonus is not None else proficiency_bonus_for_level(total_level)
    if challenge_rating is not None and kind == TokenKind.ASSET:
        from dnd_board.rules.proficiency import proficiency_bonus_for_cr

        proficiency_bonus = proficiency_bonus_for_cr(challenge_rating)
    ability_modifiers = ability_modifier_map(ability_scores)
    skill_proficiencies = sheet_config.skills if sheet_config else {}
    save_proficiencies = set(sheet_config.savingThrowProficiencies if sheet_config and sheet_config.savingThrowProficiencies else default_save_proficiencies(classes))
    from dnd_board.rules.progression import saving_throw_proficiencies_from_grants, spell_damage_traits_from_grants, tool_proficiencies_from_grants

    save_proficiencies.update(saving_throw_proficiencies_from_grants(sheet_config.progressionGrants if sheet_config else None))
    configured_spells = hydrated_spell_entries(sheet_config.spells if sheet_config and sheet_config.spells else [])
    configured_spellbook = hydrated_spell_entries(sheet_config.spellbook if sheet_config and sheet_config.spellbook else [])
    from dnd_board.rules.feats import effective_armor_training, effective_equipment_proficiencies, hydrated_feat

    configured_feats = [hydrated_feat(feat, sheet_config) for feat in sheet_config.feats or []] if sheet_config else []

    proficiencies = effective_equipment_proficiencies(
        classes,
        configured_feats,
        [
            *(sheet_config.proficiencies if sheet_config and sheet_config.proficiencies else []),
            *tool_proficiencies_from_grants(sheet_config.progressionGrants if sheet_config else None),
        ],
    )
    _, shield_trained = effective_armor_training(classes, configured_feats, proficiencies)
    from dnd_board.rules.half_casters import half_caster_grants
    from dnd_board.rules.initiative_pools import initiative_pools
    from dnd_board.rules.metamagic import metamagic_grants
    from dnd_board.rules.pact_magic import pact_pool
    from dnd_board.rules.shared.resources import allows_slot_instead
    from dnd_board.rules.slot_capacity import with_ordinary_slots

    configured_resources = sheet_config.resources if sheet_config and sheet_config.resources else []
    # Background free casts supplement class resources. Other authored trackers replace their defaults.
    defaults = []
    if all(allows_slot_instead(resource.resource) for resource in configured_resources):
        defaults = default_resources(classes, ability_scores, configured_feats, proficiency_bonus)
    configured_resources = with_ordinary_slots(classes, configured_resources, defaults, resource_overrides)
    configured_resources = [r for r in configured_resources if r.resource != ResourceId.PACT_MAGIC_SLOTS]
    magic_features, magic_resources = metamagic_grants(classes, sheet_config.metamagic if sheet_config else None)
    configured_spells, half_caster_resources = half_caster_grants(classes, configured_spells)
    if pact := pact_pool(classes):
        from dnd_board.rules.pact_magic import invocation_features
        magic_resources.append(pact)
        if sheet_config:
            magic_features.extend(invocation_features(sheet_config, pact))
    magic_resources.extend(half_caster_resources)
    pool_abilities, pools = initiative_pools(classes, ability_scores, configured_resources)
    magic_resources.extend(pools)
    existing = {r.resource for r in configured_resources}
    configured_resources = [*configured_resources, *(r for r in magic_resources if r.resource not in existing)]
    if long_rest_capacity:
        configured_resources = [
            replace(r, maxUses=r.maxUses + long_rest_capacity.get(r.resource, 0))
            for r in configured_resources
        ]
    resources = apply_resource_overrides(
        with_heroic_inspiration_resource(with_hit_die_resources(configured_resources, classes), kind),
        resource_overrides,
    )
    subclass_abilities = default_subclass_abilities(classes)
    abilities = [*resource_roll_abilities(resources), *subclass_abilities, *pool_abilities]
    class_features = default_features(classes)
    features = [*class_features, *magic_features]
    feat_eligibility_sheet = SimpleNamespace(
        savingThrowProficiencies=save_proficiencies,
        race=sheet_config.race if sheet_config and sheet_config.race else "",
        background=sheet_config.background if sheet_config and sheet_config.background else "",
        abilityScores=ability_scores,
        classes=classes,
        proficiencies=proficiencies,
        feats=configured_feats,
        features=[*features, *(sheet_config.features if sheet_config and sheet_config.features else [])],
        abilities=abilities,
        spells=configured_spells,
    )
    pending_choices = default_progression_choices(
        classes,
        configured_spells,
        skill_proficiencies,
        configured_feats,
        feat_eligibility_sheet,
        spellbook=configured_spellbook,
        progression_grants=sheet_config.progressionGrants if sheet_config else None,
    )
    spells = [*default_spells(classes), *default_spellcasting_spells(classes, configured_spells)]
    if sheet_config:
        features = [*(sheet_config.traits or []), *features, *(sheet_config.features or []), *configured_feats]
    equipment = apply_equipment_slot_overrides(sheet_config.equipment if sheet_config and sheet_config.equipment else [], equipment_slot_overrides or {})
    purse = sheet_config.purse if sheet_config and sheet_config.purse else Purse()
    armor_class = base_armor_class(sheet_config, equipment, dexterity_modifier, shield_trained=shield_trained)
    armor_bonus = default_armor_class_bonus(classes, equipment)
    armor_bonus += default_feat_armor_class_bonus(configured_feats, equipment, ability_scores)
    attacks = sheet_config.attacks if sheet_config and sheet_config.attacks else default_attacks(kind)
    from dnd_board.rules.inventory import sheet_weapon_attacks
    attacks = default_feat_attacks(classes, equipment, list(sheet_weapon_attacks(attacks, equipment, ability_scores)), configured_feats)
    from dnd_board.rules.equipment import EquipmentId
    for item in equipment:
        if (item.definitionId == EquipmentId.TORCHES and item.quantity == 1 and item.lamp and item.lamp.lit
                and item.slot in (EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND)
                and not any(a.id == item.id for a in attacks)):
            attacks.append(AttackAction(
                item.id, "Torch", AbilityType.STRENGTH, 0, DiceType.D4, damageType=DamageType.FIRE,
                attackType=AttackActionType.TORCH, damageBonus=1,
                damageAbilityModifier=AttackDamageAbilityModifierMode.EXCLUDED,
            ))
    if not any(attack.attackType == AttackActionType.UNARMED_STRIKE for attack in attacks):
        # A zero count represents flat damage. No damage die is rolled, doubled or rerolled.
        attacks.append(AttackAction(
            id=enum_key(AttackActionType.UNARMED_STRIKE), name=enum_label(AttackActionType.UNARMED_STRIKE),
            attackType=AttackActionType.UNARMED_STRIKE, ability=AbilityType.STRENGTH,
            damageType=DamageType.BLUDGEONING, damageDiceCount=0, damageDiceType=DiceType.D4, damageBonus=1,
        ))
    attacks = [attack_action_with_default_mechanics(attack) for attack in attacks]
    abilities.extend(default_feat_abilities(classes, configured_feats))
    speed = (sheet_config.speed if sheet_config and sheet_config.speed is not None else 30) + default_feat_speed_bonus(configured_feats)

    speed, special_speeds = class_movement_rates(
        classes, equipment, speed, sheet_config.specialSpeeds if sheet_config else [],
    )

    initiative_proficiency = 0 if printed_initiative else default_feat_initiative_bonus(configured_feats, proficiency_bonus)
    sheet = CharacterSheet(
        id=token_id,
        tokenId=token_id,
        kind=kind,
        name=name,
        owner=owner,
        avatarUrl=avatar_url,
        characterClass=CharacterClass(name=primary_class.name, level=primary_class.level),
        classes=classes,
        race=sheet_config.race if sheet_config and sheet_config.race else "",
        background=sheet_config.background if sheet_config and sheet_config.background else "",
        alignment=sheet_config.alignment if sheet_config and sheet_config.alignment else "",
        proficiencyBonus=proficiency_bonus,
        hp=HitPoints(current=clamp_int(current_hp, 0, max_hp) if current_hp is not None else max_hp, max=max_hp, temporary=0),
        abilityScores=ability_scores,
        abilityModifiers=ability_modifiers,
        armorClass=armor_class + armor_bonus,
        armorBonus=armor_bonus,
        challengeRating=challenge_rating,
        printedInitiative=printed_initiative,
        initiativeProficiency=initiative_proficiency,
        initiativeBonus=printed_initiative.modifier if printed_initiative else dexterity_modifier + initiative_proficiency,
        speed=speed,
        specialSpeeds=special_speeds,
        savingThrows=build_saving_throws(ability_modifiers, save_proficiencies, proficiency_bonus),
        skills=build_skills(ability_modifiers, skill_proficiencies, proficiency_bonus),
        passiveChecks=build_passive_checks(ability_modifiers, skill_proficiencies, proficiency_bonus),
        pendingChoices=pending_choices,
        resources=resources,
        abilities=abilities,
        features=features,
        spells=spells,
        spellbook=configured_spellbook,
        proficiencies=proficiencies,
        conditions=sheet_config.conditions if sheet_config and sheet_config.conditions else [],
        exhaustionLevel=1 if sheet_config and sheet_config.conditions and ConditionType.EXHAUSTION in sheet_config.conditions else 0,
        creatureSize=sheet_config.creatureSize if sheet_config else None,
        conditionImmunities=(sheet_config.conditionImmunities or []) if sheet_config else [],
        creatureTypes=sheet_config.creatureTypes if sheet_config and sheet_config.creatureTypes else [CreatureType.HUMANOID] if kind == TokenKind.CHARACTER else [],
        damageResistances=sheet_config.damageResistances if sheet_config and sheet_config.damageResistances else [],
        damageVulnerabilities=sheet_config.damageVulnerabilities if sheet_config and sheet_config.damageVulnerabilities else [],
        damageImmunities=sheet_config.damageImmunities if sheet_config and sheet_config.damageImmunities else [],
        attacks=attacks,
        equipment=equipment,
        ammunitionSpent=dict(sheet_config.ammunitionSpent) if sheet_config else {},
        ammunitionFight=sheet_config.ammunitionFight if sheet_config else None,
        spellDamageTraits=spell_damage_traits_from_grants(sheet_config.progressionGrants if sheet_config else None, classes),
        purse=purse,
        askBeforeSave=sheet_config.askBeforeSave if sheet_config else False,
    )
    from dnd_board.rules.shared.character_effects import character_allocation_value
    from dnd_board.rules.shared.effects import CalculationType

    apply_class_speed_bonuses(sheet, class_features)
    attack_count = character_allocation_value(sheet, CalculationType.ATTACKS_PER_ACTION)

    sheet.attacks = [replace(
        attack,
        activationInstances=attack_count,
        proficient=attack_is_proficient(sheet, attack),
    ) for attack in sheet.attacks]
    refresh_passive_perception(sheet)
    return sheet


def impeded_underwater(sheet: CharacterSheet, action: AttackAction) -> bool:
    """SRD p. 16. Use the selected weapon mode before adding secondary effects."""
    from dnd_board.rules.equipment import WeaponTrainingCategory, equipment_definition

    if not sheet.underwater:
        return False
    item = attack_equipment_item(sheet, action)
    definition = equipment_definition(item.definitionId) if item and item.definitionId else None
    if action.weaponCategory != WeaponCategory.IMPROVISED and action.attackType != AttackActionType.TORCH and (
        not definition or definition.weaponTraining not in (WeaponTrainingCategory.SIMPLE, WeaponTrainingCategory.MARTIAL)
    ):
        return False
    if action.attackRange == AttackRangeType.RANGED or action.attackType == AttackActionType.THROWN_WEAPON:
        return True
    return action.damageType != DamageType.PIERCING and not any(rate.mode == SpeedMode.SWIM for rate in sheet.specialSpeeds)


def melee_reach(action: AttackAction) -> int | None:
    """SRD 5.2.1 pp. 15, 90, 190. Only this weapon extends its own reach."""
    if action.attackRange != AttackRangeType.MELEE or action.attackType == AttackActionType.THROWN_WEAPON:
        return None
    if action.attackType == AttackActionType.UNARMED_STRIKE:
        return 5
    return 10 if WeaponProperty.REACH in (action.properties or ()) else 5


def build_attack_roll_payload(
    sheet: CharacterSheet,
    roller: str,
    action: AttackAction,
    weapon_option: str | None = None,
    *, long_range: bool = False,
) -> RollPayload:
    action = effective_attack_action(sheet, action, weapon_option)
    ability_score = getattr(sheet.abilityScores, enum_key(action.ability))
    modifier_breakdown = [
        RollModifierBreakdown(source=enum_label(action.ability), value=ability_modifier(ability_score)),
        *attack_roll_modifier_breakdown(sheet.classes, action),
    ]
    if action.toHitBonus:
        modifier_breakdown.append(RollModifierBreakdown(source=f"{action.name} Attack Bonus", value=action.toHitBonus))
    if action.proficient:
        modifier_breakdown.append(RollModifierBreakdown(source="Proficiency", value=sheet.proficiencyBonus))
    modifier_breakdown.extend(active_roll_modifier_breakdown(sheet, RollModifierEffectTarget.ATTACK_ROLL))
    modifier_breakdown.extend(exhaustion_d20_modifier_breakdown(sheet))
    modifier = sum(part.value for part in modifier_breakdown)
    advantage_conditions = condition_outgoing_attack_advantage_conditions(sheet)
    disadvantage_conditions = condition_outgoing_attack_disadvantage_conditions(sheet)
    disadvantage_sources = armor_training_disadvantage_sources(sheet, action.ability)
    if (sheet.weather and sheet.weather.strongWind
            and (action.attackRange == AttackRangeType.RANGED or action.attackType == AttackActionType.THROWN_WEAPON)
            and attack_equipment_item(sheet, action)):
        disadvantage_sources.append(D20DisadvantageSource.STRONG_WIND)
    if long_range:
        disadvantage_sources.append(D20DisadvantageSource.LONG_RANGE)
    if impeded_underwater(sheet, action):
        disadvantage_sources.append(D20DisadvantageSource.UNDERWATER)
    if WeaponProperty.HEAVY in (action.properties or []):
        score = sheet.abilityScores.strength if action.weaponCategory == WeaponCategory.MELEE else sheet.abilityScores.dexterity
        if score < 13:
            disadvantage_sources.append(D20DisadvantageSource.HEAVY_WEAPON)
    circumstance = matching_circumstance(sheet, D20TestType.ATTACK_ROLL)
    positive, negative = d20_sources(
        bool(advantage_conditions), bool(disadvantage_conditions or disadvantage_sources), circumstance,
    )
    dice, die_roll, die = resolve_d20_dice(positive, negative)
    created_at = time_ns()
    return RollPayload(
        id=f"roll-{created_at}",
        sheetId=sheet.id,
        tokenId=sheet.tokenId,
        roller=roller,
        source=RollSource(section=SheetSectionType.ATTACKS, sourceId=action.id, actionId=enum_key(RollResolutionMode.ATTACK_VS_ARMOR_CLASS)),
        sourceLabel=action.name,
        attackAbility=action.ability,
        reachFeet=melee_reach(action),
        attackRange=action.attackRange,
        attackType=action.attackType,
        criticalMinimum=min((
            feature.mechanics.weaponAndUnarmedCriticalMinimum for feature in sheet.features
            if feature.mechanics and feature.mechanics.weaponAndUnarmedCriticalMinimum is not None
        ), default=20),
        resolution=RollResolutionMode.ATTACK_VS_ARMOR_CLASS,
        label="Attack Roll",
        iconUrl=None,
        dice=dice,
        diceType=DiceType.D20,
        die=die,
        modifier=modifier,
        modifierBreakdown=modifier_breakdown,
        total=die_roll + modifier,
        createdAt=created_at,
        advantageConditions=advantage_conditions or None,
        disadvantageConditions=disadvantage_conditions or None,
        disadvantageSources=disadvantage_sources or None,
        circumstance=circumstance,
        d20Advantage=positive,
        d20Disadvantage=negative,
        sourceConditions=sheet.conditions or None,
        damageType=action.damageType,
        d20TestType=D20TestType.ATTACK_ROLL,
    )


def build_damage_roll_payload(
    sheet: CharacterSheet,
    roller: str,
    action: AttackAction,
    weapon_option: str | None = None,
) -> RollPayload:
    action = effective_attack_action(sheet, action, weapon_option)
    direct_damage = None
    if action.mechanics is not None:
        from dnd_board.rules.shared.character_effects import direct_damage_effect_at

        direct_damage = direct_damage_effect_at(action.mechanics, 0)
    ability_score = getattr(sheet.abilityScores, enum_key(action.ability))
    modifier_breakdown = []
    ability_bonus = ability_modifier(ability_score)
    if action.damageAbilityModifier == AttackDamageAbilityModifierMode.INCLUDED:
        modifier_breakdown.append(RollModifierBreakdown(source=enum_label(action.ability), value=ability_bonus))
    elif action.damageAbilityModifier == AttackDamageAbilityModifierMode.NEGATIVE_ONLY and ability_bonus < 0:
        modifier_breakdown.append(RollModifierBreakdown(source=enum_label(action.ability), value=ability_bonus))
    # A Torch deals a fixed amount, so damage-roll modifiers have no roll to modify.
    fixed_torch = action.attackType == AttackActionType.TORCH
    if not fixed_torch:
        modifier_breakdown.extend(damage_roll_modifier_breakdown(
            sheet.classes, sheet.features, sheet.equipment, action, ability_modifier(ability_score),
        ))
    if action.damageBonus:
        modifier_breakdown.append(RollModifierBreakdown(source=f"{action.name} Damage Bonus", value=action.damageBonus))
    if not fixed_torch:
        modifier_breakdown.extend(active_roll_modifier_breakdown(sheet, RollModifierEffectTarget.DAMAGE_ROLL))
    modifier = sum(part.value for part in modifier_breakdown)
    from dnd_board.rules.shared.effects import DiceAmount

    damage_amount = direct_damage.amount if direct_damage is not None else None
    if direct_damage is not None and not isinstance(damage_amount, DiceAmount):
        raise ValueError("Attack damage must use a dice amount before it is rolled")
    count = damage_amount.diceCount if isinstance(damage_amount, DiceAmount) else action.damageDiceCount
    dice_type = damage_amount.diceType if isinstance(damage_amount, DiceAmount) else action.damageDiceType
    static_bonus = damage_amount.staticBonus if isinstance(damage_amount, DiceAmount) else 0
    sides = dice_type.value
    dice = [random.randint(1, sides) for _ in range(count)]
    if uses_great_weapon_fighting(sheet.classes, action):
        dice = [max(3, roll) for roll in dice]
        modifier_breakdown.append(RollModifierBreakdown(source="Great Weapon Fighting", value=0, description="Treated weapon damage dice of 1 or 2 as 3."))
    modifier += static_bonus
    damage_total = sum(dice) + modifier
    minimum_damage = None if fixed_torch else active_minimum_modifier(sheet, RollModifierEffectTarget.DAMAGE_ROLL)
    # A replacement die can make a previously unnecessary floor apply.
    if minimum_damage is None and (modifier < 0 or any(part.dice for part in modifier_breakdown)):
        minimum_damage = ("Minimum damage", 0)
    if minimum_damage is not None:
        source_label, minimum = minimum_damage
        floor_bonus = max(0, minimum - damage_total)
        modifier_breakdown.append(RollModifierBreakdown(
            source=source_label, value=floor_bonus, minimumDamage=minimum,
            description=f"{source_label} damage can't be reduced below {minimum}.",
        ))
        modifier += floor_bonus
        damage_total += floor_bonus
    created_at = time_ns()
    return RollPayload(
        id=f"roll-{created_at}",
        sheetId=sheet.id,
        tokenId=sheet.tokenId,
        roller=roller,
        source=RollSource(section=SheetSectionType.ATTACKS, sourceId=action.id, actionId=enum_key(RollResolutionMode.APPLY_DAMAGE)),
        sourceLabel=action.name,
        attackAbility=action.ability,
        attackRange=action.attackRange,
        attackType=action.attackType,
        resolution=RollResolutionMode.APPLY_DAMAGE,
        label="Damage Roll",
        iconUrl=None,
        dice=dice,
        diceType=dice_type,
        die=dice_formula(count, dice_type) if count else "Fixed",
        modifier=modifier,
        modifierBreakdown=modifier_breakdown,
        total=damage_total,
        createdAt=created_at,
        damageType=direct_damage.damageType if direct_damage is not None else action.damageType,
        pendingEffect=direct_attack_pending_effect(action, damage_total),
    )


def build_combined_attack_roll_payload(
    sheet: CharacterSheet,
    roller: str,
    action: AttackAction,
    weapon_option: str | None = None,
    *, long_range: bool = False,
) -> RollPayload:
    action = effective_attack_action(sheet, action, weapon_option)
    attack_roll = build_attack_roll_payload(sheet, roller, action, weapon_option, long_range=long_range)
    damage_roll = build_damage_roll_payload(sheet, roller, action, weapon_option)
    pending_effect = None
    effect_inputs = None
    effect_node_ids = []
    if action.mechanics is not None:
        from dnd_board.rules.shared.character_effects import damage_effect_nodes
        from dnd_board.rules.shared.effects import EffectAmountInput, EffectResolutionInputs

        pending_effect = action.mechanics.activatedEffects[0]
        damage_nodes = damage_effect_nodes(pending_effect)
        if damage_nodes:
            effect_node_ids = [damage_nodes[0][0]]
            effect_inputs = EffectResolutionInputs(amounts=[EffectAmountInput(effect_node_ids[0], damage_roll.total)])
    damage_component = RollDamageComponent(
        damageType=damage_roll.damageType or action.damageType,
        dice=damage_roll.dice,
        diceType=damage_roll.diceType,
        die=damage_roll.die,
        modifier=damage_roll.modifier,
        modifierBreakdown=damage_roll.modifierBreakdown,
        total=damage_roll.total,
        effectNodeIds=effect_node_ids,
        kind=DamageComponentKind.WEAPON_DICE if damage_roll.dice else DamageComponentKind.OTHER,
    )
    return replace(
        attack_roll,
        label=action.name,
        damageType=damage_component.damageType,
        damageComponents=[damage_component],
        pendingEffect=pending_effect,
        effectInputs=effect_inputs,
    )


def direct_attack_pending_effect(action: AttackAction, damage_total: int) -> EffectNode | None:
    if action.mechanics is None:
        return None
    from dnd_board.rules.shared.character_effects import resolved_damage_effect_node
    from dnd_board.rules.shared.effects import AttackRollEffect

    root = action.mechanics.activatedEffects[0]
    pending = root.onHit if isinstance(root, AttackRollEffect) else root
    return resolved_damage_effect_node(pending, damage_total) if pending is not None else None


def attack_action_with_default_mechanics(action: AttackAction) -> AttackAction:
    if action.mechanics is not None:
        return action
    from dnd_board.rules.shared.effects import (
        ApplyEffect,
        AttackRoll,
        AttackRollEffect,
        AttackRollType,
        DamageEffect,
        DiceAmount,
        FeatureMechanics,
    )

    return replace(
        action,
        mechanics=FeatureMechanics(activatedEffects=[
            AttackRollEffect(
                attack=AttackRoll(AttackRollType.WEAPON, ability=action.ability),
                onHit=ApplyEffect(DamageEffect(
                    amount=DiceAmount(action.damageDiceCount, action.damageDiceType),
                    damageType=action.damageType,
                )),
            )
        ]),
    )


def attack_is_proficient(sheet: CharacterSheet, action: AttackAction) -> bool:
    from dnd_board.rules.feats import catalog_weapon_proficiency

    if action.attackType == AttackActionType.UNARMED_STRIKE:
        return True
    if attack_equipment_item(sheet, action) and any(
        f.mechanics and f.mechanics.proficientWeaponId == action.id for f in sheet.features
    ):
        return True
    if action.attackType == AttackActionType.TORCH:
        from dnd_board.rules.equipment import WeaponTrainingCategory
        from dnd_board.rules.feats import has_weapon_proficiency
        return has_weapon_proficiency(sheet, WeaponTrainingCategory.SIMPLE)
    training = catalog_weapon_proficiency(sheet, action)
    return action.proficient if training is None else training


def effective_attack_action(
    sheet: CharacterSheet,
    action: AttackAction,
    weapon_option: str | None = None,
) -> AttackAction:
    from dnd_board.rules.shared.weapon_effects import ongoing_weapon_attack

    result = ongoing_weapon_attack(sheet, action, weapon_option)
    return replace(result, proficient=attack_is_proficient(sheet, result))


def weapon_attack_is_wielded(sheet: CharacterSheet, action: AttackAction) -> bool:
    if not attack_requires_wielded_weapon(sheet, action):
        return True
    item = attack_equipment_item(sheet, action)
    if not item:
        return False
    return WeaponProperty.TWO_HANDED not in (action.properties or []) or item.slot == EquipmentSlot.TWO_HANDS


def attack_requires_wielded_weapon(sheet: CharacterSheet, action: AttackAction) -> bool:
    if action.attackType == AttackActionType.UNARMED_STRIKE:
        return False
    return action.attackType == AttackActionType.TORCH or any(
        item.itemType == EquipmentType.WEAPON and item.id == action.id
        for item in sheet.equipment
    )


def attack_equipment_item(sheet: CharacterSheet, action: AttackAction) -> EquipmentItem | None:
    if action.attackType == AttackActionType.UNARMED_STRIKE:
        return None
    return next(
        (
            item
            for item in sheet.equipment
            if (item.itemType == EquipmentType.WEAPON or action.attackType == AttackActionType.TORCH and item.lamp and item.lamp.lit)
            and item.id == action.id
            and item.slot in {EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND, EquipmentSlot.TWO_HANDS}
        ),
        None,
    )


def unique_spell_ids(spells: list[SpellId]) -> list[SpellId]:
    return list(dict.fromkeys(spells))


def build_spell_attack_roll_payload(sheet: CharacterSheet, roller: str, spell: SpellEntry) -> RollPayload:
    from dnd_board.rules.shared.character_effects import first_attack_roll_effect
    roots = spell.mechanics.activatedEffects if spell.mechanics else ()
    attack = next((node.attack for root in roots if (node := first_attack_roll_effect(root))), None)
    casting_ability = spell_casting_ability(sheet, spell)
    ability_score = getattr(sheet.abilityScores, enum_key(casting_ability))
    modifier_breakdown = [
        RollModifierBreakdown(source=enum_label(casting_ability), value=ability_modifier(ability_score)),
        RollModifierBreakdown(source="Proficiency", value=sheet.proficiencyBonus),
    ]
    modifier_breakdown.extend(active_roll_modifier_breakdown(sheet, RollModifierEffectTarget.ATTACK_ROLL))
    modifier_breakdown.extend(exhaustion_d20_modifier_breakdown(sheet))
    modifier = sum(part.value for part in modifier_breakdown)
    advantage_conditions = condition_outgoing_attack_advantage_conditions(sheet)
    disadvantage_conditions = condition_outgoing_attack_disadvantage_conditions(sheet)
    disadvantage_sources = armor_training_disadvantage_sources(sheet, casting_ability)
    circumstance = matching_circumstance(sheet, D20TestType.ATTACK_ROLL)
    positive, negative = d20_sources(
        bool(advantage_conditions), bool(disadvantage_conditions or disadvantage_sources), circumstance,
    )
    dice, die_roll, die = resolve_d20_dice(positive, negative)
    created_at = time_ns()
    return RollPayload(
        id=f"roll-{created_at}",
        sheetId=sheet.id,
        tokenId=sheet.tokenId,
        roller=roller,
        source=RollSource(section=SheetSectionType.SPELLS, sourceId=spell_cast_key(sheet, spell), actionId=enum_key(RollResolutionMode.ATTACK_VS_ARMOR_CLASS)),
        sourceLabel=enum_label(spell.name),
        resolution=RollResolutionMode.ATTACK_VS_ARMOR_CLASS,
        label="Spell Attack",
        attackRange=attack.attackRange if attack else None,
        iconUrl=None,
        dice=dice,
        diceType=DiceType.D20,
        die=die,
        modifier=modifier,
        modifierBreakdown=modifier_breakdown,
        total=die_roll + modifier,
        createdAt=created_at,
        advantageConditions=advantage_conditions or None,
        disadvantageConditions=disadvantage_conditions or None,
        disadvantageSources=disadvantage_sources or None,
        circumstance=circumstance,
        d20Advantage=positive,
        d20Disadvantage=negative,
        sourceConditions=sheet.conditions or None,
        damageType=first_spell_damage_type(spell),
        d20TestType=D20TestType.ATTACK_ROLL,
    )


def build_spell_damage_roll_payload(
    sheet: CharacterSheet,
    roller: str,
    spell: SpellEntry,
    effect_index: int = 0,
    spell_slot_level: int | None = None,
    instance_index: int | None = None,
    damage_save_succeeded: bool | None = None,
    choice_index: int | None = None,
) -> RollPayload:
    if spell.mechanics is None:
        raise ValueError("Spell has no mechanics")
    from dnd_board.rules.shared.character_effects import build_direct_spell_damage_roll_payload

    roll = build_direct_spell_damage_roll_payload(
        sheet,
        roller,
        spell,
        effect_index,
        spell_slot_level,
        instance_index,
        damage_save_succeeded,
        choice_index,
    )
    roll.ignoresSaveCover = spell.mechanics.ignoresSaveCover
    roll.areaOrigin = spell.targeting.area.shape != SpellAreaShape.NONE
    roll.blockedByDefense = spell.mechanics.readyDartsBlockedBy
    return roll


def active_spell_damage_roll_modifier_breakdown(sheet: CharacterSheet) -> list[RollModifierBreakdown]:
    return [
        entry
        for entry in active_roll_modifier_breakdown(sheet, RollModifierEffectTarget.DAMAGE_ROLL)
        if entry.source == enum_label(ConditionType.RAY_OF_ENFEEBLEMENT)
    ]


def build_spell_healing_roll_payload(
    sheet: CharacterSheet,
    roller: str,
    spell: SpellEntry,
    effect_index: int = 0,
    spell_slot_level: int | None = None,
) -> RollPayload:
    if spell.mechanics is None:
        raise ValueError("Spell has no mechanics")
    from dnd_board.rules.shared.character_effects import build_direct_spell_healing_roll_payload

    return build_direct_spell_healing_roll_payload(sheet, roller, spell, effect_index, spell_slot_level)



def build_spell_temporary_hit_points_roll_payload(
    sheet: CharacterSheet,
    roller: str,
    spell: SpellEntry,
    effect_index: int = 0,
    spell_slot_level: int | None = None,
) -> RollPayload:
    if spell.mechanics is None:
        raise ValueError("Spell has no mechanics")
    from dnd_board.rules.shared.character_effects import build_direct_spell_temporary_hit_points_roll_payload

    return build_direct_spell_temporary_hit_points_roll_payload(sheet, roller, spell, effect_index, spell_slot_level)



def build_spell_condition_roll_payload(
    sheet: CharacterSheet,
    roller: str,
    spell: SpellEntry,
    effect_index: int = 0,
    choice_index: int | None = None,
) -> RollPayload:
    if spell.mechanics is None:
        raise ValueError("Spell has no mechanics")
    from dnd_board.rules.shared.character_effects import build_direct_spell_condition_roll_payload

    roll = build_direct_spell_condition_roll_payload(sheet, roller, spell, effect_index, choice_index)
    roll.ignoresSaveCover = spell.mechanics.ignoresSaveCover
    roll.areaOrigin = spell.targeting.area.shape != SpellAreaShape.NONE
    roll.casterOnly = spell.mechanics.hitDefense is not None
    return roll













def spell_damage_action_id(effect_index: int, spell_slot_level: int | None = None, instance_index: int | None = None) -> str:
    slot_suffix = f"-slot-{spell_slot_level}" if spell_slot_level is not None else ""
    instance_suffix = f"-instance-{instance_index}" if instance_index is not None else ""
    return f"damage-{effect_index}{slot_suffix}{instance_suffix}"


def spell_healing_action_id(effect_index: int, spell_slot_level: int | None = None) -> str:
    slot_suffix = f"-slot-{spell_slot_level}" if spell_slot_level is not None else ""
    return f"healing-{effect_index}{slot_suffix}"






def spell_condition_action_id(effect_index: int) -> str:
    return f"condition-{effect_index}"




def first_spell_damage_type(spell: SpellEntry) -> DamageType | None:
    if spell.mechanics is None:
        return None
    from dnd_board.rules.shared.character_effects import direct_damage_effect_at

    direct_damage = direct_damage_effect_at(spell.mechanics, 0)
    return direct_damage.damageType if direct_damage is not None else None


def spell_save_dc(sheet: CharacterSheet, spell: SpellEntry) -> int:
    ability_score = getattr(sheet.abilityScores, enum_key(spell_casting_ability(sheet, spell)))
    return 8 + sheet.proficiencyBonus + ability_modifier(ability_score)


CLASS_SPELLCASTING_ABILITIES: dict[ClassType, AbilityType] = {
    ClassType.ARTIFICER: AbilityType.INTELLIGENCE,
    ClassType.BARD: AbilityType.CHARISMA,
    ClassType.CLERIC: AbilityType.WISDOM,
    ClassType.DRUID: AbilityType.WISDOM,
    ClassType.PALADIN: AbilityType.CHARISMA,
    ClassType.RANGER: AbilityType.WISDOM,
    ClassType.SORCERER: AbilityType.CHARISMA,
    ClassType.WARLOCK: AbilityType.CHARISMA,
    ClassType.WIZARD: AbilityType.INTELLIGENCE,
}


SPELL_SOURCE_ABILITIES = {
    SpellSource.ARTIFICER: AbilityType.INTELLIGENCE,
    SpellSource.ARCANE_TRICKSTER: AbilityType.INTELLIGENCE,
    SpellSource.ELDRITCH_KNIGHT: AbilityType.INTELLIGENCE,
    SpellSource.WIZARD: AbilityType.INTELLIGENCE,
    SpellSource.BARD: AbilityType.CHARISMA,
    SpellSource.PALADIN: AbilityType.CHARISMA,
    SpellSource.SORCERER: AbilityType.CHARISMA,
    SpellSource.WARLOCK: AbilityType.CHARISMA,
    SpellSource.CLERIC: AbilityType.WISDOM,
    SpellSource.DRUID: AbilityType.WISDOM,
    SpellSource.RANGER: AbilityType.WISDOM,
}


def spell_cast_key(sheet: CharacterSheet, spell: SpellEntry) -> str:
    """Keep legacy IDs for unique preparations. Disambiguate grants on the same sheet."""
    key = enum_key(spell.id)
    if sum(candidate.id == spell.id for candidate in sheet.spells) < 2:
        return key
    parts = (spell.source, spell.castingAbility, spell.resourceId)
    return "-".join([key, *(enum_key(part) if part else "none" for part in parts)])


def spell_for_cast(sheet: CharacterSheet, key: str) -> SpellEntry | None:
    return next((entry for entry in [*sheet.spells, *sheet.spellbook]
                 if spell_cast_key(sheet, entry) == key), None)


def spell_casting_ability(sheet: CharacterSheet, spell: SpellEntry) -> AbilityType:
    if spell.castingAbility is not None:
        return spell.castingAbility
    if spell.source in SPELL_SOURCE_ABILITIES:
        return SPELL_SOURCE_ABILITIES[spell.source]
    abilities = {
        entry.castingAbility for entry in [*sheet.spells, *sheet.spellbook]
        if entry.id == spell.id and entry.castingAbility is not None
        and entry.source == spell.source
    }
    if not abilities and spell.source is None:
        abilities = {CLASS_SPELLCASTING_ABILITIES[entry.name] for entry in sheet.classes
                     if entry.name in CLASS_SPELLCASTING_ABILITIES}
    if len(abilities) == 1:
        return abilities.pop()
    raise ValueError("Specify a spellcasting ability for this preparation")


def build_ability_check_roll_payload(
    sheet: CharacterSheet, roller: str, ability: AbilityType, skill: SkillType | None = None,
    tool: ToolType | None = None, *, assisted: bool = False, vault: bool = False, footwear: bool = False,
    check_bonus: CheckBonus | None = None, pace_mode: CircumstanceMode | None = None,
    senses: CheckSenses = CheckSenses(), penalty: D20DisadvantageSource | None = None,
) -> RollPayload:
    ability_score = getattr(sheet.abilityScores, enum_key(ability))
    modifier_breakdown = [RollModifierBreakdown(source=enum_label(ability), value=ability_modifier(ability_score))]
    label = enum_label(ability)
    bindings = [enum_label(value) for value in (skill, tool) if value is not None]
    if bindings:
        label += f" ({' + '.join(bindings)})"
    if check_bonus:
        if check_bonus.value:
            modifier_breakdown.append(RollModifierBreakdown(check_bonus.source, check_bonus.value, check_bonus.description))
        label += f" · {check_bonus.label}"
    label += senses.label(sheet)
    if senses.blocked(sheet):
        created = time_ns()
        return RollPayload(
            id=f"roll-{created}", sheetId=sheet.id, tokenId=sheet.tokenId, roller=roller,
            source=RollSource(SheetSectionType.ABILITY_SCORES, enum_key(ability), enum_key(AbilityRollType.CHECK)),
            sourceLabel=label, label=label,
            resolution=RollResolutionMode.NONE, iconUrl=None, dice=[], diceType=DiceType.D20,
            die="d20", modifier=0, modifierBreakdown=[], total=0, createdAt=created,
            d20TestType=D20TestType.ABILITY_CHECK, automaticCheckFailure=True, checkSkill=skill, checkTool=tool,
        )
    # Use only the selected ability. A second proficiency grants advantage,
    # while expertise still supplies the single largest proficiency bonus.
    training = ProficiencyLevel.NONE
    if skill is not None:
        training = next((entry.proficiency for entry in sheet.skills if entry.name == enum_key(skill)), training)
    tool_trained = tool is not None and tool in sheet.trained_tools
    combined = tool_trained and training != ProficiencyLevel.NONE
    if tool_trained and not combined:
        training = ProficiencyLevel.PROFICIENT
    bonus = skill_proficiency_bonus(training, sheet.proficiencyBonus)
    if bonus:
        modifier_breakdown.append(RollModifierBreakdown(source=enum_label(training), value=bonus))
    modifier_breakdown.extend(active_roll_modifier_breakdown(sheet, RollModifierEffectTarget.ABILITY_CHECK, ability))
    modifier_breakdown.extend(exhaustion_d20_modifier_breakdown(sheet))
    from dnd_board.rules.equipment import check_advantages

    perception = ability == AbilityType.WISDOM and skill == SkillType.PERCEPTION
    if perception and sheet.weather and sheet.weather.perception_penalty:
        penalty = sheet.weather.perception_penalty
    elif perception and senses.light and not senses.in_range:
        penalty = D20DisadvantageSource.LIGHTLY_OBSCURED
    gear = check_advantages(sheet, ability, skill)
    advantage_conditions = condition_ability_check_advantage_conditions(sheet, ability)
    disadvantage_conditions = condition_ability_check_disadvantage_conditions(sheet, ability)
    roll = build_d20_roll_payload(
        sheet=sheet,
        roller=roller,
        source=RollSource(section=SheetSectionType.ABILITY_SCORES, sourceId=enum_key(ability), actionId=enum_key(AbilityRollType.CHECK)),
        source_label=label,
        label=f"{label} Check",
        modifier_breakdown=modifier_breakdown,
        advantage_conditions=advantage_conditions,
        disadvantage_conditions=disadvantage_conditions,
        ability=ability,
        d20_test_type=D20TestType.ABILITY_CHECK,
        pace_mode=pace_mode,
        disadvantage_source=penalty,
        extra_advantage=combined or assisted or vault or footwear or bool(gear) or bool(check_bonus and check_bonus.advantage),
    )
    if penalty and penalty != D20DisadvantageSource.LIGHTLY_OBSCURED:
        roll.label += " · " + enum_label(penalty)
    if pace_mode:
        roll.label += " · Travel pace " + enum_label(pace_mode)
    if gear:
        roll.label += " · Advantage from " + ", ".join(gear)
    roll.usedCheckBonus = check_bonus is not None
    if assisted:
        roll.label += " · Help"
    if footwear:
        roll.usedFootwear = True
        roll.label += " · Modified footwear"
    roll.checkSkill = skill
    roll.checkTool = tool
    roll.toolAdvantage = combined if tool else None
    return roll


def build_saving_throw_roll_payload(
    sheet: CharacterSheet, roller: str, ability: AbilityType, *,
    extra_advantage: bool = False, disadvantage_source: D20DisadvantageSource | None = None,
    pending_conditions: list[ConditionType] | None = None,
) -> RollPayload:
    save = next((saving_throw for saving_throw in sheet.savingThrows if saving_throw.ability == ability), None)
    ability_score = getattr(sheet.abilityScores, enum_key(ability))
    ability_modifier_value = ability_modifier(ability_score)
    if save is None:
        modifier_breakdown = [RollModifierBreakdown(source=enum_label(ability), value=ability_modifier_value)]
    else:
        modifier_breakdown = [RollModifierBreakdown(source=enum_label(ability), value=ability_modifier_value)]
        if save.proficient:
            modifier_breakdown.append(RollModifierBreakdown(source="Proficiency", value=sheet.proficiencyBonus))
    dodge = dodge_save_bonus(sheet, ability)
    if dodge:
        modifier_breakdown.append(dodge)
    modifier_breakdown.extend(cover_saving_throw_bonus_breakdown(active_cover_conditions(sheet), ability))
    modifier_breakdown.extend(active_roll_modifier_breakdown(sheet, RollModifierEffectTarget.SAVING_THROW, ability))
    modifier_breakdown.extend(exhaustion_d20_modifier_breakdown(sheet))
    advantage_conditions = condition_saving_throw_advantage_conditions(sheet, ability, pending_conditions)
    disadvantage_conditions = condition_saving_throw_disadvantage_conditions(sheet, ability)
    forced_failure_conditions = condition_saving_throw_forced_failure_conditions(sheet, ability)
    if forced_failure_conditions:
        modifier_breakdown.append(RollModifierBreakdown(source=text_list_label([enum_label(condition) for condition in forced_failure_conditions]), value=0, description=f"Automatically fails {enum_label(ability)} saving throws."))
    roll = build_d20_roll_payload(
        sheet=sheet,
        roller=roller,
        source=RollSource(section=SheetSectionType.ABILITY_SCORES, sourceId=enum_key(ability), actionId=enum_key(AbilityRollType.SAVE)),
        source_label=enum_label(ability),
        label=f"{enum_label(ability)} Save",
        modifier_breakdown=modifier_breakdown,
        advantage_conditions=advantage_conditions,
        disadvantage_conditions=disadvantage_conditions,
        ability=ability,
        extra_advantage=bool(dodge) or extra_advantage,
        disadvantage_source=disadvantage_source,
        allow_circumstance=not forced_failure_conditions,
        d20_test_type=D20TestType.SAVING_THROW,
    )
    roll.automaticSaveFailure = bool(forced_failure_conditions)
    return roll


def build_death_saving_throw_roll_payload(sheet: CharacterSheet, roller: str) -> RollPayload:
    from dnd_board.rules.shared.effects import CalculationType

    breakdown = active_roll_modifier_breakdown(sheet, RollModifierEffectTarget.SAVING_THROW)
    breakdown.extend(exhaustion_d20_modifier_breakdown(sheet))
    roll = build_d20_roll_payload(
        sheet=sheet,
        roller=roller,
        source=RollSource(
            section=SheetSectionType.ABILITY_SCORES,
            sourceId=enum_key(AbilityRollType.DEATH_SAVE),
            actionId=enum_key(AbilityRollType.DEATH_SAVE),
        ),
        source_label="Death Save",
        label="Death Saving Throw",
        modifier_breakdown=breakdown,
        d20_test_type=D20TestType.SAVING_THROW,
        defer_pair=True,
    )
    return apply_passive_d20_roll_modifiers(sheet, roll, CalculationType.DEATH_SAVING_THROW)


def apply_passive_d20_roll_modifiers(
    sheet: CharacterSheet,
    roll: RollPayload,
    calculation: CalculationType,
) -> RollPayload:
    from dnd_board.rules.shared.character_effects import applicable_character_modifiers
    from dnd_board.rules.shared.effects import ModifierOperation, ModifierScope

    modifiers = applicable_character_modifiers(sheet, calculation, ModifierScope.OWNER, roll, sheet, sheet)
    advantage = [(label, modifier) for label, modifier in modifiers if modifier.operation == ModifierOperation.ADVANTAGE]
    disadvantage = [(label, modifier) for label, modifier in modifiers if modifier.operation == ModifierOperation.DISADVANTAGE]
    for label, modifier in (*advantage, *disadvantage):
        roll.modifierBreakdown.append(RollModifierBreakdown(source=label, value=0, description=modifier.description))
    roll.d20Advantage = bool(roll.d20Advantage or advantage)
    roll.d20Disadvantage = bool(roll.d20Disadvantage or disadvantage)
    roll.dice, selected, roll.die = resolve_d20_dice(roll.d20Advantage, roll.d20Disadvantage, roll.dice)
    roll.total = selected + roll.modifier
    return roll


DAMAGE_RESISTANCE_CONDITIONS: dict[ConditionType, DamageType] = {
    ConditionType.RESISTANCE_ACID: DamageType.ACID,
    ConditionType.RESISTANCE_BLUDGEONING: DamageType.BLUDGEONING,
    ConditionType.RESISTANCE_COLD: DamageType.COLD,
    ConditionType.RESISTANCE_FIRE: DamageType.FIRE,
    ConditionType.RESISTANCE_FORCE: DamageType.FORCE,
    ConditionType.RESISTANCE_LIGHTNING: DamageType.LIGHTNING,
    ConditionType.RESISTANCE_NECROTIC: DamageType.NECROTIC,
    ConditionType.RESISTANCE_PIERCING: DamageType.PIERCING,
    ConditionType.RESISTANCE_POISON: DamageType.POISON,
    ConditionType.RESISTANCE_PSYCHIC: DamageType.PSYCHIC,
    ConditionType.RESISTANCE_RADIANT: DamageType.RADIANT,
    ConditionType.RESISTANCE_SLASHING: DamageType.SLASHING,
    ConditionType.RESISTANCE_THUNDER: DamageType.THUNDER,
}


def _rolled_modifier(source: str, modifier: Modifier, value: int) -> RollModifierBreakdown:
    from dnd_board.rules.shared.effects import DiceAmount, ModifierOperation

    amount = modifier.amount
    subtract = modifier.operation == ModifierOperation.SUBTRACT
    sign = -1 if subtract else 1
    if isinstance(amount, DiceAmount):
        dice = [random.randint(1, amount.diceType.value) for _ in range(amount.diceCount)]
        return RollModifierBreakdown(
            source, sign * (sum(dice) + amount.staticBonus), modifier.description,
            dice=dice, diceType=amount.diceType, subtract=subtract,
        )
    return RollModifierBreakdown(source, sign * value, modifier.description)


def active_roll_modifier_breakdown(
    sheet: CharacterSheet,
    target: RollModifierEffectTarget,
    ability: AbilityType | None = None,
) -> list[RollModifierBreakdown]:
    from dnd_board.rules.shared.character_effects import active_ongoing_modifiers
    from dnd_board.rules.shared.condition_effects import condition_modifiers
    from dnd_board.rules.shared.effects import CalculationType, FixedAmount, ModifierOperation

    calculations = {
        RollModifierEffectTarget.ATTACK_ROLL: CalculationType.ATTACK_ROLL,
        RollModifierEffectTarget.DAMAGE_ROLL: CalculationType.DAMAGE_ROLL,
        RollModifierEffectTarget.SAVING_THROW: CalculationType.SAVING_THROW,
        RollModifierEffectTarget.ABILITY_CHECK: CalculationType.ABILITY_CHECK,
        RollModifierEffectTarget.INITIATIVE: CalculationType.INITIATIVE,
        RollModifierEffectTarget.CONCENTRATION_SAVE: CalculationType.CONCENTRATION_SAVE,
        RollModifierEffectTarget.ARMOR_CLASS: CalculationType.ARMOR_CLASS,
    }
    modifiers: list[RollModifierBreakdown] = []
    entries = [
        (enum_label(condition), effect)
    for condition, effect in condition_modifiers(sheet.conditions, calculations[target], ability=ability, explicit_suppressions=sheet.suppressedConditions)
    ] + [
        (active.sourceLabel, effect)
        for active, effect in active_ongoing_modifiers(sheet, calculations[target], ability=ability)
    ]
    for source_label, effect in entries:
        if effect.operation not in {ModifierOperation.ADD, ModifierOperation.SUBTRACT}:
            continue
        value = effect.amount.value if isinstance(effect.amount, FixedAmount) else 0
        modifiers.append(_rolled_modifier(source_label, effect, value))
    return modifiers


def active_minimum_modifier(
    sheet: CharacterSheet,
    target: RollModifierEffectTarget,
) -> tuple[str, int] | None:
    from dnd_board.rules.shared.character_effects import active_ongoing_modifiers
    from dnd_board.rules.shared.condition_effects import condition_modifiers
    from dnd_board.rules.shared.effects import CalculationType, FixedAmount, ModifierOperation

    calculations = {
        RollModifierEffectTarget.ATTACK_ROLL: CalculationType.ATTACK_ROLL,
        RollModifierEffectTarget.DAMAGE_ROLL: CalculationType.DAMAGE_ROLL,
        RollModifierEffectTarget.SAVING_THROW: CalculationType.SAVING_THROW,
        RollModifierEffectTarget.ABILITY_CHECK: CalculationType.ABILITY_CHECK,
        RollModifierEffectTarget.INITIATIVE: CalculationType.INITIATIVE,
        RollModifierEffectTarget.CONCENTRATION_SAVE: CalculationType.CONCENTRATION_SAVE,
        RollModifierEffectTarget.ARMOR_CLASS: CalculationType.ARMOR_CLASS,
    }
    entries = [
        (enum_label(condition), modifier)
        for condition, modifier in condition_modifiers(
            sheet.conditions,
            calculations[target],
            explicit_suppressions=sheet.suppressedConditions,
        )
    ] + [
        (active.sourceLabel, modifier)
        for active, modifier in active_ongoing_modifiers(sheet, calculations[target])
    ]
    minimums = [
        (source, modifier.amount.value)
        for source, modifier in entries
        if modifier.operation == ModifierOperation.MINIMUM and isinstance(modifier.amount, FixedAmount)
    ]
    return max(minimums, key=lambda entry: entry[1]) if minimums else None


def exhaustion_d20_modifier_breakdown(sheet: CharacterSheet) -> list[RollModifierBreakdown]:
    if sheet.exhaustionLevel <= 0:
        return []
    penalty = -2 * min(sheet.exhaustionLevel, 6)
    return [
        RollModifierBreakdown(
            source=enum_label(ConditionType.EXHAUSTION),
            value=penalty,
            description=f"Subtract {abs(penalty)} from D20 Tests.",
        )
    ]


def condition_saving_throw_advantage_conditions(
    sheet: CharacterSheet,
    ability: AbilityType,
    pending_conditions: list[ConditionType] | None = None,
) -> list[ConditionType]:
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation
    return modifier_conditions(
        sheet.conditions,
        CalculationType.SAVING_THROW,
        ModifierOperation.ADVANTAGE,
        ability=ability,
        explicit_suppressions=sheet.suppressedConditions,
        pending_conditions=pending_conditions,
    )


def condition_saving_throw_disadvantage_conditions(sheet: CharacterSheet, ability: AbilityType) -> list[ConditionType]:
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation, ModifierScope
    return modifier_conditions(sheet.conditions, CalculationType.SAVING_THROW, ModifierOperation.DISADVANTAGE, ability=ability, explicit_suppressions=sheet.suppressedConditions)


def condition_saving_throw_forced_failure_conditions(sheet: CharacterSheet, ability: AbilityType) -> list[ConditionType]:
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation
    return modifier_conditions(sheet.conditions, CalculationType.SAVING_THROW, ModifierOperation.FORCE_FAILURE, ability=ability, explicit_suppressions=sheet.suppressedConditions)


def with_hidden(sheet: CharacterSheet, conditions: list[ConditionType]) -> list[ConditionType]:
    # Hide supplies Invisible without writing it into unrelated condition sources.
    if sheet.hiddenInvisible:
        return unique_conditions([*conditions, ConditionType.INVISIBLE])
    return conditions


def visibility_conditions(sheet: CharacterSheet) -> list[ConditionType]:
    # Keep DM-confirmed concealment by fog separate from other obscuration.
    if sheet.weather and sheet.weather.fog:
        return with_hidden(sheet, unique_conditions([*sheet.conditions, ConditionType.HEAVILY_OBSCURED]))
    return with_hidden(sheet, sheet.conditions)


def condition_outgoing_attack_advantage_conditions(sheet: CharacterSheet) -> list[ConditionType]:
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation
    return modifier_conditions(visibility_conditions(sheet), CalculationType.ATTACK_ROLL, ModifierOperation.ADVANTAGE, explicit_suppressions=sheet.suppressedConditions)


def fear_roll_conditions(sheet: CharacterSheet) -> list[ConditionType]:
    # Keep timed fear out of permanent condition edits and unrelated fear sources.
    if any(sheet.feyFearSources.values()):
        return unique_conditions([*sheet.conditions, ConditionType.FRIGHTENED])
    return sheet.conditions


def condition_outgoing_attack_disadvantage_conditions(sheet: CharacterSheet) -> list[ConditionType]:
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation
    return modifier_conditions(fear_roll_conditions(sheet), CalculationType.ATTACK_ROLL, ModifierOperation.DISADVANTAGE, explicit_suppressions=sheet.suppressedConditions)


def condition_incoming_attack_advantage_conditions(sheet: CharacterSheet) -> list[ConditionType]:
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation
    return modifier_conditions(sheet.conditions, CalculationType.ATTACK_ROLL, ModifierOperation.ADVANTAGE, against_owner=True, explicit_suppressions=sheet.suppressedConditions)


def condition_incoming_attack_disadvantage_conditions(sheet: CharacterSheet) -> list[ConditionType]:
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation
    return modifier_conditions(visibility_conditions(sheet), CalculationType.ATTACK_ROLL, ModifierOperation.DISADVANTAGE, against_owner=True, explicit_suppressions=sheet.suppressedConditions)


def condition_ability_check_disadvantage_conditions(sheet: CharacterSheet, ability: AbilityType) -> list[ConditionType]:
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation
    return modifier_conditions(fear_roll_conditions(sheet), CalculationType.ABILITY_CHECK, ModifierOperation.DISADVANTAGE, ability=ability, explicit_suppressions=sheet.suppressedConditions)


def condition_ability_check_advantage_conditions(sheet: CharacterSheet, ability: AbilityType) -> list[ConditionType]:
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation
    return modifier_conditions(sheet.conditions, CalculationType.ABILITY_CHECK, ModifierOperation.ADVANTAGE, ability=ability, explicit_suppressions=sheet.suppressedConditions)


def modifier_conditions(
    conditions: list[ConditionType],
    calculation: CalculationType,
    operation: ModifierOperation,
    *,
    ability: AbilityType | None = None,
    against_owner: bool = False,
    explicit_suppressions: list[ConditionType] | None = None,
    pending_conditions: list[ConditionType] | None = None,
) -> list[ConditionType]:
    from dnd_board.rules.shared.condition_effects import condition_modifiers
    from dnd_board.rules.shared.effects import ModifierScope

    scope = ModifierScope.AGAINST_OWNER if against_owner else ModifierScope.OWNER
    return [
        condition
        for condition, entry in condition_modifiers(
            conditions,
            calculation,
            scope=scope,
            ability=ability,
            explicit_suppressions=explicit_suppressions,
            pending_conditions=pending_conditions,
        )
        if entry.operation == operation
    ]


def condition_armor_class_bonus(conditions: list[ConditionType]) -> int:
    from dnd_board.rules.shared.condition_effects import condition_modifiers
    from dnd_board.rules.shared.effects import CalculationType, FixedAmount, ModifierOperation

    total = 0
    for _condition, entry in condition_modifiers(conditions, CalculationType.ARMOR_CLASS):
        if not isinstance(entry.amount, FixedAmount):
            continue
        total += entry.amount.value if entry.operation == ModifierOperation.ADD else -entry.amount.value
    return total


def dodge_save_bonus(sheet: CharacterSheet, ability: AbilityType) -> RollModifierBreakdown | None:
    if sheet.dodging and ability == AbilityType.DEXTERITY:
        return RollModifierBreakdown("Dodge", 0, "Advantage on Dexterity saves")
    return None


COVER_CONDITIONS = {
    Cover.HALF: ConditionType.HALF_COVER,
    Cover.THREE_QUARTERS: ConditionType.THREE_QUARTERS_COVER,
    Cover.TOTAL: ConditionType.FULL_COVER,
}


def cover_from_origin(sheet: CharacterSheet, ruling: Cover | None = None) -> Cover:
    if ruling is not None:
        return ruling
    conditions = active_cover_conditions(sheet)
    return next((degree for degree, condition in COVER_CONDITIONS.items() if condition in conditions), Cover.CLEAR)


def cover_blocks(target: CharacterSheet, source_id: str, ruling: Cover | None, *, area: bool) -> bool:
    # Even the caster may be behind an obstacle relative to an area's origin.
    if target.id == source_id and not area and ruling is None:
        return False
    return cover_from_origin(target, ruling) == Cover.TOTAL


def with_cover(sheet: CharacterSheet, ruling: Cover | None) -> CharacterSheet:
    """Project one direction without changing persistent conditions or the displayed base AC."""
    if ruling is None or sheet.directionalCover == ruling:
        return sheet
    def bonus(degree):
        return condition_armor_class_bonus([COVER_CONDITIONS[degree]]) if degree in COVER_CONDITIONS else 0
    delta = bonus(ruling) - bonus(cover_from_origin(sheet))
    return replace(sheet, directionalCover=ruling, armorClass=sheet.armorClass + delta)


def active_cover_conditions(sheet: CharacterSheet) -> list[ConditionType]:
    active = [c for c in sheet.conditions if c not in sheet.suppressedConditions]
    if sheet.hitDefense and sheet.hitDefense not in active and sheet.hitDefense not in sheet.suppressedConditions:
        active.append(sheet.hitDefense)
    state = sheet.activeConcentration.repeatedAttack if sheet.activeConcentration else None
    if state and state.hand and state.hand.cover and ConditionType.HALF_COVER not in active:
        active.append(ConditionType.HALF_COVER)
    if sheet.directionalCover is not None:
        active = [c for c in active if c not in COVER_CONDITIONS.values()]
        if sheet.directionalCover in COVER_CONDITIONS:
            active.append(COVER_CONDITIONS[sheet.directionalCover])
    if ConditionType.FULL_COVER in active:
        active = [c for c in active if c not in (ConditionType.HALF_COVER, ConditionType.THREE_QUARTERS_COVER)]
    elif ConditionType.THREE_QUARTERS_COVER in active:
        active = [c for c in active if c != ConditionType.HALF_COVER]
    return active


def cover_saving_throw_bonus_breakdown(conditions: list[ConditionType], ability: AbilityType) -> list[RollModifierBreakdown]:
    if ability != AbilityType.DEXTERITY:
        return []
    cover_bonuses = {ConditionType.HALF_COVER: 2, ConditionType.THREE_QUARTERS_COVER: 5}
    return [
        RollModifierBreakdown(
            source=enum_label(condition),
            value=bonus,
            description=f"Add {bonus} to Dexterity saving throws from cover.",
        )
        for condition, bonus in cover_bonuses.items()
        if condition in conditions
    ]


def condition_adjusted_armor_class(sheet: CharacterSheet) -> int:
    from dnd_board.rules.shared.character_effects import active_ongoing_modifiers
    from dnd_board.rules.shared.condition_effects import condition_modifiers
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation, ModifierScope

    entries = [
        (feature.id, feature.name, modifier)
        for feature in sheet.features if feature.mechanics
        for modifier in feature.mechanics.passiveModifiers
        if modifier.calculation == CalculationType.ARMOR_CLASS
        and modifier.operation == ModifierOperation.BASE_FORMULA
        and modifier.scope == ModifierScope.OWNER
    ] + [
        (enum_key(condition), enum_label(condition), modifier)
        for condition, modifier in condition_modifiers(active_cover_conditions(sheet), CalculationType.ARMOR_CLASS, explicit_suppressions=sheet.suppressedConditions)
    ] + [
        (f"effect-{active.id.resolutionSeed}-{active.id.effectNodeId.path}", active.sourceLabel, modifier)
        for active, modifier in active_ongoing_modifiers(sheet, CalculationType.ARMOR_CLASS)
    ]
    bases = {"standard": ("Standard", sheet.armorClass)}
    minimum = None
    adjustment = 0
    for key, label, entry in entries:
        if not static_owner_modifier_applies(sheet, entry.predicates):
            continue
        amount = condition_modifier_amount(sheet, entry.amount)
        if entry.operation == ModifierOperation.BASE_FORMULA:
            bases[key] = (label, amount + sheet.armorBonus)
        elif entry.operation == ModifierOperation.MINIMUM:
            minimum = amount if minimum is None else max(minimum, amount)
        elif entry.operation == ModifierOperation.SET:
            bases = {"standard": ("Fixed", amount)}
        elif entry.operation == ModifierOperation.ADD:
            adjustment += amount
        elif entry.operation == ModifierOperation.SUBTRACT:
            adjustment -= amount

    sheet.armorOptions = [
        ArmorClassOption(key, label, (max(base, minimum) if minimum is not None else base) + adjustment)
        for key, (label, base) in bases.items()
    ]
    if sheet.armorPreference not in bases:
        sheet.armorPreference = None
    return next((option.total for option in sheet.armorOptions if option.key == sheet.armorPreference),
                max(option.total for option in sheet.armorOptions))


def static_owner_modifier_applies(sheet: CharacterSheet, predicates: list[object]) -> bool:
    from dnd_board.rules.shared.effects import (
        OwnerAbilityScoreAtLeastPredicate,
        OwnerWearsArmorCategoryPredicate,
        OwnerWearsArmorPredicate,
        OwnerWearsHeavyArmorPredicate,
        OwnerWieldsShieldPredicate,
    )

    armor = worn_armor(sheet.equipment)
    for predicate in predicates:
        if isinstance(predicate, OwnerWearsArmorPredicate):
            if bool(armor) != predicate.expected:
                return False
        elif isinstance(predicate, OwnerWieldsShieldPredicate):
            from dnd_board.rules.feats import is_wielding_shield

            if is_wielding_shield(sheet.equipment) != predicate.expected:
                return False
        elif isinstance(predicate, OwnerWearsHeavyArmorPredicate):
            wears_heavy = armor is not None and armor.armorCategory == ArmorCategory.HEAVY
            if wears_heavy != predicate.expected:
                return False
        elif isinstance(predicate, OwnerWearsArmorCategoryPredicate):
            if armor is None or armor.armorCategory != predicate.category:
                return False
        elif isinstance(predicate, OwnerAbilityScoreAtLeastPredicate):
            if getattr(sheet.abilityScores, enum_key(predicate.ability)) < predicate.minimum:
                return False
        else:
            return False
    return True


def condition_modifier_amount(sheet: CharacterSheet, amount: object) -> int:
    from dnd_board.rules.shared.effects import AmountCalculation, CalculatedAmount, CombinedAmount, FixedAmount

    if isinstance(amount, FixedAmount):
        return amount.value
    if isinstance(amount, CombinedAmount):
        return sum(condition_modifier_amount(sheet, part) for part in amount.amounts)
    if isinstance(amount, CalculatedAmount):
        if amount.calculation == AmountCalculation.SOURCE_ABILITY_MODIFIER and amount.ability is not None:
            return ability_modifier(getattr(sheet.abilityScores, enum_key(amount.ability))) * amount.multiplier
        if amount.calculation == AmountCalculation.SOURCE_EQUIPPED_SHIELD_ARMOR_CLASS:
            from dnd_board.rules.feats import has_shield_training

            return equipped_shield_bonus(sheet.equipment, shield_trained=has_shield_training(sheet)) * amount.multiplier
    return 0


def condition_adjusted_speed(speed: int, conditions: list[ConditionType]) -> int:
    return condition_adjusted_speed_for_exhaustion(speed, conditions, 1 if ConditionType.EXHAUSTION in conditions else 0)


def condition_adjusted_speed_for_exhaustion(
    speed: int,
    conditions: list[ConditionType],
    exhaustion_level: int,
    ongoing_effects: list[ActiveOngoingEffect] | None = None,
    suppressed_conditions: list[ConditionType] | None = None,
) -> int:
    from dnd_board.rules.shared.condition_effects import condition_modifiers
    from dnd_board.rules.shared.effects import CalculationType, FixedAmount, ModifierOperation

    entries = list(condition_modifiers(conditions, CalculationType.SPEED, explicit_suppressions=suppressed_conditions))
    entries.extend(
        (active.sourceLabel, modifier)
        for active in ongoing_effects or []
        for modifier in active.effect.modifiers
        if modifier.calculation == CalculationType.SPEED
    )
    adjusted = speed
    for _condition, entry in entries:
        if entry.operation == ModifierOperation.MULTIPLY:
            adjusted = adjusted * entry.numerator // entry.denominator
    for _condition, entry in entries:
        if not isinstance(entry.amount, FixedAmount):
            continue
        if entry.operation == ModifierOperation.ADD:
            adjusted += entry.amount.value
        elif entry.operation == ModifierOperation.SUBTRACT:
            adjusted -= entry.amount.value
    if exhaustion_level > 0:
        adjusted = max(0, adjusted - 5 * min(exhaustion_level, 6))
    if any(entry.operation == ModifierOperation.SET and isinstance(entry.amount, FixedAmount) and entry.amount.value == 0 for _condition, entry in entries):
        adjusted = 0
    return adjusted


def thief_level_three(classes: list[CharacterClassLevel]) -> bool:
    from dnd_board.rules.classes.rogue.base import RogueSubclassType

    return any(c.name == ClassType.ROGUE and c.subclass == RogueSubclassType.THIEF and c.level >= 3 for c in classes)


def apply_class_speed_bonuses(sheet: CharacterSheet, features: list[SheetFeature]) -> None:
    """Add conditional class increases once to each established rate before temporary effects."""
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation, ModifierScope

    sheet.speedBonuses = [
        SpeedBonus(feature.name, condition_modifier_amount(sheet, modifier.amount),
                   static_owner_modifier_applies(sheet, modifier.predicates))
        for feature in features if feature.mechanics
        for modifier in feature.mechanics.passiveModifiers
        if modifier.calculation == CalculationType.SPEED and modifier.scope == ModifierScope.OWNER
        and modifier.operation == ModifierOperation.ADD
    ]
    bonus = sum(entry.feet for entry in sheet.speedBonuses if entry.active)
    if bonus:
        sheet.speed += bonus
        sheet.specialSpeeds = [replace(rate, feet=rate.feet + bonus) for rate in sheet.specialSpeeds]


def class_movement_rates(classes: list[CharacterClassLevel], equipment: list[EquipmentItem], speed: int,
                         authored: list[MovementRate]) -> tuple[int, list[MovementRate]]:
    # SRD pp. 59, 64. Heavy armor affects only Roving's increase to walking Speed.
    roving = any(c.name == ClassType.RANGER and c.level >= 6 for c in classes)
    thief = thief_level_three(classes)
    armor = worn_armor(equipment)
    if roving and (armor is None or armor.armorCategory != ArmorCategory.HEAVY):
        speed += 10
    rates = {r.mode: r.feet for r in authored}
    if roving or thief:
        rates[SpeedMode.CLIMB] = max(speed, rates.get(SpeedMode.CLIMB, 0))
    if roving:
        rates[SpeedMode.SWIM] = max(speed, rates.get(SpeedMode.SWIM, 0))
    return speed, [MovementRate(mode, feet) for mode, feet in rates.items()]


def worn_armor(equipment: list[EquipmentItem]) -> EquipmentItem | None:
    return next((item for item in equipment if item.itemType == EquipmentType.ARMOR and item.slot == EquipmentSlot.ARMOR), None)


def untrained_worn_armor(sheet: CharacterSheet) -> EquipmentItem | None:
    from dnd_board.rules.feats import has_armor_proficiency

    armor = worn_armor(sheet.equipment)
    if armor is None or armor.armorCategory is None or has_armor_proficiency(sheet, armor.armorCategory):
        return None
    return armor


def armor_training_disadvantage_sources(
    sheet: CharacterSheet, ability: AbilityType | None
) -> list[D20DisadvantageSource]:
    if ability not in {AbilityType.STRENGTH, AbilityType.DEXTERITY} or untrained_worn_armor(sheet) is None:
        return []
    return [D20DisadvantageSource.UNTRAINED_ARMOR]


def equipped_shield_bonus(equipment: list[EquipmentItem], *, shield_trained: bool = True) -> int:
    if not shield_trained:
        return 0
    return max((item.armorClassBonus for item in equipment
                if item.itemType == EquipmentType.SHIELD and item.slot in {EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND}), default=0)


def matching_circumstance(sheet: CharacterSheet, test: D20TestType) -> D20Circumstance | None:
    ruling = sheet.circumstance
    return ruling if ruling and ruling.test == test else None


def d20_sources(
    positive: bool, negative: bool, circumstance: D20Circumstance | None,
) -> tuple[bool, bool]:
    mode = circumstance.mode if circumstance else None
    return positive or mode == CircumstanceMode.ADVANTAGE, negative or mode == CircumstanceMode.DISADVANTAGE


def resolve_d20_dice(
    positive: bool, negative: bool, existing: list[int] | None = None,
) -> tuple[list[int], int, str]:
    dice = [existing[0] if existing else random.randint(1, 20)]
    if positive == negative:
        return dice, dice[0], enum_key(DiceType.D20)
    dice.append(existing[1] if existing and len(existing) > 1 else random.randint(1, 20))
    if positive:
        return dice, max(dice), "2d20kh1"
    return dice, min(dice), "2d20kl1"


def condition_d20_roll(
    advantage_conditions: list[ConditionType] | None = None,
    disadvantage_conditions: list[ConditionType] | None = None,
    disadvantage_sources: list[D20DisadvantageSource] | None = None,
    *,
    extra_advantage: bool = False,
    extra_disadvantage: bool = False,
    circumstance: D20Circumstance | None = None,
) -> tuple[list[int], int, str]:
    return resolve_d20_dice(*d20_sources(
        bool(advantage_conditions) or extra_advantage,
        bool(disadvantage_conditions or disadvantage_sources) or extra_disadvantage,
        circumstance,
    ))


def build_d20_roll_payload(
    *,
    sheet: CharacterSheet,
    roller: str,
    source: RollSource,
    source_label: str,
    label: str,
    modifier_breakdown: list[RollModifierBreakdown],
    advantage_conditions: list[ConditionType] | None = None,
    disadvantage_conditions: list[ConditionType] | None = None,
    d20_test_type: D20TestType,
    ability: AbilityType | None = None,
    extra_advantage: bool = False,
    pace_mode: CircumstanceMode | None = None,
    disadvantage_source: D20DisadvantageSource | None = None,
    defer_pair: bool = False,
    allow_circumstance: bool = True,
) -> RollPayload:
    modifier = sum(part.value for part in modifier_breakdown)
    disadvantage_sources = armor_training_disadvantage_sources(sheet, ability)
    if disadvantage_source:
        disadvantage_sources.append(disadvantage_source)
    if pace_mode == CircumstanceMode.DISADVANTAGE:
        disadvantage_sources.append(D20DisadvantageSource.TRAVEL_PACE)
    circumstance = matching_circumstance(sheet, d20_test_type) if allow_circumstance else None
    positive, negative = d20_sources(
        bool(advantage_conditions) or extra_advantage or pace_mode == CircumstanceMode.ADVANTAGE,
        bool(disadvantage_conditions or disadvantage_sources),
        circumstance,
    )
    # Death saves must combine passive sources before drawing a second die.
    dice, die_roll, die = resolve_d20_dice(False, False) if defer_pair else resolve_d20_dice(positive, negative)
    created_at = time_ns()
    return RollPayload(
        id=f"roll-{created_at}",
        sheetId=sheet.id,
        tokenId=sheet.tokenId,
        roller=roller,
        source=source,
        sourceLabel=source_label,
        resolution=RollResolutionMode.NONE,
        label=label,
        iconUrl=None,
        dice=dice,
        diceType=DiceType.D20,
        die=die,
        modifier=modifier,
        modifierBreakdown=modifier_breakdown,
        advantageConditions=advantage_conditions or None,
        disadvantageConditions=disadvantage_conditions or None,
        disadvantageSources=disadvantage_sources or None,
        circumstance=circumstance,
        d20Advantage=positive,
        d20Disadvantage=negative,
        total=die_roll + modifier,
        createdAt=created_at,
        d20TestType=d20_test_type,
    )


def build_roll_action_payload(
    sheet: CharacterSheet,
    roller: str,
    source: RollSource,
    action: RollAction,
    source_label: str | None = None,
) -> RollPayload:
    dice = [random.randint(1, action.diceType.value) for _ in range(action.diceCount)]
    modifier = roll_action_modifier(sheet, action)
    modifier_breakdown = []
    if modifier:
        modifier_breakdown.append(RollModifierBreakdown(source=roll_action_modifier_label(action), value=modifier))
    label = enum_label(action.name)
    created_at = time_ns()
    pending_effect = None
    damage_saving_throw = None
    damage_save_dc = None
    damage_save_outcome = None
    if action.mechanics is not None and action.mechanics.activatedEffects:
        from dnd_board.rules.shared.character_effects import (
            direct_damage_effect_at,
            direct_damage_save_outcome,
            first_saving_throw_effect,
            resolved_amount_effect_node,
        )

        pending_effect = action.mechanics.activatedEffects[0]
        if pending_effect is not None:
            pending_effect = resolved_amount_effect_node(pending_effect, sum(dice) + modifier)
            from dnd_board.rules.shared.effects import ApplyEffect, DamageEffect, FixedAmount, SequenceEffect

            if action.resolution == RollResolutionMode.APPLY_DAMAGE and direct_damage_effect_at(action.mechanics, 0) is None:
                pending_effect = SequenceEffect([
                    ApplyEffect(DamageEffect(FixedAmount(sum(dice) + modifier), action.damageType)),
                    pending_effect,
                ])
            saving_throw_effect = first_saving_throw_effect(pending_effect)
            if saving_throw_effect is not None:
                damage_saving_throw = saving_throw_effect.savingThrow.ability
                damage_save_dc = effect_saving_throw_dc(sheet, saving_throw_effect.savingThrow)
                damage_save_outcome = direct_damage_save_outcome(pending_effect, saving_throw_effect)
    return RollPayload(
        id=f"roll-{created_at}",
        sheetId=sheet.id,
        tokenId=sheet.tokenId,
        roller=roller,
        source=source,
        sourceLabel=source_label or enum_label(action.name),
        resolution=action.resolution,
        label=label,
        iconUrl=None,
        dice=dice,
        diceType=action.diceType,
        die=dice_formula(action.diceCount, action.diceType),
        modifier=modifier,
        modifierBreakdown=modifier_breakdown,
        total=sum(dice) + modifier,
        createdAt=created_at,
        damageType=action.damageType,
        damageSavingThrow=damage_saving_throw,
        damageSaveDc=damage_save_dc,
        damageSaveOutcome=damage_save_outcome,
        pendingEffect=pending_effect,
    )


def effect_saving_throw_dc(sheet: CharacterSheet, saving_throw: SavingThrow) -> int:
    from dnd_board.rules.shared.effects import DifficultyClassType

    difficulty_class = saving_throw.difficultyClass
    if difficulty_class.calculation == DifficultyClassType.FIXED:
        assert difficulty_class.fixedValue is not None
        return difficulty_class.fixedValue
    if difficulty_class.calculation == DifficultyClassType.SOURCE_ABILITY:
        assert difficulty_class.ability is not None
        score = getattr(sheet.abilityScores, enum_key(difficulty_class.ability))
        return 8 + sheet.proficiencyBonus + ability_modifier(score)
    if difficulty_class.calculation == DifficultyClassType.SOURCE_BEST_ABILITY:
        score = max(
            getattr(sheet.abilityScores, enum_key(ability))
            for ability in difficulty_class.abilities
        )
        return 8 + sheet.proficiencyBonus + ability_modifier(score)
    casting_abilities = list(dict.fromkeys(
        spell.status.castingAbility
        for spell in [*sheet.spells, *sheet.spellbook]
        if spell.status.castingAbility is not None
    ))
    if not casting_abilities:
        raise ValueError("A spell save DC requires a casting ability")
    casting_ability = max(
        casting_abilities,
        key=lambda ability: ability_modifier(getattr(sheet.abilityScores, enum_key(ability))),
    )
    return 8 + sheet.proficiencyBonus + ability_modifier(getattr(sheet.abilityScores, enum_key(casting_ability)))


def strongest_save_dc_ability(sheet: CharacterSheet) -> AbilityType:
    return max(
        (AbilityType.STRENGTH, AbilityType.DEXTERITY),
        key=lambda ability: ability_modifier(getattr(sheet.abilityScores, enum_key(ability))),
    )


def roll_action_modifier(sheet: CharacterSheet, action: RollAction) -> int:
    if action.modifier == RollModifierType.CLASS_LEVEL:
        return sheet.characterClass.level + action.staticModifier
    if action.modifier == RollModifierType.PROFICIENCY_BONUS:
        return sheet.proficiencyBonus + action.staticModifier
    if action.modifier == RollModifierType.ABILITY_MODIFIER and action.modifierAbility is not None:
        return ability_modifier(getattr(sheet.abilityScores, enum_key(action.modifierAbility))) + action.staticModifier
    return action.staticModifier


def roll_action_modifier_label(action: RollAction) -> str:
    if action.modifier == RollModifierType.CLASS_LEVEL:
        return "Class Level"
    if action.modifier == RollModifierType.PROFICIENCY_BONUS:
        return "Proficiency"
    if action.modifier == RollModifierType.ABILITY_MODIFIER and action.modifierAbility is not None:
        return enum_label(action.modifierAbility)
    return "Modifier"


def resolve_roll_against_target(
    roll: RollPayload,
    target: CharacterSheet,
    source: CharacterSheet | None = None,
    effect_resolution: ResolvedCharacterEffect | None = None,
    *, target_modifiers_applied: bool = False,
) -> RollResolution:
    from dnd_board.rules.shared.character_effects import attack_hits

    if effect_resolution is None:
        if not target_modifiers_applied:
            roll = attack_roll_with_target_condition_modifiers(roll, target, source)
        if roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS:
            roll = attack_roll_with_critical_damage(roll, hit=attack_hits(roll, target.armorClass))
    target_conditions = list(target.conditions)
    adjusted_damage = 0
    damage_blocked_by_creature_type = False
    if roll.pendingEffect is not None and target_creature_type_matches(roll, target):
        from dnd_board.rules.shared.character_effects import effect_targets_only_source, execute_pending_character_effect

        if effect_targets_only_source(roll.pendingEffect) and target.id != roll.sheetId:
            target_hp = target.hp
            outcome = "has no effect; effect targets its source"
        else:
            effect_resolution = effect_resolution or execute_pending_character_effect(roll, target, source)
            target_hp = effect_resolution.hitPoints
            target_conditions = effect_resolution.conditions
            outcome = effect_resolution.outcome
    elif roll.pendingEffect is not None and not target_creature_type_matches(roll, target):
        target_hp = target.hp
        outcome = f"has no effect; target is not {creature_type_list_label(roll.targetCreatureTypes or [])}"
    elif roll.resolution == RollResolutionMode.ATTACK_VS_ARMOR_CLASS:
        roll = replace(roll, attackHit=attack_hits(roll, target.armorClass))
        outcome = "hits" if roll.attackHit else "misses"
        target_hp = target.hp
    elif roll.resolution == RollResolutionMode.APPLY_DAMAGE:
        if not target_creature_type_matches(roll, target):
            damage_blocked_by_creature_type = True
            target_hp = target.hp
            outcome = f"has no effect; target is not {creature_type_list_label(roll.targetCreatureTypes or [])}"
        else:
            adjusted_damage, outcome = resolved_damage_total_and_outcome(roll, target, source)
            remaining_damage = adjusted_damage
            next_temporary = max(0, target.hp.temporary - remaining_damage)
            remaining_damage = max(0, remaining_damage - target.hp.temporary)
            next_hp = max(0, target.hp.current - remaining_damage)
            target_hp = HitPoints(current=next_hp, max=target.hp.max, temporary=next_temporary)
    elif roll.resolution == RollResolutionMode.HEAL_SELF:
        next_hp = target.hp.current
        if not target.healingBlocked and ConditionType.DEAD not in target.conditions:
            next_hp = min(target.hp.max, next_hp + max(0, roll.total))
        target_hp = HitPoints(current=next_hp, max=target.hp.max, temporary=target.hp.temporary)
        outcome = "healing blocked" if target.healingBlocked else f"heals {next_hp - target.hp.current} hit points"
    elif roll.resolution == RollResolutionMode.APPLY_TEMPORARY_HIT_POINTS:
        rolled_temporary = max(0, roll.total)
        next_temporary = max(target.hp.temporary, rolled_temporary)
        target_hp = HitPoints(current=target.hp.current, max=target.hp.max, temporary=next_temporary)
        outcome = (
            f"gains {rolled_temporary} temporary hit points"
            if rolled_temporary >= target.hp.temporary
            else f"keeps {target.hp.temporary} temporary hit points"
        )
    else:
        target_hp = target.hp
        outcome = f"rolls {roll.total}"

    return RollResolution(
        id=f"resolution-{time_ns()}",
        roll=roll,
        targetSheetId=target.id,
        targetTokenId=target.tokenId,
        targetName=target.name,
        targetArmorClass=target.armorClass,
        targetHp=target_hp,
        targetConditions=target_conditions,
        outcome=outcome,
        createdAt=time_ns(),
        damageTaken=adjusted_damage,
        sheetUpdates=character_effect_sheet_updates(effect_resolution, target) if effect_resolution is not None else None,
    )


def character_effect_sheet_updates(
    resolution: ResolvedCharacterEffect,
    primary_target: CharacterSheet,
) -> list[CharacterStateUpdate]:
    from dnd_board.rules.shared.effects import EffectTarget

    updates: list[CharacterStateUpdate] = []
    for participant in resolution.participants:
        sheet = participant.sheet
        state = participant.state
        is_primary_target = sheet.id == primary_target.id
        changed = (
            state.hitPoints != sheet.hp
            or state.dyingResult is not None
            or state.conditions != sheet.conditions
            or state.suppressedConditions != sheet.suppressedConditions
            or state.damageResistances != sheet.damageResistances
            or state.damageVulnerabilities != sheet.damageVulnerabilities
            or state.damageImmunities != sheet.damageImmunities
            or state.ongoingEffects != sheet.ongoingEffects
        )
        if not is_primary_target and not changed:
            continue
        applied_effects = [
            applied for applied in resolution.appliedEffects
            if (
                (applied.bindings is None and is_primary_target)
                or (
                    applied.bindings is not None
                    and (
                        applied.bindings.sourceSheetId
                        if applied.effect.target == EffectTarget.SOURCE
                        else applied.bindings.targetSheetId
                    ) == sheet.id
                )
            )
        ]
        scheduled_effects = [
            active for active in resolution.scheduledEffects
            if active.targetSheetId == sheet.id
        ]
        updates.append(CharacterStateUpdate(
            sheetId=sheet.id,
            tokenId=sheet.tokenId,
            hp=state.hitPoints,
            dyingResult=state.dyingResult,
            conditions=state.conditions,
            damageResistances=state.damageResistances,
            damageVulnerabilities=state.damageVulnerabilities,
            damageImmunities=state.damageImmunities,
            appliedEffects=applied_effects or None,
            scheduledEffects=scheduled_effects or None,
            ongoingEffects=state.ongoingEffects if state.ongoingEffects != sheet.ongoingEffects else None,
            suppressedConditions=(
                state.suppressedConditions
                if state.suppressedConditions != sheet.suppressedConditions
                else None
            ),
        ))
    return updates


def _grapple_disadvantage(source: CharacterSheet, target: CharacterSheet) -> bool:
    from dnd_board.rules.shared.condition_effects import condition_ongoing_effects

    # A magical hand is a separate object. Even its caster is a different target.
    if source.handHolds:
        return True
    # Each hold exempts only its own grappler. An unbound condition remains manual.
    return any(
        hold.targetId == source.tokenId and hold.sourceId != target.tokenId
        for hold in source.grapples
    ) and any(
        condition == ConditionType.GRAPPLED
        for condition, _ in condition_ongoing_effects(source.conditions, source.suppressedConditions)
    )


def prone_for_attacks(target: CharacterSheet) -> bool:
    # Unconscious also imposes Prone, even on old sheets with only Unconscious recorded.
    if ConditionType.PRONE in target.suppressedConditions or ConditionType.PRONE in target.conditionImmunities:
        return False
    return ConditionType.PRONE in target.conditions or (
        ConditionType.UNCONSCIOUS in target.conditions
        and ConditionType.UNCONSCIOUS not in target.suppressedConditions
        and ConditionType.UNCONSCIOUS not in target.conditionImmunities
    )


def attack_needs_distance(target: CharacterSheet) -> bool:
    from dnd_board.rules.shared.condition_effects import critical_on_close_hit

    return prone_for_attacks(target) or critical_on_close_hit(target.conditions, target.suppressedConditions)


def attack_roll_with_target_condition_modifiers(
    roll: RollPayload,
    target: CharacterSheet,
    source: CharacterSheet | None = None,
) -> RollPayload:
    from dnd_board.rules.shared.character_effects import (
        CharacterEffectExecutionContext,
        active_ongoing_modifiers,
        applicable_character_modifiers,
    )
    from dnd_board.rules.shared.effects import CalculationType, EffectNodeId, ModifierOperation, ModifierScope

    if roll.resolution != RollResolutionMode.ATTACK_VS_ARMOR_CLASS:
        return roll
    from dnd_board.rules.shared.condition_effects import critical_on_close_hit

    close_critical = roll.withinFiveFeet and critical_on_close_hit(target.conditions, target.suppressedConditions)
    if roll.criticalOnHit != close_critical:
        roll = replace(roll, criticalOnHit=close_critical)
    advantage_conditions = unique_conditions([*(roll.advantageConditions or []), *condition_incoming_attack_advantage_conditions(target)])
    disadvantages = condition_incoming_attack_disadvantage_conditions(target)
    if prone_for_attacks(target):
        if roll.withinFiveFeet:
            advantage_conditions = unique_conditions([*advantage_conditions, ConditionType.PRONE])
        else:
            disadvantages.append(ConditionType.PRONE)
    if source is not None and _grapple_disadvantage(source, target):
        disadvantages.append(ConditionType.GRAPPLED)
    disadvantage_conditions = unique_conditions([*(roll.disadvantageConditions or []), *disadvantages])
    ongoing_entries = [
        (active.sourceLabel, modifier, target)
        for active, modifier in active_ongoing_modifiers(
            target,
            CalculationType.ATTACK_ROLL,
            scope=ModifierScope.AGAINST_OWNER,
        )
    ]
    if source is not None:
        ongoing_entries.extend(
            (active.sourceLabel, modifier, source)
            for active, modifier in active_ongoing_modifiers(
                source,
                CalculationType.ATTACK_ROLL,
                scope=ModifierScope.OWNER,
            )
        )
    applicable_ongoing_entries = [
        (label, modifier)
        for label, modifier, owner in ongoing_entries
        if CharacterEffectExecutionContext(
            roll,
            target,
            source,
            owner=owner,
        ).evaluate_predicates(EffectNodeId(()), modifier.predicates)
    ]
    target_passive_entries = applicable_character_modifiers(
        target,
        CalculationType.ATTACK_ROLL,
        ModifierScope.AGAINST_OWNER,
        roll,
        target,
        source,
    )
    passive_entries_with_owner = [
        (target, label, modifier)
        for label, modifier in target_passive_entries
    ]
    if source is not None:
        passive_entries_with_owner.extend(
            (source, label, modifier)
            for label, modifier in applicable_character_modifiers(
                source,
                CalculationType.ATTACK_ROLL,
                ModifierScope.OWNER,
                roll,
                target,
                source,
            )
        )
    passive_entries = [
        (label, modifier)
        for _owner, label, modifier in passive_entries_with_owner
    ]
    # A positive ruling includes senses that penetrate fog. See Invisibility
    # alone removes only Invisible, never the independent Blinded modifiers.
    sight = roll.defenderSeesAttacker
    concealment = {ConditionType.INVISIBLE, ConditionType.HEAVILY_OBSCURED}
    if sight is True:
        advantage_conditions = [c for c in advantage_conditions if c not in concealment]
    elif ConditionType.SEE_INVISIBILITY in target.conditions and ConditionType.SEE_INVISIBILITY not in target.suppressedConditions:
        advantage_conditions = [c for c in advantage_conditions if c != ConditionType.INVISIBLE]
    if roll.targetSight == "seen" or roll.attackKind == AttackKind.OPPORTUNITY:
        disadvantage_conditions = [c for c in disadvantage_conditions if c not in concealment]
    elif roll.sourceConditions and ConditionType.SEE_INVISIBILITY in roll.sourceConditions:
        disadvantage_conditions = [c for c in disadvantage_conditions if c != ConditionType.INVISIBLE]
    modifier_breakdown = [
        *roll.modifierBreakdown,
        *target_incoming_attack_modifier_breakdown(target, roll, source),
        *[
            RollModifierBreakdown(label, 0, modifier.description)
            for label, modifier in [*applicable_ongoing_entries, *passive_entries]
            if modifier.operation in {ModifierOperation.ADVANTAGE, ModifierOperation.DISADVANTAGE}
        ],
        *[
            _attack_modifier_amount(owner, label, modifier)
            for owner, label, modifier in passive_entries_with_owner
            if modifier.operation in {ModifierOperation.ADD, ModifierOperation.SUBTRACT}
        ],
    ]
    modifier = sum(part.value for part in modifier_breakdown)
    # This ruling belongs only to the current attack against this defender.
    if roll.attackHelp and not any(m.source == "Help" for m in modifier_breakdown):
        modifier_breakdown.append(RollModifierBreakdown("Help", 0, "Advantage"))
    dodge = target.dodging and sight is True
    unseen_target = roll.targetSight in ("unseen", "absent")
    if dodge:
        modifier_breakdown.append(RollModifierBreakdown("Dodge", 0, "Disadvantage"))
    elif sight is False:
        modifier_breakdown.append(RollModifierBreakdown("Unseen attacker", 0, "Advantage"))
    nearby = roll.nearbyEnemy and (roll.attackRange == AttackRangeType.RANGED
                                   or roll.attackType == AttackActionType.THROWN_WEAPON)
    if nearby and not any(m.source == "Nearby enemy" for m in modifier_breakdown):
        modifier_breakdown.append(RollModifierBreakdown("Nearby enemy", 0, "Disadvantage on ranged attacks"))
    if unseen_target:
        modifier_breakdown.append(RollModifierBreakdown("Unseen target", 0, "Disadvantage"))
    ongoing_advantage = any(
        modifier.operation == ModifierOperation.ADVANTAGE
        for _label, modifier in applicable_ongoing_entries
    )
    ongoing_disadvantage = any(
        modifier.operation == ModifierOperation.DISADVANTAGE
        for _label, modifier in applicable_ongoing_entries
    )
    passive_advantage = any(
        modifier.operation == ModifierOperation.ADVANTAGE
        for _label, modifier in passive_entries
    )
    passive_disadvantage = any(
        modifier.operation == ModifierOperation.DISADVANTAGE
        for _label, modifier in passive_entries
    )
    if (
        advantage_conditions == (roll.advantageConditions or [])
        and disadvantage_conditions == (roll.disadvantageConditions or [])
        and modifier_breakdown == roll.modifierBreakdown
        and not ongoing_advantage
        and not ongoing_disadvantage
        and not passive_advantage
        and not passive_disadvantage
    ):
        return roll
    # Preserve late reactions when recalculating a targeted attack. Prior
    # condition flags can drop out when the other party sees through invisibility.
    retained_advantage = roll.d20Advantage and not (set(roll.advantageConditions or []) - set(advantage_conditions))
    retained_disadvantage = roll.d20Disadvantage and not (set(roll.disadvantageConditions or []) - set(disadvantage_conditions))
    positive, negative = d20_sources(
        roll.attackHelp or sight is False or bool(advantage_conditions or retained_advantage) or ongoing_advantage or passive_advantage,
        bool(disadvantage_conditions or roll.disadvantageSources or retained_disadvantage)
        or ongoing_disadvantage or passive_disadvantage or dodge or unseen_target or nearby,
        roll.circumstance,
    )
    dice, die_roll, die = resolve_d20_dice(positive, negative, roll.dice)
    return replace(
        roll,
        dice=dice,
        die=die,
        d20Advantage=positive,
        d20Disadvantage=negative,
        modifier=modifier,
        modifierBreakdown=modifier_breakdown,
        total=die_roll + modifier,
        advantageConditions=advantage_conditions or None,
        disadvantageConditions=disadvantage_conditions or None,
    )


def _attack_modifier_amount(sheet: CharacterSheet, label: str, modifier: Modifier) -> RollModifierBreakdown:
    from dnd_board.rules.shared.effects import AmountCalculation, CalculatedAmount

    amount = modifier.amount
    value = condition_modifier_amount(sheet, amount)
    if isinstance(amount, CalculatedAmount) and amount.calculation == AmountCalculation.SOURCE_PROFICIENCY_BONUS:
        value = sheet.proficiencyBonus * amount.multiplier
    return _rolled_modifier(label, modifier, value)


def reapply_damage_minimum(roll: RollPayload | RollDamageComponent):
    """Undo the previous floor adjustment before applying it to the new dice."""
    for index, entry in enumerate(roll.modifierBreakdown):
        if entry.minimumDamage is None:
            continue
        raw_total = roll.total - entry.value
        adjustment = max(0, entry.minimumDamage - raw_total)
        parts = list(roll.modifierBreakdown)
        parts[index] = replace(entry, value=adjustment)
        return replace(roll, modifierBreakdown=parts, total=raw_total + adjustment,
                       modifier=roll.modifier - entry.value + adjustment)
    return roll


def attack_roll_with_critical_damage(roll: RollPayload, *, hit: bool = False) -> RollPayload:
    if (
        roll.resolution != RollResolutionMode.ATTACK_VS_ARMOR_CLASS
        or not roll.damageComponents
        or roll.pendingEffect is None
    ):
        return roll
    from dnd_board.rules.shared.character_effects import attack_scores_critical

    if not attack_scores_critical(roll, hit=hit):
        return roll
    components = []
    amount_inputs = list(roll.effectInputs.amounts) if roll.effectInputs is not None else []
    for component in roll.damageComponents:
        critical_dice = [random.randint(1, component.diceType.value) for _ in component.dice]
        # Bonus damage may use a different die from the base attack, including
        # attacks with no base die. Flat adjustments and reductions apply once.
        extras = []
        for part in component.modifierBreakdown:
            if not part.dice or part.diceType is None or part.subtract:
                continue
            dice = [random.randint(1, part.diceType.value) for _ in part.dice]
            extras.append(replace(part, source=f"{part.source} critical", value=sum(dice), dice=dice))
        bonus = sum(part.value for part in extras)
        critical_component = replace(
            component,
            dice=[*component.dice, *critical_dice],
            die=dice_formula(len(component.dice) * 2, component.diceType) if component.dice else component.die,
            modifier=component.modifier + bonus,
            modifierBreakdown=[*component.modifierBreakdown, *extras],
            total=component.total + sum(critical_dice) + bonus,
        )
        critical_component = reapply_damage_minimum(critical_component)
        components.append(critical_component)
        if component.effectNodeIds:
            from dnd_board.rules.shared.effects import EffectAmountInput

            amount_inputs = [entry for entry in amount_inputs if entry.effectNodeId not in component.effectNodeIds]
            amount_inputs.extend(EffectAmountInput(node_id, critical_component.total) for node_id in component.effectNodeIds)

    return replace(
        roll,
        damageComponents=components,
        effectInputs=replace(roll.effectInputs, amounts=amount_inputs) if roll.effectInputs is not None else None,
        criticalHit=True,
    )


def target_incoming_attack_modifier_breakdown(
    target: CharacterSheet,
    roll: RollPayload | None = None,
    source: CharacterSheet | None = None,
) -> list[RollModifierBreakdown]:
    from dnd_board.rules.shared.character_effects import CharacterEffectExecutionContext, active_ongoing_modifiers
    from dnd_board.rules.shared.condition_effects import condition_modifiers
    from dnd_board.rules.shared.effects import AmountCalculation, CalculatedAmount, CalculationType, EffectNodeId, FixedAmount, ModifierOperation, ModifierScope

    entries = [
        (enum_label(condition), modifier)
        for condition, modifier in condition_modifiers(
            target.conditions,
            CalculationType.ATTACK_ROLL,
            scope=ModifierScope.AGAINST_OWNER,
            explicit_suppressions=target.suppressedConditions,
        )
    ] + [
        (active.sourceLabel, modifier)
        for active, modifier in active_ongoing_modifiers(target, CalculationType.ATTACK_ROLL, scope=ModifierScope.AGAINST_OWNER)
        if roll is None or CharacterEffectExecutionContext(
            roll,
            target,
            source,
            owner=target,
        ).evaluate_predicates(EffectNodeId(()), modifier.predicates)
    ]
    breakdown: list[RollModifierBreakdown] = []
    for source_label, modifier in entries:
        if modifier.operation not in {ModifierOperation.ADD, ModifierOperation.SUBTRACT}:
            continue
        value = modifier.amount.value if isinstance(modifier.amount, FixedAmount) else 0
        if (
            isinstance(modifier.amount, CalculatedAmount)
            and modifier.amount.calculation == AmountCalculation.SOURCE_PROFICIENCY_BONUS
        ):
            value = target.proficiencyBonus * modifier.amount.multiplier
        breakdown.append(_rolled_modifier(source_label, modifier, value))
    return breakdown


def unique_conditions(conditions: list[ConditionType]) -> list[ConditionType]:
    return list(dict.fromkeys(conditions))


def resolved_damage_total_and_outcome(roll: RollPayload, target: CharacterSheet, source: CharacterSheet | None = None) -> tuple[int, str]:
    save_halved = bool(roll.damageSaveSucceeded and roll.damageSaveOutcome == SpellSaveOutcome.HALF_DAMAGE)
    divisor = 2 if save_halved else 1
    outcomes = []
    total = 0
    applied = False
    for part in roll.damageComponents or [roll]:
        reduction = active_damage_reduction_roll(part.damageType, target)
        trait = spell_damage_trait(source, part.damageType) if roll.source.section == SheetSectionType.SPELLS else None
        ignores = trait.ignoresResistance if trait is not None else False
        amount, extra = damage_with_coating(
            max(0, part.total) // divisor, part.damageType, target, reduction, ignores, applied,
        )
        applied = applied or bool(extra)
        total += amount
        describe = damage_component_outcome if roll.damageComponents else damage_outcome
        raw = part.total + (extra.bonus if extra else 0)
        outcomes.append(describe(raw, amount, part.damageType, target, reduction, save_halved,
                                 ignores_resistance=ignores) + (extra.outcome() if extra else ""))
    if not roll.damageComponents:
        return total, outcomes[0]
    return total, f"deals {total} damage ({'; '.join(outcomes)})"


def damage_with_coating(amount: int, kind: DamageType | None, target: CharacterSheet, reduction: int,
                        ignores_resistance: bool, applied: bool) -> tuple[int, DamageCoating | None]:
    # Check the trigger without the bonus. Reuse the same reduction roll, then
    # mitigate the combined amount once. Never create a second damage event.
    base = damage_after_defenses(amount, kind, target, reduction, ignores_resistance=ignores_resistance)
    coating = target.coating
    if applied or not base or not coating or kind != coating.damageType:
        return base, None
    combined = damage_after_defenses(amount + coating.bonus, kind, target, reduction,
                                      ignores_resistance=ignores_resistance)
    return combined, coating


def target_creature_type_matches(roll: RollPayload, target: CharacterSheet) -> bool:
    return not roll.targetCreatureTypes or bool(set(roll.targetCreatureTypes).intersection(target.creatureTypes))


def creature_type_list_label(creature_types: list[CreatureType]) -> str:
    labels = [enum_label(creature_type) for creature_type in creature_types]
    if not labels:
        return "a valid creature type"
    if len(labels) == 1:
        return labels[0]
    if len(labels) == 2:
        return f"{labels[0]} or {labels[1]}"
    return f"{', '.join(labels[:-1])}, or {labels[-1]}"


def condition_immunity_blocks(target: CharacterSheet, condition: ConditionType) -> bool:
    from dnd_board.rules.shared.condition_effects import prevented_conditions

    return condition in target.conditionImmunities or condition in prevented_conditions(target.conditions, target.suppressedConditions)


def spell_damage_trait(source: CharacterSheet | None, damage_type: DamageType | None) -> SpellDamageTrait | None:
    return next((trait for trait in source.spellDamageTraits if trait.damageType == damage_type), None) if source is not None else None


def damage_after_defenses(damage: int, damage_type: DamageType | None, target: CharacterSheet, damage_reduction: int = 0, *, ignores_resistance: bool = False) -> int:
    if damage_type is None:
        return damage
    if damage_type in target.damageImmunities:
        return 0
    adjusted = max(0, damage - damage_reduction)
    if not ignores_resistance and damage_type in effective_damage_resistances(target):
        adjusted //= 2
    if damage_type in target.damageVulnerabilities:
        adjusted *= 2
    return adjusted


def effective_damage_resistances(target: CharacterSheet) -> set[DamageType]:
    # Environmental resistance belongs to the recipient at resolution. Keep it
    # out of the editable defenses so surfacing never modifies another grant.
    resistances = set(effective_damage_resistance_list(target))
    if target.underwater:
        resistances.add(DamageType.FIRE)
    return resistances


def effective_damage_resistance_list(target: CharacterSheet) -> list[DamageType]:
    from dnd_board.rules.shared.condition_effects import condition_damage_resistances

    resistances = set(target.damageResistances)
    ordered_resistances = list(target.damageResistances)
    for damage_type in condition_damage_resistances(target.conditions, target.suppressedConditions):
        resistances.add(damage_type)
        if damage_type not in ordered_resistances:
            ordered_resistances.append(damage_type)
    return [damage_type for damage_type in ordered_resistances if damage_type in resistances]


def active_damage_reduction_roll(damage_type: DamageType | None, target: CharacterSheet) -> int:
    if damage_type is None or damage_type not in active_damage_reduction_types(target):
        return 0
    return random.randint(1, 4)


def active_damage_reduction_types(target: CharacterSheet) -> set[DamageType]:
    return {DAMAGE_RESISTANCE_CONDITIONS[condition] for condition in target.conditions if condition in DAMAGE_RESISTANCE_CONDITIONS}


def damage_outcome(raw_damage: int, adjusted_damage: int, damage_type: DamageType | None, target: CharacterSheet, damage_reduction: int = 0, save_halved: bool = False, damage_reduction_label: str | None = None, *, ignores_resistance: bool = False) -> str:
    ignored_resistance = ignores_resistance and damage_type in effective_damage_resistances(target) if damage_type is not None else False
    if (adjusted_damage == raw_damage and not save_halved and not ignored_resistance) or damage_type is None:
        return f"deals {adjusted_damage} damage"
    damage_label = enum_label(damage_type)
    if damage_type in target.damageImmunities:
        return f"deals 0 damage after {damage_label} immunity"
    adjustments = []
    if save_halved:
        adjustments.append("successful save")
    if damage_reduction:
        adjustments.append(
            f"{damage_reduction_label or f'Resistance {damage_label}'} reduces damage by {damage_reduction}"
        )
    if ignored_resistance:
        adjustments.append(f"ignoring {damage_label} resistance")
    if not ignores_resistance and damage_type in effective_damage_resistances(target):
        adjustments.append(f"{damage_label} resistance")
    if damage_type in target.damageVulnerabilities:
        adjustments.append(f"{damage_label} vulnerability")
    return f"deals {adjusted_damage} damage after {', '.join(adjustments)}"


def damage_component_outcome(
    raw_damage: int,
    adjusted_damage: int,
    damage_type: DamageType,
    target: CharacterSheet,
    damage_reduction: int = 0,
    save_halved: bool = False,
    ignores_resistance: bool = False,
) -> str:
    damage_label = enum_label(damage_type)
    ignored_resistance = ignores_resistance and damage_type in effective_damage_resistances(target)
    if adjusted_damage == raw_damage and not save_halved and not ignored_resistance:
        return f"{damage_label} {adjusted_damage}"
    if damage_type in target.damageImmunities:
        return f"{damage_label} 0 after immunity"
    adjustments = []
    if save_halved:
        adjustments.append("successful save")
    if damage_reduction:
        adjustments.append(f"Resistance {damage_label} reduces damage by {damage_reduction}")
    if ignored_resistance:
        adjustments.append("ignoring resistance")
    if not ignores_resistance and damage_type in effective_damage_resistances(target):
        adjustments.append("resistance")
    if damage_type in target.damageVulnerabilities:
        adjustments.append("vulnerability")
    return f"{damage_label} {adjusted_damage} after {', '.join(adjustments)}"


def saving_throw_total(target: CharacterSheet, ability: AbilityType) -> int:
    saving_throw = next((save for save in target.savingThrows if save.ability == ability), None)
    ability_score = getattr(target.abilityScores, enum_key(ability))
    total = random.randint(1, 20) + ability_modifier(ability_score)
    if saving_throw is not None and saving_throw.proficient:
        total += target.proficiencyBonus
    return total


def apply_condition_outcomes(current_conditions: list[ConditionType], outcomes: list[str]) -> list[ConditionType]:
    next_conditions = list(current_conditions)
    for condition in ConditionType:
        if any(f"gains {enum_label(condition)}" in outcome for outcome in outcomes) and condition not in next_conditions:
            next_conditions.append(condition)
    from dnd_board.rules.shared.condition_effects import normalize_conditions

    return normalize_conditions(next_conditions)


def generated_ability_scores(seed: str) -> AbilityScores:
    rng = random.Random(seed)
    return AbilityScores(
        strength=rng.randint(8, 15),
        dexterity=rng.randint(8, 15),
        constitution=rng.randint(8, 15),
        intelligence=rng.randint(8, 15),
        wisdom=rng.randint(8, 15),
        charisma=rng.randint(8, 15),
    )


def generated_max_hp(seed: str, ability_scores: AbilityScores) -> int:
    rng = random.Random(f"{seed}:hp")
    return max(1, rng.randint(8, 24) + ability_modifier(ability_scores.constitution))


def ability_modifier(score: int) -> int:
    return (score - 10) // 2


def proficiency_bonus_for_level(level: int) -> int:
    return 2 + max(0, min(19, level - 1)) // 4


def base_armor_class(
    sheet_config: PartyMemberSheet | None,
    equipment: list[EquipmentItem],
    dexterity_modifier: int,
    *,
    shield_trained: bool = True,
) -> int:
    shield_bonus = equipped_shield_bonus(equipment, shield_trained=shield_trained)
    if sheet_config and sheet_config.armorClass is not None:
        return sheet_config.armorClass - (
            equipped_shield_bonus(equipment) if not shield_trained else 0
        )

    worn_armor = next((item for item in equipment if item.itemType == EquipmentType.ARMOR and item.slot == EquipmentSlot.ARMOR), None)
    if worn_armor is not None and worn_armor.armorClass > 0:
        armor_class = armor_item_class(worn_armor, dexterity_modifier)
        return armor_class + shield_bonus
    return 10 + dexterity_modifier + shield_bonus


def armor_item_class(item: EquipmentItem, dexterity_modifier: int) -> int:
    if item.armorCategory == ArmorCategory.HEAVY:
        return item.armorClass
    if item.armorCategory == ArmorCategory.MEDIUM:
        return item.armorClass + min(2, dexterity_modifier)
    return item.armorClass + dexterity_modifier


def ability_modifier_map(ability_scores: AbilityScores) -> dict[str, int]:
    return {enum_key(ability): ability_modifier(getattr(ability_scores, enum_key(ability))) for ability in ABILITY_NAMES}


def ability_scores_after_adjustments(
    base_scores: AbilityScores,
    adjustments: Iterable[AbilityScoreAdjustment],
) -> AbilityScores:
    from dnd_board.rules.shared.effects import adjusted_ability_score

    scores = replace(base_scores)
    for adjustment in adjustments:
        ability_key = enum_key(adjustment.ability)
        setattr(scores, ability_key, adjusted_ability_score(getattr(scores, ability_key), adjustment))
    return scores


def apply_ongoing_ability_score_adjustments(
    sheet: CharacterSheet,
    *,
    adjust_armor_class: bool = True,
) -> CharacterSheet:
    adjustments = [
        adjustment
        for active in sheet.ongoingEffects
        for adjustment in active.effect.abilityScoreAdjustments
    ]
    if not adjustments:
        return sheet

    original_modifiers = sheet.abilityModifiers
    adjusted_scores = ability_scores_after_adjustments(sheet.abilityScores, adjustments)
    adjusted_modifiers = ability_modifier_map(adjusted_scores)

    dexterity_key = enum_key(AbilityType.DEXTERITY)
    dexterity_delta = adjusted_modifiers[dexterity_key] - original_modifiers[dexterity_key]
    if adjust_armor_class and dexterity_delta:
        sheet.armorClass += (
            base_armor_class(None, sheet.equipment, adjusted_modifiers[dexterity_key])
            - base_armor_class(None, sheet.equipment, original_modifiers[dexterity_key])
        )
    sheet.initiativeBonus += dexterity_delta
    sheet.abilityScores = adjusted_scores
    sheet.abilityModifiers = adjusted_modifiers
    sheet.savingThrows = build_saving_throws(
        adjusted_modifiers,
        {saving_throw.ability for saving_throw in sheet.savingThrows if saving_throw.proficient},
        sheet.proficiencyBonus,
    )
    skill_proficiencies = {skill.name: skill.proficiency for skill in sheet.skills}
    sheet.skills = build_skills(adjusted_modifiers, skill_proficiencies, sheet.proficiencyBonus)
    sheet.passiveChecks = build_passive_checks(adjusted_modifiers, skill_proficiencies, sheet.proficiencyBonus)
    return sheet


def ongoing_effect_abilities(sheet: CharacterSheet) -> list[SheetAbility]:
    from dnd_board.rules.shared.weapon_effects import mechanics_bound_to_selections

    return [
        SheetAbility(
            id=enum_key(action.id),
            name=action.label,
            source=active.sourceLabel,
            activation=action.activation,
            description=action.description,
            mechanics=mechanics_bound_to_selections(
                action.mechanics,
                active.bindings,
                action.selectionExclusions,
            ),
        )
        for active in sheet.ongoingEffects
        for action in active.effect.grantedActions
    ]


def build_saving_throws(ability_modifiers: dict[str, int], proficient_abilities: set[AbilityType], proficiency_bonus: int) -> list[SavingThrowBonus]:
    return [
        SavingThrowBonus(
            ability=ability,
            proficient=ability in proficient_abilities,
            modifier=ability_modifiers[enum_key(ability)] + (proficiency_bonus if ability in proficient_abilities else 0),
        )
        for ability in ABILITY_NAMES
    ]


def build_skills(ability_modifiers: dict[str, int], skill_proficiencies: dict[str, ProficiencyLevel], proficiency_bonus: int) -> list[SkillBonus]:
    skills = []
    for skill, ability in SKILL_ABILITIES.items():
        training = skill_proficiencies.get(skill, ProficiencyLevel.NONE)
        modifier = ability_modifiers[enum_key(ability)] + skill_proficiency_bonus(training, proficiency_bonus)
        skills.append(SkillBonus(
            name=skill, ability=ability, proficiency=training,
            modifier=modifier, passive=10 + modifier,
        ))
    return skills


def refresh_passive_perception(sheet: CharacterSheet, pace_mode: CircumstanceMode | None = None) -> None:
    """Recompute from training after room conditions and suppressions are known."""
    key = enum_key(SkillType.PERCEPTION)
    perception = next(skill for skill in sheet.skills if skill.name == key)
    from dnd_board.rules.equipment import check_advantages
    from dnd_board.rules.shared.condition_effects import unaware_of_surroundings

    sheet.unaware = unaware_of_surroundings(sheet.conditions, [*sheet.suppressedConditions, *sheet.conditionImmunities])
    if sheet.unaware:
        perception.passive = sheet.obscuredPassive = sheet.hearingPassive = None
        sheet.passiveChecks.pop(key, None)
        return

    advantage = bool(condition_ability_check_advantage_conditions(sheet, AbilityType.WISDOM)
                     or check_advantages(sheet, AbilityType.WISDOM, SkillType.PERCEPTION))
    disadvantage = bool(condition_ability_check_disadvantage_conditions(sheet, AbilityType.WISDOM))
    advantage |= pace_mode == CircumstanceMode.ADVANTAGE
    disadvantage |= pace_mode == CircumstanceMode.DISADVANTAGE
    disadvantage |= bool(sheet.weather and sheet.weather.perception_penalty)
    sheet.obscuredPassive = None if sheet.blinded else 10 + perception.modifier - (0 if advantage else 5)
    perception.passive = 10 + perception.modifier + 5 * (int(advantage) - int(disadvantage))
    sheet.hearingPassive = None if sheet.deafened else perception.passive
    sheet.passiveChecks[key] = perception.passive


def build_passive_checks(ability_modifiers: dict[str, int], skill_proficiencies: dict[str, ProficiencyLevel], proficiency_bonus: int) -> dict[str, int]:
    skills = build_skills(ability_modifiers, skill_proficiencies, proficiency_bonus)
    passive_skill_keys = {enum_key(SkillType.PERCEPTION), enum_key(SkillType.INVESTIGATION), enum_key(SkillType.INSIGHT)}
    return {skill.name: skill.passive for skill in skills if skill.name in passive_skill_keys}


def skill_proficiency_bonus(
    level: ProficiencyLevel | None, bonus: int, adjustments: Iterable[ProficiencyAdjustment] = (),
) -> int:
    if level == ProficiencyLevel.EXPERTISE:
        adjustments = (*adjustments, ProficiencyAdjustment.DOUBLE)
    return adjusted_proficiency(
        bonus, proficient=level in (ProficiencyLevel.PROFICIENT, ProficiencyLevel.EXPERTISE),
        adjustments=adjustments,
    )


def proficiency_multiplier(level: ProficiencyLevel | None) -> int:
    return skill_proficiency_bonus(level, 1)


def default_save_proficiencies(classes: list[CharacterClassLevel]) -> list[AbilityType]:
    primary = classes[0].name if classes else None
    proficiencies: list[AbilityType] = []
    if any(c.name == ClassType.MONK and c.level >= 14 for c in classes):
        return list(AbilityType)
    if primary == ClassType.MONK:
        proficiencies.extend([AbilityType.STRENGTH, AbilityType.DEXTERITY])
    if primary in (ClassType.FIGHTER, ClassType.BARBARIAN):
        proficiencies.extend([AbilityType.STRENGTH, AbilityType.CONSTITUTION])
    if primary == ClassType.ROGUE:
        proficiencies.extend([AbilityType.DEXTERITY, AbilityType.INTELLIGENCE])
    if primary == ClassType.WIZARD:
        proficiencies.extend([AbilityType.INTELLIGENCE, AbilityType.WISDOM])
    if any(character_class.name == ClassType.ROGUE and character_class.level >= 15 for character_class in classes):
        proficiencies.extend([AbilityType.WISDOM, AbilityType.CHARISMA])
    return list(dict.fromkeys(proficiencies))


def default_attacks(kind: TokenKind) -> list[AttackAction]:
    from dnd_board.rules.shared.effects import ApplyEffect, AttackRoll, AttackRollEffect, AttackRollType, DamageEffect, DiceAmount, FeatureMechanics

    return [
        AttackAction(
            id="main-hand",
            placeholder=True,
            name="Main Hand" if kind == TokenKind.CHARACTER else "Strike",
            ability=AbilityType.STRENGTH,
            damageDiceCount=1,
            damageDiceType=DiceType.D8,
            properties=[],
            mechanics=(
                FeatureMechanics(
                    activatedEffects=[AttackRollEffect(
                        attack=AttackRoll(AttackRollType.WEAPON, ability=AbilityType.STRENGTH),
                        onHit=ApplyEffect(DamageEffect(DiceAmount(1, DiceType.D8), DamageType.SLASHING)),
                    )]
                )
                if kind == TokenKind.ASSET
                else None
            ),
        )
    ]


def default_resources(classes: list[CharacterClassLevel], ability_scores: AbilityScores | None = None, feats: list[SheetFeature] | None = None, proficiency_bonus: int = 2) -> list[ResourceTracker]:
    from dnd_board.rules.classes.fighter.archetypes import fighter_subclass_resources
    from dnd_board.rules.classes.fighter.base import fighter_resources
    from dnd_board.rules.classes.rogue.archetypes import rogue_subclass_resources
    from dnd_board.rules.classes.rogue.base import rogue_resources
    from dnd_board.rules.classes.wizard.archetypes import wizard_subclass_resources
    from dnd_board.rules.classes.wizard.base import wizard_resources
    from dnd_board.rules.feats import feat_resources
    from dnd_board.rules.shared.combat_superiority import combat_superiority_resource

    resources = [
        *fighter_resources(classes),
        *fighter_subclass_resources(classes, ability_scores),
        *rogue_resources(classes),
        *rogue_subclass_resources(classes, ability_scores),
        *wizard_resources(classes),
        *wizard_subclass_resources(classes),
        *feat_resources(classes, feats, proficiency_bonus),
        *hit_die_resources(classes),
    ]
    superiority_dice = combat_superiority_resource(classes)
    if superiority_dice is not None:
        resources.append(superiority_dice)
    return resources


HIT_DIE_RESOURCES: dict[int, ResourceId] = {
    6: ResourceId.HIT_DIE_D6,
    8: ResourceId.HIT_DIE_D8,
    10: ResourceId.HIT_DIE_D10,
    12: ResourceId.HIT_DIE_D12,
}


def hit_die_resources(classes: list[CharacterClassLevel]) -> list[ResourceTracker]:
    counts: dict[ResourceId, int] = {}
    for character_class in classes:
        resource_id = HIT_DIE_RESOURCES.get(CLASS_HIT_DICE[character_class.name])
        if resource_id is not None:
            counts[resource_id] = counts.get(resource_id, 0) + character_class.level
    return [
        ResourceTracker(
            id=enum_key(resource_id),
            name=resource_id.value,
            currentUses=count,
            maxUses=count,
            activation=TimeEconomy.SPECIAL,
            description="Spend during a Short Rest to regain Hit Points, or as required by a feature.",
            resource=resource_id,
        )
        for resource_id, count in counts.items()
    ]


def with_heroic_inspiration_resource(resources: list[ResourceTracker], kind: TokenKind) -> list[ResourceTracker]:
    if kind != TokenKind.CHARACTER or any(resource.resource == ResourceId.HEROIC_INSPIRATION for resource in resources):
        return resources
    return [*resources, ResourceTracker(
        id=enum_key(ResourceId.HEROIC_INSPIRATION),
        name=ResourceId.HEROIC_INSPIRATION.value,
        currentUses=0,
        maxUses=1,
        activation=TimeEconomy.SPECIAL,
        description="Spend to reroll one die immediately after rolling it; use the new roll.",
        resource=ResourceId.HEROIC_INSPIRATION,
    )]


def with_hit_die_resources(resources: list[ResourceTracker], classes: list[CharacterClassLevel]) -> list[ResourceTracker]:
    expected = {resource.resource: resource for resource in hit_die_resources(classes)}
    result: list[ResourceTracker] = []
    # Authored sheets can supply one tracker per class for the same die size.
    spent: dict[ResourceId, int] = {}
    for row in resources:
        if row.resource in expected:
            spent[row.resource] = spent.get(row.resource, 0) + max(0, row.maxUses - row.currentUses)
    for resource in resources:
        if resource.kind != ResourceKind.HIT_DIE:
            result.append(resource)
            continue
        pool = expected.pop(resource.resource, None)
        if pool is not None:
            result.append(replace(pool, currentUses=max(0, pool.maxUses - spent[resource.resource])))
    result.extend(expected.values())
    return result


def resource_roll_abilities(resources: list[ResourceTracker]) -> list[SheetAbility]:
    abilities: list[SheetAbility] = []
    for resource in resources:
        for action in resource.rollActions or []:
            abilities.append(
                SheetAbility(
                    id=enum_key(action.id),
                    name=enum_label(action.name),
                    source=action.source or resource.source or resource.name,
                    activation=action.activation or resource.activation,
                    description=action.description or dice_formula(action.diceCount, action.diceType),
                    resourceId=resource.resource,
                    rollActions=[action],
                )
            )
    return abilities


def apply_resource_overrides(resources: list[ResourceTracker], overrides: dict[str, int]) -> list[ResourceTracker]:
    return [
        ResourceTracker(
            id=resource.id,
            name=resource.name,
            currentUses=clamp_int(overrides.get(resource.id, resource.currentUses), 0, resource.maxUses),
            maxUses=resource.maxUses,
            activation=resource.activation,
            description=resource.description,
            rollActions=resource.rollActions,
            source=resource.source,
            spellSlotLevel=resource.spellSlotLevel,
            mechanics=resource.mechanics,
            resource=resource.resource,
            kind=resource.kind,
            recoveries=resource.recoveries,
        )
        for resource in resources
    ]


def apply_equipment_slot_overrides(equipment: list[EquipmentItem], overrides: dict[str, EquipmentSlot]) -> list[EquipmentItem]:
    return [
        replace(item, slot=overrides.get(item.id, item.slot),
                equipped=overrides.get(item.id, item.slot) != EquipmentSlot.CARRIED)
        for item in equipment
    ]


def default_features(classes: list[CharacterClassLevel]) -> list[SheetFeature]:
    from dnd_board.rules.classes.fighter.base import fighter_features
    from dnd_board.rules.classes.rogue.base import rogue_features
    from dnd_board.rules.classes.wizard.base import wizard_features

    from dnd_board.rules.martial_defenses import martial_features

    return [*fighter_features(classes), *rogue_features(classes), *wizard_features(classes), *martial_features(classes)]


def default_feat_abilities(
    classes: list[CharacterClassLevel],
    feats: list[SheetFeature] | None = None,
) -> list[SheetAbility]:
    from dnd_board.rules.feats import feat_abilities

    return feat_abilities(classes, feats)


def default_feat_speed_bonus(feats: list[SheetFeature]) -> int:
    from dnd_board.rules.feats import feat_speed_bonus

    return feat_speed_bonus(feats)


def default_feat_initiative_bonus(feats: list[SheetFeature], proficiency_bonus: int) -> int:
    from dnd_board.rules.feats import feat_initiative_bonus

    return feat_initiative_bonus(feats, proficiency_bonus)


def default_feat_armor_class_bonus(
    feats: list[SheetFeature],
    equipment: list[EquipmentItem],
    ability_scores: AbilityScores,
) -> int:
    from dnd_board.rules.feats import selected_general_feat_modifiers
    from dnd_board.rules.shared.effects import CalculationType, ModifierOperation, ModifierScope

    sheet = SimpleNamespace(equipment=equipment, abilityScores=ability_scores)
    return sum(
        condition_modifier_amount(sheet, modifier.amount)
        for _definition, modifier in selected_general_feat_modifiers(feats, CalculationType.ARMOR_CLASS)
        if modifier.scope == ModifierScope.OWNER
        and modifier.operation == ModifierOperation.ADD
        and static_owner_modifier_applies(sheet, modifier.predicates)
    )


def default_subclass_abilities(classes: list[CharacterClassLevel]) -> list[SheetAbility]:
    from dnd_board.rules.classes.fighter.archetypes import fighter_subclass_abilities
    from dnd_board.rules.classes.rogue.archetypes import rogue_subclass_abilities
    from dnd_board.rules.classes.rogue.base import rogue_abilities
    from dnd_board.rules.classes.wizard.archetypes import wizard_subclass_abilities

    return [*fighter_subclass_abilities(classes), *rogue_abilities(classes), *rogue_subclass_abilities(classes), *wizard_subclass_abilities(classes)]


def default_spells(classes: list[CharacterClassLevel]) -> list[SpellEntry]:
    from dnd_board.rules.classes.fighter.archetypes import fighter_subclass_spells
    from dnd_board.rules.classes.rogue.archetypes import rogue_subclass_spells

    return [*fighter_subclass_spells(classes), *rogue_subclass_spells(classes)]


def default_spellcasting_spells(classes: list[CharacterClassLevel], spells: list[SpellEntry]) -> list[SpellEntry]:
    from dnd_board.rules.classes.fighter.archetypes import normalized_spellcasting_spells
    from dnd_board.rules.classes.rogue.archetypes import normalized_arcane_trickster_spells

    return normalized_arcane_trickster_spells(classes, normalized_spellcasting_spells(classes, spells))


def hydrated_spell_entries(spells: list[SpellEntry]) -> list[SpellEntry]:
    from dnd_board.rules.spells import direct_repeated_spell, spell_entry, spell_resource_costs

    hydrated: list[SpellEntry] = []
    for spell in spells:
        current = spell_entry(spell.id)
        if current is None:
            hydrated.append(spell)
            continue
        status = SpellStatus(
            source=spell.source,
            castingAbility=spell.castingAbility,
            resourceId=spell.resourceId,
            reset=spell.reset,
        )
        hydrated_current = replace(current, status=status)
        hydrated.append(replace(
            hydrated_current,
            resourceCosts=(
                # Older catalog entries stored empty costs for repeated actions.
                spell_resource_costs(hydrated_current)
                if spell.resourceCosts is None or (
                    not spell.resourceCosts and hydrated_current.mechanics
                    and (hydrated_current.mechanics.turnProtection or hydrated_current.mechanics.sustainedArea
                         or hydrated_current.mechanics.conjuredWeapon or hydrated_current.mechanics.repeatedAttack
                         or hydrated_current.mechanics.bonusMovementActions)
                ) or (
                    not spell.resourceCosts and spell.source in SPELL_SOURCE_ABILITIES and direct_repeated_spell(hydrated_current)
                )
                else spell.resourceCosts
            ),
        ))
    return hydrated


def default_progression_choices(
    classes: list[CharacterClassLevel],
    spells: list[SpellEntry],
    skill_proficiencies: dict[str, ProficiencyLevel] | None = None,
    feats: list[SheetFeature] | None = None,
    feat_eligibility_sheet=None,
    *,
    spellbook: list[SpellEntry] | None = None,
    progression_grants: list[ProgressionGrantRecord] | None = None,
) -> list[ProgressionChoice]:
    from dnd_board.rules.progression import progression_choices

    return progression_choices(
        classes,
        spells,
        skill_proficiencies or {},
        feats,
        feat_eligibility_sheet,
        spellbook=spellbook,
        progression_grants=progression_grants,
    )


def default_armor_class_bonus(classes: list[CharacterClassLevel], equipment: list[EquipmentItem]) -> int:
    from dnd_board.rules.feats import armor_class_bonus

    return armor_class_bonus(classes, equipment)


def default_feat_attacks(classes: list[CharacterClassLevel], equipment: list[EquipmentItem], attacks: list[AttackAction], feats=None) -> list[AttackAction]:
    from dnd_board.rules.classes.rogue.archetypes import rogue_subclass_attacks
    from dnd_board.rules.feats import feat_attacks

    return rogue_subclass_attacks(classes, feat_attacks(classes, equipment, attacks, feats))


def attack_roll_modifier_breakdown(classes: list[CharacterClassLevel], action: AttackAction) -> list[RollModifierBreakdown]:
    from dnd_board.rules.feats import attack_roll_modifiers

    return attack_roll_modifiers(classes, action)


def damage_roll_modifier_breakdown(classes: list[CharacterClassLevel], feats, equipment: list[EquipmentItem], action: AttackAction, ability_modifier_value: int) -> list[RollModifierBreakdown]:
    from dnd_board.rules.feats import damage_roll_modifiers

    return damage_roll_modifiers(classes, feats, equipment, action, ability_modifier_value)


def uses_great_weapon_fighting(classes: list[CharacterClassLevel], action: AttackAction) -> bool:
    from dnd_board.rules.feats import great_weapon_fighting_applies

    return great_weapon_fighting_applies(classes, action)


def party_manifest_from_dict(value: Any) -> PartyManifest | None:
    loaded = typed_json_to_value(value, PartyManifest)
    return loaded if isinstance(loaded, PartyManifest) else None


def typed_json_to_value(node: Any, expected_type: Any = Any) -> Any:
    if not isinstance(node, dict) or TYPE_KEY not in node:
        return None

    expected_type = non_null_type(expected_type)
    type_name = str(node.get(TYPE_KEY))
    if type_name == typed_json_primitive_type_key(TypedJsonPrimitiveType.NONE):
        return None
    if type_name == typed_json_primitive_type_key(TypedJsonPrimitiveType.LIST):
        expected_item_type = Any
        if get_origin(expected_type) is list:
            expected_args = get_args(expected_type)
            expected_item_type = expected_args[0] if expected_args else Any
        items = node.get(ITEMS_KEY)
        if not isinstance(items, list):
            return None
        converted_items = [typed_json_to_value(item, expected_item_type) for item in items]
        if type_allows_none(expected_item_type):
            return converted_items
        return [item for item in converted_items if item is not None]
    if type_name == typed_json_primitive_type_key(TypedJsonPrimitiveType.TUPLE):
        expected_item_type = Any
        if get_origin(expected_type) is tuple:
            expected_args = get_args(expected_type)
            expected_item_type = expected_args[0] if expected_args else Any
        items = node.get(ITEMS_KEY)
        if not isinstance(items, list):
            return None
        converted_items = [typed_json_to_value(item, expected_item_type) for item in items]
        return tuple(item for item in converted_items if item is not None)
    if type_name.startswith(typed_json_primitive_type_key(TypedJsonPrimitiveType.DICTIONARY)):
        expected_value_type = Any
        if get_origin(expected_type) is dict:
            expected_args = get_args(expected_type)
            expected_value_type = expected_args[1] if len(expected_args) > 1 else Any
        raw_items = node.get(VALUE_KEY)
        if not isinstance(raw_items, dict):
            return None
        return {str(key): typed_json_to_value(item, expected_value_type) for key, item in raw_items.items()}
    if type_name in typed_json_scalar_type_keys():
        value = typed_primitive_value(type_name, node.get(VALUE_KEY))
        if isinstance(expected_type, type) and issubclass(expected_type, Enum):
            return enum_value(expected_type, value)
        return value if value_matches_type(value, expected_type) else None

    registry = typed_json_registry()
    model_type = registry.get(type_name)
    if model_type is None:
        return None
    if isinstance(model_type, type) and issubclass(model_type, Enum):
        value = enum_value(model_type, node.get(VALUE_KEY))
        return value if value_matches_type(value, expected_type) else None
    if isinstance(model_type, type) and is_dataclass(model_type):
        value = typed_dataclass_from_json(model_type, node)
        return value if value_matches_type(value, expected_type) else None
    return None


def non_null_type(expected_type: Any) -> Any:
    origin = get_origin(expected_type)
    if origin not in {Union, UnionType}:
        return expected_type
    options = [option for option in get_args(expected_type) if option is not type(None)]
    return options[0] if len(options) == 1 else expected_type


def type_allows_none(expected_type: Any) -> bool:
    if expected_type is Any or expected_type is type(None):
        return True
    origin = get_origin(expected_type)
    return origin in {Union, UnionType} and type(None) in get_args(expected_type)


def value_matches_type(value: Any, expected_type: Any) -> bool:
    if value is None:
        return False
    if expected_type is Any:
        return True

    origin = get_origin(expected_type)
    if origin in {Union, UnionType}:
        return any(value_matches_type(value, option) for option in get_args(expected_type) if option is not type(None))
    if origin is list:
        return isinstance(value, list)
    if origin is dict:
        return isinstance(value, dict)
    if not isinstance(expected_type, type):
        return True
    if expected_type is bool:
        return isinstance(value, bool)
    if expected_type is int:
        return isinstance(value, int) and not isinstance(value, bool)
    if expected_type is float:
        return isinstance(value, float)
    return isinstance(value, expected_type)


@cache
def _model_type_hints(model_type: type[Any]) -> Mapping[str, Any]:
    from dnd_board.rules.shared.effects import AppliedEffectResult, EffectNode, FeatureMechanics, Interaction, SpellDamageTrait, WeaponAttackOption
    from dnd_board.rules.equipment import EquipmentId
    from dnd_board.rules.progression import ProgressionGrantRecord

    hints = get_type_hints(
        model_type,
        localns={
            "AppliedEffectResult": AppliedEffectResult,
            "EffectNode": EffectNode,
            "FeatureMechanics": FeatureMechanics,
            "Interaction": Interaction,
            "SpellDamageTrait": SpellDamageTrait,
            "EquipmentId": EquipmentId,
            "ProgressionGrantRecord": ProgressionGrantRecord,
            "WeaponAttackOption": WeaponAttackOption,
        },
    )
    return MappingProxyType(hints)


def typed_dataclass_from_json(model_type: type[Any], node: dict[str, Any]) -> Any | None:
    raw_fields = node.get(FIELDS_KEY)
    if not isinstance(raw_fields, dict):
        return None

    type_hints = _model_type_hints(model_type)
    kwargs: dict[str, Any] = {}
    for field in fields(model_type):
        if not field.init:
            continue
        if field.name not in raw_fields:
            continue
        raw_value = raw_fields[field.name]
        expected_type = type_hints.get(field.name, field.type)
        converted = typed_json_to_value(raw_value, expected_type)
        # Missing scores can be generated. Never regenerate a saved set that failed validation.
        if non_null_type(expected_type) is AbilityScores and raw_value not in (None, typed_json_from_value(None)):
            if not isinstance(converted, AbilityScores):
                raise ValueError(f"Invalid saved {field.name}: expected six integer scores between 1 and 30")
        if converted is not None:
            kwargs[field.name] = converted

    try:
        return model_type(**kwargs)
    except (TypeError, ValueError):
        return None


def typed_json_primitive_type_key(primitive_type: TypedJsonPrimitiveType) -> str:
    return primitive_type.value


def typed_json_scalar_type_keys() -> set[str]:
    return {
        typed_json_primitive_type_key(TypedJsonPrimitiveType.STRING),
        typed_json_primitive_type_key(TypedJsonPrimitiveType.INTEGER),
        typed_json_primitive_type_key(TypedJsonPrimitiveType.FLOAT),
        typed_json_primitive_type_key(TypedJsonPrimitiveType.BOOLEAN),
    }


def typed_primitive_value(type_name: str, value: Any) -> Any:
    if type_name == typed_json_primitive_type_key(TypedJsonPrimitiveType.STRING) and isinstance(value, str):
        return value
    if type_name == typed_json_primitive_type_key(TypedJsonPrimitiveType.INTEGER) and isinstance(value, int) and not isinstance(value, bool):
        return value
    if type_name == typed_json_primitive_type_key(TypedJsonPrimitiveType.FLOAT) and isinstance(value, float):
        return value
    if type_name == typed_json_primitive_type_key(TypedJsonPrimitiveType.BOOLEAN) and isinstance(value, bool):
        return value
    return None


@cache
def typed_json_registry() -> Mapping[str, type[Any]]:
    from dnd_board.rules.classes.fighter.archetypes import FighterSubclassResourceType, FighterSubclassRollActionType
    from dnd_board.rules.classes.fighter.base import FighterFeatureType, FighterRollActionType, FighterSubclassType
    from dnd_board.rules.classes.rogue.archetypes import RogueSubclassAbilityType, RogueSubclassAttackType, RogueSubclassResourceType, RogueSubclassRollActionType
    from dnd_board.rules.classes.rogue.base import RogueAbilityType, RogueFeatureType, RogueResourceType, RogueSubclassType
    from dnd_board.rules.classes.wizard.archetypes import WizardSubclassFeatureType, WizardSubclassResourceType
    from dnd_board.rules.classes.wizard.base import WizardFeatureType, WizardResourceType, WizardSubclassType
    from dnd_board.rules.shared.combat_superiority import BattleMasterResourceType, MonsterHunterSuperiorityActionType, ScoutSuperiorityActionType
    from dnd_board.rules.shared.effects import effect_model_types
    from dnd_board.rules.shared.resources import resource_model_types
    from dnd_board.rules.progression import progression_model_types

    return MappingProxyType({
        type_.__name__: type_
        for type_ in [
            AbilityScores,
            ReadiedAction,
            ReadyResponse,
            MovementRate,
            MovementAction,
            SpeedMode,
            ActivationTiming,
            AbilityRollType,
            D20TestType,
            D20Circumstance,
            CircumstanceMode,
            D20DisadvantageSource,
            AbilityType,
            ArcaneShotType,
            ArmorCategory,
            AttackAction,
            AttackActionType,
            AttackDamageAbilityModifierMode,
            AttackKind,
            AttackRangeType,
            BattleMasterManeuverType,
            BattleMasterResourceType,
            MonsterHunterSuperiorityActionType,
            FighterFeatureType,
            FighterRollActionType,
            FighterSubclassResourceType,
            FighterSubclassRollActionType,
            CharacterClassLevel,
            ClassOptionKind,
            MetamagicOption,
            Invocation,
            CreatureSize,
            ClassOptionSelection,
            ClassType,
            CurrencyUnit,
            CreatureType,
            DamageType,
            DiceType,
            ConditionType,
            ConditionDuration,
            EquipmentSlot,
            EquipmentType,
            EquipmentItem,
            LampState,
            ScrapState,
            FightingStyleType,
            FighterSubclassType,
            RogueAbilityType,
            RogueFeatureType,
            RogueResourceType,
            RogueSubclassAbilityType,
            RogueSubclassAttackType,
            RogueSubclassResourceType,
            RogueSubclassRollActionType,
            RogueSubclassType,
            PartyManifest,
            PartyMemberConfig,
            PartyMemberSheet,
            Money,
            ProgressionChoice,
            ProgressionChoiceOption,
            ProgressionChoiceType,
            ProficiencyLevel,
            Purse,
            RestType,
            RollAction,
            RollLogEntry,
            RollLogEntryType,
            RollModifierBreakdown,
            RollModifierEffectTarget,
            RollModifierType,
            RollResolutionMode,
            RollSource,
            ResolutionInterceptorPrompt,
            EffectChoicePromptOption,
            ResolutionInterceptorTrigger,
            ResolutionInterceptorType,
            ResourceTracker,
            RuneType,
            SkillType,
            SpellAreaShape,
            SpellAttackType,
            SpellComponent,
            SpellConeArea,
            SpellCubeArea,
            SpellCylinderArea,
            SpellDuration,
            SpellDurationUnit,
            SpellEffectTarget,
            SpellEffectTrigger,
            SpellEntry,
            TableSpellEffect,
            SpellId,
            SpellLineArea,
            SpellNoArea,
            SpellRadiusArea,
            SpellRangeType,
            SpellSavingThrow,
            SpellSaveOutcome,
            SpellScaling,
            SpellScalingType,
            SpellSchool,
            SpellSource,
            SpellStatus,
            ReactionGroup,
            SpellTargeting,
            SheetFeature,
            SheetAbility,
            SheetSectionType,
            ScoutSuperiorityActionType,
            TimeEconomy,
            WeaponProperty,
            WeaponCategory,
            WizardFeatureType,
            WizardResourceType,
            WizardSubclassFeatureType,
            WizardSubclassResourceType,
            WizardSubclassType,
            *effect_model_types(),
            *resource_model_types(),
            *progression_model_types(),
        ]
    })


def typed_json_from_value(value: Any) -> dict[str, Any]:
    if value is None:
        return {TYPE_KEY: typed_json_primitive_type_key(TypedJsonPrimitiveType.NONE), VALUE_KEY: None}
    if isinstance(value, Enum):
        return {TYPE_KEY: value.__class__.__name__, VALUE_KEY: value.name}
    if isinstance(value, list):
        return {TYPE_KEY: typed_json_primitive_type_key(TypedJsonPrimitiveType.LIST), ITEMS_KEY: [typed_json_from_value(item) for item in value]}
    if isinstance(value, tuple):
        return {TYPE_KEY: typed_json_primitive_type_key(TypedJsonPrimitiveType.TUPLE), ITEMS_KEY: [typed_json_from_value(item) for item in value]}
    if isinstance(value, dict):
        return {
            TYPE_KEY: typed_json_primitive_type_key(TypedJsonPrimitiveType.DICTIONARY),
            VALUE_KEY: {str(key): typed_json_from_value(item) for key, item in value.items()},
        }
    if isinstance(value, str):
        return {TYPE_KEY: typed_json_primitive_type_key(TypedJsonPrimitiveType.STRING), VALUE_KEY: value}
    if isinstance(value, bool):
        return {TYPE_KEY: typed_json_primitive_type_key(TypedJsonPrimitiveType.BOOLEAN), VALUE_KEY: value}
    if isinstance(value, int):
        return {TYPE_KEY: typed_json_primitive_type_key(TypedJsonPrimitiveType.INTEGER), VALUE_KEY: value}
    if isinstance(value, float):
        return {TYPE_KEY: typed_json_primitive_type_key(TypedJsonPrimitiveType.FLOAT), VALUE_KEY: value}
    if is_dataclass(value):
        return {
            TYPE_KEY: value.__class__.__name__,
            FIELDS_KEY: {
                field.name: typed_json_from_value(getattr(value, field.name))
                for field in fields(value)
                if getattr(value, field.name) is not None
            },
        }
    raise TypeError(f"Unsupported typed JSON value: {value.__class__.__name__}")


def sheet_to_dict(sheet: CharacterSheet) -> dict[str, Any]:
    return serialize_dataclass(sheet)


def roll_payload_to_dict(payload: RollPayload) -> dict[str, Any]:
    return serialize_dataclass(payload)


def roll_resolution_to_dict(resolution: RollResolution) -> dict[str, Any]:
    return serialize_dataclass(resolution)


def roll_log_entry_to_dict(entry: RollLogEntry) -> dict[str, Any]:
    return serialize_dataclass(entry)


def resolution_interceptor_prompt_to_dict(prompt: ResolutionInterceptorPrompt) -> dict[str, Any]:
    data = serialize_dataclass(prompt)
    if prompt.interruptSlots or prompt.interceptorType == ResolutionInterceptorType.HIT_DEFENSE:
        # Decisions reveal the trigger only. The attacker and damage may still be private.
        data.pop("responseRolls", None)
        for key in ("sourceRoll", "pendingRoll"):
            data[key] = {"id": prompt.sourceRoll.id}
    return data


def serialize_dataclass(value: Any) -> Any:
    return serialize_value(value)


def serialize_value(value: Any) -> Any:
    if isinstance(value, Enum):
        return enum_key(value)
    if isinstance(value, list):
        return [serialize_value(item) for item in value]
    if isinstance(value, tuple):
        return [serialize_value(item) for item in value]
    if isinstance(value, dict):
        return {key: serialize_value(item) for key, item in value.items()}
    if hasattr(value, "__dataclass_fields__"):
        data: dict[str, Any] = {}
        for field in fields(value):
            field_value = getattr(value, field.name)
            if field_value is None:
                continue
            data[field.name] = serialize_value(field_value)
            field_label = serialize_label_value(field_value)
            if field_label is not None:
                data[f"{field.name}Label"] = field_label
        for key, computed_value in computed_api_values(value).items():
            data[key] = serialize_value(computed_value)
        return data
    return value


def serialize_label_value(value: Any) -> Any:
    if isinstance(value, Enum):
        return enum_label(value)
    if isinstance(value, list) and value and all(isinstance(item, Enum) for item in value):
        return [enum_label(item) for item in value]
    return None


def computed_api_values(value: Any) -> dict[str, Any]:
    return {
        name: getattr(value, name)
        for name, attribute in vars(value.__class__).items()
        if isinstance(attribute, property) and attribute.fget is not None and getattr(attribute.fget, "__api_field__", False)
    }


def spell_target_range_label(targeting: SpellTargeting) -> str:
    if targeting.rangeType == SpellRangeType.SELF:
        return "Self"
    if targeting.rangeType == SpellRangeType.TOUCH:
        return "Touch"
    if targeting.rangeType == SpellRangeType.SIGHT:
        return "Sight"
    if targeting.rangeType == SpellRangeType.UNLIMITED:
        return "Unlimited"
    if targeting.rangeType == SpellRangeType.SPECIAL:
        return "Special"
    return f"{targeting.distanceFeet} ft"


def spell_area_label(area: SpellArea) -> str:
    if isinstance(area, SpellNoArea):
        return ""
    if isinstance(area, SpellRadiusArea):
        return f"{area.radiusFeet} ft radius"
    if isinstance(area, SpellConeArea):
        return f"{area.lengthFeet} ft cone"
    if isinstance(area, SpellCubeArea):
        return f"{area.sizeFeet} ft cube"
    if isinstance(area, SpellLineArea):
        return f"{area.lengthFeet} ft line x {area.widthFeet} ft"
    if isinstance(area, SpellCylinderArea):
        return f"{area.radiusFeet} ft radius x {area.heightFeet} ft cylinder"
    return ""


@cache
def _enum_lookup(enum_type: type[Enum]) -> Mapping[str, Enum]:
    # Index only declared aliases, never arbitrary input. First matching member wins.
    lookup = {}
    for member in enum_type:
        for key in (member.name, enum_key(member).upper(), enum_label(member).replace(" ", "_").upper()):
            lookup.setdefault(key, member)
        if isinstance(member.value, str):
            lookup.setdefault(member.value.replace("-", "_").replace(" ", "_").upper(), member)
    return MappingProxyType(lookup)


def enum_value(enum_type: type[Enum], value: Any) -> Any:
    if value is None:
        return None
    normalized = str(value).strip().replace("-", "_").replace(" ", "_").upper()
    return _enum_lookup(enum_type).get(normalized)


def damage_die_formula(attack: AttackAction) -> str:
    if attack.damageDiceCount == 0:
        return str(attack.damageBonus)
    return dice_formula(attack.damageDiceCount, attack.damageDiceType)


def dice_formula(count: int, dice_type: DiceType) -> str:
    return f"{count}d{dice_type.value}"


def score_integer(value: Any, error: str) -> int:
    # Form controls can send integer strings. Never truncate decimals or treat a checkbox as a point.
    if type(value) is int:
        return value
    if isinstance(value, str) and value.strip().isdecimal():
        try:
            return int(value)
        except ValueError:
            pass
    raise ValueError(error)


def clamped_ability_score(value: Any) -> int:
    score = score_integer(value, "Ability scores must be integers")
    if score < 1 or score > 30:
        raise ValueError("Ability scores must be between 1 and 30")
    return score


def positive_int(value: Any) -> int | None:
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def safe_int(value: Any, default: int) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def optional_text(value: Any, limit: int) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text[:limit] if text else None


def text_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    return [text for item in value if (text := optional_text(item, 80)) is not None]


def sanitize_identifier(value: str) -> str:
    return "".join(character for character in value.strip().lower() if character.isalnum() or character == "-")[:60]


def to_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0


def clamp_int(value: int, minimum: int, maximum: int) -> int:
    return min(maximum, max(minimum, value))
