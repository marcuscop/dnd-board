"""Run the test backend from a disposable working directory."""
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

import uvicorn


def seed_training_party(work: Path, campaign: str, *, mage_armor: bool = False) -> None:
    from dnd_board.character_sheet import (
        AbilityScores, CharacterClassLevel, ClassType, ConditionType, PartyManifest, PartyMemberConfig,
        PartyMemberSheet, typed_json_from_value,
    )
    party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Scout", maxHp=30, abilityScores=AbilityScores(14, 12, 14, 10, 10, 10),
        sheet=PartyMemberSheet(conditions=[ConditionType.MAGE_ARMOR] if mage_armor else None, classes=[CharacterClassLevel(ClassType.FIGHTER, 4)]),
    )])
    if campaign in ("movement", "ready"):
        from dnd_board.character_sheet import MovementRate, SpeedMode
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.ROGUE, 2)]
        party.members[0].sheet.specialSpeeds = [MovementRate(SpeedMode.FLY, 50)]
    if campaign == "close-hit":
        from dnd_board.character_sheet import EquipmentSlot
        from dnd_board.rules.equipment import EquipmentId, equipment_item
        whip = equipment_item(EquipmentId.WHIP)
        whip.slot = EquipmentSlot.MAIN_HAND
        whip.inventoryManaged = True
        party.members[0].sheet.equipment = [whip]
    if campaign == "fixed-jump":
        from dnd_board.character_sheet import EquipmentSlot
        from dnd_board.rules.equipment import EquipmentId, equipment_item
        boots = equipment_item(EquipmentId.BOOTS_OF_STRIDING_AND_SPRINGING)
        boots.attunedTo = "player-1"
        boots.slot = EquipmentSlot.FEET
        party.members[0].sheet.equipment = [boots]
        party.members[0].sheet.conditions = [ConditionType.JUMP]
    if campaign == "continuous-descent":
        from dnd_board.rules.equipment import EquipmentId, equipment_item
        ring = equipment_item(EquipmentId.RING_OF_FEATHER_FALLING)
        ring.attunedTo = "player-1"
        party.members[0].sheet.equipment = [ring]
    if campaign == "hide":
        from dnd_board.character_sheet import ProficiencyLevel
        party.members[0].abilityScores = AbilityScores(10, 20, 10, 10, 10, 10)
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.ROGUE, 17)]
        party.members[0].sheet.baseSkills = {"stealth": ProficiencyLevel.EXPERTISE}
    if campaign == "help-check":
        party.members[0].sheet.proficiencies = ["Thieves’ Tools"]
    if campaign in ("hide", "knockout", "first-aid-action", "help-attack", "help-check", "opportunity", "ready-attack", "ready-dodge", "ready", "movement", "dodge", "grapple", "martial-dc", "martial-rolls", "light-follow", "bonus-strike", "flurry", "fixed-jump", "delayed-impact", "timed-fall", "slow-fall", "acrobatic-movement", "step-wind", "patient-defense", "extra-attack", "strike-size", "held-move", "close-hit", "reaction-cost"):
        conditions = [ConditionType.UNCONSCIOUS] if campaign == "close-hit" else []
        party.members.append(PartyMemberConfig(id="player-2", name="Marina", maxHp=25,
                                              sheet=PartyMemberSheet(conditions=conditions),
                                              abilityScores=AbilityScores(12, 16, 10, 10, 10, 10)))
    if campaign in ("help-attack", "reaction-cost", "strike-size"):
        from dnd_board.character_sheet import EquipmentItem, EquipmentSlot, EquipmentType, FightingStyleType
        party.members.append(PartyMemberConfig(
            id="player-3", name="Guard", maxHp=25, abilityScores=AbilityScores(14, 12, 14, 10, 10, 10),
            sheet=PartyMemberSheet(
                classes=[CharacterClassLevel(ClassType.FIGHTER, 1, fightingStyle=FightingStyleType.PROTECTION)],
                equipment=[EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD,
                                         slot=EquipmentSlot.OFF_HAND)],
            ),
        ))
    if campaign in ("martial-dc", "martial-rolls", "light-follow", "bonus-strike", "flurry", "delayed-impact", "timed-fall", "slow-fall", "acrobatic-movement", "step-wind", "patient-defense", "extra-attack"):
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.MONK, 1)]
        party.members[0].abilityScores = AbilityScores(12, 18, 10, 10, 14, 10)
    if campaign == "unarmored-movement":
        from dnd_board.character_sheet import EquipmentItem, EquipmentSlot, EquipmentType
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.MONK, 6)]
        party.members[0].sheet.equipment = [EquipmentItem(
            "shield", "Shield", itemType=EquipmentType.SHIELD, slot=EquipmentSlot.CARRIED,
        )]
    if campaign == "extra-attack":
        party.members[0].sheet.classes[0].level = 5
    if campaign in ("flurry", "delayed-impact", "timed-fall", "slow-fall", "acrobatic-movement", "step-wind", "patient-defense"):
        party.members[0].sheet.classes[0].level = 10
    if campaign == "light-follow":
        from dnd_board.character_sheet import EquipmentSlot
        from dnd_board.rules.equipment import EquipmentId, equipment_item
        club, dagger = equipment_item(EquipmentId.CLUB), equipment_item(EquipmentId.DAGGER)
        club.slot, dagger.slot = EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND
        club.inventoryManaged = dagger.inventoryManaged = True
        party.members[0].sheet.equipment = [club, dagger]
    if campaign == "strike-size":
        from dnd_board.character_sheet import CreatureSize
        for member, size in zip(party.members, (CreatureSize.SMALL, CreatureSize.MEDIUM, CreatureSize.LARGE), strict=True):
            member.sheet.creatureSize = size
    folder = work / "campaigns" / campaign / "party"
    folder.mkdir(parents=True)
    (folder / "party.json").write_text(json.dumps(typed_json_from_value(party)))


