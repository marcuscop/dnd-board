from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from dnd_board.character_sheet import AbilityType, enum_key
from dnd_board.rules.shared.tool_types import MUSICAL_INSTRUMENT_OPTIONS, ToolType
from dnd_board.rules.equipment import EQUIPMENT_DEFINITIONS, SAMPLE_TOOLS, EquipmentCost, VARIABLE_COST, cost_gp, cost_sp


SLEIGHT_LOCKS = ("Standard Lock", "Manacles")


class ToolCategory(Enum):
    ARTISAN = "Artisan Tools"
    GAMING_SET = "Gaming Set"
    MUSICAL_INSTRUMENT = "Musical Instrument"
    OTHER = "Other Tools"


@dataclass(frozen=True)
class ToolWork:
    subject: str
    detail: str | None = None
    choices: tuple[str, ...] = ()
    requirement: str | None = None
    guidance: str | None = None
    sharedSet: bool = False
    participant: bool = False
    sleightChoices: tuple[str, ...] = ()


@dataclass(frozen=True)
class ToolUtilizeAction:
    description: str
    dc: int
    work: ToolWork | None = None
    inquiry: bool = False


@dataclass(frozen=True)
class ToolDefinition:
    toolType: ToolType
    category: ToolCategory
    ability: AbilityType
    weightLb: int | None
    cost: EquipmentCost
    utilizeActions: tuple[ToolUtilizeAction, ...] = ()
    craftOutputs: tuple[str, ...] = ()
    variantParent: ToolType | None = None
    hasVariants: bool = False

    @property
    def costLabel(self) -> str:
        return self.cost.label


def tool_definition(tool_type: ToolType) -> ToolDefinition:
    return TOOL_DEFINITIONS[tool_type]


def utilize_actions(tool: ToolType) -> tuple[ToolUtilizeAction, ...]:
    definition = tool_definition(tool)
    if definition.variantParent and not definition.utilizeActions:
        return tool_definition(definition.variantParent).utilizeActions
    return definition.utilizeActions


def tool_definitions() -> dict[ToolType, ToolDefinition]:
    return dict(TOOL_DEFINITIONS)


def serialized_tool_details() -> dict[str, dict]:
    return {
        enum_key(tool_type): {
            "category": definition.category.value,
            "ability": enum_key(definition.ability),
            "weightLb": definition.weightLb,
            "cost": definition.costLabel,
            "utilizeActions": [
                {"description": action.description, "dc": action.dc}
                for action in definition.utilizeActions
            ],
            "craftOutputs": list(definition.craftOutputs),
            "hasVariants": definition.hasVariants,
            "variantParent": enum_key(definition.variantParent) if definition.variantParent else None,
        }
        for tool_type, definition in TOOL_DEFINITIONS.items()
    }


def artisan_tool(tool_type: ToolType, ability: AbilityType, weight: int, cost: EquipmentCost, utilize: tuple[ToolUtilizeAction, ...], craft: tuple[str, ...]) -> ToolDefinition:
    return ToolDefinition(tool_type, ToolCategory.ARTISAN, ability, weight, cost, utilize, craft)


def other_tool(tool_type: ToolType, ability: AbilityType, weight: int | None, cost: EquipmentCost, utilize: tuple[ToolUtilizeAction, ...], craft: tuple[str, ...] = ()) -> ToolDefinition:
    return ToolDefinition(tool_type, ToolCategory.OTHER, ability, weight, cost, utilize, craft)


def gaming_set(tool_type: ToolType, cost: EquipmentCost) -> ToolDefinition:
    return ToolDefinition(tool_type, ToolCategory.GAMING_SET, AbilityType.WISDOM, None, cost, variantParent=ToolType.GAMING_SET)


def musical_instrument(tool_type: ToolType) -> ToolDefinition:
    gear = EQUIPMENT_DEFINITIONS[SAMPLE_TOOLS[tool_type]]
    return ToolDefinition(tool_type, ToolCategory.MUSICAL_INSTRUMENT, AbilityType.CHARISMA,
                          int(gear.weightLb), gear.cost, variantParent=ToolType.MUSICAL_INSTRUMENT)


