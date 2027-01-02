from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re

from dnd_board.rules.shared.tool_types import ToolType

from dnd_board.character_sheet import (
    AbilityType, FixedJump, ResourceId,
    ArmorCategory,
    CharacterSheet,
    ConditionType,
    SkillType,
    AttackRangeType,
    ClassType,
    CurrencyUnit,
    DamageType,
    DiceType,
    EquipmentItem,
    EquipmentSlot,
    SpellId,
    EquipmentType,
    Money,
    WeaponCategory,
    WeaponProperty,
    enum_key,
    enum_label,
    enum_value,
)


CLASS_ARMOR_TRAINING: dict[ClassType, tuple[tuple[ArmorCategory, ...], bool]] = {
    ClassType.ARTIFICER: ((ArmorCategory.LIGHT, ArmorCategory.MEDIUM), True),
    ClassType.BARBARIAN: ((ArmorCategory.LIGHT, ArmorCategory.MEDIUM), True),
    ClassType.MONK: ((), False),
    ClassType.BARD: ((ArmorCategory.LIGHT,), False),
    ClassType.CLERIC: ((ArmorCategory.LIGHT, ArmorCategory.MEDIUM), True),
    ClassType.DRUID: ((ArmorCategory.LIGHT,), True),
    ClassType.FIGHTER: ((ArmorCategory.LIGHT, ArmorCategory.MEDIUM, ArmorCategory.HEAVY), True),
    ClassType.PALADIN: ((ArmorCategory.LIGHT, ArmorCategory.MEDIUM, ArmorCategory.HEAVY), True),
    ClassType.RANGER: ((ArmorCategory.LIGHT, ArmorCategory.MEDIUM), True),
    ClassType.ROGUE: ((ArmorCategory.LIGHT,), False),
    ClassType.SORCERER: ((), False),
    ClassType.WARLOCK: ((ArmorCategory.LIGHT,), False),
    ClassType.WIZARD: ((), False),
}

MULTICLASS_ARMOR_TRAINING: dict[ClassType, tuple[tuple[ArmorCategory, ...], bool]] = {
    **CLASS_ARMOR_TRAINING,
    ClassType.BARBARIAN: ((), True),
    ClassType.FIGHTER: ((ArmorCategory.LIGHT, ArmorCategory.MEDIUM), True),
    ClassType.PALADIN: ((ArmorCategory.LIGHT, ArmorCategory.MEDIUM), True),
}


class EquipmentId(Enum):
    HANDAXE = "Handaxe"
    BATTLEAXE = "Battleaxe"
    FLAIL = "Flail"
    GREATAXE = "Greataxe"
    GREATSWORD = "Greatsword"
    LANCE = "Lance"
    LONGSWORD = "Longsword"
    MAUL = "Maul"
    MORNINGSTAR = "Morningstar"
    RAPIER = "Rapier"
    SCIMITAR = "Scimitar"
    SHORTSWORD = "Shortsword"
    TRIDENT = "Trident"
    WARHAMMER = "Warhammer"
    WAR_PICK = "War Pick"
    WHIP = "Whip"
    HELM_OF_COMPREHENDING_LANGUAGES = "Helm of Comprehending Languages"
    ACID = "Acid"
    ALCHEMISTS_SUPPLIES = ToolType.ALCHEMISTS_SUPPLIES.value
    BREWERS_SUPPLIES = ToolType.BREWERS_SUPPLIES.value
    CARTOGRAPHERS_TOOLS = ToolType.CARTOGRAPHERS_TOOLS.value
    NAVIGATORS_TOOLS = ToolType.NAVIGATORS_TOOLS.value
    CARPENTERS_TOOLS = ToolType.CARPENTERS_TOOLS.value
    SMITHS_TOOLS = ToolType.SMITHS_TOOLS.value
    CALLIGRAPHERS_SUPPLIES = ToolType.CALLIGRAPHERS_SUPPLIES.value
    FORGERY_KIT = ToolType.FORGERY_KIT.value
    DISGUISE_KIT = ToolType.DISGUISE_KIT.value
    LEATHERWORKERS_TOOLS = ToolType.LEATHERWORKERS_TOOLS.value
    MASONS_TOOLS = ToolType.MASONS_TOOLS.value
    PAINTERS_SUPPLIES = ToolType.PAINTERS_SUPPLIES.value
    WEAVERS_TOOLS = ToolType.WEAVERS_TOOLS.value
    WOODCARVERS_TOOLS = ToolType.WOODCARVERS_TOOLS.value
    TINKERS_TOOLS = ToolType.TINKERS_TOOLS.value
    COBBLERS_TOOLS = ToolType.COBBLERS_TOOLS.value
    COOKS_UTENSILS = ToolType.COOKS_UTENSILS.value
    GLASSBLOWERS_TOOLS = ToolType.GLASSBLOWERS_TOOLS.value
    JEWELERS_TOOLS = ToolType.JEWELERS_TOOLS.value
    POTTERS_TOOLS = ToolType.POTTERS_TOOLS.value
    HERBALISM_KIT = ToolType.HERBALISM_KIT.value
    POISONERS_KIT = ToolType.POISONERS_KIT.value
    ALCHEMISTS_FIRE = "Alchemist's Fire"
    ARCANE_FOCUS = "Arcane Focus"
    ARROWS = "Arrows"
    BACKPACK = "Backpack"
    BALL_BEARINGS = "Ball Bearings"
    BASKET = "Basket"
    BEDROLL = "Bedroll"
    BELL = "Bell"
    BLANKET = "Blanket"
    BLOCK_AND_TACKLE = "Block and Tackle"
    BOLTS = "Bolts"
    BOOK = "Book"
    BULLSEYE_LANTERN = "Bullseye Lantern"
    BUCKET = "Bucket"
    CALTROPS = "Caltrops"
    CANDLES = "Candles"
    CHAIN = "Chain"
    CLIMBERS_KIT = "Climber's Kit"
    CLUB = "Club"
    COSTUME = "Costume"
    CROWBAR = "Crowbar"
    DAGGER = "Dagger"
    FINE_CLOTHES = "Fine Clothes"
    GAMING_SET = "Gaming Set"
    BAGPIPES = ToolType.BAGPIPES.value
    DRUM = ToolType.DRUM.value
    DULCIMER = ToolType.DULCIMER.value
    FLUTE = ToolType.FLUTE.value
    HORN = ToolType.HORN.value
    LUTE = ToolType.LUTE.value
    LYRE = ToolType.LYRE.value
    PAN_FLUTE = ToolType.PAN_FLUTE.value
    SHAWM = ToolType.SHAWM.value
    VIOL = ToolType.VIOL.value
    THIEVES_TOOLS = ToolType.THIEVES_TOOLS.value
    DICE_SET = ToolType.DICE_SET.value
    DRAGONCHESS_SET = ToolType.DRAGONCHESS_SET.value
    PLAYING_CARD_SET = ToolType.PLAYING_CARD_SET.value
    THREE_DRAGON_ANTE_SET = ToolType.THREE_DRAGON_ANTE_SET.value
    GLASS_BOTTLE = "Glass Bottle"
    GRAPPLING_HOOK = "Grappling Hook"
    GREATCLUB = "Greatclub"
    GLAIVE = "Glaive"
    HALBERD = "Halberd"
    HAND_CROSSBOW = "Hand Crossbow"
    HEAVY_CROSSBOW = "Heavy Crossbow"
    BOOTS_OF_STRIDING_AND_SPRINGING = "Boots of Striding and Springing"
    RING_OF_FEATHER_FALLING = "Ring of Feather Falling"
    SENTINEL_SHIELD = "Sentinel Shield"
    ROD_OF_ALERTNESS = "Rod of Alertness"
    CHIME_OF_OPENING = "Chime of Opening"
    HEALERS_KIT = "Healer's Kit"
    HOLY_SYMBOL = "Holy Symbol"
    HOLY_WATER = "Holy Water"
    HOODED_LANTERN = "Hooded Lantern"
    HUNTING_TRAP = "Hunting Trap"
    INK = "Ink"
    INK_PEN = "Ink Pen"
    IRON_POT = "Iron Pot"
    IRON_SPIKES = "Iron Spikes"
    JAVELIN = "Javelin"
    LADDER = "Ladder"
    LAMP = "Lamp"
    LIGHT_CROSSBOW = "Light Crossbow"
    LIGHT_HAMMER = "Light Hammer"
    MACE = "Mace"
    MANACLES = "Manacles"
    MAP = "Map"
    MAP_OR_SCROLL_CASE = "Map or Scroll Case"
    MIRROR = "Mirror"
    MUSICAL_INSTRUMENT = "Musical Instrument"
    NET = "Net"
    OIL = "Oil"
    PAPER = "Paper"
    PARCHMENT = "Parchment"
    PERFUME = "Perfume"
    PIKE = "Pike"
    POLE = "Pole"
    PORTABLE_RAM = "Portable Ram"
    POUCH = "Pouch"
    QUARTERSTAFF = "Quarterstaff"
    QUIVER = "Quiver"
    RATIONS = "Rations"
    ROBE = "Robe"
    ROPE = "Rope"
    SHORTBOW = "Shortbow"
    SHOVEL = "Shovel"
    SICKLE = "Sickle"
    SIGNAL_WHISTLE = "Signal Whistle"
    SPEAR = "Spear"
    STRING = "String"
    TENT = "Tent"
    TINDERBOX = "Tinderbox"
    TORCHES = "Torches"
    TRAVELERS_CLOTHES = "Traveler's Clothes"
    VIAL = "Vial"
    WATERSKIN = "Waterskin"


