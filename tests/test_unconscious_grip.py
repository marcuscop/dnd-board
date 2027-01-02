"""SRD pp. 17–18, 92, 177, 184–185, 191. Loss of grip survives recovery."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C, EquipmentSlot as Slot
from dnd_board.rules.equipment import EquipmentId as Item
from test_cast_payment import checkpoint
from test_dodge import condition
from test_first_aid import A, B, hp
from test_held_gear import MAIN, OFF, ROD, SHIELD, equip, setup
from test_knockout import card, choose, hit
from test_ordered_hp import damage, heal
from test_sleep import sleep
from test_unarmed_actions import BASE, client, party, room, sheet


def test_sleep(monkeypatch):
    setup((Item.DAGGER, MAIN, None), (ROD, OFF, A))
    checkpoint(monkeypatch, room(), sleep)
    dagger, rod = sheet(1).equipment
    assert dagger.slot == rod.slot == Slot.CARRIED and rod.attunedTo == A
    assert equip(dagger.id, "mainHand").status_code == 409
    assert equip(rod.id, "offHand", "dm").status_code == 409
    checkpoint(monkeypatch, room(), lambda: sleep(False))
    assert all(i.slot == Slot.CARRIED for i in sheet(1).equipment)
    assert equip(dagger.id, "mainHand").is_success


def test_manual(monkeypatch):
    setup((Item.GREATSWORD, Slot.CARRIED, None))
    key = sheet(1).equipment[0].id
    assert equip(key, "twoHands").is_success
    checkpoint(monkeypatch, room(), lambda: condition("unconscious"))
    assert sheet(1).equipment[0].slot == Slot.CARRIED
    assert equip(key, "twoHands").status_code == 409
    assert condition("unconscious", False).is_success and sheet(1).equipment[0].slot == Slot.CARRIED


def test_strapped(monkeypatch):
    setup((Item.CLUB, MAIN, None), (SHIELD, OFF, None), (Item.DAGGER, Slot.CARRIED, None))
    checkpoint(monkeypatch, room(), lambda: hp(0, A))
    assert [i.slot for i in sheet(1).equipment] == [Slot.CARRIED, OFF, Slot.CARRIED]
    checkpoint(monkeypatch, room(), lambda: hp(5, A))
    assert C.UNCONSCIOUS not in sheet(1).conditions and sheet(1).equipment[0].slot == Slot.CARRIED


@pytest.mark.parametrize("name", ["incapacitated", "paralyzed", "stunned", "petrified", "prone"])
def test_other_conditions(name):
    assert condition(name).is_success
    assert sheet(1).equipment[0].slot == MAIN


@pytest.mark.parametrize("suppressed", [True, False])
def test_protection(monkeypatch, suppressed):
    if suppressed:
        room().suppressed_conditions[A] = [C.UNCONSCIOUS]
    else:
        room().party.members[0].sheet.conditionImmunities = [C.UNCONSCIOUS]
    server.save_room_to_disk(room())
    checkpoint(monkeypatch, room(), lambda: condition("unconscious"))
    assert sheet(1).equipment[0].slot == MAIN
    if suppressed:
        room().suppressed_conditions.pop(A)
        server.save_room_to_disk(room())
        assert sheet(1).equipment[0].slot == Slot.CARRIED


def test_legacy():
    room().party.members[0].sheet.conditions = [C.UNCONSCIOUS]
    server.write_room_save(room(), server.save_path(room().id))
    server.rooms.clear()
    assert sheet(1).equipment[0].slot == Slot.CARRIED
    assert condition("unconscious", False).is_success
    server.rooms.clear()
    assert sheet(1).equipment[0].slot == Slot.CARRIED


@pytest.mark.parametrize("immune", [C.PRONE, C.UNCONSCIOUS, None])
def test_sequence(monkeypatch, immune):
    if immune:
        room().party.members[1].sheet.conditionImmunities = [immune]
    assert hp(4).is_success
    checkpoint(monkeypatch, room(), card(damage(4), heal(3)))
    assert room().hit_points[B] == 3 and C.UNCONSCIOUS not in sheet().conditions
    assert sheet().equipment[0].slot == (MAIN if immune == C.UNCONSCIOUS else Slot.CARRIED)
    assert sheet(1).equipment[0].slot == MAIN


@pytest.mark.parametrize("knockout", [True, False])
def test_impact(monkeypatch, knockout):
    for item in room().party.members[0].sheet.equipment:
        item.inventoryManaged = True
    monkeypatch.setattr("random.randint", lambda a, b: min(14, b))
    assert hp(1).is_success and hit().is_success and room().pending_save
    assert sheet().equipment[0].slot == MAIN
    checkpoint(monkeypatch, room(), lambda: choose(knockout))
    assert room().hit_points[B] == int(knockout) and sheet().equipment[0].slot == Slot.CARRIED
    assert C.UNCONSCIOUS in sheet().conditions


def test_bond(monkeypatch):
    from dnd_board.character_sheet import AbilityType, SpellId, SpellSource
    from test_spell_sources import grant
    from test_weapon_bonds import ACTOR, BASE, PATH, change, config, live, setup, sheet
    owner = setup(monkeypatch)
    config().spells = [grant(SpellId.SHILLELAGH, SpellSource.MAGIC_INITIATE, AbilityType.WISDOM)]
    assert change(owner, "club").is_success
    key = config().pactWeaponId
    cast = owner.post(f"{PATH}/spells/shillelagh/rolls/effect?playerKey={ACTOR}&equipmentInstanceId={key}")
    assert owner.post(f"{BASE}/rolls/{cast.json()['roll']['id']}/resolve?playerKey=dm&targetSheetId={ACTOR}").is_success
    assert sheet().ongoingEffects
    checkpoint(monkeypatch, live(), lambda: owner.post(PATH + "/conditions/unconscious?playerKey=dm&active=true"))
    assert config().pactWeaponId == key and not sheet().ongoingEffects
    assert next(i for i in sheet().equipment if i.id == key).slot == Slot.CARRIED


def test_damage_card(monkeypatch):
    from dnd_board.character_sheet import RollResolutionMode
    resolve = card()
    roll, = room().pending_rolls.values()
    roll.pendingEffect = None
    roll.resolution = RollResolutionMode.APPLY_DAMAGE
    roll.total = 30
    checkpoint(monkeypatch, room(), resolve)
    assert room().hit_points[B] == 0 and C.UNCONSCIOUS in sheet().conditions
    assert sheet().equipment[0].slot == Slot.CARRIED


def test_granted_immunity():
    from dnd_board.application.room_state import ActiveConcentration
    from dnd_board.character_sheet import SpellId, TurnProtection
    grant = TurnProtection([A], C.UNCONSCIOUS, 0, 10, 1, 1)
    room().active_concentrations[B] = ActiveConcentration(B, SpellId.HEROISM, "Protection", [], protection=grant)
    room().condition_overrides[A] = [C.UNCONSCIOUS]
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert C.UNCONSCIOUS in sheet(1).suppressedConditions and sheet(1).equipment[0].slot == MAIN
    room().active_concentrations.pop(B)
    server.save_room_to_disk(room())
    assert sheet(1).equipment[0].slot == Slot.CARRIED