TOOL_DEFINITIONS: dict[ToolType, ToolDefinition] = {
    ToolType.ARTISANS_TOOLS: ToolDefinition(ToolType.ARTISANS_TOOLS, ToolCategory.ARTISAN, AbilityType.INTELLIGENCE, None, VARIABLE_COST, hasVariants=True),
    ToolType.ALCHEMISTS_SUPPLIES: artisan_tool(ToolType.ALCHEMISTS_SUPPLIES, AbilityType.INTELLIGENCE, 8, cost_gp(50), (ToolUtilizeAction("Identify a substance", 15, inquiry=True), ToolUtilizeAction("Start a fire", 15)), ("Acid", "Alchemist's Fire", "Component Pouch", "Oil", "Paper", "Perfume")),
    ToolType.BREWERS_SUPPLIES: artisan_tool(ToolType.BREWERS_SUPPLIES, AbilityType.INTELLIGENCE, 9, cost_gp(20), (ToolUtilizeAction("Detect poisoned drink", 15, inquiry=True), ToolUtilizeAction("Identify alcohol", 10, inquiry=True)), ("Antitoxin",)),
    ToolType.CALLIGRAPHERS_SUPPLIES: artisan_tool(ToolType.CALLIGRAPHERS_SUPPLIES, AbilityType.DEXTERITY, 5, cost_gp(10), (ToolUtilizeAction("Write text with impressive flourishes that guard against forgery", 15, ToolWork(
        "Public document label", guidance="Keep the text private. The DM judges how the flourishes guard against forgery.")),), ("Ink", "Spell Scroll")),
    ToolType.CARPENTERS_TOOLS: artisan_tool(ToolType.CARPENTERS_TOOLS, AbilityType.STRENGTH, 6, cost_gp(8), (ToolUtilizeAction("Seal or pry open a door or container", 20, ToolWork(
        "Public object name", "Operation", ("Seal door", "Seal container", "Pry open door", "Pry open container"),
        guidance="The DM handles object state and special protections. This does not pick locks or deal damage.")),), ("Club", "Greatclub", "Quarterstaff", "Barrel", "Chest", "Ladder", "Pole", "Portable Ram", "Torch")),
    ToolType.CARTOGRAPHERS_TOOLS: artisan_tool(ToolType.CARTOGRAPHERS_TOOLS, AbilityType.WISDOM, 6, cost_gp(15), (ToolUtilizeAction("Draft a map of a small area", 15, ToolWork(
        "Public area name", requirement="The area is small.",
        guidance="The DM supplies map details and judges accuracy. A draft does not automatically grant a bonus.")),), ("Map",)),
    ToolType.COBBLERS_TOOLS: artisan_tool(ToolType.COBBLERS_TOOLS, AbilityType.DEXTERITY, 5, cost_gp(5), (ToolUtilizeAction("Modify footwear to grant Advantage on the wearer's next Dexterity (Acrobatics) check", 10),), ("Climber's Kit",)),
    ToolType.COOKS_UTENSILS: artisan_tool(ToolType.COOKS_UTENSILS, AbilityType.WISDOM, 8, cost_gp(1), (ToolUtilizeAction("Improve food's flavor", 10), ToolUtilizeAction("Detect spoiled or poisoned food", 15, inquiry=True)), ("Rations",)),
    ToolType.GLASSBLOWERS_TOOLS: artisan_tool(ToolType.GLASSBLOWERS_TOOLS, AbilityType.INTELLIGENCE, 5, cost_gp(30), (ToolUtilizeAction("Discern what a glass object held in the past 24 hours", 15, inquiry=True),), ("Glass Bottle", "Magnifying Glass", "Spyglass", "Vial")),
    ToolType.JEWELERS_TOOLS: artisan_tool(ToolType.JEWELERS_TOOLS, AbilityType.INTELLIGENCE, 2, cost_gp(25), (ToolUtilizeAction("Discern a gem's value", 15, inquiry=True),), ("Arcane Focus", "Holy Symbol")),
    ToolType.LEATHERWORKERS_TOOLS: artisan_tool(ToolType.LEATHERWORKERS_TOOLS, AbilityType.DEXTERITY, 5, cost_gp(5), (ToolUtilizeAction("Add a design to a leather item", 10, ToolWork("Leather item", "Design")),), ("Sling", "Whip", "Hide Armor", "Leather Armor", "Studded Leather Armor", "Backpack", "Crossbow Bolt Case", "Map or Scroll Case", "Parchment", "Pouch", "Quiver", "Waterskin")),
    ToolType.MASONS_TOOLS: artisan_tool(ToolType.MASONS_TOOLS, AbilityType.STRENGTH, 8, cost_gp(10), (ToolUtilizeAction("Chisel a symbol or hole in stone", 10, ToolWork("Stone surface", "Chisel", ("Symbol", "Hole"))),), ("Block and Tackle",)),
    ToolType.PAINTERS_SUPPLIES: artisan_tool(ToolType.PAINTERS_SUPPLIES, AbilityType.WISDOM, 5, cost_gp(10), (ToolUtilizeAction("Paint a recognizable image of something you've seen", 10, ToolWork("Subject of painting", requirement="The painter has seen this subject.")),), ("Druidic Focus", "Holy Symbol")),
    ToolType.POTTERS_TOOLS: artisan_tool(ToolType.POTTERS_TOOLS, AbilityType.INTELLIGENCE, 3, cost_gp(10), (ToolUtilizeAction("Discern what a ceramic object held in the past 24 hours", 15, inquiry=True),), ("Jug", "Lamp")),
    ToolType.SMITHS_TOOLS: artisan_tool(ToolType.SMITHS_TOOLS, AbilityType.STRENGTH, 8, cost_gp(20), (ToolUtilizeAction("Pry open a door or container", 20, ToolWork(
        "Public object name", "Operation", ("Pry open door", "Pry open container"),
        guidance="The DM handles object state and special protections. This does not pick locks or deal damage.")),), ("Any Melee weapon except Club, Greatclub, Quarterstaff, and Whip", "Medium armor except Hide", "Heavy armor", "Ball Bearings", "Bucket", "Caltrops", "Chain", "Crowbar", "Firearm Bullets", "Grappling Hook", "Iron Pot", "Iron Spikes", "Sling Bullets")),
    ToolType.TINKERS_TOOLS: artisan_tool(ToolType.TINKERS_TOOLS, AbilityType.DEXTERITY, 10, cost_gp(50), (ToolUtilizeAction("Assemble a Tiny item composed of scrap, which falls apart in 1 minute", 20),), ("Musket", "Pistol", "Bell", "Bullseye Lantern", "Flask", "Hooded Lantern", "Hunting Trap", "Lock", "Manacles", "Mirror", "Shovel", "Signal Whistle", "Tinderbox")),
    ToolType.WEAVERS_TOOLS: artisan_tool(ToolType.WEAVERS_TOOLS, AbilityType.DEXTERITY, 5, cost_gp(1), (ToolUtilizeAction("Mend a tear in clothing", 10, ToolWork("Torn garment")), ToolUtilizeAction("Sew a Tiny design", 10, ToolWork("Fabric or garment", "Design", requirement="The design is Tiny."))), ("Padded Armor", "Basket", "Bedroll", "Blanket", "Fine Clothes", "Net", "Robe", "Rope", "Sack", "String", "Tent", "Traveler's Clothes")),
    ToolType.WOODCARVERS_TOOLS: artisan_tool(ToolType.WOODCARVERS_TOOLS, AbilityType.DEXTERITY, 5, cost_gp(1), (ToolUtilizeAction("Carve a pattern in wood", 10, ToolWork("Wooden object", "Pattern")),), ("Club", "Greatclub", "Quarterstaff", "Ranged weapons except Pistol, Musket, and Sling", "Arcane Focus", "Arrows", "Bolts", "Druidic Focus", "Ink Pen", "Needles")),
    ToolType.DISGUISE_KIT: other_tool(ToolType.DISGUISE_KIT, AbilityType.CHARISMA, 3, cost_gp(25), (ToolUtilizeAction("Apply makeup", 10, ToolWork(
        "Public makeup label", guidance="Choose yourself or another character within reach. The DM judges duration and impersonation.")),), ("Costume",)),
    ToolType.FORGERY_KIT: other_tool(ToolType.FORGERY_KIT, AbilityType.DEXTERITY, 5, cost_gp(15), (ToolUtilizeAction("Mimic 10 or fewer words of someone else's handwriting", 15, ToolWork(
        "Public document label", "Word count", tuple(str(n) for n in range(1, 11)),
        requirement="This copies someone else’s handwriting.",
        guidance="Keep the text private. Agree on the word count with the DM. Copying a seal takes a separate action.")),
        ToolUtilizeAction("Duplicate a wax seal", 20, ToolWork(
            "Public seal label", guidance="Keep seal details private. The DM decides whether the copy convinces anyone.")))),
    ToolType.GAMING_SET: ToolDefinition(ToolType.GAMING_SET, ToolCategory.GAMING_SET, AbilityType.WISDOM, None, VARIABLE_COST, (ToolUtilizeAction("Discern whether someone is cheating", 10, ToolWork(
        "Public game label", sharedSet=True, participant=True,
        guidance="Choose a player or identify someone privately to the DM. On success the DM tells you whether they are cheating.")),
        ToolUtilizeAction("Win the game", 20, ToolWork(
            "Public game label", sharedSet=True, guidance="Success wins the game. The DM handles any stakes."))), hasVariants=True),
    ToolType.DICE_SET: gaming_set(ToolType.DICE_SET, cost_sp(1)),
    ToolType.DRAGONCHESS_SET: gaming_set(ToolType.DRAGONCHESS_SET, cost_gp(1)),
    ToolType.PLAYING_CARD_SET: gaming_set(ToolType.PLAYING_CARD_SET, cost_sp(5)),
    ToolType.THREE_DRAGON_ANTE_SET: gaming_set(ToolType.THREE_DRAGON_ANTE_SET, cost_gp(1)),
    ToolType.HERBALISM_KIT: other_tool(ToolType.HERBALISM_KIT, AbilityType.INTELLIGENCE, 3, cost_gp(5), (ToolUtilizeAction("Identify a plant", 10, inquiry=True),), ("Antitoxin", "Candle", "Healer's Kit", "Potion of Healing")),
    ToolType.MUSICAL_INSTRUMENT: ToolDefinition(
        ToolType.MUSICAL_INSTRUMENT, ToolCategory.MUSICAL_INSTRUMENT, AbilityType.CHARISMA, None, VARIABLE_COST,
        (ToolUtilizeAction("Play a known tune", 10, ToolWork(
            "Public performance label", requirement="I know this tune.",
            guidance="Use a public label such as Tavern recital. Keep private details at the table.")),
         ToolUtilizeAction("Improvise a song", 15, ToolWork(
            "Public performance label", guidance="Use a public label. The DM handles audience reactions."))),
        hasVariants=True),
    **{tool: musical_instrument(tool) for tool in MUSICAL_INSTRUMENT_OPTIONS},
    ToolType.NAVIGATORS_TOOLS: other_tool(ToolType.NAVIGATORS_TOOLS, AbilityType.WISDOM, 2, cost_gp(25), (ToolUtilizeAction("Plot a course", 10, ToolWork(
        "Public course name", guidance="Use a public label. The DM provides the route on success.")),
        ToolUtilizeAction("Determine position by stargazing", 15, ToolWork(
            "Public observation name", requirement="The stars are visible for this observation.",
            guidance="Use a public label. The DM reveals your position on success.")))),
    ToolType.POISONERS_KIT: other_tool(ToolType.POISONERS_KIT, AbilityType.INTELLIGENCE, 2, cost_gp(50), (ToolUtilizeAction("Detect a poisoned object", 10, inquiry=True),), ("Basic Poison",)),
    ToolType.THIEVES_TOOLS: other_tool(ToolType.THIEVES_TOOLS, AbilityType.DEXTERITY, 1, cost_gp(25), (
        ToolUtilizeAction("Pick a lock", 15, ToolWork(
            "Public lock label", detail="Lock type", choices=(*SLEIGHT_LOCKS, "Other mundane lock"), sleightChoices=SLEIGHT_LOCKS,
            requirement="I am picking without a key and no magical protection prevents this attempt.",
            guidance="Use a public label. Opening a lock does not disarm a trap.")),
        ToolUtilizeAction("Disarm a trap", 15, ToolWork(
            "Public trap label", requirement="The trap is located and the standard DC 15 tool check applies.",
            guidance="Keep secrets at the table. Check special trap rules with the DM before rolling.")),
    )),
}
