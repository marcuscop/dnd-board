"""One direct casting, all assignments locked before damage. SRD 5.2.1 pp. 105–106, 146."""
from copy import deepcopy
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_builder import background_spell_entries, background_spell_resources
from dnd_board.character_sheet import PartyMemberSheet, SpellId, SpellSource
from dnd_board.rules.backgrounds import BackgroundType
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import caster, checkpoint
from test_held import BASE, CASTER, GUARD, PATH, advance
from test_pact_magic import ORDINARY, PACT, POINTS, left as pool
from test_shield import WARD, WIZARD, campaign
from test_spell_interrupt import left, slots
from test_spell_sources import grant, live, setup_caster, start_turns


def setup(monkeypatch, *, defenses=(), level=5):
    client = setup_caster([grant(SpellId.MAGIC_MISSILE, SpellSource.WIZARD)])
    campaign().party.members[0].sheet.classes = [replace(WIZARD, level=level)]
    start_turns(client, PartyMemberSheet(
        classes=[WIZARD], armorClass=40, spells=[grant(key, SpellSource.WIZARD) for key in defenses],
    ))
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    return client


def volley(client, targets=(GUARD, GUARD, GUARD), *, player=CASTER, **options):
    encounter = campaign().encounter
    params = {"playerKey": player}
    if encounter:
        params["turnId"] = encounter.turnId
    data = {"castKey": "magicMissile", "slot": 1, "targets": targets, "confirmed": True, **options}
    return client.post(PATH + "/volley", params=params, json=data)


def retry(monkeypatch, attempt):
    room = campaign()

    def decisions():
        return deepcopy((room.selection, room.proposals, room.last_review))

    before = decisions()

    def checked():
        response = attempt()
        if response.status_code == 503:
            assert decisions() == before
        return response

    checkpoint(monkeypatch, room, checked)
    assert not campaign().selection and not campaign().pending_rolls


def hp(actor=GUARD):
    room = campaign()
    return room.hit_points.get(actor, next(member.maxHp for member in room.party.members if member.id == actor))


def test_ordered_split(monkeypatch):
    client = setup(monkeypatch)
    dice = iter([1, 4, 2, 3])

    def damage(low, high):
        assert (low, high) == (1, 4)
        return next(dice)

    monkeypatch.setattr("random.randint", damage)
    result = volley(client, [GUARD, CASTER, GUARD, CASTER], slot=2)
    assert result.is_success, result.text
    assert next(dice, None) is None
    assert hp() == 15 and hp(CASTER) == 21
    assert not campaign().pending_rolls and not campaign().selection
    assert len({entry.roll.id for entry in campaign().roll_history if entry.resolution and entry.roll.source.sourceId == "magicMissile"}) == 4
    server.rooms.clear()
    assert hp() == 15 and hp(CASTER) == 21
    assert slots(campaign(), CASTER, 2) == 2 and left(campaign(), CASTER, ResourceId.ACTION) == 0
    assert not live()[1].spellParts
    assert volley(client).status_code == 409


def test_highest_slot(monkeypatch):
    client = setup(monkeypatch, level=17)
    result = volley(client, [CASTER] * 6 + [GUARD] * 5, slot=9)
    assert result.is_success, result.text
    assert hp(CASTER) == 12 and hp() == 5 and slots(campaign(), CASTER, 9) == 0


def test_denied_before_payment(monkeypatch):
    client = setup(monkeypatch)
    monkeypatch.setattr("random.randint", lambda *_: pytest.fail("Rolled on an invalid declaration"))
    for options in [
        dict(targets=[GUARD] * 2), dict(targets=[GUARD] * 4), dict(targets=["missing"] * 3),
        dict(confirmed=False), dict(slot=None), dict(slot=0), dict(slot=9), dict(invalid=-1),
        dict(invalid=1), dict(castKey="unprepared"), dict(player=GUARD),
    ]:
        assert 400 <= volley(client, **options).status_code < 500, options
    assert client.post(PATH + "/conditions/incapacitated?playerKey=dm&active=true").is_success
    assert volley(client).status_code == 400
    assert slots(campaign(), CASTER, 1) == 4 and left(campaign(), CASTER, ResourceId.ACTION) == 1
    assert hp() == 20 and not campaign().selection


