"""SRD 5.2.1 pp. 25, 87, 106. Exercise the source selected on the live sheet."""
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import (
    AbilityScores, AbilityType, AttackAction, CharacterClassLevel, ClassType, DiceType,
    EquipmentSlot, PartyManifest, PartyMemberConfig, PartyMemberSheet, SpellId, SpellSource,
    SpellStatus, build_spell_attack_roll_payload, spell_save_dc,
)
from dnd_board.character_builder import background_spell_entries, background_spell_resources
from dnd_board.rules.backgrounds import BackgroundType
from dnd_board.rules.shared.resources import ResourceId
from dnd_board.rules.equipment import EquipmentId, equipment_item
from dnd_board.rules.spells import spell_entry

BASE = "/api/rooms/spell-source"
PATH = BASE + "/sheet/player-1"


def grant(spell, source, ability=None):
    return replace(spell_entry(spell), status=SpellStatus(source=source, castingAbility=ability))


def setup_caster(spells, resources=None):
    room = server.get_or_create_room("spell-source")
    club = replace(equipment_item(EquipmentId.CLUB), slot=EquipmentSlot.MAIN_HAND)
    room.party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Caster", maxHp=30, abilityScores=AbilityScores(8, 10, 14, 18, 16, 12),
        sheet=PartyMemberSheet(
            classes=[CharacterClassLevel(ClassType.SORCERER, 2), CharacterClassLevel(ClassType.WIZARD, 3)],
            spells=spells, resources=resources, equipment=[club],
            attacks=[AttackAction(club.id, club.name, AbilityType.STRENGTH, 1, DiceType.D4)],
        ),
    )])
    server.save_room_to_disk(room)
    server.rooms.clear()
    return TestClient(server.app)


def live():
    room = server.get_or_create_room("spell-source")
    return room, server.token_to_sheet(room.tokens["player-1"], room.id)


def keys(client):
    spells = client.get(PATH + "?playerKey=player-1").json()["sheet"]["spells"]
    return {spell["source"]: spell["castKey"] for spell in spells}


@pytest.mark.parametrize("source,modifier", [
    (SpellSource.BARD, 1), (SpellSource.PALADIN, 1), (SpellSource.SORCERER, 1),
    (SpellSource.WARLOCK, 1), (SpellSource.CLERIC, 3), (SpellSource.DRUID, 3),
    (SpellSource.RANGER, 3), (SpellSource.WIZARD, 4),
])
def test_source_selects_ability_with_total_level_proficiency(source, modifier):
    # Isolate the ability rule independently of spell list membership.
    spell = grant(SpellId.FIRE_BOLT, source)
    setup_caster([spell])
    _, sheet = live()
    assert build_spell_attack_roll_payload(sheet, "player-1", spell).modifier == modifier + 3
    assert spell_save_dc(sheet, spell) == 8 + modifier + 3


def test_same_spell_uses_chosen_grant_after_reload_and_keeps_separate_rolls():
    client = setup_caster([
        grant(SpellId.FIRE_BOLT, SpellSource.SORCERER),
        grant(SpellId.FIRE_BOLT, SpellSource.WIZARD),
        grant(SpellId.FIRE_BOLT, SpellSource.MAGIC_INITIATE, AbilityType.WISDOM),
    ])
    choices = keys(client)
    def cast(key):
        return client.post(f"{PATH}/spells/{key}/rolls/damage?playerKey=player-1")
    assert cast("fireBolt").status_code == 409
    assert cast("fireBolt-magicInitiate-charisma-none").status_code == 404
    assert not live()[0].pending_rolls
    for source, expected in [("wizard", 7), ("sorcerer", 4), ("magicInitiate", 6)]:
        result = cast(choices[source])
        assert result.is_success, result.text
        roll = result.json()["roll"]
        assert roll["modifier"] == expected
        assert roll["source"]["sourceId"] == choices[source]
    assert {roll.source.sourceId for roll in live()[0].pending_rolls.values()} == set(choices.values())


