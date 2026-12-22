"""SRD 5.2.1 pp. 78, 104–105, 117, 187, 206, 226."""
import random

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, PartyMemberSheet, SpellId, SpellSource
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.shared.resources import ResourceId
from test_spell_sources import BASE, PATH, advance, cast_turn, grant, live, setup_caster, start_turns


RITUAL = "ritual-comprehendLanguages"
SLOT = "slot-comprehendLanguages-1"
HELM = equipment_item(EquipmentId.HELM_OF_COMPREHENDING_LANGUAGES)
ITEM = f"item-{HELM.id}"


def setup(*, book=False, ward=False, wizard=True, prepared=True):
    spell = grant(SpellId.COMPREHEND_LANGUAGES, SpellSource.WIZARD)
    client = setup_caster([grant(SpellId.HEALING_WORD, SpellSource.CLERIC), *([spell] if prepared else [])])
    config = live()[0].party.members[0].sheet
    config.equipment = [HELM]
    if book:
        config.spellbook = [spell]
    if not wizard:
        config.classes = [CharacterClassLevel(ClassType.SORCERER, 5)]
    start_turns(client, PartyMemberSheet(
        classes=[CharacterClassLevel(ClassType.WIZARD, 7)],
        spells=[grant(SpellId.COUNTERSPELL, SpellSource.WIZARD)],
    ) if ward else None)
    assert wear(client, "head").is_success
    return client


def wear(client, slot):
    return client.post(f"{PATH}/equipment/{HELM.id}/slot?playerKey=player-1&slot={slot}")


def cast(client, key, level=None, owner="player-1"):
    room, _ = live()
    params = {"playerKey": owner}
    if room.encounter:
        params["turnId"] = room.encounter.turnId
    if level is not None:
        params["spellSlotLevel"] = level
    return client.post(f"{PATH}/casting/{key}", params=params)


def slots():
    return next(r.currentUses for r in live()[1].resources if r.spellSlotLevel == 1)


def participant():
    return participant_state(live()[0].encounter, "player-1")


@pytest.mark.parametrize("key", [RITUAL, ITEM])
@pytest.mark.parametrize("paid_first", [True, False])
def test_slotless_orders(key, paid_first):
    client = setup()
    assert slots() == 4
    if paid_first:
        assert cast_turn(client, "healingWord", kind="healing").is_success
        assert cast(client, SLOT, 1).status_code == 409
    server.rooms.clear()
    result = cast(client, key)
    assert result.is_success, result.text
    server.rooms.clear()
    assert slots() == 4 - paid_first
    assert participant().levelledCastTurn == live()[0].encounter.turnId
    assert next(r.current for r in participant().resources if r.resource == ResourceId.ACTION) == 0
    if not paid_first:
        assert cast_turn(client, "healingWord", kind="healing").is_success
    assert slots() == 3
    assert sum(u.resource == ResourceId.SPELL_SLOT for u in participant().interactionUsages) == 1


def test_ordinary_cast_and_denials():
    client = setup()
    for key in (RITUAL, ITEM):
        assert cast(client, key, 2).status_code == 409
    assert cast(client, "ritual-healingWord").status_code == 409
    assert cast(client, SLOT).status_code == 409
    assert cast(client, RITUAL, owner="player-2").status_code in (403, 404)
    assert cast(client, SLOT, 1).is_success
    assert slots() == 3
    assert cast_turn(client, "healingWord", kind="healing").status_code == 409
    assert cast(client, ITEM).status_code == 409
    assert not live()[1].activeConcentration


def test_item_requires_worn_grant_and_has_no_component_trigger():
    client = setup(ward=True, prepared=False)
    assert wear(client, "carried").is_success
    server.rooms.clear()
    assert cast(client, ITEM).status_code == 409
    assert cast(client, RITUAL).status_code == 409
    assert wear(client, "head").is_success
    server.rooms.clear()
    assert "literal" in cast(client, ITEM).json()["outcome"]
    assert not live()[0].pending_resolution_prompts
    assert slots() == 4