@pytest.mark.parametrize("path", ["split", "invalid", "dead", "shielded", "outside", "inspiration"])
def test_checkpoint(monkeypatch, path):
    client = setup(monkeypatch)
    if path == "outside":
        assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    if path in ("dead", "shielded"):
        assert client.post(f"{WARD}/conditions/{path}?playerKey=dm&active=true").is_success
    if path == "inspiration":
        room = campaign()
        room.resource_uses.setdefault(CASTER, {})["heroicInspiration"] = 1
        server.save_room_to_disk(room)
        assert volley(client, [GUARD, CASTER, GUARD]).is_success
        assert hp() == 20 and len(room.selection.projectiles) == 2
        url = BASE + "/inspiration/" + room.pending_inspiration.id + "?playerKey=player-1&dieIndex=0"
        retry(monkeypatch, lambda: client.post(url))
    elif path == "invalid":
        retry(monkeypatch, lambda: volley(client, [], invalid=3))
    else:
        retry(monkeypatch, lambda: volley(client, [GUARD, CASTER], invalid=1))
    assert hp() == {"split": 17, "outside": 17, "inspiration": 14}.get(path, 20)
    assert hp(CASTER) == (30 if path == "invalid" else 27)
    assert slots(campaign(), CASTER, 1) == 3 and not live()[1].spellParts


@pytest.mark.parametrize("policy", ["adjudication", "approval"])
def test_review(monkeypatch, policy):
    client = setup(monkeypatch)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    with monkeypatch.context() as patch:
        patch.setattr("random.randint", lambda *_: pytest.fail("Rolled before approval"))
        proposal = volley(client, [GUARD, CASTER, GUARD], intent="Split").json()["proposal"]
        assert proposal["intent"] == "Split" and "Guard, Caster, Guard" in proposal["label"]
        assert not client.get(BASE + "/sheet?playerKey=" + GUARD).json()["proposals"]
        assert slots(campaign(), CASTER, 1) == 4 and hp() == 20 and not campaign().selection
        url = f"{BASE}/proposals/{proposal['id']}/approve?playerKey=dm"
        assert client.post(url, json={"targets": [CASTER]}).status_code in (400, 409)
    retry(monkeypatch, lambda: client.post(url, json={}))
    assert hp(CASTER) == 27 and hp() == 14 and slots(campaign(), CASTER, 1) == 3
    assert client.post(url, json={}).status_code == 404


@pytest.mark.parametrize("choice", ["skip", "shield-1"])
def test_two_defenders(monkeypatch, choice):
    client = setup(monkeypatch, defenses=[SpellId.SHIELD])
    room = campaign()
    third = "player-3"
    room.party.members.append(replace(deepcopy(room.party.members[1]), id=third, name="Sage"))
    server.save_room_to_disk(room)
    server.rooms.clear()
    order = [dict(participantId=key, initiative=20-i) for i, key in enumerate([CASTER, GUARD, third])]
    assert client.put(BASE + "/encounter?playerKey=dm", json=order).is_success
    assert volley(client, [CASTER, GUARD, third, GUARD], slot=2).is_success
    room = campaign()
    pending, = room.pending_resolution_prompts.values()
    assert pending.ownerSheetId == GUARD and pending.label == "Shield"
    assert hp(CASTER) == 30 and hp() == 20
    assert not advance(client).is_success
    first = f"{BASE}/resolution-prompts/{pending.id}/respond?playerKey={GUARD}&choice={choice}"
    assert client.post(first).is_success
    pending, = room.pending_resolution_prompts.values()
    assert pending.ownerSheetId == third and hp(CASTER) == 30 and hp() == 20
    second = f"{BASE}/resolution-prompts/{pending.id}/respond?playerKey={third}&choice=shield-1"
    retry(monkeypatch, lambda: client.post(second))
    assert hp(CASTER) == 27 and hp(third) == 20 and hp() == (14 if choice == "skip" else 20)
    assert slots(campaign(), GUARD, 1) == (4 if choice == "skip" else 3)
    assert slots(campaign(), third, 1) == 3 and slots(campaign(), CASTER, 2) == 2


@pytest.mark.parametrize("save", [1, 20])
def test_counterspell(monkeypatch, save):
    client = setup(monkeypatch, defenses=[SpellId.COUNTERSPELL, SpellId.SHIELD])
    rolls = []

    def dice(a, b):
        rolls.append(b)
        return save if b == 20 else 2

    monkeypatch.setattr("random.randint", dice)
    assert volley(client).json()["awaitingReaction"]
    prompt, = campaign().pending_resolution_prompts.values()
    assert prompt.interruptSlots and not rolls and hp() == 20 and not campaign().selection
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={GUARD}&use=true&choice={prompt.interruptSlots[0].id}"
    retry(monkeypatch, lambda: client.post(url))
    assert slots(campaign(), GUARD, 3) == 1 and left(campaign(), GUARD, ResourceId.REACTION) == 0
    assert slots(campaign(), CASTER, 1) == (4 if save == 1 else 3)
    assert left(campaign(), CASTER, ResourceId.ACTION) == 0 and hp() == (20 if save == 1 else 11)
    assert (4 in rolls) == (save == 20)