SAMPLE_TOOLS = {
    ToolType.BAGPIPES: EquipmentId.BAGPIPES,
    ToolType.DRUM: EquipmentId.DRUM,
    ToolType.DULCIMER: EquipmentId.DULCIMER,
    ToolType.FLUTE: EquipmentId.FLUTE,
    ToolType.HORN: EquipmentId.HORN,
    ToolType.LUTE: EquipmentId.LUTE,
    ToolType.LYRE: EquipmentId.LYRE,
    ToolType.PAN_FLUTE: EquipmentId.PAN_FLUTE,
    ToolType.SHAWM: EquipmentId.SHAWM,
    ToolType.VIOL: EquipmentId.VIOL,
    ToolType.THIEVES_TOOLS: EquipmentId.THIEVES_TOOLS,
    ToolType.DICE_SET: EquipmentId.DICE_SET,
    ToolType.DRAGONCHESS_SET: EquipmentId.DRAGONCHESS_SET,
    ToolType.PLAYING_CARD_SET: EquipmentId.PLAYING_CARD_SET,
    ToolType.THREE_DRAGON_ANTE_SET: EquipmentId.THREE_DRAGON_ANTE_SET,
    ToolType.DISGUISE_KIT: EquipmentId.DISGUISE_KIT,
    ToolType.CALLIGRAPHERS_SUPPLIES: EquipmentId.CALLIGRAPHERS_SUPPLIES,
    ToolType.FORGERY_KIT: EquipmentId.FORGERY_KIT,
    ToolType.CARPENTERS_TOOLS: EquipmentId.CARPENTERS_TOOLS,
    ToolType.SMITHS_TOOLS: EquipmentId.SMITHS_TOOLS,
    ToolType.CARTOGRAPHERS_TOOLS: EquipmentId.CARTOGRAPHERS_TOOLS,
    ToolType.NAVIGATORS_TOOLS: EquipmentId.NAVIGATORS_TOOLS,
    ToolType.LEATHERWORKERS_TOOLS: EquipmentId.LEATHERWORKERS_TOOLS,
    ToolType.MASONS_TOOLS: EquipmentId.MASONS_TOOLS,
    ToolType.PAINTERS_SUPPLIES: EquipmentId.PAINTERS_SUPPLIES,
    ToolType.WEAVERS_TOOLS: EquipmentId.WEAVERS_TOOLS,
    ToolType.WOODCARVERS_TOOLS: EquipmentId.WOODCARVERS_TOOLS,
    ToolType.TINKERS_TOOLS: EquipmentId.TINKERS_TOOLS,
    ToolType.COBBLERS_TOOLS: EquipmentId.COBBLERS_TOOLS,
    ToolType.ALCHEMISTS_SUPPLIES: EquipmentId.ALCHEMISTS_SUPPLIES,
    ToolType.BREWERS_SUPPLIES: EquipmentId.BREWERS_SUPPLIES,
    ToolType.COOKS_UTENSILS: EquipmentId.COOKS_UTENSILS,
    ToolType.GLASSBLOWERS_TOOLS: EquipmentId.GLASSBLOWERS_TOOLS,
    ToolType.JEWELERS_TOOLS: EquipmentId.JEWELERS_TOOLS,
    ToolType.POTTERS_TOOLS: EquipmentId.POTTERS_TOOLS,
    ToolType.HERBALISM_KIT: EquipmentId.HERBALISM_KIT,
    ToolType.POISONERS_KIT: EquipmentId.POISONERS_KIT,
}


class EquipmentCategory(Enum):
    ADVENTURING_GEAR = "Adventuring Gear"
    AMMUNITION = "Ammunition"
    ARMOR = "Armor"
    CLOTHING = "Clothing"
    FOCUS = "Focus"
    SHIELD = "Shield"
    TOOL = "Tool"
    WEAPON = "Weapon"


class EquipmentCostType(Enum):
    FIXED = "Fixed"
    VARIABLE = "Variable"


@dataclass(frozen=True)
class EquipmentCost:
    type: EquipmentCostType
    money: Money | None = None

    @property
    def label(self) -> str:
        return self.money.label if self.money else "Varies"


def fixed_cost(quantity: int, unit: CurrencyUnit) -> EquipmentCost:
    return EquipmentCost(EquipmentCostType.FIXED, Money(quantity, unit))


