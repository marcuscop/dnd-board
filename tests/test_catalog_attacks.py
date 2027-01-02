"""Independent weapon rows from SRD 5.2.1 pp. 89–91 for the current catalog."""
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, AttackAction, AttackActionType, AttackRangeType, CharacterClassLevel,
    ClassType, DiceType, EquipmentSlot, PartyManifest, PartyMember, PartyMemberConfig,
    PartyMemberSheet, TokenKind, build_character_sheet, build_combined_attack_roll_payload,
    enum_key,
)
from dnd_board.rules.equipment import EQUIPMENT_DEFINITIONS, EquipmentCategory, EquipmentId, equipment_item
from dnd_board.rules.shared.character_effects import CharacterEffectExecutionContext
from dnd_board.rules.shared.effects import EffectNodeId, SourceAttackRangePredicate, SourceAttackTypePredicate


SIMPLE = {
    EquipmentId.CLUB, EquipmentId.DAGGER, EquipmentId.GREATCLUB, EquipmentId.HANDAXE, EquipmentId.JAVELIN,
    EquipmentId.LIGHT_HAMMER, EquipmentId.MACE, EquipmentId.QUARTERSTAFF,
    EquipmentId.SICKLE, EquipmentId.SPEAR, EquipmentId.LIGHT_CROSSBOW, EquipmentId.SHORTBOW,
}
MARTIAL = {
    EquipmentId.BATTLEAXE, EquipmentId.FLAIL, EquipmentId.GLAIVE, EquipmentId.GREATAXE,
    EquipmentId.GREATSWORD, EquipmentId.HALBERD, EquipmentId.LANCE, EquipmentId.LONGSWORD,
    EquipmentId.MAUL, EquipmentId.MORNINGSTAR, EquipmentId.PIKE, EquipmentId.RAPIER,
    EquipmentId.SCIMITAR, EquipmentId.SHORTSWORD, EquipmentId.TRIDENT, EquipmentId.WARHAMMER,
    EquipmentId.WAR_PICK, EquipmentId.WHIP,
    EquipmentId.HAND_CROSSBOW, EquipmentId.HEAVY_CROSSBOW,
}
RANGED = {EquipmentId.LIGHT_CROSSBOW, EquipmentId.SHORTBOW, EquipmentId.HAND_CROSSBOW, EquipmentId.HEAVY_CROSSBOW}
THROWN = {
    EquipmentId.DAGGER, EquipmentId.HANDAXE, EquipmentId.JAVELIN,
    EquipmentId.LIGHT_HAMMER, EquipmentId.SPEAR, EquipmentId.TRIDENT,
}
FINESSE = {EquipmentId.DAGGER, EquipmentId.RAPIER, EquipmentId.SCIMITAR, EquipmentId.SHORTSWORD, EquipmentId.WHIP}
TWO_HANDS = {
    EquipmentId.GREATAXE, EquipmentId.GREATSWORD, EquipmentId.LANCE, EquipmentId.MAUL,
    EquipmentId.GREATCLUB, EquipmentId.GLAIVE, EquipmentId.HALBERD, EquipmentId.PIKE,
    EquipmentId.LIGHT_CROSSBOW, EquipmentId.HEAVY_CROSSBOW, EquipmentId.SHORTBOW,
}


def test_weapon_inventory_is_exhaustive():
    assert SIMPLE | MARTIAL == {
        key for key, definition in EQUIPMENT_DEFINITIONS.items() if definition.category == EquipmentCategory.WEAPON
    }


@pytest.mark.parametrize("weapon", sorted(SIMPLE | MARTIAL, key=enum_key))
@pytest.mark.parametrize("authored", [True, False])
def test_catalog_weapon_modes_and_training(weapon, authored):
    slot = EquipmentSlot.TWO_HANDS if weapon in TWO_HANDS else EquipmentSlot.MAIN_HAND
    item = replace(equipment_item(weapon), slot=slot, inventoryManaged=not authored, name="Renamed")
    # Deliberately inconsistent physical ability and training on imported attacks.
    attack = AttackAction(item.id, "Special", AbilityType.STRENGTH if weapon in RANGED else AbilityType.DEXTERITY,
                          1, DiceType.D6, proficient=False, toHitBonus=2, damageBonus=1)
    for character_class in (ClassType.WIZARD, ClassType.ROGUE, ClassType.FIGHTER):
        trained = (weapon in SIMPLE or character_class == ClassType.FIGHTER
                   or (character_class == ClassType.ROGUE and weapon in FINESSE | {EquipmentId.HAND_CROSSBOW}))
        member = PartyMember("hero", "Hero", "player-1", None, AbilityScores(12, 18, 10, 10, 10, 10), 30,
                             PartyMemberSheet(classes=[CharacterClassLevel(character_class, 5)],
                                              attacks=[attack] if authored else [], equipment=[item]))
        sheet = build_character_sheet(token_id=member.id, kind=TokenKind.CHARACTER, name=member.name,
                                      owner=member.owner, avatar_url=None, party_member=member,
                                      current_hp=None, resource_overrides={})
        action, = [entry for entry in sheet.attacks if entry.id == item.id]
        assert action.proficient == trained
        assert action.attackRange == (AttackRangeType.RANGED if weapon in RANGED else AttackRangeType.MELEE)
        modes = {None: 4 if weapon in RANGED | FINESSE else 1}
        if weapon in THROWN:
            modes.update(strength=1, throwStrength=1)
        if weapon in FINESSE:
            modes.update(strength=1, dexterity=4)
            if weapon in THROWN:
                modes.update(throwDexterity=4)
        assert {enum_key(option.id) for option in action.weaponAttackOptions or []} == modes.keys() - {None}
        for mode, modifier in modes.items():
            roll = build_combined_attack_roll_payload(sheet, "player-1", action, mode)
            assert roll.modifier == modifier + (3 if trained else 0) + (2 if authored else 0)
            assert roll.damageComponents[0].modifier == modifier + int(authored)


