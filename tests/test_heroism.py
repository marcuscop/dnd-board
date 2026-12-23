"""Shared declaration and turn grants, SRD 5.2.1 pp. 18, 104–106, 140, 179."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, ConditionType, PartyMemberSheet, SpellId, SpellSource
from test_cast_payment import checkpoint
from test_spell_sources import BASE, PATH, grant, live, setup_caster, start_turns

CASTER, GUARD = "player-1", "player-2"
HERO = grant(SpellId.HEROISM, SpellSource.BARD)
BARD = CharacterClassLevel(ClassType.BARD, 5)


def setup(*, encounter=True, other=None, charisma=16):
    client = setup_caster([HERO])
    room, _ = live()
    member = room.party.members[0]
    member.sheet.classes = [BARD]
    member.abilityScores = replace(member.abilityScores, charisma=charisma)
    server.save_room_to_disk(room)
    if encounter:
        start_turns(client, other)
    return client


def cast(client, *targets, caster=CASTER, **params):
    room, _ = live()
    query = dict(playerKey=caster, castKey="heroism", confirmed=True, spellSlotLevel=1)
    if room.encounter:
        query["turnId"] = room.encounter.turnId
    return client.post(f"{BASE}/sheet/{caster}/protection/cast", params={k: v for k, v in {**query, **params}.items() if v is not None}, json=list(targets))


def end(client, caster=CASTER):
    active = live()[0].active_concentrations[caster]
    return client.post(f"{BASE}/sheet/{caster}/protection/end", params={
        "playerKey": caster, "startedAt": active.protection.startedAt,
    })


def advance(client):
    return client.post(BASE + "/encounter/advance", params={"playerKey": "dm", "turnId": live()[0].encounter.turnId})


def choose(client, replace, **params):
    query = dict(playerKey=GUARD, replace=replace, turnId=live()[0].encounter.turnId)
    return client.post(BASE + "/sheet/player-2/protection/choose", params={**query, **params})


def left(level):
    return next(r.currentUses for r in live()[1].resources if r.spellSlotLevel == level)


def test_declaration():
    client = setup()
    room, sheet = live()
    assert left(2) == 3
    for targets, params in [
        ([], {}), ([GUARD, CASTER], {}), ([GUARD, GUARD], dict(spellSlotLevel=2)),
        ([GUARD], dict(confirmed=False)), ([GUARD], dict(turnId="old")),
        (["missing"], {}), ([GUARD], dict(playerKey=GUARD)), ([GUARD], dict(spellSlotLevel=None)),
        ([GUARD], dict(spellSlotLevel=4)), ([GUARD], dict(castKey="aid")),
    ]:
        assert cast(client, *targets, **params).status_code in (400, 403, 404, 409)
    assert room.encounter and not room.active_concentrations and left(1) == 4
    assert cast(client, CASTER, GUARD, spellSlotLevel=2).is_success
    assert left(2) == 2
    assert cast(client, GUARD).status_code == 409
    assert not any(room.temporary_hit_points.values())
    server.rooms.clear()
    room, sheet = live()
    assert sheet.activeConcentration.protection.targets == [CASTER, GUARD]
    assert ConditionType.FRIGHTENED in sheet.conditionImmunities
    assert advance(client).is_success and room.temporary_hit_points[GUARD] == 3
    assert advance(client).is_success and sheet.hp.temporary == 0
    assert live()[1].hp.temporary == 3 and left(2) == 2
    assert end(client).is_success
    server.rooms.clear()
    assert not live()[1].protections and live()[1].hp.temporary == 3


def test_invalid_and_suppression():
    client = setup(encounter=False)
    assert client.post(PATH + "/conditions/frightened?playerKey=dm&active=true").is_success
    response = cast(client, CASTER, invalidCount=1, spellSlotLevel=2)
    assert "No effect on 1" in response.json()["outcome"]
    assert left(2) == 2 and ConditionType.FRIGHTENED in live()[1].suppressedConditions
    assert cast(client, invalidCount=1).is_success
    server.rooms.clear()
    assert left(1) == 3 and not live()[0].active_concentrations
    assert ConditionType.FRIGHTENED in live()[1].conditions and not live()[1].suppressedConditions


@pytest.mark.parametrize("accept", [True, False])
def test_choice(monkeypatch, accept):
    client = setup()
    room, _ = live()
    room.temporary_hit_points[GUARD] = 7
    assert cast(client, GUARD).is_success
    assert advance(client).is_success
    assert room.protection_choice == (GUARD, 3)
    for viewer in (CASTER, GUARD, "dm"):
        state = client.get(BASE + "/sheet?playerKey=" + viewer).json()
        guard = next(s for s in state["sheets"] if s["id"] == GUARD)
        direct = client.get(BASE + "/sheet/player-2?playerKey=" + viewer).json()["sheet"]
        assert direct.get("temporaryOffer") == guard.get("temporaryOffer") == (None if viewer == CASTER else 3)
    assert advance(client).status_code == 409
    assert choose(client, True, turnId="old").status_code == 409
    assert choose(client, True, playerKey=CASTER).status_code in (403, 404)
    checkpoint(monkeypatch, room, lambda: choose(client, accept))
    assert live()[0].temporary_hit_points[GUARD] == (3 if accept else 7)
    assert choose(client, True).status_code == 409


def test_overlap():
    client = setup(other=PartyMemberSheet(classes=[BARD], spells=[HERO]))
    room, _ = live()
    room.party.members[1].abilityScores = replace(room.party.members[0].abilityScores, charisma=14)
    assert cast(client, CASTER).is_success
    assert advance(client).is_success
    assert cast(client, CASTER, caster=GUARD).is_success
    assert advance(client).is_success and live()[1].hp.temporary == 3
    assert end(client).is_success
    assert "2 temporary" in live()[1].protections[0]
    assert live()[1].hp.temporary == 3


@pytest.mark.parametrize("path", ["cast", "end", "hp", "exhaustion", "short", "long", "incapacitated", "dead", "advance", "expiry", "start"])
def test_checkpoint(monkeypatch, path):
    client = setup(encounter=path in ("expiry", "advance"))
    room, _ = live()
    if path != "cast":
        assert cast(client, GUARD if path == "advance" else CASTER).is_success
    if path == "expiry":
        for _ in range(19):
            assert advance(client).is_success
        assert live()[1].activeConcentration.protection.remaining == 1
    actions = {
        "cast": lambda: cast(client, CASTER),
        "end": lambda: end(client),
        "exhaustion": lambda: client.post(PATH + "/exhaustion?playerKey=dm&level=6"),
        "hp": lambda: client.post(PATH + "/hp?playerKey=dm", json={"current": 0}),
        "advance": lambda: advance(client),
        "expiry": lambda: advance(client),
        "start": lambda: client.post(BASE + "/encounter?playerKey=dm", json=[dict(participantId=CASTER, initiative=10)]),
        **{key: lambda: client.post(PATH + f"/conditions/{path}?playerKey=dm&active=true") for key in ("dead", "incapacitated")},
        **{key: lambda: client.post(BASE + f"/sheet/rest?playerKey=dm&rest={path}") for key in ("long", "short")},
    }
    checkpoint(monkeypatch, room, actions[path])
    assert bool(live()[1].activeConcentration) == (path in ("cast", "start", "advance"))
    if path in ("advance", "expiry", "start"):
        assert live()[0].temporary_hit_points[GUARD if path == "advance" else CASTER] == 3


@pytest.mark.parametrize("face", [1, 20])
def test_interrupt(monkeypatch, face):
    client = setup(encounter=False)
    assert cast(client, CASTER).is_success
    start_turns(client, PartyMemberSheet(classes=[replace(BARD, name=ClassType.WIZARD)],
                                       spells=[grant(SpellId.COUNTERSPELL, SpellSource.WIZARD)]))
    room, _ = live()
    monkeypatch.setattr("random.randint", lambda a, b: face)
    assert cast(client, CASTER, GUARD, spellSlotLevel=2).json()["awaitingReaction"]
    assert not room.active_concentrations
    prompt, = room.pending_resolution_prompts.values()
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey=player-2&use=true&choice={prompt.interruptSlots[0].id}"
    checkpoint(monkeypatch, room, lambda: client.post(url))
    assert left(2) == (3 if face == 1 else 2)
    assert bool(live()[1].activeConcentration) == (face == 20)


def test_damage(monkeypatch):
    client = setup(encounter=False)
    room, _ = live()
    room.temporary_hit_points[CASTER] = 7
    assert cast(client, CASTER).is_success
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    roll = client.post(PATH + "/rolls/damage?playerKey=dm&attackId=club").json()["roll"]
    url = f"{BASE}/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId={CASTER}"
    checkpoint(monkeypatch, room, lambda: client.post(url))
    assert not live()[1].activeConcentration
    assert 0 < live()[1].hp.temporary < 7 and live()[1].hp.current == 30


def test_restart():
    client = setup()
    room, _ = live()
    room.temporary_hit_points[GUARD] = 1
    assert cast(client, GUARD).is_success
    before = server.save_path(room.id).read_bytes()
    assert advance(client).is_success and room.protection_choice
    assert server.save_path(room.id).read_bytes() == before
    server.rooms.clear()
    assert not live()[0].protection_choice and live()[0].encounter.currentParticipantId == CASTER
    assert advance(client).is_success and choose(client, True).is_success
    server.rooms.clear()
    assert live()[0].temporary_hit_points[GUARD] == 3


def test_award_checkpoint(monkeypatch):
    from dnd_board.rules.classes.fighter.base import FighterSubclassType
    champion = CharacterClassLevel(ClassType.FIGHTER, 10, subclass=FighterSubclassType.CHAMPION)
    client = setup(other=PartyMemberSheet(classes=[champion]))
    room, _ = live()
    assert cast(client, GUARD).is_success and advance(client).is_success
    decision, = room.inspiration_awards
    url = f"{BASE}/inspiration-awards/{decision}?playerKey={GUARD}"
    checkpoint(monkeypatch, room, lambda: client.post(url, json={"targetSheetId": GUARD}))
    assert live()[0].temporary_hit_points[GUARD] == 3


def test_rest_checkpoint(monkeypatch):
    from dnd_board.character_sheet import ToolType
    from dnd_board.rules.feats import general_feat_feature
    client = setup()
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    room, _ = live()
    config = room.party.members[0].sheet
    config.feats = [general_feat_feature("musician")]
    config.proficiencies = [ToolType.LUTE.value]
    assert cast(client, GUARD).is_success
    response = client.post(BASE + "/sheet/rest?playerKey=dm&rest=short")
    prompt, = response.json()["pendingRestPrompts"]
    url = f"{BASE}/sheet/rest/prompts/{prompt['id']}/respond?playerKey=dm"
    checkpoint(monkeypatch, room, lambda: client.post(url, json={"targetSheetIds": [GUARD]}))
    assert not live()[0].active_concentrations


def test_pact_quickened():
    from dnd_board.character_sheet import MetamagicOption
    from test_pact_magic import PACT, POINTS, SORCERER, WARLOCK, left as uses
    client = setup(encounter=False)
    room, _ = live()
    config = room.party.members[0].sheet
    config.classes = [BARD, SORCERER, WARLOCK]
    config.metamagic = [MetamagicOption.QUICKENED_SPELL]
    start_turns(client)
    assert cast(client, CASTER, GUARD, castKey="pact-quickened-heroism", spellSlotLevel=3).is_success
    server.rooms.clear()
    assert uses(PACT) == 1 and uses(POINTS) == 3
    assert live()[1].activeConcentration.protection.level == 3
    assert cast(client, GUARD).status_code == 409


def test_access():
    from dnd_board.character_sheet import ArmorCategory, EquipmentItem, EquipmentSlot, EquipmentType
    from dnd_board.rules.spells import bard_spell_entry, paladin_spell_entry
    client = setup(encounter=False)
    room, _ = live()
    config = room.party.members[0].sheet
    config.spells = []
    assert cast(client, CASTER).status_code == 404
    config = room.party.members[0].sheet
    config.spells = [bard_spell_entry(SpellId.HEROISM)]
    config.equipment = [EquipmentItem(id="plate", name="Plate", itemType=EquipmentType.ARMOR,
                                      armorCategory=ArmorCategory.HEAVY, slot=EquipmentSlot.ARMOR, armorClass=18)]
    assert cast(client, CASTER).status_code == 409 and left(1) == 4
    config.equipment = []
    config.spells = [paladin_spell_entry(SpellId.HEROISM)]
    config.classes = [CharacterClassLevel(ClassType.PALADIN, 5)]
    assert cast(client, CASTER).is_success
    assert live()[1].activeConcentration.protection.temporary == 3


@pytest.mark.parametrize("score", [8, 10, 18])
def test_modifier(score):
    client = setup(charisma=score)
    assert cast(client, GUARD).is_success
    room, _ = live()
    room.party.members[0].abilityScores = replace(room.party.members[0].abilityScores, charisma=20)
    assert client.post(BASE + "/sheet/player-2/hp?playerKey=dm", json={"current": 0}).is_success
    assert advance(client).is_success
    recipient = client.get(BASE + "/sheet/player-2?playerKey=dm").json()["sheet"]
    assert recipient["hp"]["temporary"] == max(0, (score - 10) // 2)
    assert recipient["hp"]["current"] == 0 and "unconscious" in recipient["conditions"]
    assert recipient["protections"]


def test_edit_checkpoint(monkeypatch):
    client = setup()
    assert cast(client, GUARD).is_success
    checkpoint(monkeypatch, live()[0], lambda: client.put(
        BASE + "/encounter?playerKey=dm", json=[dict(participantId=GUARD, initiative=10)]))
    assert live()[0].temporary_hit_points[GUARD] == 3


def test_recast_and_rests():
    client = setup(encounter=False)
    assert cast(client, CASTER).is_success
    room, sheet = live()
    stale = sheet.activeConcentration.protection.startedAt
    room.temporary_hit_points[CASTER] = 4
    assert cast(client, CASTER).is_success
    assert client.post(PATH + f"/protection/end?playerKey=dm&startedAt={stale}").status_code == 409
    for rest, expected in (("short", 4), ("long", 0)):
        assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=" + rest).is_success
        server.rooms.clear()
        assert not live()[1].protections and live()[1].hp.temporary == expected


def test_condition_cleanup():
    client = setup()
    url = BASE + "/sheet/player-2/conditions/prone?playerKey=dm&active="
    assert client.post(url + "true").is_success
    assert cast(client, CASTER).is_success
    assert client.post(url + "false").is_success
    server.rooms.clear()
    assert live()[1].protections and live()[1].activeConcentration.protection.targets == [CASTER]


def test_npc_decision():
    import asyncio
    client = setup(encounter=False)
    npc = client.post(BASE + "/npcs?playerKey=dm", json={"name": "Scout"}).json()["id"]
    room, _ = live()
    assert client.post(BASE + "/interactions/trade?playerKey=dm", json={"npc": npc, "opened": True}).is_success
    room.temporary_hit_points[npc] = 1
    assert cast(client, npc).is_success
    assert client.post(BASE + "/encounter?playerKey=dm", json=[dict(participantId=npc, initiative=12)]).is_success
    assert room.protection_choice == (npc, 3)
    dm = server.Player("dm", "DM", "dm", None, room.id)
    for action in ("delete_token", "clear_scene"):
        asyncio.run(server.handle_message(dm, {"type": action, "tokenId": npc}))
        assert npc in room.tokens
    assert client.post(BASE + f"/sheet/{npc}/protection/choose",
                       params=dict(playerKey="dm", turnId=room.encounter.turnId, replace=True)).is_success
    assert room.temporary_hit_points[npc] == 3 and server.checkpoint_ready(room)


def test_outstanding_concentration_roll(monkeypatch):
    client = setup(encounter=False)
    room, _ = live()
    room.party.members[0].sheet.spells.append(grant(SpellId.FEAR, SpellSource.BARD))
    response = client.post(PATH + "/spells/fear/rolls/effect?playerKey=player-1&spellSlotLevel=3")
    old = response.json()["roll"]["id"]
    stale = f"{BASE}/rolls/{old}/resolve?playerKey=dm&targetSheetId={CASTER}"
    # Check rejection in the same session. A reload alone would discard every roll.
    def attempt():
        response = cast(client, CASTER)
        if response.is_success:
            assert client.post(stale).status_code == 404
        return response
    checkpoint(monkeypatch, room, attempt)
    assert live()[1].activeConcentration.protection