def cost_cp(quantity: int) -> EquipmentCost:
    return EquipmentCost(EquipmentCostType.FIXED, Money(quantity, CurrencyUnit.CP))


def cost_sp(quantity: int) -> EquipmentCost:
    return EquipmentCost(EquipmentCostType.FIXED, Money(quantity, CurrencyUnit.SP))


def cost_gp(quantity: int) -> EquipmentCost:
    return EquipmentCost(EquipmentCostType.FIXED, Money(quantity, CurrencyUnit.GP))


VARIABLE_COST = EquipmentCost(EquipmentCostType.VARIABLE)


class WeaponTrainingCategory(Enum):
    SIMPLE = "Simple"
    MARTIAL = "Martial"
    IMPROVISED = "Improvised"


@dataclass(frozen=True)
class WeaponTrainingProfile:
    categories: tuple[WeaponTrainingCategory, ...] = ()
    martialPropertiesAny: tuple[WeaponProperty, ...] = ()

    def permits(self, definition: EquipmentDefinition) -> bool:
        if definition.weaponTraining in self.categories:
            return True
        return definition.weaponTraining == WeaponTrainingCategory.MARTIAL and any(
            prop in definition.properties for prop in self.martialPropertiesAny
        )

    def permits_category(self, category: WeaponTrainingCategory) -> bool:
        return category in self.categories or any(
            definition.weaponTraining == category and self.permits(definition)
            for definition in EQUIPMENT_DEFINITIONS.values()
        )


def catalog_attack_weapon_training(
    equipment: list[EquipmentItem], attack_id: str, training: WeaponTrainingProfile
) -> bool | None:
    item = next(
        (item for item in equipment if item.itemType == EquipmentType.WEAPON and item.id == attack_id),
        None,
    )
    if item is None or item.definitionId is None:
        return None
    definition = equipment_definition(item.definitionId)
    return training.permits(definition) if definition is not None and definition.weaponTraining is not None else None


CLASS_WEAPON_TRAINING: dict[ClassType, WeaponTrainingProfile] = {
    ClassType.ADVENTURER: WeaponTrainingProfile(),
    ClassType.ARTIFICER: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE,)),
    ClassType.BARBARIAN: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE, WeaponTrainingCategory.MARTIAL)),
    ClassType.MONK: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE,), (WeaponProperty.LIGHT,)),
    ClassType.BARD: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE,)),
    ClassType.CLERIC: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE,)),
    ClassType.CREATURE: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE, WeaponTrainingCategory.MARTIAL)),
    ClassType.DRUID: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE,)),
    ClassType.FIGHTER: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE, WeaponTrainingCategory.MARTIAL)),
    ClassType.PALADIN: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE, WeaponTrainingCategory.MARTIAL)),
    ClassType.RANGER: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE, WeaponTrainingCategory.MARTIAL)),
    ClassType.ROGUE: WeaponTrainingProfile(
        (WeaponTrainingCategory.SIMPLE,),
        (WeaponProperty.FINESSE, WeaponProperty.LIGHT),
    ),
    ClassType.SORCERER: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE,)),
    ClassType.WARLOCK: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE,)),
    ClassType.WIZARD: WeaponTrainingProfile((WeaponTrainingCategory.SIMPLE,)),
}


MULTICLASS_WEAPON_TRAINING: dict[ClassType, WeaponTrainingProfile] = {
    **{character_class: WeaponTrainingProfile() for character_class in ClassType},
    ClassType.BARBARIAN: WeaponTrainingProfile((WeaponTrainingCategory.MARTIAL,)),
    ClassType.FIGHTER: WeaponTrainingProfile((WeaponTrainingCategory.MARTIAL,)),
    ClassType.PALADIN: WeaponTrainingProfile((WeaponTrainingCategory.MARTIAL,)),
    ClassType.RANGER: WeaponTrainingProfile((WeaponTrainingCategory.MARTIAL,)),
}


class WeaponMastery(Enum):
    CLEAVE = "Cleave"
    GRAZE = "Graze"
    NICK = "Nick"
    PUSH = "Push"
    SAP = "Sap"
    SLOW = "Slow"
    TOPPLE = "Topple"
    VEX = "Vex"


@dataclass(frozen=True)
class HeldAdvantage:
    ability: AbilityType
    skill: SkillType
    initiative: bool
    requiresAttunement: bool = False


@dataclass(frozen=True)
class WornDescent:
    rate: int
    requiresAttunement: bool = True


@dataclass(frozen=True)
class WornJump:
    jump: FixedJump
    minimumSpeed: int
    requiresAttunement: bool = True


@dataclass(frozen=True)
class EquipmentDefinition:
    equipmentId: EquipmentId
    name: str
    category: EquipmentCategory
    cost: EquipmentCost
    weightLb: float = 0.0
    armorCategory: ArmorCategory | None = None
    armorClass: int = 0
    armorClassBonus: int = 0
    strengthRequirement: int | None = None
    stealthDisadvantage: bool = False
    weaponTraining: WeaponTrainingCategory | None = None
    weaponCategory: WeaponCategory | None = None
    attackRange: AttackRangeType | None = None
    damageDiceCount: int = 0
    damageDiceType: DiceType | None = None
    damageType: DamageType | None = None
    properties: tuple[WeaponProperty, ...] = ()
    normalRangeFeet: int | None = None
    longRangeFeet: int | None = None
    mastery: WeaponMastery | None = None
    toolType: ToolType | None = None
    notes: str = ""
    wornSpell: SpellId | None = None
    wornSlot: EquipmentSlot | None = None
    wornDescent: WornDescent | None = None
    wornJump: WornJump | None = None
    heldAdvantage: HeldAdvantage | None = None
    ammunition: EquipmentId | None = None
    packSize: int = 1

    @property
    def wornBenefit(self):
        return self.wornDescent or self.wornJump

    @property
    def itemType(self) -> EquipmentType:
        return equipment_type_for_category(self.category)

    @property
    def costLabel(self) -> str:
        return self.cost.label


def equipment_type_for_category(category: EquipmentCategory) -> EquipmentType:
    if category == EquipmentCategory.ARMOR:
        return EquipmentType.ARMOR
    if category == EquipmentCategory.SHIELD:
        return EquipmentType.SHIELD
    if category == EquipmentCategory.WEAPON:
        return EquipmentType.WEAPON
    return EquipmentType.GEAR


