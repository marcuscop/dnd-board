"""Explicit payment is separate from the preparation and from the casting time."""
from copy import deepcopy
from dataclasses import replace

import pytest

import test_marks as marks

from dnd_board import server
from dnd_board.character_sheet import ClassType, MetamagicOption, PartyMemberSheet, SpellId, SpellSource
from dnd_board.rules.shared.resources import ResourceId
from test_pact_magic import ORDINARY, PACT, POINTS, SORCERER, WARLOCK, left
from test_spell_sources import BASE, PATH, cast_turn, grant, live, setup_caster, start_turns
from test_table_spells import participant

ACTOR = "player-1"


def caster(*, encounter=True, recall=False, ward=False):
    client = setup_caster([
        grant(SpellId.MAGIC_MISSILE, SpellSource.WIZARD),
        grant(SpellId.FIRE_BOLT, SpellSource.SORCERER),
        grant(SpellId.SCORCHING_RAY, SpellSource.WIZARD),
        grant(SpellId.GUIDING_BOLT, SpellSource.CLERIC),
        grant(SpellId.INVISIBILITY, SpellSource.WIZARD),
        grant(SpellId.FALSE_LIFE, SpellSource.WIZARD),
        grant(SpellId.HELLISH_REBUKE, SpellSource.WARLOCK),
        grant(SpellId.HEALING_WORD, SpellSource.CLERIC),
        grant(SpellId.BURNING_HANDS, SpellSource.WIZARD),
    ])
    room, _ = live()
    config = room.party.members[0].sheet
    config.classes = [SORCERER, WARLOCK]
    config.metamagic = [MetamagicOption.QUICKENED_SPELL]
    if recall:
        from dnd_board.rules.feats import general_feat_feature
        config.classes = [replace(SORCERER, level=14), WARLOCK]
        config.feats = [general_feat_feature("boonOfSpellRecall")]
    server.save_room_to_disk(room)
    if encounter:
        start_turns(client, PartyMemberSheet(classes=[SORCERER],
            spells=[grant(SpellId.COUNTERSPELL, SpellSource.SORCERER)]) if ward else None)
    return client


def test_explicit_pool_and_rank():
    client = caster()
    for invalid in (None, 1, 2, 4):
        assert cast_turn(client, "pact-burningHands", level=invalid).status_code == 409
    assert cast_turn(client, "pact-fireBolt", level=3).status_code == 409
    assert left(PACT) == left(ORDINARY) == 2
    assert cast_turn(client, "pact-healingWord", kind="healing", level=3).is_success
    server.rooms.clear()
    assert left(PACT) == 1 and left(ORDINARY) == 2
    assert cast_turn(client, "burningHands", level=3).status_code == 409


def test_warlock_preparation_ordinary_slot():
    client = caster(encounter=False)
    response = client.post(PATH + "/spells/hellishRebuke/rolls/damage?playerKey=player-1&spellSlotLevel=3")
    assert response.is_success, response.text
    server.rooms.clear()
    assert left(PACT) == 2 and left(ORDINARY) == 1


def test_equal_rank_separate_parts():
    client = caster(encounter=False)
    def dart(prefix, index):
        return client.post(PATH + f"/spells/{prefix}magicMissile/rolls/damage", params={
            "playerKey": ACTOR, "spellSlotLevel": 3, "instanceIndex": index,
        })
    assert dart("pact-", 4).is_success
    assert dart("", 1).is_success
    server.rooms.clear()
    assert dart("pact-", 4).status_code == 409
    assert dart("", 4).is_success
    assert dart("pact-", 1).is_success
    server.rooms.clear()
    assert {p.pactSlot: p.remaining for p in live()[1].spellParts} == {False: (0, 2, 3), True: (0, 2, 3)}
    assert left(PACT) == left(ORDINARY) == 1


@pytest.mark.parametrize("face", [1, 3])
def test_quickened_recall_and_depleted_pool(monkeypatch, face):
    client = caster(recall=True)
    ordinary = left(ORDINARY)
    assert client.post(PATH + "/resources/pactMagicSlots?playerKey=dm&currentUses=1").is_success
    rolls = []
    def roll(low, high):
        rolls.append(high)
        return face
    monkeypatch.setattr("random.randint", roll)
    assert cast_turn(client, "pact-quickened-magicMissile", level=3, instanceIndex=4).is_success
    server.rooms.clear()
    assert left(PACT) == int(face == 3)
    assert bool(participant().interactionUsages) == (face != 3)
    assert cast_turn(client, "burningHands", level=3).status_code == 409
    assert cast_turn(client, "magicMissile", level=3, instanceIndex=2).status_code == 409
    assert live()[1].spellParts[0].pactSlot
    for part in range(4):
        assert cast_turn(client, "pact-magicMissile", level=3, instanceIndex=part).is_success
    server.rooms.clear()
    assert not live()[1].spellParts
    assert left(POINTS) == 12 and left(ORDINARY) == ordinary and left(PACT) == int(face == 3)
    assert rolls.count(4) == 6  # five darts and one preservation roll