def test_book_and_missed_action():
    client = setup(book=True, prepared=False)
    options = client.get(PATH + "?playerKey=player-1").json()["sheet"]["tableCasts"]
    assert "spellbook" in next(o for o in options if o["key"] == RITUAL)["requirement"]
    assert cast(client, SLOT, 1).status_code == 409
    assert cast(client, RITUAL).is_success
    server.rooms.clear()
    assert live()[1].activeConcentration.ritualActionsLeft == 100
    assert cast(client, "continue").status_code == 409
    advance(client)
    assert cast(client, "continue").status_code == 409
    advance(client)
    assert cast(client, "continue").is_success
    assert live()[1].activeConcentration.ritualActionsLeft == 99
    advance(client)
    advance(client)
    advance(client)
    server.rooms.clear()
    assert not live()[1].activeConcentration
    advance(client)
    assert cast(client, "continue").status_code == 409
    assert cast(client, RITUAL).is_success
    assert live()[1].activeConcentration.ritualActionsLeft == 100
    assert slots() == 4


def test_unprepared_book_requires_ritual_adept():
    assert cast(setup(book=True, prepared=False, wizard=False), RITUAL).status_code == 409


def test_ritual_interrupted_at_declaration(monkeypatch):
    client = setup(ward=True)
    monkeypatch.setattr(random, "randint", lambda a, b: 1)
    assert cast(client, RITUAL).json()["awaitingReaction"]
    prompt, = live()[0].pending_resolution_prompts.values()
    choice = next(option.id for option in prompt.interruptSlots if option.level == 3)
    response = client.post(f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey=player-2&use=true&choice={choice}")
    assert response.is_success, response.text
    server.rooms.clear()
    room, _ = live()
    ward = server.token_to_sheet(room.tokens["player-2"], room.id)
    assert next(r.currentUses for r in ward.resources if r.spellSlotLevel == 3) == 2
    assert not live()[1].activeConcentration
    assert slots() == 4
    assert cast_turn(client, "healingWord", kind="healing").is_success


def test_incapacitation_and_completion():
    client = setup()
    assert cast(client, RITUAL).is_success
    assert client.post(PATH + "/hp?playerKey=dm", json={"current": 0}).is_success
    server.rooms.clear()
    assert not live()[1].activeConcentration
    assert client.post(PATH + "/hp?playerKey=dm", json={"current": 5}).is_success
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    assert cast(client, "continue").status_code == 409
    assert cast(client, RITUAL).is_success
    assert cast(client, "stop").is_success
    assert cast(client, RITUAL).is_success
    server.rooms.clear()
    assert "literal" in cast(client, "continue").json()["outcome"]
    assert cast(client, "continue").status_code == 409
    assert slots() == 4


def test_ritual_completion_in_initiative():
    client = setup()
    assert cast(client, RITUAL).is_success
    advance(client)
    advance(client)
    # Resume a checkpoint on the last turn without simulating 99 identical rounds.
    room, _ = live()
    room.active_concentrations["player-1"].ritualActionsLeft = 1
    server.save_room_to_disk(room)
    server.rooms.clear()
    assert "literal" in cast(client, "continue").json()["outcome"]
    server.rooms.clear()
    assert not live()[1].activeConcentration
    assert not participant().interactionUsages
    assert participant().levelledCastTurn != live()[0].encounter.turnId
    assert next(r.current for r in participant().resources if r.resource == ResourceId.ACTION) == 0
    assert slots() == 4


def test_failed_correction_preserves_ritual(monkeypatch):
    client = setup()
    assert cast(client, RITUAL).is_success

    def fail(*args):
        raise OSError("disk unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        assert client.post(PATH + "/hp?playerKey=dm", json={"current": 0}).status_code == 503
    assert live()[1].activeConcentration.ritualActionsLeft == 100
    server.rooms.clear()
    assert live()[1].activeConcentration.ritualActionsLeft == 100