def valid_equipment_slots(item: EquipmentItem) -> set[EquipmentSlot]:
    definition = equipment_definition(item.definitionId) if item.definitionId else None
    if definition and definition.heldAdvantage:
        if item.quantity != 1 or item.itemType != definition.itemType:
            return {EquipmentSlot.CARRIED}
        return {EquipmentSlot.CARRIED, EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND}
    if definition and definition.wornSlot:
        if definition.wornBenefit and (item.quantity != 1 or item.itemType != definition.itemType):
            return {EquipmentSlot.CARRIED}
        return {EquipmentSlot.CARRIED, definition.wornSlot}
    if item.itemType == EquipmentType.ARMOR:
        return {EquipmentSlot.CARRIED, EquipmentSlot.ARMOR}
    if item.definitionId == EquipmentId.TORCHES and item.quantity == 1:
        return {EquipmentSlot.CARRIED, EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND}
    if item.itemType == EquipmentType.SHIELD:
        return {EquipmentSlot.CARRIED, EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND}
    if item.itemType != EquipmentType.WEAPON:
        return {EquipmentSlot.CARRIED}
    definition = equipment_definition(item.definitionId or item.id)
    properties = set(definition.properties) if definition is not None else set()
    if WeaponProperty.TWO_HANDED in properties:
        return {EquipmentSlot.CARRIED, EquipmentSlot.TWO_HANDS}
    slots = {EquipmentSlot.CARRIED, EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND}
    if definition is None or WeaponProperty.VERSATILE in properties:
        slots.add(EquipmentSlot.TWO_HANDS)
    return slots


def worn_benefit(actor, equipment, item):
    definition = EQUIPMENT_DEFINITIONS.get(item.definitionId)
    if not definition or not (rule := definition.wornBenefit):
        return None, ""
    if item.quantity != 1 or item.itemType != definition.itemType:
        return None, "Requires one individual item of the correct type."
    if rule.requiresAttunement:
        if item.attunedTo != actor:
            return None, "Requires attunement to this character."
        attuned = [i for i in equipment if i.attunedTo == actor]
        if len(attuned) > 3 or sum(i.definitionId == item.definitionId for i in attuned) != 1:
            return None, "Check attunement limits and duplicate items with the DM."
    if item.slot != definition.wornSlot:
        return None, definition.notes
    return rule, definition.notes


def worn_descent(actor, equipment, item):
    rule, note = worn_benefit(actor, equipment, item)
    return (rule, note) if isinstance(rule, WornDescent) else (None, "")


def active_grip(sheet: CharacterSheet) -> bool:
    return not any(c in sheet.conditions and c not in sheet.suppressedConditions
                   for c in (ConditionType.UNCONSCIOUS, ConditionType.DEAD))


def held_benefit(sheet: CharacterSheet, item: EquipmentItem) -> tuple[HeldAdvantage | None, str]:
    definition = equipment_definition(item.definitionId) if item.definitionId else None
    if not definition or not (rule := definition.heldAdvantage):
        return None, ""
    if item.quantity != 1 or item.itemType != definition.itemType:
        return None, "Requires one individual item of the correct type."
    if rule.requiresAttunement and item.attunedTo != sheet.id:
        return None, "Requires attunement to this character."
    if item.slot not in (EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND):
        return None, definition.notes
    if not active_grip(sheet):
        return None, "No active grip."
    return rule, definition.notes


def held_advantages(sheet: CharacterSheet):
    for item in sheet.equipment:
        rule, _ = held_benefit(sheet, item)
        if rule:
            yield item.name, rule


def check_advantages(sheet: CharacterSheet, ability: AbilityType, skill: SkillType | None) -> list[str]:
    if skill is None:
        return []
    return [name for name, rule in held_advantages(sheet) if rule.ability == ability and rule.skill == skill]


def equipment_definition(value: str | EquipmentId) -> EquipmentDefinition | None:
    equipment_id = value if isinstance(value, EquipmentId) else enum_value(EquipmentId, value)
    return EQUIPMENT_DEFINITIONS.get(equipment_id)


def equipment_item(value: str | EquipmentId, *, quantity: int = 1, name: str | None = None, notes: str = "") -> EquipmentItem | None:
    definition = equipment_definition(value)
    if definition is None:
        return None
    return EquipmentItem(
        id=equipment_item_id(definition.equipmentId, name),
        name=name or definition.name,
        definitionId=definition.equipmentId,
        quantity=quantity,
        weight=float(definition.weightLb * quantity / definition.packSize),
        notes=notes or definition.notes,
        itemType=definition.itemType,
        slot=EquipmentSlot.CARRIED,
        armorCategory=definition.armorCategory,
        armorClass=definition.armorClass,
        armorClassBonus=definition.armorClassBonus,
    )


def equipment_item_id(equipment_id: EquipmentId, name: str | None = None) -> str:
    suffix = re.sub(r"[^a-zA-Z0-9]+", "-", (name or enum_key(equipment_id))).strip("-").lower()
    return suffix or enum_key(equipment_id)


def tool_equipment_item(tool_type: ToolType, *, quantity: int = 1) -> EquipmentItem:
    if tool_type in SAMPLE_TOOLS:
        item = equipment_item(SAMPLE_TOOLS[tool_type], quantity=quantity)
        item.id = enum_key(tool_type)
        return item
    return EquipmentItem(
        id=enum_key(tool_type),
        name=enum_label(tool_type),
        quantity=quantity,
        itemType=EquipmentType.GEAR,
        slot=EquipmentSlot.CARRIED,
        notes="Tool from background equipment.",
    )


def weapon_definition(
    equipment_id: EquipmentId,
    training: WeaponTrainingCategory,
    category: WeaponCategory,
    damage_dice_count: int,
    damage_dice_type: DiceType,
    damage_type: DamageType,
    properties: tuple[WeaponProperty, ...],
    mastery: WeaponMastery,
    weight: float,
    cost: EquipmentCost,
    normal_range: int | None = None,
    long_range: int | None = None,
    ammunition: EquipmentId | None = None,
) -> EquipmentDefinition:
    return EquipmentDefinition(
        equipmentId=equipment_id,
        name=equipment_id.value,
        category=EquipmentCategory.WEAPON,
        cost=cost,
        weightLb=weight,
        weaponTraining=training,
        weaponCategory=category,
        attackRange=AttackRangeType.RANGED if category == WeaponCategory.RANGED else AttackRangeType.MELEE,
        damageDiceCount=damage_dice_count,
        damageDiceType=damage_dice_type,
        damageType=damage_type,
        properties=properties,
        normalRangeFeet=normal_range,
        longRangeFeet=long_range,
        ammunition=ammunition,
        mastery=mastery,
    )


def gear_definition(equipment_id: EquipmentId, weight: float, cost: EquipmentCost, notes: str = "", category: EquipmentCategory = EquipmentCategory.ADVENTURING_GEAR, *, pack_size: int = 1) -> EquipmentDefinition:
    return EquipmentDefinition(equipment_id, equipment_id.value, category, cost, weight, notes=notes, packSize=pack_size)


