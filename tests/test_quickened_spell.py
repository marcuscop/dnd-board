"""SRD 5.2.1 pp. 66–67. Cast history and slot expenditure are distinct."""
import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_builder import background_spell_entries, background_spell_resources
from dnd_board.character_sheet import (
    AbilityScores, CharacterClassLevel, ClassType, MetamagicOption, PartyManifest, PartyMemberConfig,
    PartyMemberSheet, SpellId,
)
from dnd_board.rules.backgrounds import BackgroundType
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.spells import sorcerer_spell_entry, wizard_spell_entry

BASE = "/api/rooms/quicken"
ACTOR = "player-1"


def setup(level=5, *, selected=True, ward=False):
    room = server.get_or_create_room("quicken")
    free = (SpellId.BURNING_HANDS,)
    config = PartyMemberSheet(
        classes=[CharacterClassLevel(ClassType.SORCERER, level)],
        metamagic=[MetamagicOption.QUICKENED_SPELL] if selected else None,
        spells=[*background_spell_entries(BackgroundType.SAGE, free),
                *(sorcerer_spell_entry(s) for s in (SpellId.FIRE_BOLT, SpellId.MAGIC_MISSILE,
                                                   SpellId.COUNTERSPELL, SpellId.FIREBALL)),
                wizard_spell_entry(SpellId.RAY_OF_FROST)],
        resources=background_spell_resources(BackgroundType.SAGE, free),
    )
    room.party = PartyManifest(members=[
        PartyMemberConfig(id=ACTOR, name="Ash", maxHp=40, abilityScores=AbilityScores(10, 12, 10, 16, 12, 18),
                          sheet=config),
        PartyMemberConfig(id="player-2", name="Ward", maxHp=40, abilityScores=AbilityScores(10, 12, 10, 18, 12, 10),
                          sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.WIZARD, 5)],
                                                 spells=[wizard_spell_entry(SpellId.COUNTERSPELL)] if ward else [])),
    ])
    server.save_room_to_disk(room)
    server.rooms.clear()
    client = TestClient(server.app)
    order = [dict(participantId=f"player-{i}", initiative=20-i) for i in (1, 2)]
    assert client.post(BASE + "/encounter?playerKey=dm", json=order).is_success
    return client


def live():
    return server.get_or_create_room("quicken")


def cast(client, spell, kind="damage", **params):
    return client.post(f"{BASE}/sheet/{ACTOR}/spells/{spell}/rolls/{kind}",
                       params=dict(playerKey=ACTOR, turnId=live().encounter.turnId, **params))


def left(resource):
    room = live()
    for r in participant_state(room.encounter, ACTOR).resources if room.encounter else ():
        if r.resource == resource:
            return r.current
    sheet = server.token_to_sheet(room.tokens[ACTOR], room.id)
    return next(r.currentUses for r in sheet.resources if r.resource == resource)


def advance(client):
    assert client.post(BASE + "/sheet/player-1/rolls/clear?playerKey=player-1").is_success
    assert client.post(BASE + "/encounter/advance", params={"playerKey": "dm", "turnId": live().encounter.turnId}).is_success


@pytest.mark.parametrize("quick_first", [False, True])
def test_free_levelled_cast_and_quickened_cantrip_conflict_both_orders(quick_first):
    client = setup()
    first, second = ("quickened-fireBolt", "burningHands") if quick_first else ("burningHands", "quickened-fireBolt")
    result = cast(client, first)
    assert result.is_success, result.text
    server.rooms.clear()
    blocked = cast(client, second)
    assert blocked.status_code == 409 and "level 1+" in blocked.text, blocked.text
    assert left(ResourceId.SORCERY_POINTS) == (3 if quick_first else 5)
    assert left(ResourceId.ACTION) == int(quick_first)
    assert left(ResourceId.BONUS_ACTION) == int(not quick_first)
    assert left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 4
    assert left(ResourceId.MAGIC_INITIATE_FREE_CAST) == int(quick_first)
    advance(client)
    assert cast(client, "quickened-fireBolt").status_code == 409
    advance(client)
    assert cast(client, second).is_success


@pytest.mark.parametrize("first", [True, False])
def test_other_source_and_ordinary_cantrip_in_either_order(first):
    client = setup()
    spells = ["quickened-rayOfFrost", "fireBolt"]
    for key in spells if first else reversed(spells):
        result = cast(client, key, "attack")
        assert result.is_success, result.text
    assert left(ResourceId.SORCERY_POINTS) == 3
    assert left(ResourceId.BONUS_ACTION) == left(ResourceId.ACTION) == 0


def test_quickened_darts_cost_once_and_resume_after_reload():
    client = setup()
    assert cast(client, "quickened-magicMissile", instanceIndex=1).is_success
    server.rooms.clear()
    for index in (0, 2):
        result = cast(client, "magicMissile", instanceIndex=index)
        assert result.is_success, result.text
    assert left(ResourceId.SORCERY_POINTS) == 3
    assert left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 3
    assert left(ResourceId.ACTION) == 1 and left(ResourceId.BONUS_ACTION) == 0
    assert cast(client, "fireBolt").is_success