def seed_multiclass_party(work: Path, campaign: str, *, repeated: bool = False) -> None:
    from dnd_board.character_sheet import (
        AbilityScores, CharacterClassLevel, ClassType, PartyManifest, PartyMemberConfig,
        PartyMemberSheet, SpellId, typed_json_from_value,
    )
    from dnd_board.character_builder import background_spell_entries, background_spell_resources
    from dnd_board.rules.backgrounds import BackgroundType
    from dnd_board.rules.spells import sorcerer_spell_entry, wizard_spell_entry

    ids = (SpellId.MAGIC_MISSILE if repeated else SpellId.BURNING_HANDS,)

    party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Mara", maxHp=30, abilityScores=AbilityScores(10, 12, 14, 18, 10, 12),
        sheet=PartyMemberSheet(
            classes=[CharacterClassLevel(ClassType.SORCERER, 2), CharacterClassLevel(ClassType.WIZARD, 3)],
            spells=[sorcerer_spell_entry(SpellId.FIRE_BOLT), wizard_spell_entry(SpellId.FIRE_BOLT),
                    *background_spell_entries(BackgroundType.SAGE, ids)],
            resources=background_spell_resources(BackgroundType.SAGE, ids),
        ),
    )])
    if campaign in {"pact-parts", "combined-slots"}:
        party.members[0].sheet.classes.append(CharacterClassLevel(ClassType.WARLOCK, 5))
    if campaign == "pact":
        config = party.members[0].sheet
        config.classes = [CharacterClassLevel(ClassType.SORCERER, 5), CharacterClassLevel(ClassType.WARLOCK, 5)]
        config.spells = [sorcerer_spell_entry(SpellId.COMPREHEND_LANGUAGES)]
    if campaign == "ritual":
        from dnd_board.rules.equipment import EquipmentId, equipment_item
        from dnd_board.character_sheet import EquipmentSlot
        helm = equipment_item(EquipmentId.HELM_OF_COMPREHENDING_LANGUAGES)
        helm.slot = EquipmentSlot.HEAD
        party.members[0].sheet.equipment = [helm]
        party.members[0].sheet.spells.append(wizard_spell_entry(SpellId.COMPREHEND_LANGUAGES))
    if campaign == "quicken":
        from dnd_board.character_sheet import MetamagicOption

        party.members[0].sheet.metamagic = [MetamagicOption.QUICKENED_SPELL]
    if campaign == "recall":
        from dnd_board.rules.feats import general_feat_feature

        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.WIZARD, 19)]
        party.members[0].sheet.feats = [general_feat_feature("boonOfSpellRecall")]
    if campaign == "defend":
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.WIZARD, 5)]
        party.members[0].sheet.spells.append(wizard_spell_entry(SpellId.COUNTERSPELL))
    if campaign in {"interrupt", "defend"}:
        party.members.append(PartyMemberConfig(
            id="player-2", name="Ward", maxHp=30, abilityScores=AbilityScores(10, 12, 14, 18, 10, 12),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.WIZARD, 5)],
                                   spells=[wizard_spell_entry(SpellId.COUNTERSPELL)]),
        ))
    folder = work / "campaigns" / campaign / "party"
    folder.mkdir(parents=True)
    (folder / "party.json").write_text(json.dumps(typed_json_from_value(party)))


