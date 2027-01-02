"""SRD 5.2.1 pp. 8, 92, 103, 184, 186, 191, 241, 243."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, ConditionType, EquipmentSlot
from dnd_board.rules.equipment import EquipmentId, equipment_item
from test_cast_payment import checkpoint
from test_circumstance import fixed
from test_dodge import condition
from test_initiative_features import A, B, ROLL
from test_unarmed_actions import BASE, client, party, room, sheet

SHIELD = EquipmentId.SENTINEL_SHIELD
ROD = EquipmentId.ROD_OF_ALERTNESS
PATH = BASE + "/sheet/" + A
MAIN = EquipmentSlot.MAIN_HAND
OFF = EquipmentSlot.OFF_HAND


def setup(*items, wizard=False):
    config = room().party.members[0].sheet
    if wizard:
        config.classes = [CharacterClassLevel(ClassType.WIZARD, 1)]
    config.equipment = []
    for key, slot, owner in items:
        item = equipment_item(key)
        item.slot = slot
        item.attunedTo = owner
        config.equipment.append(item)
    server.save_room_to_disk(room())
    server.rooms.clear()


def equip(item, slot, who=A):
    return client.post(f"{PATH}/equipment/{item}/slot?playerKey={who}&slot={slot}")


def score():
    return client.post(ROLL + "&fixed=true", json=[A]).json()["initiatives"][0]["total"]


def check(skill="perception", ability="wisdom"):
    return client.post(PATH + "/rolls/ability-check", params={
        "playerKey": A, "ability": ability, "skill": skill,
    }).json()["roll"]


@pytest.mark.parametrize("wizard", [True, False])
def test_shield(wizard):
    setup(wizard=wizard)
    grant = PATH + "/inventory?playerKey="
    body = dict(action="grant", item="sentinelShield")
    assert client.post(grant + A, json=body).status_code == 403
    assert client.post(grant + "dm", json=body | {"quantity": 2}).status_code == 409
    assert client.post(grant + "dm", json=body).is_success
    shield, = sheet(1).equipment
    assert shield.weight == 6 and shield.attunedTo is None
    assert score() == 10
    assert equip(shield.id, "offHand", B).status_code == 403
    assert equip(shield.id, "offHand").is_success
    server.rooms.clear()
    assert sheet(1).armorClass == (10 if wizard else 12)
    assert score() == 15 and sheet(1).passiveChecks["perception"] == 15
    assert equip(shield.id, "carried").is_success
    assert score() == sheet(1).armorClass == 10


@pytest.mark.parametrize("attuned,slot,active", [(None, MAIN, False), (B, OFF, False), (A, MAIN, True),
                                                  (A, OFF, True), (A, EquipmentSlot.CARRIED, False)])
def test_rod(attuned, slot, active):
    setup((ROD, slot, attuned))
    assert score() == (15 if active else 10)
    assert sheet(1).passiveChecks["perception"] == score()
    assert sheet(2).passiveChecks["perception"] == 10
    assert check()["die"] == ("2d20kh1" if active else "d20")
    assert check("insight")["die"] == check("perception", "intelligence")["die"] == "d20"


def test_stacking(monkeypatch):
    setup((ROD, MAIN, A), (SHIELD, OFF, None))
    assert score() == 15
    fixed(monkeypatch, 3, 19, 4, 17, 9, 11)
    result = client.post(ROLL, json=[A]).json()["initiatives"][0]
    assert result["total"] == 19
    assert result["advantageFeatures"] == ["Rod of Alertness", "Sentinel Shield"]
    assert check()["total"] == 17
    assert sheet(1).passiveChecks["perception"] == 15
    assert client.post(ROLL + "&surprised=" + A, json=[A]).json()["initiatives"][0]["total"] == 9
    assert condition("poisoned").is_success
    assert check()["total"] == 11
    assert score() == sheet(1).passiveChecks["perception"] == 10
    assert next(s.passive for s in sheet(1).skills if s.name == "perception") == 10


def test_grip(monkeypatch):
    setup((ROD, MAIN, A), (SHIELD, OFF, None))
    assert condition("incapacitated").is_success
    assert score() == 10 and sheet(1).passiveChecks["perception"] == 15
    assert condition("incapacitated", False).is_success
    checkpoint(monkeypatch, room(), lambda: condition("unconscious"))
    rod, shield = sheet(1).equipment
    assert rod.slot == EquipmentSlot.CARRIED and rod.attunedTo == A and shield.slot == OFF
    assert score() == 5 and "perception" not in sheet(1).passiveChecks
    assert equip(rod.id, "mainHand").status_code == 409
    assert condition("unconscious", False).is_success
    server.rooms.clear()
    assert score() == 15
    assert equip(shield.id, "carried").is_success and score() == 10
    assert equip(rod.id, "mainHand").is_success and score() == 15
    checkpoint(monkeypatch, room(), lambda: condition("dead"))
    assert sheet(1).equipment[0].attunedTo is None
    assert condition("dead", False).is_success
    assert equip(rod.id, "mainHand").is_success and score() == 10


def test_swap_and_failure(monkeypatch):
    setup((ROD, MAIN, A), (SHIELD, EquipmentSlot.CARRIED, None))
    rod, shield = sheet(1).equipment
    assert equip(rod.id, "twoHands").status_code == 400
    checkpoint(monkeypatch, room(), lambda: equip(shield.id, "mainHand"))
    assert sheet(1).equipment[0].slot == EquipmentSlot.CARRIED
    assert score() == 15
    assert equip(shield.id, "carried").is_success and score() == 10
    item = room().party.members[0].sheet.equipment[0]
    item.quantity = 2
    assert equip(rod.id, "offHand").status_code == 400
    item.quantity = 1
    item.definitionId = None
    room().equipment_slots[A][item.id] = MAIN
    assert score() == 10


def test_attunement_follows_creature(monkeypatch):
    setup((ROD, MAIN, B))
    checkpoint(monkeypatch, room(), lambda: condition("unconscious", actor=2))
    assert sheet(1).equipment[0].slot == MAIN
    assert sheet(1).equipment[0].attunedTo == B
    checkpoint(monkeypatch, room(), lambda: condition("dead", actor=2))
    assert sheet(1).equipment[0].slot == MAIN
    assert sheet(1).equipment[0].attunedTo is None


@pytest.mark.parametrize("name", ["unconscious", "dead"])
def test_published_grip(name):
    setup((ROD, MAIN, A))
    rod = condition(name).json()["sheet"]["equipment"][0]
    assert rod["slot"] == "carried" and rod.get("attunedTo") == (None if name == "dead" else A)


def test_pending_check():
    from dnd_board.rules.feats import general_feat_feature

    setup((ROD, MAIN, A))
    room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    server.save_room_to_disk(room())
    assert client.post(PATH + "/rolls/ability-check?ability=strength&playerKey=player-1").is_success
    assert room().pending_resolution_prompts
    before = server.save_path(room().id).read_bytes()
    for name in ("unconscious", "dead"):
        assert condition(name).status_code == 409
    assert client.post(PATH + "/exhaustion?playerKey=dm&level=6").status_code == 409
    assert room().pending_resolution_prompts and sheet(1).equipment[0].slot == MAIN
    assert server.save_path(room().id).read_bytes() == before


@pytest.mark.parametrize("initial", [ConditionType.DEAD, ConditionType.UNCONSCIOUS])
def test_initial_loss_of_grip(initial):
    setup((ROD, MAIN, A))
    room().party.members[0].sheet.conditions = [initial]
    server.write_room_save(room(), server.save_path(room().id))
    server.rooms.clear()
    assert condition(initial.name.lower(), False).is_success
    server.rooms.clear()
    rod, = sheet(1).equipment
    assert rod.slot == EquipmentSlot.CARRIED and score() == 10
    assert rod.attunedTo == (None if initial == ConditionType.DEAD else A)