EQUIPMENT_DEFINITIONS: dict[EquipmentId, EquipmentDefinition] = {
    EquipmentId.HANDAXE: weapon_definition(
        EquipmentId.HANDAXE, WeaponTrainingCategory.SIMPLE, WeaponCategory.MELEE,
        1, DiceType.D6, DamageType.SLASHING, (WeaponProperty.LIGHT, WeaponProperty.THROWN,),
        WeaponMastery.VEX, 2, cost_gp(5), 20, 60,
    ),
    EquipmentId.BATTLEAXE: weapon_definition(
        EquipmentId.BATTLEAXE, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D8, DamageType.SLASHING, (WeaponProperty.VERSATILE,),
        WeaponMastery.TOPPLE, 4, cost_gp(10),
    ),
    EquipmentId.FLAIL: weapon_definition(
        EquipmentId.FLAIL, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D8, DamageType.BLUDGEONING, (),
        WeaponMastery.SAP, 2, cost_gp(10),
    ),
    EquipmentId.GREATAXE: weapon_definition(
        EquipmentId.GREATAXE, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D12, DamageType.SLASHING, (WeaponProperty.HEAVY, WeaponProperty.TWO_HANDED,),
        WeaponMastery.CLEAVE, 7, cost_gp(30),
    ),
    EquipmentId.GREATSWORD: weapon_definition(
        EquipmentId.GREATSWORD, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        2, DiceType.D6, DamageType.SLASHING, (WeaponProperty.HEAVY, WeaponProperty.TWO_HANDED,),
        WeaponMastery.GRAZE, 6, cost_gp(50),
    ),
    EquipmentId.LANCE: weapon_definition(
        EquipmentId.LANCE, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D10, DamageType.PIERCING, (WeaponProperty.HEAVY, WeaponProperty.REACH, WeaponProperty.TWO_HANDED,),
        WeaponMastery.TOPPLE, 6, cost_gp(10),
    ),
    EquipmentId.LONGSWORD: weapon_definition(
        EquipmentId.LONGSWORD, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D8, DamageType.SLASHING, (WeaponProperty.VERSATILE,),
        WeaponMastery.SAP, 3, cost_gp(15),
    ),
    EquipmentId.MAUL: weapon_definition(
        EquipmentId.MAUL, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        2, DiceType.D6, DamageType.BLUDGEONING, (WeaponProperty.HEAVY, WeaponProperty.TWO_HANDED,),
        WeaponMastery.TOPPLE, 10, cost_gp(10),
    ),
    EquipmentId.MORNINGSTAR: weapon_definition(
        EquipmentId.MORNINGSTAR, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D8, DamageType.PIERCING, (),
        WeaponMastery.SAP, 4, cost_gp(15),
    ),
    EquipmentId.RAPIER: weapon_definition(
        EquipmentId.RAPIER, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D8, DamageType.PIERCING, (WeaponProperty.FINESSE,),
        WeaponMastery.VEX, 2, cost_gp(25),
    ),
    EquipmentId.SCIMITAR: weapon_definition(
        EquipmentId.SCIMITAR, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D6, DamageType.SLASHING, (WeaponProperty.FINESSE, WeaponProperty.LIGHT,),
        WeaponMastery.NICK, 3, cost_gp(25),
    ),
    EquipmentId.SHORTSWORD: weapon_definition(
        EquipmentId.SHORTSWORD, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D6, DamageType.PIERCING, (WeaponProperty.FINESSE, WeaponProperty.LIGHT,),
        WeaponMastery.VEX, 2, cost_gp(10),
    ),
    EquipmentId.TRIDENT: weapon_definition(
        EquipmentId.TRIDENT, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D8, DamageType.PIERCING, (WeaponProperty.THROWN, WeaponProperty.VERSATILE,),
        WeaponMastery.TOPPLE, 4, cost_gp(5), 20, 60,
    ),
    EquipmentId.WARHAMMER: weapon_definition(
        EquipmentId.WARHAMMER, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D8, DamageType.BLUDGEONING, (WeaponProperty.VERSATILE,),
        WeaponMastery.PUSH, 5, cost_gp(15),
    ),
    EquipmentId.WAR_PICK: weapon_definition(
        EquipmentId.WAR_PICK, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D8, DamageType.PIERCING, (WeaponProperty.VERSATILE,),
        WeaponMastery.SAP, 2, cost_gp(5),
    ),
    EquipmentId.WHIP: weapon_definition(
        EquipmentId.WHIP, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE,
        1, DiceType.D4, DamageType.SLASHING, (WeaponProperty.FINESSE, WeaponProperty.REACH,),
        WeaponMastery.SLOW, 3, cost_gp(2),
    ),
    EquipmentId.DAGGER: weapon_definition(EquipmentId.DAGGER, WeaponTrainingCategory.SIMPLE, WeaponCategory.MELEE, 1, DiceType.D4, DamageType.PIERCING, (WeaponProperty.FINESSE, WeaponProperty.LIGHT, WeaponProperty.THROWN), WeaponMastery.NICK, 1, cost_gp(2), 20, 60),
    EquipmentId.CLUB: weapon_definition(EquipmentId.CLUB, WeaponTrainingCategory.SIMPLE, WeaponCategory.MELEE, 1, DiceType.D4, DamageType.BLUDGEONING, (WeaponProperty.LIGHT,), WeaponMastery.SLOW, 2, cost_sp(1)),
    EquipmentId.GREATCLUB: weapon_definition(EquipmentId.GREATCLUB, WeaponTrainingCategory.SIMPLE, WeaponCategory.MELEE, 1, DiceType.D8, DamageType.BLUDGEONING, (WeaponProperty.TWO_HANDED,), WeaponMastery.PUSH, 10, cost_sp(2)),
    EquipmentId.JAVELIN: weapon_definition(EquipmentId.JAVELIN, WeaponTrainingCategory.SIMPLE, WeaponCategory.MELEE, 1, DiceType.D6, DamageType.PIERCING, (WeaponProperty.THROWN,), WeaponMastery.SLOW, 2, cost_sp(5), 30, 120),
    EquipmentId.LIGHT_CROSSBOW: weapon_definition(EquipmentId.LIGHT_CROSSBOW, WeaponTrainingCategory.SIMPLE, WeaponCategory.RANGED, 1, DiceType.D8, DamageType.PIERCING, (WeaponProperty.AMMUNITION, WeaponProperty.LOADING, WeaponProperty.TWO_HANDED), WeaponMastery.SLOW, 5, cost_gp(25), 80, 320, EquipmentId.BOLTS),
    EquipmentId.LIGHT_HAMMER: weapon_definition(EquipmentId.LIGHT_HAMMER, WeaponTrainingCategory.SIMPLE, WeaponCategory.MELEE, 1, DiceType.D4, DamageType.BLUDGEONING, (WeaponProperty.LIGHT, WeaponProperty.THROWN), WeaponMastery.NICK, 2, cost_gp(2), 20, 60),
    EquipmentId.MACE: weapon_definition(EquipmentId.MACE, WeaponTrainingCategory.SIMPLE, WeaponCategory.MELEE, 1, DiceType.D6, DamageType.BLUDGEONING, (), WeaponMastery.SAP, 4, cost_gp(5)),
    EquipmentId.QUARTERSTAFF: weapon_definition(EquipmentId.QUARTERSTAFF, WeaponTrainingCategory.SIMPLE, WeaponCategory.MELEE, 1, DiceType.D6, DamageType.BLUDGEONING, (WeaponProperty.VERSATILE,), WeaponMastery.TOPPLE, 4, cost_sp(2)),
    EquipmentId.SHORTBOW: weapon_definition(EquipmentId.SHORTBOW, WeaponTrainingCategory.SIMPLE, WeaponCategory.RANGED, 1, DiceType.D6, DamageType.PIERCING, (WeaponProperty.AMMUNITION, WeaponProperty.TWO_HANDED), WeaponMastery.VEX, 2, cost_gp(25), 80, 320, EquipmentId.ARROWS),
    EquipmentId.SICKLE: weapon_definition(EquipmentId.SICKLE, WeaponTrainingCategory.SIMPLE, WeaponCategory.MELEE, 1, DiceType.D4, DamageType.SLASHING, (WeaponProperty.LIGHT,), WeaponMastery.NICK, 2, cost_gp(1)),
    EquipmentId.SPEAR: weapon_definition(EquipmentId.SPEAR, WeaponTrainingCategory.SIMPLE, WeaponCategory.MELEE, 1, DiceType.D6, DamageType.PIERCING, (WeaponProperty.THROWN, WeaponProperty.VERSATILE), WeaponMastery.SAP, 3, cost_gp(1), 20, 60),
    EquipmentId.GLAIVE: weapon_definition(EquipmentId.GLAIVE, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE, 1, DiceType.D10, DamageType.SLASHING, (WeaponProperty.HEAVY, WeaponProperty.REACH, WeaponProperty.TWO_HANDED), WeaponMastery.GRAZE, 6, cost_gp(20)),
    EquipmentId.HALBERD: weapon_definition(EquipmentId.HALBERD, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE, 1, DiceType.D10, DamageType.SLASHING, (WeaponProperty.HEAVY, WeaponProperty.REACH, WeaponProperty.TWO_HANDED), WeaponMastery.CLEAVE, 6, cost_gp(20)),
    EquipmentId.HAND_CROSSBOW: weapon_definition(EquipmentId.HAND_CROSSBOW, WeaponTrainingCategory.MARTIAL, WeaponCategory.RANGED, 1, DiceType.D6, DamageType.PIERCING, (WeaponProperty.AMMUNITION, WeaponProperty.LIGHT, WeaponProperty.LOADING), WeaponMastery.VEX, 3, cost_gp(75), 30, 120, EquipmentId.BOLTS),
    EquipmentId.HEAVY_CROSSBOW: weapon_definition(EquipmentId.HEAVY_CROSSBOW, WeaponTrainingCategory.MARTIAL, WeaponCategory.RANGED, 1, DiceType.D10, DamageType.PIERCING, (WeaponProperty.AMMUNITION, WeaponProperty.HEAVY, WeaponProperty.LOADING, WeaponProperty.TWO_HANDED), WeaponMastery.PUSH, 18, cost_gp(50), 100, 400, EquipmentId.BOLTS),
    EquipmentId.PIKE: weapon_definition(EquipmentId.PIKE, WeaponTrainingCategory.MARTIAL, WeaponCategory.MELEE, 1, DiceType.D10, DamageType.PIERCING, (WeaponProperty.HEAVY, WeaponProperty.REACH, WeaponProperty.TWO_HANDED), WeaponMastery.PUSH, 18, cost_gp(5)),
    EquipmentId.ARCANE_FOCUS: gear_definition(EquipmentId.ARCANE_FOCUS, 0, VARIABLE_COST, category=EquipmentCategory.FOCUS),
    EquipmentId.ARROWS: gear_definition(EquipmentId.ARROWS, 1, cost_gp(1), "Ammunition for bows.", EquipmentCategory.AMMUNITION, pack_size=20),
    EquipmentId.BOLTS: gear_definition(EquipmentId.BOLTS, 1.5, cost_gp(1), "Ammunition for crossbows.", EquipmentCategory.AMMUNITION, pack_size=20),
    EquipmentId.BOOK: gear_definition(EquipmentId.BOOK, 5, cost_gp(25)),
    EquipmentId.HELM_OF_COMPREHENDING_LANGUAGES: EquipmentDefinition(
        EquipmentId.HELM_OF_COMPREHENDING_LANGUAGES, "Helm of Comprehending Languages",
        EquipmentCategory.CLOTHING, VARIABLE_COST, wornSpell=SpellId.COMPREHEND_LANGUAGES,
        wornSlot=EquipmentSlot.HEAD, notes="Wear on your head to cast Comprehend Languages.",
    ),
    EquipmentId.BACKPACK: gear_definition(EquipmentId.BACKPACK, 5, cost_gp(2)),
    EquipmentId.BALL_BEARINGS: gear_definition(EquipmentId.BALL_BEARINGS, 2, cost_gp(1)),
    EquipmentId.BASKET: gear_definition(EquipmentId.BASKET, 2, cost_sp(4)),
    EquipmentId.BEDROLL: gear_definition(EquipmentId.BEDROLL, 7, cost_gp(1)),
    EquipmentId.BELL: gear_definition(EquipmentId.BELL, 0, cost_gp(1)),
    EquipmentId.BLANKET: gear_definition(EquipmentId.BLANKET, 3, cost_sp(5)),
    EquipmentId.BLOCK_AND_TACKLE: gear_definition(EquipmentId.BLOCK_AND_TACKLE, 5, cost_gp(1)),
    EquipmentId.BULLSEYE_LANTERN: gear_definition(EquipmentId.BULLSEYE_LANTERN, 2, cost_gp(10)),
    EquipmentId.BUCKET: gear_definition(EquipmentId.BUCKET, 2, cost_cp(5)),
    EquipmentId.CALTROPS: gear_definition(EquipmentId.CALTROPS, 2, cost_gp(1)),
    EquipmentId.CANDLES: gear_definition(EquipmentId.CANDLES, 0, cost_cp(1)),
    EquipmentId.CHAIN: gear_definition(EquipmentId.CHAIN, 10, cost_gp(5)),
    EquipmentId.CLIMBERS_KIT: gear_definition(EquipmentId.CLIMBERS_KIT, 12, cost_gp(25)),
    EquipmentId.COSTUME: gear_definition(EquipmentId.COSTUME, 4, cost_gp(5), category=EquipmentCategory.CLOTHING),
    EquipmentId.CROWBAR: gear_definition(EquipmentId.CROWBAR, 5, cost_gp(2)),
    EquipmentId.FINE_CLOTHES: gear_definition(EquipmentId.FINE_CLOTHES, 6, cost_gp(15), category=EquipmentCategory.CLOTHING),
    EquipmentId.BAGPIPES: gear_definition(EquipmentId.BAGPIPES, 6, cost_gp(30), category=EquipmentCategory.TOOL),
    EquipmentId.DRUM: gear_definition(EquipmentId.DRUM, 3, cost_gp(6), category=EquipmentCategory.TOOL),
    EquipmentId.DULCIMER: gear_definition(EquipmentId.DULCIMER, 10, cost_gp(25), category=EquipmentCategory.TOOL),
    EquipmentId.FLUTE: gear_definition(EquipmentId.FLUTE, 1, cost_gp(2), category=EquipmentCategory.TOOL),
    EquipmentId.HORN: gear_definition(EquipmentId.HORN, 2, cost_gp(3), category=EquipmentCategory.TOOL),
    EquipmentId.LUTE: gear_definition(EquipmentId.LUTE, 2, cost_gp(35), category=EquipmentCategory.TOOL),
    EquipmentId.LYRE: gear_definition(EquipmentId.LYRE, 2, cost_gp(30), category=EquipmentCategory.TOOL),
    EquipmentId.PAN_FLUTE: gear_definition(EquipmentId.PAN_FLUTE, 2, cost_gp(12), category=EquipmentCategory.TOOL),
    EquipmentId.SHAWM: gear_definition(EquipmentId.SHAWM, 1, cost_gp(2), category=EquipmentCategory.TOOL),
    EquipmentId.VIOL: gear_definition(EquipmentId.VIOL, 1, cost_gp(30), category=EquipmentCategory.TOOL),
    EquipmentId.THIEVES_TOOLS: gear_definition(EquipmentId.THIEVES_TOOLS, 1, cost_gp(25), category=EquipmentCategory.TOOL),
    EquipmentId.DICE_SET: gear_definition(EquipmentId.DICE_SET, 0, cost_sp(1), category=EquipmentCategory.TOOL),
    EquipmentId.DRAGONCHESS_SET: gear_definition(EquipmentId.DRAGONCHESS_SET, 0, cost_gp(1), category=EquipmentCategory.TOOL),
    EquipmentId.PLAYING_CARD_SET: gear_definition(EquipmentId.PLAYING_CARD_SET, 0, cost_sp(5), category=EquipmentCategory.TOOL),
    EquipmentId.THREE_DRAGON_ANTE_SET: gear_definition(EquipmentId.THREE_DRAGON_ANTE_SET, 0, cost_gp(1), category=EquipmentCategory.TOOL),
    EquipmentId.GAMING_SET: gear_definition(EquipmentId.GAMING_SET, 0, VARIABLE_COST, category=EquipmentCategory.TOOL),
    EquipmentId.GLASS_BOTTLE: gear_definition(EquipmentId.GLASS_BOTTLE, 2, cost_gp(2)),
    EquipmentId.GRAPPLING_HOOK: gear_definition(EquipmentId.GRAPPLING_HOOK, 4, cost_gp(2)),
    EquipmentId.BOOTS_OF_STRIDING_AND_SPRINGING: EquipmentDefinition(
        EquipmentId.BOOTS_OF_STRIDING_AND_SPRINGING, EquipmentId.BOOTS_OF_STRIDING_AND_SPRINGING.value,
        EquipmentCategory.CLOTHING, VARIABLE_COST, wornSlot=EquipmentSlot.FEET,
        wornJump=WornJump(FixedJump(ResourceId.SPRINGING_BOOTS, 30, 10), minimumSpeed=30),
        notes="Wear the attuned pair for a minimum Speed of 30 ft before conditions and one fixed jump on each turn of yours.",
    ),
    EquipmentId.RING_OF_FEATHER_FALLING: EquipmentDefinition(
        EquipmentId.RING_OF_FEATHER_FALLING, EquipmentId.RING_OF_FEATHER_FALLING.value,
        EquipmentCategory.CLOTHING, VARIABLE_COST, wornSlot=EquipmentSlot.FINGER,
        wornDescent=WornDescent(60), notes="While worn and attuned, descend 60 feet per round without falling damage.",
    ),
    EquipmentId.SENTINEL_SHIELD: EquipmentDefinition(
        EquipmentId.SENTINEL_SHIELD, EquipmentId.SENTINEL_SHIELD.value, EquipmentCategory.SHIELD,
        VARIABLE_COST, 6, armorClassBonus=2,
        heldAdvantage=HeldAdvantage(AbilityType.WISDOM, SkillType.PERCEPTION, initiative=True),
        notes="While strapped and held, gain Advantage on Initiative and Wisdom (Perception). Don or doff with Utilize.",
    ),
    EquipmentId.ROD_OF_ALERTNESS: EquipmentDefinition(
        EquipmentId.ROD_OF_ALERTNESS, EquipmentId.ROD_OF_ALERTNESS.value, EquipmentCategory.FOCUS,
        VARIABLE_COST, 2,
        heldAdvantage=HeldAdvantage(AbilityType.WISDOM, SkillType.PERCEPTION, initiative=True, requiresAttunement=True),
        notes="While attuned and holding the rod, gain Advantage on Initiative and Wisdom (Perception).",
    ),
    EquipmentId.CHIME_OF_OPENING: gear_definition(
        EquipmentId.CHIME_OF_OPENING, 1, VARIABLE_COST,
        "Rare wondrous item. Strike to cast Knock as a Magic action. Cracks after ten uses.",
    ),
    EquipmentId.HEALERS_KIT: gear_definition(EquipmentId.HEALERS_KIT, 3, cost_gp(5)),
    EquipmentId.HOLY_SYMBOL: gear_definition(EquipmentId.HOLY_SYMBOL, 0, cost_gp(5), category=EquipmentCategory.FOCUS),
    EquipmentId.HOLY_WATER: gear_definition(EquipmentId.HOLY_WATER, 1, cost_gp(25)),
    EquipmentId.HOODED_LANTERN: gear_definition(EquipmentId.HOODED_LANTERN, 2, cost_gp(5)),
    EquipmentId.HUNTING_TRAP: gear_definition(EquipmentId.HUNTING_TRAP, 25, cost_gp(5)),
    EquipmentId.INK: gear_definition(EquipmentId.INK, 0, cost_gp(10)),
    EquipmentId.INK_PEN: gear_definition(EquipmentId.INK_PEN, 0, cost_cp(2)),
    EquipmentId.IRON_POT: gear_definition(EquipmentId.IRON_POT, 10, cost_gp(2)),
    EquipmentId.IRON_SPIKES: gear_definition(EquipmentId.IRON_SPIKES, 5, cost_gp(1)),
    EquipmentId.LADDER: gear_definition(EquipmentId.LADDER, 25, cost_sp(1)),
    EquipmentId.LAMP: gear_definition(EquipmentId.LAMP, 1, cost_sp(5)),
    EquipmentId.MANACLES: gear_definition(EquipmentId.MANACLES, 6, cost_gp(2)),
    EquipmentId.MAP: gear_definition(EquipmentId.MAP, 0, cost_gp(1)),
    EquipmentId.MAP_OR_SCROLL_CASE: gear_definition(EquipmentId.MAP_OR_SCROLL_CASE, 1, cost_gp(1)),
    EquipmentId.MIRROR: gear_definition(EquipmentId.MIRROR, 0.5, cost_gp(5)),
    EquipmentId.MUSICAL_INSTRUMENT: gear_definition(EquipmentId.MUSICAL_INSTRUMENT, 0, VARIABLE_COST, category=EquipmentCategory.TOOL),
    EquipmentId.NET: gear_definition(EquipmentId.NET, 3, cost_gp(1)),
    EquipmentId.ACID: gear_definition(EquipmentId.ACID, 1, cost_gp(25)),
    EquipmentId.ALCHEMISTS_SUPPLIES: gear_definition(EquipmentId.ALCHEMISTS_SUPPLIES, 8, cost_gp(50), category=EquipmentCategory.TOOL),
    EquipmentId.BREWERS_SUPPLIES: gear_definition(EquipmentId.BREWERS_SUPPLIES, 9, cost_gp(20), category=EquipmentCategory.TOOL),
    EquipmentId.CARTOGRAPHERS_TOOLS: gear_definition(EquipmentId.CARTOGRAPHERS_TOOLS, 6, cost_gp(15), category=EquipmentCategory.TOOL),
    EquipmentId.NAVIGATORS_TOOLS: gear_definition(EquipmentId.NAVIGATORS_TOOLS, 2, cost_gp(25), category=EquipmentCategory.TOOL),
    EquipmentId.CARPENTERS_TOOLS: gear_definition(EquipmentId.CARPENTERS_TOOLS, 6, cost_gp(8), category=EquipmentCategory.TOOL),
    EquipmentId.SMITHS_TOOLS: gear_definition(EquipmentId.SMITHS_TOOLS, 8, cost_gp(20), category=EquipmentCategory.TOOL),
    EquipmentId.CALLIGRAPHERS_SUPPLIES: gear_definition(EquipmentId.CALLIGRAPHERS_SUPPLIES, 5, cost_gp(10), category=EquipmentCategory.TOOL),
    EquipmentId.FORGERY_KIT: gear_definition(EquipmentId.FORGERY_KIT, 5, cost_gp(15), category=EquipmentCategory.TOOL),
    EquipmentId.DISGUISE_KIT: gear_definition(EquipmentId.DISGUISE_KIT, 3, cost_gp(25), category=EquipmentCategory.TOOL),
    EquipmentId.LEATHERWORKERS_TOOLS: gear_definition(EquipmentId.LEATHERWORKERS_TOOLS, 5, cost_gp(5), category=EquipmentCategory.TOOL),
    EquipmentId.MASONS_TOOLS: gear_definition(EquipmentId.MASONS_TOOLS, 8, cost_gp(10), category=EquipmentCategory.TOOL),
    EquipmentId.PAINTERS_SUPPLIES: gear_definition(EquipmentId.PAINTERS_SUPPLIES, 5, cost_gp(10), category=EquipmentCategory.TOOL),
    EquipmentId.WEAVERS_TOOLS: gear_definition(EquipmentId.WEAVERS_TOOLS, 5, cost_gp(1), category=EquipmentCategory.TOOL),
    EquipmentId.WOODCARVERS_TOOLS: gear_definition(EquipmentId.WOODCARVERS_TOOLS, 5, cost_gp(1), category=EquipmentCategory.TOOL),
    EquipmentId.TINKERS_TOOLS: gear_definition(EquipmentId.TINKERS_TOOLS, 10, cost_gp(50), category=EquipmentCategory.TOOL),
    EquipmentId.COBBLERS_TOOLS: gear_definition(EquipmentId.COBBLERS_TOOLS, 5, cost_gp(5), category=EquipmentCategory.TOOL),
    EquipmentId.COOKS_UTENSILS: gear_definition(EquipmentId.COOKS_UTENSILS, 8, cost_gp(1), category=EquipmentCategory.TOOL),
    EquipmentId.GLASSBLOWERS_TOOLS: gear_definition(EquipmentId.GLASSBLOWERS_TOOLS, 5, cost_gp(30), category=EquipmentCategory.TOOL),
    EquipmentId.JEWELERS_TOOLS: gear_definition(EquipmentId.JEWELERS_TOOLS, 2, cost_gp(25), category=EquipmentCategory.TOOL),
    EquipmentId.POTTERS_TOOLS: gear_definition(EquipmentId.POTTERS_TOOLS, 3, cost_gp(10), category=EquipmentCategory.TOOL),
    EquipmentId.HERBALISM_KIT: gear_definition(EquipmentId.HERBALISM_KIT, 3, cost_gp(5), category=EquipmentCategory.TOOL),
    EquipmentId.POISONERS_KIT: gear_definition(EquipmentId.POISONERS_KIT, 2, cost_gp(50), category=EquipmentCategory.TOOL),
    EquipmentId.ALCHEMISTS_FIRE: gear_definition(EquipmentId.ALCHEMISTS_FIRE, 1, cost_gp(50)),
    EquipmentId.OIL: gear_definition(EquipmentId.OIL, 1, cost_sp(1)),
    EquipmentId.PAPER: gear_definition(EquipmentId.PAPER, 0, cost_sp(2)),
    EquipmentId.PARCHMENT: gear_definition(EquipmentId.PARCHMENT, 0, cost_sp(1)),
    EquipmentId.PERFUME: gear_definition(EquipmentId.PERFUME, 0, cost_gp(5)),
    EquipmentId.POLE: gear_definition(EquipmentId.POLE, 7, cost_cp(5)),
    EquipmentId.PORTABLE_RAM: gear_definition(EquipmentId.PORTABLE_RAM, 35, cost_gp(4)),
    EquipmentId.POUCH: gear_definition(EquipmentId.POUCH, 1, cost_sp(5)),
    EquipmentId.QUIVER: gear_definition(EquipmentId.QUIVER, 1, cost_gp(1)),
    EquipmentId.RATIONS: gear_definition(EquipmentId.RATIONS, 2, cost_sp(5)),
    EquipmentId.ROBE: gear_definition(EquipmentId.ROBE, 4, cost_gp(1), category=EquipmentCategory.CLOTHING),
    EquipmentId.ROPE: gear_definition(EquipmentId.ROPE, 5, cost_gp(1)),
    EquipmentId.SHOVEL: gear_definition(EquipmentId.SHOVEL, 5, cost_gp(2)),
    EquipmentId.SIGNAL_WHISTLE: gear_definition(EquipmentId.SIGNAL_WHISTLE, 0, cost_cp(5)),
    EquipmentId.STRING: gear_definition(EquipmentId.STRING, 0, cost_sp(1)),
    EquipmentId.TENT: gear_definition(EquipmentId.TENT, 20, cost_gp(2)),
    EquipmentId.TINDERBOX: gear_definition(EquipmentId.TINDERBOX, 1, cost_sp(5)),
    EquipmentId.TORCHES: gear_definition(EquipmentId.TORCHES, 1, cost_cp(1)),
    EquipmentId.TRAVELERS_CLOTHES: gear_definition(EquipmentId.TRAVELERS_CLOTHES, 4, cost_gp(2), category=EquipmentCategory.CLOTHING),
    EquipmentId.VIAL: gear_definition(EquipmentId.VIAL, 0, cost_gp(1)),
    EquipmentId.WATERSKIN: gear_definition(EquipmentId.WATERSKIN, 5, cost_sp(2)),
}