def test_saved_authored_dagger_preserves_default_and_validates_choices():
    room = server.get_or_create_room("authored-weapon")
    item = replace(equipment_item(EquipmentId.DAGGER), slot=EquipmentSlot.MAIN_HAND)
    action = AttackAction(item.id, "Silver knife", AbilityType.STRENGTH, 1, DiceType.D4)
    room.party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Scout", abilityScores=AbilityScores(12, 18, 10, 10, 10, 10),
        sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 5)], equipment=[item], attacks=[action]),
    )])
    server.save_room_to_disk(room)
    server.rooms.clear()
    client = TestClient(server.app)
    path = "/api/rooms/authored-weapon/sheet/player-1"
    attack = path + "/rolls/attack?playerKey=player-1&attackId=" + item.id
    def verify_attack(roll, ability, attack_range, attack_type):
        live = server.get_or_create_room("authored-weapon")
        if attack_range == AttackRangeType.MELEE:
            pending = next(payload for payload in live.pending_rolls.values() if payload.id == roll["id"])
        else:
            pending = live.roll_history[-1].resolution.roll
        sheet = server.token_to_sheet(live.tokens["player-1"], live.id)
        context = CharacterEffectExecutionContext(pending, sheet, sheet)
        assert context.source_attack().ability == ability
        assert context.evaluate_predicates(EffectNodeId((0,)), [
            SourceAttackRangePredicate(attack_range), SourceAttackTypePredicate(attack_type),
        ])
        assert context.evaluate_predicates(EffectNodeId((0,)), [
            SourceAttackRangePredicate(AttackRangeType.MELEE),
        ]) == (attack_range == AttackRangeType.MELEE)

    melee = client.post(attack).json()["roll"]
    assert melee["modifier"] == 4
    verify_attack(melee, AbilityType.STRENGTH, AttackRangeType.MELEE, AttackActionType.STANDARD)
    assert client.post(attack + "&weaponOption=spellcastingAbility").status_code == 400
    thrown = client.post(attack + '&weaponOption=throwDexterity&targets=["player-1"]&distanceFeet=0').json()["roll"]
    verify_attack(thrown, AbilityType.DEXTERITY, AttackRangeType.RANGED, AttackActionType.THROWN_WEAPON)
    assert thrown["modifier"] == 7 and thrown["damageComponents"][0]["modifier"] == 4
    assert client.post(path + "/equipment/" + item.id + "/slot?playerKey=player-1&slot=carried").is_success
    assert client.post(attack + "&weaponOption=throwDexterity").status_code == 409


@pytest.mark.parametrize("trained", [True, False])
def test_custom_weapon_training_is_independent_of_display_name(trained):
    action = AttackAction("custom", "Staff", AbilityType.STRENGTH, 1, DiceType.D6, proficient=trained)
    for name in ("Club", "Glaive", "Renamed"):
        item = replace(equipment_item(EquipmentId.CLUB), id="custom", name=name, definitionId=None,
                       slot=EquipmentSlot.MAIN_HAND)
        member = PartyMember("hero", "Hero", "player-1", None, AbilityScores(12, 18, 10, 10, 10, 10), 30,
                             PartyMemberSheet(classes=[CharacterClassLevel(ClassType.WIZARD, 5)],
                                              attacks=[action], equipment=[item]))
        sheet = build_character_sheet(token_id=member.id, kind=TokenKind.CHARACTER, name=member.name,
                                      owner=member.owner, avatar_url=None, party_member=member,
                                      current_hp=None, resource_overrides={})
        roll = build_combined_attack_roll_payload(sheet, member.owner, sheet.attacks[0])
        assert roll.modifier == (4 if trained else 1)
