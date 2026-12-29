"""Party rests are tracked separately from individual grants and Hit Dice."""
import json

from dnd_board import server
from test_cast_payment import checkpoint
from test_unarmed_actions import BASE, client, party, room

TARGET = BASE + "/short-rest-target?playerKey=dm"
REST = BASE + "/sheet/rest?playerKey=dm&rest="


def read(who="player-1"):
    return client.get(BASE + "/sheet?playerKey=" + who).json()["shortRests"]


def test_counter():
    assert read() == dict(taken=0, target=None)
    assert client.post(TARGET.replace("dm", "player-1") + "&target=5").status_code == 403
    for bad in ("-1", "1.5", "9", "100", "9007199254740992"):
        assert client.post(TARGET + "&target=" + bad).status_code == 422
    assert client.post(REST + "short", json=[dict(sheetId="missing", resourceId="hitDieD10", count=1)]).status_code == 400
    assert read() == dict(taken=0, target=None)
    assert client.post(TARGET + "&target=8").is_success
    assert read() == dict(taken=0, target=8)
    assert client.post(REST + "short").is_success
    assert client.post(TARGET + "&target=1").is_success
    assert read() == read("dm") == dict(taken=1, target=1)
    assert client.post(REST + "short").is_success
    server.rooms.clear()
    assert read() == dict(taken=2, target=1)
    assert client.post(REST + "long").is_success
    assert read() == dict(taken=0, target=1)
    assert client.post(TARGET).is_success
    server.rooms.clear()
    assert read() == dict(taken=0, target=None)


def test_legacy_snapshot():
    for kind in ("short", "long", "short", "short"):
        assert client.post(REST + kind).is_success
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    data["runtime"]["short_rest_target"] = 100
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert read() == dict(taken=2, target=8)
    del data["runtime"]["short_rests_taken"], data["runtime"]["short_rest_target"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert read() == dict(taken=2, target=None)
    assert client.post(REST + "short").is_success
    server.rooms.clear()
    assert read() == dict(taken=3, target=None)


def test_checkpoint(monkeypatch):
    checkpoint(monkeypatch, room(), lambda: client.post(TARGET + "&target=2"))
    assert read() == dict(taken=0, target=2)
    checkpoint(monkeypatch, room(), lambda: client.post(REST + "short"))
    assert read() == dict(taken=1, target=2)
    checkpoint(monkeypatch, room(), lambda: client.post(REST + "long"))
    assert read() == dict(taken=0, target=2)


def test_pending_check():
    from dnd_board.rules.feats import general_feat_feature

    room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    server.save_room_to_disk(room())
    assert client.post(BASE + "/sheet/player-1/rolls/ability-check?ability=strength&playerKey=player-1").is_success
    assert room().pending_resolution_prompts
    before = server.save_path(room().id).read_bytes()
    for url in (TARGET + "&target=1", REST + "short", REST + "long"):
        assert client.post(url).status_code == 409
    assert read() == dict(taken=0, target=None)
    assert not room().pending_rest and room().pending_resolution_prompts
    assert server.save_path(room().id).read_bytes() == before


def test_rest_benefit_uses_spell_slot_only():
    from dnd_board.character_sheet import CharacterClassLevel, ClassType, SpellId
    from dnd_board.rules.spells import cleric_spell_entry
    from test_unarmed_actions import sheet

    caster = room().party.members[0].sheet
    caster.classes = [CharacterClassLevel(ClassType.CLERIC, 5)]
    caster.spells = [cleric_spell_entry(SpellId.PRAYER_OF_HEALING)]
    server.save_room_to_disk(room())
    assert client.post(TARGET + "&target=2").is_success
    assert client.post(REST + "short").is_success
    assert client.post(BASE + "/sheet/player-2/resources/secondWind?playerKey=dm&currentUses=0").is_success

    def slots():
        return next(r.currentUses for r in sheet(1).resources if r.spellSlotLevel == 2)

    initial = slots()
    path = BASE + "/sheet/player-1/spells/prayerOfHealing/rolls/healing?playerKey=player-1&spellSlotLevel=2"
    response = client.post(path)
    assert response.is_success, response.text
    roll = response.json()["roll"]
    assert client.post(BASE + "/rolls/" + roll["id"] + "/resolve?playerKey=dm&targetSheetId=player-2").is_success
    server.rooms.clear()
    assert slots() == initial - 1
    assert next(r.currentUses for r in sheet(2).resources if r.id == "secondWind") == 1
    assert read() == dict(taken=1, target=2)
