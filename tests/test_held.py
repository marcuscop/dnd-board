"""Ready casting, holding and release through the campaign API."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import ClassType, PartyMemberSheet, SpellId, SpellSource
from test_cast_payment import checkpoint
from test_heroism import BASE, PATH, BARD, CASTER, GUARD, HERO, advance, cast, left
from test_spell_sources import grant, live, setup_caster, start_turns


def setup(*, ward=False, encounter=True):
    client = setup_caster([HERO, grant(SpellId.CURE_WOUNDS, SpellSource.BARD),
                           grant(SpellId.HEALING_WORD, SpellSource.BARD)])
    room, _ = live()
    room.party.members[0].sheet.classes = [BARD]
    server.save_room_to_disk(room)
    if encounter:
        start_turns(client, PartyMemberSheet(classes=[replace(BARD, name=ClassType.WIZARD)],
                    spells=[grant(SpellId.COUNTERSPELL, SpellSource.WIZARD)]) if ward else None)
    assert client.post(PATH + "/hp?playerKey=dm", json={"current": 4}).is_success
    return client


def post(client, path, data, **params):
    room, _ = live()
    query = dict(playerKey=CASTER, turnId=room.encounter.turnId if room.encounter else "none")
    return client.post(PATH + "/" + path, params={**query, **params}, json=data)


def hold(client, key="heroism", **options):
    data = dict(castKey=key, slot=2, protection=key.endswith("heroism"), confirmed=True, trigger="The gong sounds")
    return post(client, "hold", {**data, **options})


def plan():
    return live()[0].active_concentrations[CASTER].held


def release(client, **options):
    return post(client, "release", {**dict(id=plan().id, targets=[CASTER], confirmed=True), **options})


def test_protection():
    client = setup()
    assert hold(client).is_success
    assert left(2) == 2 and not live()[1].protections
    saved = plan()
    server.rooms.clear()
    assert plan() == saved
    assert advance(client).is_success
    assert not live()[0].temporary_hit_points.get(GUARD)
    assert release(client, targets=[CASTER, GUARD]).is_success
    server.rooms.clear()
    assert live()[1].activeConcentration.protection.targets == [CASTER, GUARD]
    assert post(client, "release", dict(id=saved.id, targets=[CASTER], confirmed=True)).status_code == 409
    assert advance(client).is_success and live()[1].hp.temporary == 1
    assert left(2) == 2


def test_healing(monkeypatch):
    client = setup()
    assert hold(client, "cureWounds").is_success
    assert live()[0].hit_points[CASTER] == 4
    assert advance(client).is_success
    server.rooms.clear()
    monkeypatch.setattr("random.randint", lambda a, b: 3)
    private_id = plan().id
    result = release(client)
    assert result.is_success, result.text
    peer = client.get(BASE + "/sheet?playerKey=player-2")
    assert peer.is_success and private_id not in peer.text and "The gong sounds" not in peer.text
    server.rooms.clear()
    assert live()[0].hit_points[CASTER] == 17
    assert not live()[0].active_concentrations and left(2) == 2


def test_restrictions():
    client = setup(encounter=False)
    assert hold(client).status_code == 409
    start_turns(client)
    for args in [dict(trigger=" "), dict(confirmed=False), dict(slot=None), dict(slot=5),
                 dict(key="healingWord"), dict(key="quickened-heroism"), dict(key="cureWounds", protection=True)]:
        assert hold(client, **args).status_code in (400, 404, 409, 422)
    assert hold(client).is_success
    assert hold(client).status_code == 409
    for key in [CASTER, GUARD, "dm"]:
        r = client.get(PATH, params=dict(playerKey=key)).json()["sheet"]
        assert bool(r.get("heldSpell")) == (key != GUARD)
        assert (plan().trigger in str(r)) == (key != GUARD)
    assert post(client, "release", dict(id=plan().id, abandon=True), playerKey=GUARD).status_code == 403
    assert post(client, "release", dict(id=plan().id, abandon=True), turnId="old").status_code == 409
    for args in [dict(confirmed=False), dict(id="old"), dict(targets=[]), dict(targets=[GUARD, GUARD]),
                 dict(targets=["missing"]), dict(invalid=2)]:
        assert release(client, **args).status_code in (404, 409)
    assert release(client, targets=[], invalid=1).is_success
    assert not live()[0].active_concentrations and left(2) == 2


@pytest.mark.parametrize("path", ["declare", "release", "heal", "abandon", "expire", "remove", "end",
                                  "incapacitated", "hp", "exhaustion", "replace"])
def test_checkpoint(monkeypatch, path):
    client = setup()
    room, _ = live()
    if path != "declare":
        assert hold(client, "cureWounds" if path == "heal" else "heroism").is_success
    if path in ("expire", "remove"):
        assert advance(client).is_success
    if path == "replace":
        assert advance(client).is_success and advance(client).is_success
        assert cast(client, CASTER).is_success
        assert advance(client).is_success and advance(client).is_success
    attempt = {
        "declare": lambda: hold(client),
        "replace": lambda: hold(client, "cureWounds"),
        "abandon": lambda: release(client, abandon=True),
        "expire": lambda: advance(client),
        "remove": lambda: client.put(BASE + "/encounter?playerKey=dm", json=[dict(participantId=GUARD, initiative=10)]),
        "end": lambda: client.delete(BASE + "/encounter?playerKey=dm"),
        "incapacitated": lambda: client.post(PATH + "/conditions/incapacitated?playerKey=dm&active=true"),
        "hp": lambda: client.post(PATH + "/hp?playerKey=dm", json={"current": 0}),
        "exhaustion": lambda: client.post(PATH + "/exhaustion?playerKey=dm&level=6"),
    }.get(path, lambda: release(client))
    checkpoint(monkeypatch, room, attempt)
    assert left(2) == (1 if path == "replace" else 2)
    if path in ("declare", "replace"):
        assert plan() and not live()[1].protections
    elif path == "release":
        assert live()[1].protections
    else:
        assert not live()[0].active_concentrations


@pytest.mark.parametrize("key", ["heroism", "cureWounds"])
@pytest.mark.parametrize("face", [1, 20])
def test_interrupt(monkeypatch, key, face):
    client = setup(encounter=False)
    assert cast(client, CASTER).is_success
    start_turns(client, PartyMemberSheet(classes=[replace(BARD, name=ClassType.WIZARD)],
                                       spells=[grant(SpellId.COUNTERSPELL, SpellSource.WIZARD)]))
    room, _ = live()
    monkeypatch.setattr("random.randint", lambda a, b: face)
    assert hold(client, key).json()["awaitingReaction"]
    assert bool(live()[1].protections) == (key == "cureWounds")
    prompt, = room.pending_resolution_prompts.values()
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey=player-2&use=true&choice={prompt.interruptSlots[0].id}"
    checkpoint(monkeypatch, room, lambda: client.post(url))
    assert left(2) == (3 if face == 1 else 2)
    if face == 20:
        assert plan() and release(client).is_success
    else:
        assert bool(live()[1].protections) == (key == "cureWounds")
        assert hold(client).status_code == 409


def test_decline():
    client = setup(ward=True)
    assert hold(client).json()["awaitingReaction"]
    room, _ = live()
    prompt, = room.pending_resolution_prompts.values()
    assert client.post(f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey=player-2&use=false").is_success
    assert release(client).is_success and not room.pending_resolution_prompts
    assert live()[1].protections


@pytest.mark.parametrize("face", [2, 20])
def test_damage(monkeypatch, face):
    client = setup()
    room, _ = live()
    room.temporary_hit_points[CASTER] = 50
    assert hold(client, "cureWounds").is_success
    assert advance(client).is_success
    monkeypatch.setattr("random.randint", lambda a, b: min(face, b))
    roll = client.post(PATH + "/rolls/damage", params=dict(playerKey="dm", attackId="club",
                       turnId=room.encounter.turnId)).json()["roll"]
    url = f"{BASE}/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId={CASTER}"
    checkpoint(monkeypatch, room, lambda: client.post(url))
    assert bool(live()[0].active_concentrations) == (face == 20)
    assert left(2) == 2


def test_surge():
    client = setup(encounter=False)
    live()[0].party.members[0].sheet.classes.append(replace(BARD, name=ClassType.FIGHTER, level=2))
    start_turns(client)
    params = dict(playerKey=CASTER, turnId=live()[0].encounter.turnId)
    assert client.post(PATH + "/dodge", params=params).is_success
    assert client.post(PATH + "/resources/actionSurge/rolls/actionSurge", params=params).is_success
    assert hold(client).status_code == 409 and left(2) == 3
    action = BASE + "/encounter/participants/player-1/resources/action?playerKey=dm&current=1"
    assert client.post(action).is_success
    assert hold(client).is_success
    assert client.post(PATH + "/dodge", params=params).is_success
    assert client.post(action).is_success
    result = hold(client, "cureWounds")
    assert result.status_code == 409 and "spell slot" in result.text and left(2) == 2


def test_competing_reaction():
    client = setup()
    assert hold(client).is_success
    reaction = BASE + "/encounter/participants/player-1/resources/reaction?playerKey=dm&current=0"
    assert client.post(reaction).is_success
    assert release(client).status_code == 409 and plan()
    assert release(client, abandon=True).is_success
    assert not live()[0].active_concentrations and left(2) == 2


@pytest.mark.parametrize("interrupt", [True, False])
def test_inspiration_checkpoint(monkeypatch, interrupt):
    client = setup(ward=interrupt)
    room, _ = live()
    room.resource_uses.setdefault(CASTER, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room)
    monkeypatch.setattr("random.randint", lambda a, b: min(20, b))
    assert hold(client, "cureWounds").is_success
    if interrupt:
        prompt, = room.pending_resolution_prompts.values()
        url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey=player-2&use=true&choice={prompt.interruptSlots[0].id}"
        assert client.post(url).is_success
    else:
        assert release(client).is_success
    url = f"{BASE}/inspiration/{room.pending_inspiration.id}?playerKey=player-1&dieIndex=0"
    checkpoint(monkeypatch, room, lambda: client.post(url))
    room, _ = live()
    assert left(2) == 2 and not room.resource_uses[CASTER]["heroicInspiration"]
    assert bool(room.active_concentrations) == interrupt
    assert room.hit_points[CASTER] == (4 if interrupt else 30)


def test_original_preparation(monkeypatch):
    client = setup()
    assert hold(client, "cureWounds").is_success
    room, _ = live()
    bard = grant(SpellId.CURE_WOUNDS, SpellSource.BARD)
    other = grant(SpellId.CURE_WOUNDS, SpellSource.CLERIC)
    room.party.members[0].sheet.spells = [other]
    server.save_room_to_disk(room)
    server.rooms.clear()
    assert release(client).status_code == 409 and plan()
    room, _ = live()
    room.party.members[0].sheet.spells.append(bard)
    server.save_room_to_disk(room)
    server.rooms.clear()
    assert client.post(BASE + "/sheet/player-2/hp?playerKey=dm", json={"current": 1}).is_success
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    assert release(client, targets=[GUARD]).is_success
    server.rooms.clear()
    assert live()[0].hit_points[GUARD] == 10 and live()[0].hit_points[CASTER] == 4


def test_pact():
    from dnd_board.character_sheet import MetamagicOption
    from test_pact_magic import PACT, POINTS, SORCERER, WARLOCK, left as uses
    client = setup(encounter=False)
    config = live()[0].party.members[0].sheet
    config.classes = [BARD, SORCERER, WARLOCK]
    config.metamagic = [MetamagicOption.QUICKENED_SPELL]
    start_turns(client)
    assert hold(client, "pact-quickened-heroism", slot=3).status_code == 409
    assert hold(client, "pact-cureWounds", slot=3).is_success
    server.rooms.clear()
    assert uses(PACT) == 1 and uses(POINTS) == 5
    assert release(client).is_success
    assert uses(PACT) == 1


def test_casting_time():
    from dnd_board.application.held import can_hold
    from dnd_board.character_sheet import SpellDuration, SpellDurationUnit, TimeEconomy
    assert can_hold(HERO)
    assert not can_hold(replace(HERO, castingTime=TimeEconomy.REACTION))
    assert not can_hold(replace(HERO, castingTime=TimeEconomy.BONUS_ACTION))
    assert not can_hold(replace(HERO, castingDuration=SpellDuration(SpellDurationUnit.MINUTE, 1)))


@pytest.mark.parametrize("retain_bard", [True, False])
def test_legacy_ability(retain_bard):
    from dnd_board.character_sheet import SpellStatus
    client = setup(encounter=False)
    live()[0].party.members[0].sheet.spells = [
        replace(grant(SpellId.CURE_WOUNDS, SpellSource.BARD), status=SpellStatus())
    ]
    start_turns(client)
    assert hold(client, "cureWounds").is_success
    saved = plan()
    room, _ = live()
    room.party.members[0].sheet.classes = ([BARD] if retain_bard else []) + [replace(BARD, name=ClassType.CLERIC)]
    server.save_room_to_disk(room)
    server.rooms.clear()
    assert release(client).status_code == 409 and plan() == saved
    assert live()[0].hit_points[CASTER] == 4