def test_part_continuation(monkeypatch):
    client = caster(encounter=False)
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    url = PATH + "/spells/pact-magicMissile/rolls/damage?playerKey=player-1&spellSlotLevel=3&instanceIndex="
    assert client.post(url + "4").is_success
    server.rooms.clear()
    assert volley(client, [CASTER] * 5, castKey="pact-magicMissile", slot=3).status_code == 409
    assert pool(PACT) == 1 and hp(CASTER) == 30
    for part in range(4):
        assert client.post(url + str(part)).is_success
    assert pool(PACT) == 1 and not live()[1].spellParts


@pytest.mark.parametrize("face", [1, 3])
def test_quickened_pact(monkeypatch, face):
    client = caster(recall=True)
    monkeypatch.setattr("random.randint", lambda a, b: face)
    ordinary = pool(ORDINARY)
    result = volley(client, [GUARD] * 5, castKey="pact-quickened-magicMissile", slot=3)
    assert result.is_success, result.text
    server.rooms.clear()
    assert left(campaign(), CASTER, ResourceId.ACTION) == 1
    assert left(campaign(), CASTER, ResourceId.BONUS_ACTION) == 0
    assert pool(ORDINARY) == ordinary
    assert pool(POINTS) == 12 and pool(PACT) == 1 + int(face == 3)
    assert hp() == 20 - 5 * (face + 1) and not live()[1].spellParts
    assert volley(client).status_code == 409


def test_free_grant(monkeypatch):
    spells = (SpellId.MAGIC_MISSILE,)
    client = setup_caster(background_spell_entries(BackgroundType.SAGE, spells),
                          background_spell_resources(BackgroundType.SAGE, spells))
    start_turns(client)
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    assert volley(client, slot=None).is_success
    server.rooms.clear()
    assert hp() == 11 and pool(ResourceId.MAGIC_INITIATE_FREE_CAST) == 0
    assert slots(campaign(), CASTER, 1) == 4


@pytest.mark.parametrize("defense,remaining", [("resistance", 17), ("vulnerability", 2), ("immunity", 20)])
def test_force_defense(monkeypatch, defense, remaining):
    client = setup(monkeypatch)
    assert client.post(f"{WARD}/defenses/{defense}/force?playerKey=dm&active=true").is_success
    assert volley(client).is_success and hp() == remaining


def test_zero_hp(monkeypatch):
    client = setup(monkeypatch)
    assert client.post(WARD + "/hp?playerKey=dm", json={"current": 2}).is_success
    assert volley(client).is_success
    server.rooms.clear()
    assert hp() == 0 and campaign().death_saves[GUARD].failures == 2


def test_concentration(monkeypatch):
    from test_heroism import HERO, BARD, cast

    client = setup_caster([grant(SpellId.MAGIC_MISSILE, SpellSource.WIZARD)])
    start_turns(client, PartyMemberSheet(classes=[BARD], spells=[HERO], askBeforeSave=True))
    assert advance(client).is_success and cast(client, GUARD, caster=GUARD).is_success
    assert advance(client).is_success
    monkeypatch.setattr("random.randint", lambda a, b: 20 if b == 20 else 2)
    assert volley(client).is_success
    room = campaign()
    for remaining in (2, 1, 0):
        assert len(room.selection.projectiles) == remaining and room.pending_save
        url = f"{BASE}/save-choices/{room.pending_save.id}?playerKey={GUARD}&fail=false"
        if remaining:
            assert client.post(url).is_success
        else:
            retry(monkeypatch, lambda: client.post(url))
    assert GUARD in campaign().active_concentrations and hp() == 11
    assert slots(campaign(), CASTER, 1) == 3


def test_reload_during_shield(monkeypatch):
    client = setup(monkeypatch, defenses=[SpellId.SHIELD])
    before = server.save_path(campaign().id).read_bytes()
    assert volley(client, [CASTER, GUARD, GUARD]).is_success
    prompt, = campaign().pending_resolution_prompts.values()
    assert slots(campaign(), CASTER, 1) == 3 and hp(CASTER) == 30
    assert server.save_path(campaign().id).read_bytes() == before
    server.rooms.clear()
    assert not campaign().selection and not campaign().pending_resolution_prompts
    assert slots(campaign(), CASTER, 1) == 4 and left(campaign(), CASTER, ResourceId.ACTION) == 1
    assert client.post(f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={GUARD}&choice=skip").status_code == 404
    assert volley(client, [CASTER] * 3).is_success and hp(CASTER) == 21


def test_ordinary_cards(monkeypatch):
    client = caster(encounter=False)
    monkeypatch.setattr("random.randint", lambda a, b: 2)
    url = PATH + "/spells/magicMissile/rolls/damage?playerKey=player-1&spellSlotLevel=1&instanceIndex="
    for part in range(3):
        assert client.post(url + str(part)).is_success
    cards = deepcopy(campaign().pending_rolls)
    assert len(cards) == 3 and not live()[1].spellParts
    assert volley(client, [CASTER] * 3).is_success
    assert hp(CASTER) == 21 and campaign().pending_rolls == cards
    assert slots(campaign(), CASTER, 1) == 2
