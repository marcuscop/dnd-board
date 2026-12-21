"""SRD 5.2.1 pp. 7–8, 92 and 177."""
import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, ArmorCategory, CharacterClassLevel, ClassType, ConditionType,
    EquipmentItem, EquipmentSlot, EquipmentType, PartyManifest, PartyMemberConfig,
    PartyMemberSheet, base_armor_class,
)

BASE = "/api/rooms/test-campaign"


def test_armor_choice_is_exclusive_and_persistent(monkeypatch):
    client = TestClient(server.app)
    room = server.get_or_create_room("test-campaign")
    room.party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Scout", abilityScores=AbilityScores(12, 14, 10, 10, 10, 10),
        sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 1)], equipment=[
            EquipmentItem(id="shield", name="Shield", itemType=EquipmentType.SHIELD,
                          slot=EquipmentSlot.OFF_HAND, armorClassBonus=2),
        ]),
    )])
    room.condition_overrides["player-1"] = [ConditionType.MAGE_ARMOR, ConditionType.SHIELD_OF_FAITH]
    path = BASE + "/sheet/player-1"

    def sheet():
        return client.get(path + "?playerKey=dm").json()["sheet"]

    def choose(key, actor="player-1"):
        return client.post(path + "/armor-preference", params={"playerKey": actor, "formula": key}).status_code

    assert sheet()["armorClass"] == 19
    assert {o["key"]: o["total"] for o in sheet()["armorOptions"]} == {"standard": 16, "mageArmor": 19}
    assert choose("standard", "player-2") == 403
    assert choose("unknown") == 400

    def fail_save(_room):
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(server, "save_room_to_disk", fail_save)
        assert choose("standard") == 503
        assert sheet()["armorClass"] == 19
    assert choose("standard") == 200
    server.rooms.clear()
    assert sheet()["armorClass"] == 16
    assert choose("mageArmor", "dm") == 200
    assert sheet()["armorClass"] == 19
    room = server.get_or_create_room("test-campaign")
    room.suppressed_conditions["player-1"] = [ConditionType.MAGE_ARMOR]
    assert sheet()["armorClass"] == 16
    assert choose("mageArmor") == 400
    assert choose("auto") == 200
    room.pending_rest = object()
    assert choose("standard") == 409


@pytest.mark.parametrize("category,dex,total", [
    (ArmorCategory.LIGHT, 4, 16), (ArmorCategory.MEDIUM, 4, 14),
    (ArmorCategory.MEDIUM, -2, 10), (ArmorCategory.HEAVY, -2, 12),
])
def test_armor_dex_and_one_shield(category, dex, total):
    items = [EquipmentItem(id="suit", name="Suit", itemType=EquipmentType.ARMOR,
                           slot=EquipmentSlot.ARMOR, armorCategory=category, armorClass=12)]
    items.extend(EquipmentItem(id=slot.name, name="Shield", itemType=EquipmentType.SHIELD,
                               slot=slot, armorClassBonus=2)
                 for slot in [EquipmentSlot.MAIN_HAND, EquipmentSlot.OFF_HAND])
    assert base_armor_class(None, items, dex, shield_trained=True) == total + 2
    assert base_armor_class(None, items, dex, shield_trained=False) == total


@pytest.mark.parametrize("rating,bonus", [("1/8", 2), ("5", 3), ("30", 9), (None, 2)])
def test_npc_rating_drives_sheet_after_reload(rating, bonus):
    client = TestClient(server.app)
    path = BASE + "/npcs?playerKey="
    payload = {"name": "Scout", "challengeRating": rating}
    assert client.post(path + "player-1", json=payload).status_code == 403
    assert client.post(path + "dm", json={**payload, "challengeRating": "31"}).status_code == 400
    assert client.post(path + "dm", json=payload).is_success
    room = server.get_or_create_room("test-campaign")
    token, = [token for token in room.tokens.values() if token.name == "Scout"]
    assert "challengeRating" not in server.token_to_dict(token)
    server.rooms.clear()
    sheet = client.get(BASE + "/sheet/" + token.id + "?playerKey=dm").json()["sheet"]
    assert sheet.get("challengeRating") == rating
    assert sheet["proficiencyBonus"] == bonus


def test_equipping_second_shield_stows_first_after_reload():
    room = server.get_or_create_room("test-campaign")
    room.party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Guard", sheet=PartyMemberSheet(equipment=[
            EquipmentItem(id=name, name=name, itemType=EquipmentType.SHIELD, slot=slot, armorClassBonus=2)
            for name, slot in [("first", EquipmentSlot.OFF_HAND), ("second", EquipmentSlot.CARRIED)]
        ]),
    )])
    path = BASE + "/sheet/player-1"
    client = TestClient(server.app)
    assert client.post(path + "/equipment/second/slot?playerKey=player-1&slot=mainHand").is_success
    server.rooms.clear()
    items = client.get(path + "?playerKey=dm").json()["sheet"]["equipment"]
    assert {item["id"]: item["slot"] for item in items} == {"first": "carried", "second": "mainHand"}