def test_source_selects_save_dc_independently_of_target_ability():
    client = setup_caster([grant(SpellId.ACID_SPLASH, source) for source in (SpellSource.SORCERER, SpellSource.WIZARD)])
    for source, key in keys(client).items():
        result = client.post(f"{PATH}/spells/{key}/rolls/damage?playerKey=player-1")
        assert result.is_success, result.text
        roll = result.json()["roll"]
        assert roll["damageSavingThrow"] == "dexterity"
        assert roll["damageSaveDc"] == {"wizard": 15, "sorcerer": 12}[source]


def test_ongoing_weapon_uses_selected_grant_after_restart():
    client = setup_caster([
        grant(SpellId.SHILLELAGH, SpellSource.MAGIC_INITIATE, AbilityType.CHARISMA),
        grant(SpellId.SHILLELAGH, SpellSource.DRUID, AbilityType.WISDOM),
    ])
    key = keys(client)["druid"]
    cast = client.post(f"{PATH}/spells/{key}/rolls/effect?playerKey=player-1&equipmentInstanceId=club")
    assert cast.is_success, cast.text
    roll_id = cast.json()["roll"]["id"]
    resolved = client.post(f"{BASE}/rolls/{roll_id}/resolve?playerKey=dm&targetSheetId=player-1")
    assert resolved.is_success, resolved.text
    server.rooms.clear()
    result = client.post(PATH + "/rolls/attack?playerKey=player-1&attackId=club&weaponOption=spellcastingAbility")
    assert result.is_success, result.text
    roll = result.json()["roll"]
    assert roll["modifier"] == 6 and roll["damageComponents"][0]["modifier"] == 3


def test_unspecified_multiclass_ability_never_defaults_to_first_class():
    client = setup_caster([spell_entry(SpellId.FIRE_BOLT)])
    assert client.post(PATH + "/spells/fireBolt/rolls/attack?playerKey=player-1").status_code == 400
    assert not live()[0].pending_rolls


def test_untagged_multiclass_cast_cannot_borrow_a_feat_ability():
    client = setup_caster([spell_entry(SpellId.FIRE_BOLT),
                           grant(SpellId.FIRE_BOLT, SpellSource.MAGIC_INITIATE, AbilityType.WISDOM)])
    _, sheet = live()
    with pytest.raises(ValueError, match="spellcasting ability"):
        build_spell_attack_roll_payload(sheet, "player-1", sheet.spells[0])
    assert client.get(PATH + "?playerKey=player-1").is_success


def test_missing_weapon_cast_ability_returns_controlled_error():
    client = setup_caster([spell_entry(SpellId.SHILLELAGH)])
    cast = client.post(PATH + "/spells/shillelagh/rolls/effect?playerKey=player-1&equipmentInstanceId=club")
    roll_id = cast.json()["roll"]["id"]
    assert client.post(f"{BASE}/rolls/{roll_id}/resolve?playerKey=dm&targetSheetId=player-1").is_success
    server.rooms.clear()
    result = client.post(PATH + "/rolls/attack?playerKey=player-1&attackId=club&weaponOption=spellcastingAbility")
    assert result.status_code == 400 and "spellcasting ability" in result.json()["detail"]
    assert not live()[0].pending_rolls


def test_free_cast_and_class_slots_are_independent_across_reload_and_rest():
    ids = (SpellId.BURNING_HANDS,)
    client = setup_caster([
        *background_spell_entries(BackgroundType.SAGE, ids, AbilityType.CHARISMA),
        grant(SpellId.BURNING_HANDS, SpellSource.WIZARD, AbilityType.INTELLIGENCE),
    ], background_spell_resources(BackgroundType.SAGE, ids))
    choices = keys(client)

    def cast(source, level=None):
        params = {"playerKey": "player-1"}
        if level is not None:
            params["spellSlotLevel"] = level
        return client.post(f"{PATH}/spells/{choices[source]}/rolls/damage", params=params)

    def remaining():
        resources = {r.resource: r.currentUses for r in live()[1].resources}
        return resources[ResourceId.MAGIC_INITIATE_FREE_CAST], resources[ResourceId.FIRST_LEVEL_SPELL_SLOTS]

    assert remaining() == (1, 4)
    assert cast("magicInitiate", 9).status_code == 400
    assert cast("wizard", 1).json()["roll"]["damageSaveDc"] == 15
    assert remaining() == (1, 3)
    assert cast("magicInitiate").json()["roll"]["damageSaveDc"] == 12
    assert remaining() == (0, 3)
    server.rooms.clear()
    assert remaining() == (0, 3)
    assert cast("magicInitiate").status_code == 409
    assert cast("magicInitiate", 1).json()["roll"]["damageSaveDc"] == 12
    assert remaining() == (0, 2)
    assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=long").is_success
    server.rooms.clear()
    assert remaining() == (1, 4)