@pytest.mark.parametrize("level,selected", [(1, True), (5, False)])
def test_unavailable_option_cannot_be_forged(level, selected):
    client = setup(level, selected=selected)
    assert cast(client, "quickened-fireBolt").status_code == 409
    assert left(ResourceId.BONUS_ACTION) == 1


def test_points_and_wrong_timing_denials_are_atomic_and_long_rest_recovers():
    client = setup(2)
    assert cast(client, "quickened-counterspell").status_code == 409
    assert cast(client, "quickened-burningHands").is_success
    assert left(ResourceId.SORCERY_POINTS) == left(ResourceId.MAGIC_INITIATE_FREE_CAST) == 0
    assert left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 3
    advance(client)
    advance(client)
    assert cast(client, "quickened-magicMissile").status_code == 409
    assert left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 3 and left(ResourceId.BONUS_ACTION) == 1
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=long").is_success
    assert left(ResourceId.SORCERY_POINTS) == 2


def test_countered_quickening_spends_points_and_blocks_self_defense(monkeypatch):
    client = setup(ward=True)
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    assert cast(client, "quickened-fireBolt").json()["awaitingReaction"]
    prompt, = live().pending_resolution_prompts.values()
    response = client.post(f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey=dm&use=true&choice=3-15")
    assert "resolution" in response.json(), response.text
    assert left(ResourceId.REACTION) == 1
    assert left(ResourceId.SORCERY_POINTS) == 3 and left(ResourceId.BONUS_ACTION) == 0
    assert cast(client, "burningHands").status_code == 409


def test_quickened_cantrip_blocks_same_chain_defense_outside_initiative(monkeypatch):
    client = setup(ward=True)
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    result = client.post(BASE + "/sheet/player-1/spells/quickened-fireBolt/rolls/damage?playerKey=player-1")
    assert result.json()["awaitingReaction"]
    prompt, = live().pending_resolution_prompts.values()
    response = client.post(f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey=dm&use=true&choice=3-15")
    assert "resolution" in response.json() and not live().pending_resolution_prompts
    assert left(ResourceId.SORCERY_POINTS) == 3


def test_interrupted_levelled_cast_keeps_slot_and_blocks_quickening(monkeypatch):
    client = setup(ward=True)
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    assert cast(client, "fireball").json()["awaitingReaction"]
    prompt, = live().pending_resolution_prompts.values()
    response = client.post(f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey=dm&use=true&choice=3-15")
    assert "resolution" in response.json()
    assert left(ResourceId.THIRD_LEVEL_SPELL_SLOTS) == 2
    result = cast(client, "quickened-fireBolt")
    assert result.status_code == 409 and "level 1+" in result.text
    assert left(ResourceId.SORCERY_POINTS) == 5


def test_insufficient_slot_never_charges_points_or_marks_turn():
    client = setup()
    sheet = server.token_to_sheet(live().tokens[ACTOR], live().id)
    slot = next(r for r in sheet.resources if r.spellSlotLevel == 3)
    live().resource_uses.setdefault(ACTOR, {})[slot.id] = 0
    assert cast(client, "quickened-fireball").status_code == 409
    assert left(ResourceId.SORCERY_POINTS) == 5 and left(ResourceId.BONUS_ACTION) == 1
    assert cast(client, "burningHands").is_success


def test_quickening_blocks_direct_reaction_only_until_turn_changes():
    from dataclasses import replace
    from dnd_board.character_sheet import SpellSource, SpellStatus
    from dnd_board.rules.spells import spell_entry

    client = setup()
    reaction = spell_entry(SpellId.HELLISH_REBUKE)
    reaction = replace(reaction, status=SpellStatus(source=SpellSource.WARLOCK), resourceCosts=None)
    live().party.members[0].sheet.spells.append(reaction)
    assert cast(client, "quickened-fireBolt").is_success
    blocked = cast(client, "hellishRebuke")
    assert blocked.status_code == 409 and "Quickened Spell" in blocked.text
    assert left(ResourceId.REACTION) == 1
    advance(client)
    assert cast(client, "hellishRebuke").is_success
    assert left(ResourceId.REACTION) == 0


def test_recall_match_preserves_slot_but_cannot_erase_levelled_cast(monkeypatch):
    from dnd_board.rules.feats import general_feat_feature

    client = setup(19)
    live().party.members[0].sheet.feats = [general_feat_feature("boonOfSpellRecall")]
    monkeypatch.setattr("random.randint", lambda low, high: 3)
    assert cast(client, "fireball").is_success
    assert left(ResourceId.THIRD_LEVEL_SPELL_SLOTS) == 3
    blocked = cast(client, "quickened-fireBolt")
    assert blocked.status_code == 409 and "level 1+" in blocked.text
    assert left(ResourceId.SORCERY_POINTS) == 19
