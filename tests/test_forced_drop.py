"""SRD 5.2.1 pp. 92, 130, 132, 183. Release on the initial failed save."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentSlot as Slot
from dnd_board.rules.equipment import EquipmentId as Item
from test_cast_payment import checkpoint
from test_compulsory_dash import A, B, THIRD, C, cast, end, finish, prepare
from test_dodge import start
from test_held_gear import MAIN, OFF, ROD, SHIELD, setup, equip
from test_unarmed_actions import BASE, client, party, room, sheet


@pytest.mark.parametrize("immune", [True, False])
def test_hands(monkeypatch, immune):
    setup((Item.CLUB, MAIN, None), (ROD, OFF, A))
    if immune:
        room().party.members[0].sheet.conditionImmunities = [C.FRIGHTENED]
    prepare(monkeypatch)
    assert sheet(1).passiveChecks["perception"] == 15
    checkpoint(monkeypatch, room(), cast)
    assert all(i.slot == Slot.CARRIED for i in sheet(1).equipment)
    assert sheet(1).equipment[1].attunedTo == A
    assert sheet(1).passiveChecks["perception"] == (10 if immune else 5)
    assert (C.FRIGHTENED in sheet(1).conditions) != immune
    start()
    assert sheet(1).compulsoryDash != immune


def test_success(monkeypatch):
    prepare(monkeypatch, 20)
    checkpoint(monkeypatch, room(), cast)
    assert sheet(1).equipment[0].slot == MAIN and C.FRIGHTENED not in sheet(1).conditions


def test_shield(monkeypatch):
    setup((SHIELD, OFF, None), (Item.CLUB, MAIN, None), (Item.DAGGER, Slot.CARRIED, None))
    prepare(monkeypatch)
    checkpoint(monkeypatch, room(), cast)
    assert [i.slot for i in sheet(1).equipment] == [OFF, Slot.CARRIED, Slot.CARRIED]
    assert end().is_success and sheet(1).equipment[1].slot == Slot.CARRIED


def test_repeat(monkeypatch):
    setup((Item.GREATSWORD, Slot.TWO_HANDS, None))
    prepare(monkeypatch)
    checkpoint(monkeypatch, room(), cast)
    sword, = sheet(1).equipment
    assert sword.slot == Slot.CARRIED
    assert equip(sword.id, "twoHands").is_success
    start()
    checkpoint(monkeypatch, room(), lambda: finish("blocked", "dm", escapeSight=False))
    assert C.FRIGHTENED in sheet(1).conditions and sheet(1).equipment[0].slot == Slot.TWO_HANDS


def test_choice(monkeypatch):
    prepare(monkeypatch)
    room().party.members[0].sheet.askBeforeSave = True
    server.save_room_to_disk(room())
    assert cast(targets=(THIRD, A)).is_success
    assert sheet(3).equipment[0].slot == Slot.CARRIED and sheet(1).equipment[0].slot == MAIN
    url = f"{BASE}/save-choices/{room().pending_save.id}?playerKey={A}&fail=true"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert [sheet(i).equipment[0].slot for i in (1, 2, 3)] == [Slot.CARRIED, MAIN, Slot.CARRIED]
    assert not client.post(url).is_success


def test_inspiration(monkeypatch):
    prepare(monkeypatch)
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    assert cast().is_success and room().pending_inspiration
    assert sheet(1).equipment[0].slot == MAIN
    url = f"{BASE}/inspiration/{room().pending_inspiration.id}?playerKey={A}&dieIndex=0"
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet(1).equipment[0].slot == MAIN and C.FRIGHTENED not in sheet(1).conditions


def test_manifestation(monkeypatch):
    from dnd_board.character_sheet import SpellId, SpellSource
    from test_lightning import DRUID
    from test_spell_sources import grant
    config = room().party.members[0].sheet
    config.classes = [DRUID]
    config.spells = [grant(SpellId.FLAME_BLADE, SpellSource.DRUID)]
    prepare(monkeypatch)
    assert client.post(f"{BASE}/sheet/{A}/conjured/cast", params=dict(
        playerKey=A, confirmed=True, castKey="flameBlade", spellSlotLevel=2)).is_success
    before = sheet(1).activeConcentration.conjuredWeapon
    assert before.present
    revision = before.revision
    checkpoint(monkeypatch, room(), cast)
    after = sheet(1).activeConcentration.conjuredWeapon
    assert not after.present and after.revision == revision + 1 and after.remaining == before.remaining
    assert sheet(1).equipment[0].slot == Slot.CARRIED


def test_assignment(monkeypatch):
    prepare(monkeypatch)
    result = client.post(f"{BASE}/sheet/{B}/spells/fear/rolls/effect?playerKey={B}&spellSlotLevel=3")
    url = f"{BASE}/rolls/{result.json()['roll']['id']}/resolve?targetSheetId={A}&playerKey="
    assert client.post(url + B).status_code == 403 and sheet(1).equipment[0].slot == MAIN
    checkpoint(monkeypatch, room(), lambda: client.post(url + "dm"))
    assert sheet(1).equipment[0].slot == Slot.CARRIED


def test_generic_release():
    from dnd_board.application.held_gear import drop_held
    setup((Item.CLUB, Slot.CARRIED, None), (ROD, OFF, A))
    assert equip(sheet(1).equipment[0].id, "mainHand").is_success
    drop_held(room(), sheet(1))
    drop_held(room(), sheet(1))
    assert all(item.slot == Slot.CARRIED for item in sheet(1).equipment)
    assert sheet(1).equipment[1].attunedTo == A