@pytest.mark.parametrize("encounter", [False, True])
@pytest.mark.parametrize("payment", ["free", "slot", "class"])
def test_repeat_spell_spends_once_and_exposes_remaining_parts(encounter, payment):
    ids = (SpellId.MAGIC_MISSILE,)
    client = setup_caster([
        *background_spell_entries(BackgroundType.SAGE, ids),
        grant(SpellId.MAGIC_MISSILE, SpellSource.WIZARD, AbilityType.INTELLIGENCE),
    ], background_spell_resources(BackgroundType.SAGE, ids))
    key = keys(client)["wizard" if payment == "class" else "magicInitiate"]
    params = {"playerKey": "player-1"}
    if payment != "free":
        params["spellSlotLevel"] = 1
    if encounter:
        order = [{"participantId": "player-1", "initiative": 15}]
        params["turnId"] = client.post(BASE + "/encounter?playerKey=dm", json=order).json()["encounter"]["turnId"]

    def cast(index):
        return client.post(f"{PATH}/spells/{key}/rolls/damage", params={**params, "instanceIndex": index})

    def parts():
        return client.get(PATH + "?playerKey=player-1").json()["sheet"]["spellParts"]

    assert cast(3).status_code >= 400
    assert cast(1).is_success
    assert parts()[0]["remaining"] == [0, 2]
    assert cast(1).status_code == 409
    assert cast(0).is_success
    assert parts()[0]["remaining"] == [2]
    assert cast(2).is_success
    assert parts() == []
    uses = {r.resource: r.currentUses for r in live()[1].resources}
    assert uses[ResourceId.MAGIC_INITIATE_FREE_CAST] == (0 if payment == "free" else 1)
    assert uses[ResourceId.FIRST_LEVEL_SPELL_SLOTS] == (4 if payment == "free" else 3)


def test_legacy_repeated_cost_and_implicit_slot_survive_interleaving_and_restart():
    legacy = replace(grant(SpellId.MAGIC_MISSILE, SpellSource.WIZARD, AbilityType.INTELLIGENCE), resourceCosts=())
    client = setup_caster([legacy, grant(SpellId.FIRE_BOLT, SpellSource.WIZARD)])
    url = PATH + "/spells/magicMissile/rolls/damage?playerKey=player-1"

    def slots():
        return next(r.currentUses for r in live()[1].resources if r.resource == ResourceId.FIRST_LEVEL_SPELL_SLOTS)

    assert client.post(url).is_success
    assert slots() == 3
    assert live()[1].spellParts[0].slotLevel == 1
    assert client.post(PATH + "/spells/fireBolt/rolls/damage?playerKey=player-1").is_success
    server.rooms.clear()
    assert client.post(url + "&instanceIndex=1&spellSlotLevel=1").is_success
    server.rooms.clear()
    assert client.post(url + "&instanceIndex=1&spellSlotLevel=1").status_code == 409
    assert client.post(url + "&instanceIndex=2").is_success
    assert slots() == 3
    assert live()[1].spellParts == []


def start_turns(client, other=None):
    room, _ = live()
    room.party.members.append(PartyMemberConfig(id="player-2", name="Guard", maxHp=20, sheet=other or PartyMemberSheet()))
    server.save_room_to_disk(room)
    server.rooms.clear()
    order = [dict(participantId=f"player-{i}", initiative=20-i) for i in (1, 2)]
    assert client.post(BASE + "/encounter?playerKey=dm", json=order).is_success


def advance(client):
    # Dismiss the roll card without undoing the casting payment.
    assert client.post(PATH + "/rolls/clear?playerKey=player-1").is_success
    room, _ = live()
    assert client.post(BASE + "/encounter/advance", params={"playerKey": "dm", "turnId": room.encounter.turnId}).is_success