def seed_hit_party(work: Path, campaign: str) -> None:
    from dnd_board.character_sheet import (
        AbilityScores, AbilityType, AttackAction, CharacterClassLevel, ClassType, DiceType,
        PartyManifest, PartyMemberConfig, PartyMemberSheet, typed_json_from_value,
    )
    party = PartyManifest(members=[
        PartyMemberConfig(
            id="player-1", name="Rose", maxHp=40, abilityScores=AbilityScores(14, 10, 10, 10, 10, 16),
            sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.RANGER if campaign in ("mark", "concentration-inspiration") else ClassType.PALADIN, 5)],
                attacks=[AttackAction("blade", "Blade", AbilityType.STRENGTH, 1, DiceType.D6, toHitBonus=20)]),
        ),
        PartyMemberConfig(
            id="player-2", name="Guard", maxHp=100, abilityScores=AbilityScores(10, 10, 10, 10, 10, 10),
            sheet=PartyMemberSheet(armorClass=10, classes=[CharacterClassLevel(ClassType.FIGHTER, 1)]),
        ),
    ])
    if campaign in ("loading", "ammunition"):
        from dnd_board.character_sheet import EquipmentSlot
        from dnd_board.rules.equipment import EquipmentId, equipment_item
        bow = equipment_item(EquipmentId.LIGHT_CROSSBOW if campaign == "loading" else EquipmentId.SHORTBOW)
        bow.slot, bow.inventoryManaged = EquipmentSlot.TWO_HANDS, True
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.FIGHTER, 5)]
        ammo = EquipmentId.BOLTS if campaign == "loading" else EquipmentId.ARROWS
        party.members[0].sheet.equipment = [bow, equipment_item(ammo, quantity=2)]
    if campaign == "natural-sleep":
        from dnd_board.character_sheet import EquipmentSlot
        from dnd_board.rules.equipment import EquipmentId, equipment_item
        club = equipment_item(EquipmentId.CLUB)
        club.slot = EquipmentSlot.MAIN_HAND
        party.members[0].sheet.equipment = [club]
    if campaign == "rest-watch":
        party.members[0].sheet.race = "Elf"
    if campaign in ("contest", "pending-pair"):
        from dnd_board.character_sheet import BattleMasterManeuverType, ClassOptionKind, ClassOptionSelection
        from dnd_board.rules.classes.fighter.base import FighterSubclassType
        from dnd_board.rules.feats import general_feat_feature
        party.members[0].sheet.classes = [CharacterClassLevel(
            ClassType.FIGHTER, 3, subclass=FighterSubclassType.BATTLE_MASTER,
            classOptions=[ClassOptionSelection(ClassOptionKind.MANEUVER, BattleMasterManeuverType.GRAPPLING_STRIKE)],
        )]
        party.members[1].abilityScores = AbilityScores(10, 16, 10, 10, 10, 10)
        for member in party.members:
            member.sheet.feats = [general_feat_feature("lucky")]
    if campaign == "makeup":
        from dataclasses import replace
        party.members.append(replace(party.members[1], id="player-3"))
    if campaign == "tinkering":
        party.members[0].abilityScores = AbilityScores(14, 30, 10, 10, 10, 16)
        from dnd_board.character_sheet import ProficiencyLevel
        party.members[0].sheet.proficiencyBonus = 5
        party.members[0].sheet.baseSkills = {"sleightOfHand": ProficiencyLevel.EXPERTISE}
    if campaign in ("footwear", "unworn"):
        party.members[0].abilityScores = AbilityScores(14, 30, 10, 10, 10, 16)
    if campaign == "alchemy":
        from dnd_board.character_sheet import ProficiencyLevel
        party.members[0].abilityScores = AbilityScores(14, 10, 10, 30, 10, 16)
        party.members[0].sheet.baseSkills = {"arcana": ProficiencyLevel.EXPERTISE}
    if campaign == "holy-water":
        from dnd_board.character_sheet import CreatureType
        party.members[1].sheet.creatureTypes = [CreatureType.UNDEAD]
    if campaign in ("acid", "flask", "holy-water", "oil"):
        party.members[1].sheet.askBeforeSave = True
    if campaign == "exposure":
        party.members[0].sheet.askBeforeSave = True
    if campaign in ("underwater-range", "underwater-ready", "underwater-spell"):
        from dataclasses import replace
        from dnd_board.rules.equipment import EquipmentId, equipment_item
        from dnd_board.character_sheet import EquipmentSlot
        party.members[0].sheet.equipment = [
            replace(equipment_item(EquipmentId.DAGGER), slot=EquipmentSlot.MAIN_HAND, inventoryManaged=True)
        ]
        if campaign == "underwater-spell":
            from dnd_board.rules.spells import wizard_spell_entry, SpellId
            caster = party.members[0].sheet
            caster.classes = [CharacterClassLevel(ClassType.FIGHTER, 1), CharacterClassLevel(ClassType.WIZARD, 3)]
            caster.spells = [wizard_spell_entry(SpellId.TRUE_STRIKE)]
            caster.equipment = [
                replace(equipment_item(EquipmentId.SHORTBOW), slot=EquipmentSlot.TWO_HANDS, inventoryManaged=True),
                equipment_item(EquipmentId.ARROWS, quantity=2),
            ]
    if campaign in ("timed-hits", "spell-knockout", "declare", "descent-manual", "descent-sources", "fall-reaction", "timed-jump", "spell-movement", "compulsory-dash", "review", "projectiles", "volley", "volley-review"):
        from copy import deepcopy
        from dnd_board.rules.spells import wizard_spell_entry, SpellId
        caster, guard = party.members
        caster.name = "Merlin"
        caster.abilityScores = AbilityScores(14, 10, 10, 18, 10, 10)
        caster.sheet.classes = [CharacterClassLevel(ClassType.WIZARD, 5)]
        caster.sheet.spells = [wizard_spell_entry(SpellId.FIREBALL), wizard_spell_entry(SpellId.FIRE_BOLT)]
        if campaign in ("projectiles", "volley", "volley-review"):
            caster.sheet.spells.append(wizard_spell_entry(SpellId.MAGIC_MISSILE))
        if campaign in ("descent-sources", "descent-manual", "fall-reaction"):
            caster.sheet.spells.append(wizard_spell_entry(SpellId.FEATHER_FALL))
        if campaign == "compulsory-dash":
            caster.sheet.spells.append(wizard_spell_entry(SpellId.FEAR))
            from dnd_board.character_sheet import EquipmentSlot
            from dnd_board.rules.equipment import EquipmentId, equipment_item
            guard.sheet.askBeforeSave = True
            club = equipment_item(EquipmentId.CLUB)
            club.slot = EquipmentSlot.MAIN_HAND
            guard.sheet.equipment = [club]
        if campaign == "spell-movement":
            from dnd_board.character_sheet import MovementRate, SpeedMode
            caster.sheet.specialSpeeds = [MovementRate(SpeedMode.FLY, 50)]
            caster.sheet.spells.append(wizard_spell_entry(SpellId.EXPEDITIOUS_RETREAT))
        if campaign == "timed-jump":
            caster.sheet.spells.append(wizard_spell_entry(SpellId.JUMP))
        if campaign == "timed-hits":
            caster.sheet.spells.append(wizard_spell_entry(SpellId.SHOCKING_GRASP))
        if campaign == "spell-knockout":
            caster.sheet.spells.append(wizard_spell_entry(SpellId.VAMPIRIC_TOUCH))
        guard.name = "Grunt 1"
        second = deepcopy(guard)
        second.id, second.name = "player-3", "Grunt 2"
        party.members.append(second)
    if campaign in ("thief-climb", "thief-jump", "locks", "fast-items"):
        from dnd_board.rules.classes.rogue.base import RogueSubclassType
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.ROGUE, 3, subclass=RogueSubclassType.THIEF)]
    if campaign == "opening-turn":
        from dnd_board.rules.classes.rogue.base import RogueSubclassType
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.ROGUE, 17, subclass=RogueSubclassType.THIEF)]
    if campaign == "held-gear":
        from dnd_board.rules.equipment import EquipmentId, equipment_item
        rod = equipment_item(EquipmentId.ROD_OF_ALERTNESS)
        rod.attunedTo = "player-1"
        party.members[0].sheet.equipment = [rod]
    if campaign == "optional-recovery":
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.MONK, 15)]
        party.members[1].sheet.classes = [CharacterClassLevel(ClassType.BARBARIAN, 15)]
    if campaign == "martial-foundations":
        party.members[0].abilityScores = AbilityScores(14, 14, 16, 10, 18, 10)
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.BARBARIAN, 7),
                                          CharacterClassLevel(ClassType.MONK, 3)]
    if campaign == "initiative-pools":
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.BARD, 18)]
        party.members[1].sheet.classes = [CharacterClassLevel(ClassType.DRUID, 20)]
    if campaign == "fate-order":
        from dnd_board.rules.feats import general_feat_feature
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.FIGHTER, 19)]
        party.members[0].sheet.feats = [general_feat_feature("boonOfFate")]
    if campaign == "alert-order":
        from dnd_board.rules.feats import general_feat_feature
        from dnd_board.rules.classes.fighter.base import FighterSubclassType
        party.members[0].sheet.feats = [general_feat_feature("alert")]
        party.members[1].sheet.classes = [CharacterClassLevel(ClassType.FIGHTER, 3, subclass=FighterSubclassType.CHAMPION)]
    if campaign == "climb":
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.RANGER, 6)]
    if campaign == "arcane-hand":
        from dnd_board.rules.spells import wizard_spell_entry, SpellId
        caster = party.members[0].sheet
        caster.classes = [CharacterClassLevel(ClassType.WIZARD, 11)]
        caster.spells = [wizard_spell_entry(SpellId.BIGBY_S_HAND)]
        party.members[1].sheet.askBeforeSave = True
    if campaign == "remote-sword":
        from dnd_board.rules.spells import wizard_spell_entry, SpellId
        caster = party.members[0].sheet
        caster.classes = [CharacterClassLevel(ClassType.WIZARD, 13)]
        caster.spells = [wizard_spell_entry(SpellId.MORDENKAINEN_S_SWORD)]
    if campaign == "remote-fey":
        from dnd_board.rules.spells import druid_spell_entry, SpellId
        caster = party.members[0].sheet
        caster.classes = [CharacterClassLevel(ClassType.DRUID, 13)]
        caster.spells = [druid_spell_entry(SpellId.CONJURE_FEY)]
    if campaign == "repeat-weapon":
        from dnd_board.rules.spells import cleric_spell_entry, SpellId
        caster = party.members[0].sheet
        caster.classes = [CharacterClassLevel(ClassType.CLERIC, 5)]
        caster.spells = [cleric_spell_entry(SpellId.SPIRITUAL_WEAPON)]
    if campaign == "shield":
        from dnd_board.rules.spells import wizard_spell_entry, SpellId
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.FIGHTER, 1)]
        party.members[1].sheet.classes = [CharacterClassLevel(ClassType.WIZARD, 5)]
        party.members[1].sheet.spells = [wizard_spell_entry(SpellId.SHIELD)]
    if campaign in ("lightning", "flame-blade"):
        from dnd_board.rules.spells import druid_spell_entry, SpellId
        config = party.members[0].sheet
        config.classes = [CharacterClassLevel(ClassType.DRUID, 7)]
        config.spells = [druid_spell_entry(SpellId.CALL_LIGHTNING if campaign == "lightning" else SpellId.FLAME_BLADE)]
    if campaign in ("heroism", "held"):
        from dnd_board.rules.spells import bard_spell_entry, SpellId
        for member in party.members:
            member.sheet.classes = [CharacterClassLevel(ClassType.BARD, 5)]
            member.sheet.spells = [bard_spell_entry(SpellId.HEROISM)]
        party.members[1].abilityScores = AbilityScores(10, 10, 10, 10, 10, 14)
    if campaign == "pact-mark":
        party.members[0].sheet.classes = [CharacterClassLevel(ClassType.RANGER, 5), CharacterClassLevel(ClassType.WARLOCK, 5)]
    if campaign == "blade":
        from dnd_board.character_sheet import Invocation
        from dnd_board.rules.equipment import EquipmentId, equipment_item
        config = party.members[0].sheet
        config.classes = [CharacterClassLevel(ClassType.WARLOCK, 5)]
        config.invocations = [Invocation.PACT_OF_THE_BLADE]
        bow = equipment_item(EquipmentId.SHORTBOW)
        bow.magicWeapon = True
        config.equipment = [bow, equipment_item(EquipmentId.ARROWS, quantity=2)]
    if campaign == "eldritch":
        from dnd_board.character_sheet import EquipmentItem, EquipmentSlot, EquipmentType, Invocation, CreatureSize
        config = party.members[0].sheet
        config.classes.append(CharacterClassLevel(ClassType.WARLOCK, 5))
        config.invocations = [Invocation.PACT_OF_THE_BLADE, Invocation.ELDRITCH_SMITE]
        config.pactWeaponId = "blade"
        config.equipment = [EquipmentItem("blade", "Blade", itemType=EquipmentType.WEAPON, slot=EquipmentSlot.MAIN_HAND)]
        party.members[1].sheet.creatureSize = CreatureSize.HUGE
    folder = work / "campaigns" / campaign / "party"
    folder.mkdir(parents=True)
    (folder / "party.json").write_text(json.dumps(typed_json_from_value(party)))