def pact_mark(client, rank):
    return client.post(marks.PATH + "/mark/cast", params=dict(
        playerKey=ACTOR, turnId=marks.live().encounter.turnId, targetSheetId=marks.TARGET,
        castKey="pact-hunterSMark", spellSlotLevel=rank,
    ))


def checkpoint(monkeypatch, room, attempt):
    sent = []
    async def notify(*args):
        sent.append(args)
    for name in ("broadcast", "broadcast_sheet_state", "broadcast_room_state"):
        monkeypatch.setattr(server, name, notify)

    def durable(r):
        return deepcopy((r.rest_progress, r.short_rest_target, r.short_rests_taken, r.stowed_footwear, r.footwear, r.equipment_slots, r.ground_oil, r.ground_hits, r.coatings, r.burning, r.intake, r.loads, r.impacts, r.timed_conditions, r.descents, r.weather, r.thin_ice, r.ice, r.temperatures, r.exposures, r.breathing, r.underwater, r.voice_blocked, r.hiding, r.failed_appeals, r.natural_sleep, r.knockouts, r.grapples, r.exhaustion_levels, r.death_saves, r.resource_uses, r.encounter,
                         r.active_casts, r.active_concentrations,
                         r.events, r.party, r.ongoing_effects, r.condition_overrides, r.temporary_hit_points, r.hit_points))

    def state():
        return (durable(room), room.protection_choice, room.protection_turn, deepcopy(room.area_hits),
                deepcopy(room.pending_rest), deepcopy(room.inspiration_awards), deepcopy(room.pending_rolls), deepcopy(room.roll_history),
                deepcopy(room.pending_resolution_prompts), deepcopy(room.pending_inspiration),
                deepcopy(room.pending_cast), deepcopy(room.pending_save), server.save_path(room.id).read_bytes())

    def fail(*args):
        raise OSError("disk full")

    before = state()
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        assert attempt().status_code == 503
    assert not sent and state() == before
    assert server.get_or_create_room(room.id) is room
    response = attempt()
    assert response.is_success, response.text
    assert sent and server.checkpoint_ready(room)
    after = durable(room)
    server.rooms.clear()
    assert durable(server.get_or_create_room(room.id)) == after


@pytest.mark.parametrize("path", ["first", "next", "outside", "healing", "attack", "effect", "temporary-hit-points", "interrupt", "preserve"])
def test_checkpoint(monkeypatch, path):
    client = caster(encounter=path != "outside", ward=path == "interrupt", recall=path == "preserve")
    room, _ = live()
    ordinary = left(ORDINARY)
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    url = PATH + "/spells/pact-magicMissile/rolls/damage?playerKey=player-1&spellSlotLevel=3&instanceIndex=4"
    single = {"healing": "healingWord", "attack": "guidingBolt",
              "effect": "invisibility", "temporary-hit-points": "falseLife"}
    if path in single:
        url = PATH + f"/spells/pact-{single[path]}/rolls/{path}?playerKey=player-1&spellSlotLevel=3"
    if room.encounter:
        url += "&turnId=" + room.encounter.turnId
    if path == "next":
        assert client.post(url).is_success
        url = url.replace("instanceIndex=4", "instanceIndex=3")
    elif path == "interrupt":
        assert client.post(url).json()["awaitingReaction"]
        prompt, = room.pending_resolution_prompts.values()
        choice = prompt.interruptSlots[0].id
        url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey=player-2&use=true&choice={choice}"
    elif path == "preserve":
        room.resource_uses.setdefault(ACTOR, {})["heroicInspiration"] = 1
        server.save_room_to_disk(room)
        assert client.post(url).is_success
        url = f"{BASE}/inspiration/{room.pending_inspiration.id}?playerKey=player-1&dieIndex=0"
    checkpoint(monkeypatch, room, lambda: client.post(url))
    assert left(PACT) == (2 if path == "interrupt" else 1)
    assert left(ORDINARY) == ordinary
    if path == "interrupt" or path in single:
        assert not live()[1].spellParts
    else:
        assert live()[1].spellParts[0].remaining == tuple(range(3 if path == "next" else 4))


@pytest.mark.parametrize("rank,hours", [(1, 1), (2, 1), (3, 8), (4, 8), (5, 24)])
def test_mark_payment(monkeypatch, rank, hours):
    client = marks.setup(monkeypatch)
    room = marks.live()
    room.party.members[0].sheet.classes.append(replace(WARLOCK, level=rank * 2))
    server.save_room_to_disk(room)
    free = marks.left()
    checkpoint(monkeypatch, room, lambda: pact_mark(client, rank))
    assert marks.sheet().activeConcentration.markHours == hours
    assert marks.left(PACT) == 1 and marks.left() == free
    assert marks.mark(client, slot=1).status_code == 409