def cast_turn(client, spell, *, kind="damage", level=None, **params):
    room, _ = live()
    if level is not None:
        params["spellSlotLevel"] = level
    return client.post(f"{PATH}/spells/{spell}/rolls/{kind}", params={
        "playerKey": "player-1", "turnId": room.encounter.turnId, **params,
    })


@pytest.mark.parametrize("bonus_first", [True, False])
def test_one_slot_across_action_and_bonus_even_after_restart(bonus_first):
    client = setup_caster([
        grant(SpellId.HEALING_WORD, SpellSource.CLERIC),
        grant(SpellId.BURNING_HANDS, SpellSource.WIZARD),
        grant(SpellId.FIRE_BOLT, SpellSource.WIZARD),
    ])
    start_turns(client)

    def action():
        return cast_turn(client, "burningHands", level=2)

    def bonus():
        return cast_turn(client, "healingWord", kind="healing")

    first, second = (bonus, action) if bonus_first else (action, bonus)
    result = first()
    assert result.is_success, result.text
    server.rooms.clear()
    room, _ = live()
    before = (room.encounter, dict(room.resource_uses["player-1"]))
    blocked = second()
    assert blocked.status_code == 409 and "slot" in blocked.text.lower(), blocked.text
    assert (room.encounter, room.resource_uses["player-1"]) == before
    if bonus_first:
        assert cast_turn(client, "fireBolt").is_success
    advance(client)
    advance(client)
    assert second().is_success


@pytest.mark.parametrize("free_first", [True, False])
def test_slotted_bonus_and_free_action_can_coexist(free_first):
    ids = (SpellId.BURNING_HANDS,)
    client = setup_caster([
        *background_spell_entries(BackgroundType.SAGE, ids),
        grant(SpellId.HEALING_WORD, SpellSource.CLERIC),
    ], background_spell_resources(BackgroundType.SAGE, ids))
    start_turns(client)
    if free_first:
        assert cast_turn(client, "burningHands").is_success
    assert cast_turn(client, "healingWord", kind="healing").is_success
    if not free_first:
        assert cast_turn(client, "burningHands", level=1).status_code == 409
        assert cast_turn(client, "burningHands").is_success
    uses = {r.resource: r.currentUses for r in live()[1].resources}
    assert uses[ResourceId.MAGIC_INITIATE_FREE_CAST] == 0
    assert uses[ResourceId.FIRST_LEVEL_SPELL_SLOTS] == 3


def test_reaction_can_spend_on_the_next_creatures_turn():
    client = setup_caster([
        grant(SpellId.BURNING_HANDS, SpellSource.WIZARD),
        grant(SpellId.HELLISH_REBUKE, SpellSource.WARLOCK, AbilityType.CHARISMA),
    ])
    start_turns(client)
    assert cast_turn(client, "burningHands").is_success
    assert cast_turn(client, "hellishRebuke").status_code == 409
    advance(client)
    response = cast_turn(client, "hellishRebuke")
    assert response.is_success, response.text
    advance(client)
    assert cast_turn(client, "burningHands").is_success


def test_failed_payment_does_not_mark_slot_used():
    client = setup_caster([
        grant(SpellId.HEALING_WORD, SpellSource.CLERIC),
        grant(SpellId.BURNING_HANDS, SpellSource.WIZARD),
    ])
    start_turns(client)
    room, sheet = live()
    level_one = next(r for r in sheet.resources if r.resource == ResourceId.FIRST_LEVEL_SPELL_SLOTS)
    room.resource_uses.setdefault("player-1", {})[level_one.id] = 0
    assert cast_turn(client, "healingWord", kind="healing").status_code == 409
    assert cast_turn(client, "burningHands", level=2).is_success


def test_spell_attack_and_another_casters_reaction_have_separate_limits():
    client = setup_caster([
        grant(SpellId.GUIDING_BOLT, SpellSource.CLERIC),
        grant(SpellId.HEALING_WORD, SpellSource.CLERIC),
    ])
    start_turns(client, PartyMemberSheet(
        classes=[CharacterClassLevel(ClassType.WIZARD, 3)],
        spells=[grant(SpellId.SHIELD, SpellSource.WIZARD)],
    ))
    assert cast_turn(client, "guidingBolt", kind="attack").is_success
    assert cast_turn(client, "healingWord", kind="healing").status_code == 409
    room, _ = live()
    response = client.post(BASE + "/sheet/player-2/spells/shield/rolls/effect",
                           params={"playerKey": "player-2", "turnId": room.encounter.turnId})
    assert response.is_success, response.text
    for participant in room.encounter.participantStates:
        assert any(u.resource == ResourceId.SPELL_SLOT and u.turnId == room.encounter.turnId
                   for u in participant.interactionUsages)