def main() -> None:
    root = Path.cwd()
    with TemporaryDirectory(prefix="dnd-e2e-") as directory:
        work = Path(directory)
        for name in ("test-campaign", "spell-test-campaign"):
            source = Path("campaigns") / name
            shutil.copytree(source, work / source, ignore=shutil.ignore_patterns("saves"))
        (work / "shared").symlink_to(root / "shared", target_is_directory=True)
        seed_hit_party(work, "timed-hits")
        seed_hit_party(work, "spell-knockout")
        seed_hit_party(work, "declare")
        seed_hit_party(work, "fall-reaction")
        seed_hit_party(work, "timed-jump")
        seed_hit_party(work, "spell-movement")
        seed_hit_party(work, "compulsory-dash")
        seed_hit_party(work, "descent-sources")
        seed_hit_party(work, "descent-manual")
        seed_hit_party(work, "projectiles")
        seed_hit_party(work, "volley")
        seed_hit_party(work, "volley-review")
        seed_hit_party(work, "review")
        seed_hit_party(work, "smite")
        seed_hit_party(work, "shield")
        seed_hit_party(work, "prone")
        seed_hit_party(work, "thief-climb")
        seed_hit_party(work, "thief-jump")
        seed_hit_party(work, "controlled")
        seed_hit_party(work, "turn-layout")
        seed_hit_party(work, "activity-layout")
        seed_hit_party(work, "npc-clear")
        seed_hit_party(work, "underwater")
        seed_hit_party(work, "breathing")
        seed_hit_party(work, "burning")
        seed_hit_party(work, "flask")
        seed_hit_party(work, "acid")
        seed_hit_party(work, "navigation")
        seed_hit_party(work, "prying")
        seed_hit_party(work, "writing")
        seed_hit_party(work, "makeup")
        seed_hit_party(work, "gaming")
        seed_hit_party(work, "locks")
        seed_hit_party(work, "contest")
        seed_hit_party(work, "pending-pair")
        seed_hit_party(work, "instruments")
        seed_hit_party(work, "artisan")
        seed_hit_party(work, "tinkering")
        seed_hit_party(work, "footwear")
        seed_hit_party(work, "unworn")
        seed_hit_party(work, "alchemy")
        seed_hit_party(work, "samples")
        seed_hit_party(work, "tinderbox")
        seed_hit_party(work, "torch")
        seed_hit_party(work, "lighting")
        seed_hit_party(work, "ground-oil")
        seed_hit_party(work, "oil")
        seed_hit_party(work, "holy-water")
        seed_hit_party(work, "holy-water-sheet")
        seed_hit_party(work, "acid-sheet")
        seed_hit_party(work, "burning-spent")
        seed_hit_party(work, "exposure")
        seed_hit_party(work, "join-race")
        seed_hit_party(work, "underwater-range")
        seed_hit_party(work, "underwater-ready")
        seed_hit_party(work, "underwater-spell")
        seed_hit_party(work, "ride")
        seed_hit_party(work, "fall")
        seed_hit_party(work, "jump")
        seed_hit_party(work, "charges")
        seed_hit_party(work, "opening-turn")
        seed_hit_party(work, "held-gear")
        seed_hit_party(work, "fast-items")
        seed_hit_party(work, "natural-sleep")
        seed_hit_party(work, "rest-timing")
        seed_hit_party(work, "rest-dice")
        seed_hit_party(work, "rest-interval")
        seed_hit_party(work, "journey")
        seed_hit_party(work, "vessel")
        seed_hit_party(work, "draft-team")
        seed_hit_party(work, "loads")
        seed_hit_party(work, "sustained-travel")
        seed_hit_party(work, "march")
        seed_hit_party(work, "supplies")
        seed_hit_party(work, "wind")
        seed_hit_party(work, "rain")
        seed_hit_party(work, "thin-ice")
        seed_hit_party(work, "ice")
        seed_hit_party(work, "weather")
        seed_hit_party(work, "rest-watch")
        seed_hit_party(work, "optional-recovery")
        seed_hit_party(work, "martial-foundations")
        seed_hit_party(work, "initiative-pools")
        seed_hit_party(work, "fate-order")
        seed_hit_party(work, "alert-order")
        seed_hit_party(work, "climb")
        seed_hit_party(work, "occupied")
        seed_hit_party(work, "crawl")
        seed_hit_party(work, "travel-review")
        seed_hit_party(work, "arcane-hand")
        seed_hit_party(work, "remote-sword")
        seed_hit_party(work, "remote-fey")
        seed_hit_party(work, "repeat-weapon")
        seed_hit_party(work, "blade")
        seed_hit_party(work, "improvised")
        seed_hit_party(work, "loading")
        seed_hit_party(work, "ammunition")
        seed_hit_party(work, "object-ready")
        seed_hit_party(work, "object-exit")
        seed_hit_party(work, "eldritch")
        seed_multiclass_party(work, "pact")
        seed_multiclass_party(work, "pact-parts", repeated=True)
        seed_multiclass_party(work, "combined-slots")
        seed_hit_party(work, "heroism")
        seed_hit_party(work, "held")
        seed_hit_party(work, "lightning")
        seed_hit_party(work, "flame-blade")
        seed_hit_party(work, "mark")
        seed_hit_party(work, "concentration-inspiration")
        seed_hit_party(work, "pact-mark")
        seed_training_party(work, "feat-training")
        seed_training_party(work, "unarmed")
        seed_training_party(work, "surge")
        seed_training_party(work, "chime")
        seed_training_party(work, "grapple")
        seed_training_party(work, "held-move")
        seed_training_party(work, "strike-size")
        seed_training_party(work, "martial-dc")
        seed_training_party(work, "martial-rolls")
        seed_training_party(work, "light-follow")
        seed_training_party(work, "bonus-strike")
        seed_training_party(work, "flurry")
        seed_training_party(work, "acrobatic-movement")
        seed_training_party(work, "slow-fall")
        seed_training_party(work, "timed-fall")
        seed_training_party(work, "fixed-jump")
        seed_training_party(work, "continuous-descent")
        seed_training_party(work, "delayed-impact")
        seed_training_party(work, "step-wind")
        seed_training_party(work, "patient-defense")
        seed_training_party(work, "unarmored-movement")
        seed_training_party(work, "extra-attack")
        seed_training_party(work, "reaction-cost")
        seed_training_party(work, "close-hit")
        seed_training_party(work, "dodge")
        seed_training_party(work, "movement")
        seed_training_party(work, "ready")
        seed_training_party(work, "influence")
        seed_training_party(work, "hide")
        seed_training_party(work, "first-aid-action")
        seed_training_party(work, "knockout")
        seed_training_party(work, "help-attack")
        seed_training_party(work, "help-check")
        seed_training_party(work, "ready-attack")
        seed_training_party(work, "ready-dodge")
        seed_training_party(work, "opportunity")
        seed_training_party(work, "armor-choice", mage_armor=True)
        seed_multiclass_party(work, "font")
        seed_multiclass_party(work, "ritual")
        seed_multiclass_party(work, "quicken")
        seed_multiclass_party(work, "recall")
        seed_multiclass_party(work, "interrupt")
        seed_multiclass_party(work, "defend")
        seed_multiclass_party(work, "spell-sources")
        seed_multiclass_party(work, "slot-turn", repeated=True)
        seed_multiclass_party(work, "spell-parts", repeated=True)
        os.chdir(work)
        try:
            uvicorn.run("dnd_board.server:app", host="127.0.0.1", port=18000)
        finally:
            os.chdir(root)


if __name__ == "__main__":
    main()