def test_rays_use_preparation_and_one_payment():
    client = caster()
    for index in (2, 0, 3, 1):
        response = cast_turn(client, "pact-scorchingRay", level=3, instanceIndex=index)
        assert response.is_success, response.text
        roll = response.json()["roll"]
        assert roll["modifier"] == 8  # Intelligence 18 and proficiency +4
        assert left(PACT) == 1 and left(ORDINARY) == 2
        server.rooms.clear()
    assert not live()[1].spellParts


def test_spent_pact_no_substitution():
    client = caster(encounter=False)
    assert client.post(PATH + "/resources/pactMagicSlots?playerKey=dm&currentUses=0").is_success
    url = PATH + "/spells/pact-burningHands/rolls/damage?playerKey=player-1&spellSlotLevel=3"
    assert client.post(url).status_code == 409
    server.rooms.clear()
    assert left(ORDINARY) == 2 and left(PACT) == 0
    assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=short").is_success
    assert client.post(url).is_success
    server.rooms.clear()
    assert left(ORDINARY) == 2 and left(PACT) == 1


@pytest.mark.parametrize("path", ["move", "end", "replace"])
def test_mark_lifecycle_retry(monkeypatch, path):
    client = marks.setup(monkeypatch, encounter=False)
    room = marks.live()
    room.party.members[0].sheet.classes.append(WARLOCK)
    server.save_room_to_disk(room)
    assert marks.mark(client).is_success
    if path == "move":
        room.active_concentrations[ACTOR].canMoveMark = True
        server.save_room_to_disk(room)
    def change():
        if path == "replace":
            return client.post(marks.PATH + "/mark/cast", params=dict(
                playerKey=ACTOR, targetSheetId=ACTOR, castKey="pact-hunterSMark", spellSlotLevel=3,
            ))
        return marks.mark(client, path, target=ACTOR)
    checkpoint(monkeypatch, room, change)
    assert marks.left(PACT) == (1 if path == "replace" else 2)
    assert marks.left() == 2
    active = marks.sheet().activeConcentration
    if path == "end":
        assert not active
    else:
        assert active.markedTargetId == ACTOR and active.markHours == (8 if path == "replace" else 1)


@pytest.mark.parametrize("encounter", [False, True])
def test_legacy_paid_parts(encounter):
    import json
    client = caster(encounter=encounter)
    room, _ = live()
    def dart(index):
        params = dict(playerKey=ACTOR, spellSlotLevel=3, instanceIndex=index)
        if encounter:
            params["turnId"] = room.encounter.turnId
        return client.post(PATH + "/spells/magicMissile/rolls/damage", params=params)
    assert dart(1).is_success
    path = server.save_path(room.id)
    removed = []
    def legacy(obj):
        if "pactSlot" in obj:
            removed.append(obj.pop("pactSlot"))
        return obj
    path.write_text(json.dumps(json.loads(path.read_text(), object_hook=legacy)))
    assert removed and not any(removed)
    server.rooms.clear()
    assert dart(0).is_success
    assert left(ORDINARY) == 1 and left(PACT) == 2
    assert live()[1].spellParts[0].remaining == (2, 3, 4)


def test_duplicate_preparation_keys_and_free_use():
    from dnd_board.character_builder import background_spell_entries, background_spell_resources
    from dnd_board.rules.backgrounds import BackgroundType
    from dnd_board.character_sheet import AbilityType
    from test_spell_sources import keys
    ids = (SpellId.BURNING_HANDS,)
    client = setup_caster([
        *background_spell_entries(BackgroundType.SAGE, ids, AbilityType.CHARISMA),
        grant(SpellId.BURNING_HANDS, SpellSource.WIZARD, AbilityType.INTELLIGENCE),
    ], background_spell_resources(BackgroundType.SAGE, ids))
    room, _ = live()
    room.party.members[0].sheet.classes = [replace(SORCERER, name=ClassType.WIZARD), WARLOCK]
    server.save_room_to_disk(room)
    choices = keys(client)
    def cast(key):
        return client.post(PATH + f"/spells/pact-{key}/rolls/damage?playerKey=player-1&spellSlotLevel=3")
    assert cast("burningHands").status_code == 409
    for preparation, dc in [("wizard", 16), ("magicInitiate", 13)]:
        key = choices[preparation]
        response = cast(key)
        assert response.is_success, response.text
        roll = response.json()["roll"]
        assert roll["damageSaveDc"] == dc and roll["source"]["sourceId"] == key
        server.rooms.clear()
    assert left(ResourceId.MAGIC_INITIATE_FREE_CAST) == 1
    assert left(PACT) == 0 and left(ORDINARY) == 2
    assert cast(choices["magicInitiate"]).status_code == 409