def test_noncasting_slot_expenditure_is_independent_in_both_orders():
    from dnd_board.application.resource_service import spend_sheet_resources
    from dnd_board.rules.shared.resources import ResourceCost

    client = setup_caster([grant(SpellId.BURNING_HANDS, SpellSource.WIZARD)])
    start_turns(client)
    cost = (ResourceCost(ResourceId.FIRST_LEVEL_SPELL_SLOTS),)
    assert spend_sheet_resources(*live(), cost)[0].current == 3
    assert cast_turn(client, "burningHands").is_success
    assert spend_sheet_resources(*live(), cost)[0].current == 1


def test_turn_limit_survives_action_surge_and_action_correction():
    client = setup_caster([
        grant(SpellId.HEALING_WORD, SpellSource.CLERIC),
        grant(SpellId.BURNING_HANDS, SpellSource.WIZARD),
    ])
    room, _ = live()
    room.party.members[0].sheet.classes.append(CharacterClassLevel(ClassType.FIGHTER, 2))
    start_turns(client)
    assert cast_turn(client, "healingWord", kind="healing").is_success
    room, _ = live()
    params = {"playerKey": "player-1", "turnId": room.encounter.turnId}
    assert client.post(PATH + "/resources/actionSurge/rolls/actionSurge", params=params).is_success
    for amount in (0, 1):
        assert client.post(BASE + f"/encounter/participants/player-1/resources/action?playerKey=dm&current={amount}").is_success
    blocked = cast_turn(client, "burningHands")
    assert blocked.status_code == 409 and "spell slot" in blocked.text
    for _ in range(2):
        assert client.post(PATH + "/rolls/attack", params={**params, "attackId": "unarmedStrike"}).is_success


def recall_caster(monkeypatch, face, *, inspired=False):
    from dnd_board.rules.feats import general_feat_feature

    client = setup_caster([
        grant(SpellId.HEALING_WORD, SpellSource.CLERIC),
        grant(SpellId.BURNING_HANDS, SpellSource.WIZARD),
        grant(SpellId.MAGIC_MISSILE, SpellSource.WIZARD),
        grant(SpellId.FIRE_BOLT, SpellSource.WIZARD),
    ])
    room, _ = live()
    config = room.party.members[0].sheet
    config.classes = [CharacterClassLevel(ClassType.WIZARD, 19)]
    config.feats = [general_feat_feature("boonOfSpellRecall")]
    if inspired:
        room.resource_uses.setdefault("player-1", {})["heroicInspiration"] = 1
    start_turns(client)
    monkeypatch.setattr("random.randint", lambda low, high: min(face, high))
    return client


def recall_rolls():
    return [entry.roll for entry in live()[0].roll_history if "Boon of Spell Recall" in entry.roll.label]


def remaining(level):
    return next(r.currentUses for r in live()[1].resources if r.spellSlotLevel == level)


@pytest.mark.parametrize("level,face", [(1, 1), (2, 2), (3, 3), (4, 4), (4, 1), (5, 4)])
def test_recall_uses_actual_slot_and_tracks_only_expenditure(monkeypatch, level, face):
    client = recall_caster(monkeypatch, face)
    before = remaining(level)
    result = cast_turn(client, "burningHands", level=level)
    assert result.is_success, result.text
    assert [r.dice for r in recall_rolls()] == ([[face]] if level <= 4 else [])
    server.rooms.clear()
    assert remaining(level) == before - (face != level)
    if level <= 4:
        assert any("Boon of Spell Recall" in event.summary for event in live()[0].events)
    followup = cast_turn(client, "healingWord", kind="healing")
    assert followup.status_code == (200 if face == level else 409)
    assert len(recall_rolls()) == int(face == level)


def test_recall_only_once_for_paid_parts(monkeypatch):
    client = recall_caster(monkeypatch, 1)
    for index in range(3):
        assert cast_turn(client, "magicMissile", instanceIndex=index).is_success
    assert remaining(1) == 4
    assert len(recall_rolls()) == 1


def test_recall_excludes_unavailable_slots_and_cantrips(monkeypatch):
    client = recall_caster(monkeypatch, 1)
    room, sheet = live()
    slot = next(r for r in sheet.resources if r.spellSlotLevel == 1)
    room.resource_uses.setdefault(sheet.id, {})[slot.id] = 0
    assert cast_turn(client, "burningHands").status_code == 409
    assert cast_turn(client, "fireBolt", kind="attack").is_success
    assert not recall_rolls()


@pytest.mark.parametrize("initial,replacement", [(1, 2), (2, 1)])
def test_inspiration_replaces_recall_before_spending(monkeypatch, initial, replacement):
    client = recall_caster(monkeypatch, initial, inspired=True)
    result = cast_turn(client, "burningHands")
    pending = live()[0].pending_inspiration
    assert pending and "Spell Recall" in pending.roll.label, result.text
    assert remaining(1) == 4
    monkeypatch.setattr("random.randint", lambda low, high: replacement)
    url = f"{BASE}/inspiration/{pending.id}?playerKey=player-1&dieIndex=0"
    assert client.post(url).is_success
    assert client.post(url).status_code == 404
    assert remaining(1) == 4 - (replacement != 1)
    assert recall_rolls()[0].dice == [replacement]
    assert live()[0].resource_uses["player-1"]["heroicInspiration"] == 0


@pytest.mark.parametrize("custom", [True, False])
@pytest.mark.parametrize("empty_mechanics", [True, False])
def test_legacy_recall_projection_preserves_dm_overrides(monkeypatch, custom, empty_mechanics):
    from dnd_board.rules.shared.effects import FeatureMechanics

    client = recall_caster(monkeypatch, 1)
    room, _ = live()
    config = room.party.members[0].sheet
    old = ("+1 to Intelligence, Wisdom or Charisma, up to 30. For a slot of level 1 through 4, "
           "roll a d4. Have the DM restore the slot on a match. Prerequisite: Level 19+.")
    description = "DM applies this benefit manually." if custom else old
    mechanics = FeatureMechanics() if empty_mechanics else None
    config.feats = [replace(config.feats[0], description=description, mechanics=mechanics)]
    server.save_room_to_disk(room)
    server.rooms.clear()
    feature = next(f for f in live()[1].features if f.id == "boonOfSpellRecall")
    assert (feature.description == description) == custom
    assert cast_turn(client, "burningHands").is_success
    assert remaining(1) == (3 if custom else 4)
    assert live()[0].party.members[0].sheet.feats[0].description == description


def test_recall_excludes_free_grants_and_noncasting_payments(monkeypatch):
    from dnd_board.application.resource_service import spend_sheet_resources
    from dnd_board.rules.shared.resources import ResourceCost

    client = recall_caster(monkeypatch, 1)
    room, sheet = live()
    spend_sheet_resources(room, sheet, (ResourceCost(ResourceId.FIRST_LEVEL_SPELL_SLOTS),))
    config = room.party.members[0].sheet
    ids = (SpellId.BURNING_HANDS,)
    config.spells = background_spell_entries(BackgroundType.SAGE, ids)
    config.resources = background_spell_resources(BackgroundType.SAGE, ids)
    assert cast_turn(client, "burningHands").is_success
    assert remaining(1) == 3 and not recall_rolls()


def test_slot_preservation_die_comes_from_the_feature(monkeypatch):
    from dnd_board.rules.shared.effects import FeatureMechanics

    client = recall_caster(monkeypatch, 5)
    config = live()[0].party.members[0].sheet
    config.feats = [replace(config.feats[0], id="other", name="Other",
                            mechanics=FeatureMechanics(preserveSlotOnMatchingDie=DiceType.D6))]
    before = remaining(5)
    assert cast_turn(client, "burningHands", level=5).is_success
    assert remaining(5) == before
    assert any(e.roll.label == "Other · Level 5 slot · preserved" for e in live()[0].roll_history)
