"""Paid Ready releases use the shared selected-target resolution loop."""
from copy import deepcopy

import pytest

from dnd_board import server
from dnd_board.character_sheet import ClassType, CharacterClassLevel, SpellId, SpellSource
from test_cast_payment import checkpoint
from test_held import BASE, PATH, CASTER, GUARD, advance, hold, left, live, plan, post, release
from test_spell_sources import grant, setup_caster, start_turns


def setup(monkeypatch, face=15, level=5):
    client = setup_caster([grant(key, SpellSource.WIZARD) for key in (SpellId.FIRE_BOLT, SpellId.MAGIC_MISSILE)])
    live()[0].party.members[0].sheet.classes = [CharacterClassLevel(ClassType.WIZARD, level)]
    start_turns(client)
    monkeypatch.setattr("random.randint", lambda a, b: face if b == 20 else 2)
    return client


def hp(key=GUARD):
    return live()[0].hit_points.get(key, 20 if key == GUARD else 30)


@pytest.mark.parametrize("face,damage", [(1, 0), (15, 4), (20, 8)])
def test_bolt(monkeypatch, face, damage):
    client = setup(monkeypatch, face)
    assert hold(client, "fireBolt", slot=None).is_success
    assert advance(client).is_success
    server.rooms.clear()
    result = release(client, targets=[GUARD])
    assert result.is_success, result.text
    server.rooms.clear()
    assert hp() == 20 - damage
    assert not live()[0].active_concentrations and left(2) == 3


def test_darts(monkeypatch):
    client = setup(monkeypatch)
    assert hold(client, "magicMissile").is_success
    assert plan().limit == 4 and left(2) == 2
    assert advance(client).is_success
    server.rooms.clear()
    assert release(client, targets=[GUARD] * 3).status_code == 409
    assert release(client, targets=[GUARD] * 5).status_code == 409
    result = release(client, targets=[GUARD, CASTER, GUARD, GUARD])
    assert result.is_success, result.text
    server.rooms.clear()
    assert hp() == 11 and hp(CASTER) == 27 and left(2) == 2


@pytest.mark.parametrize("level,dice", [(1, 1), (11, 3), (17, 4)])
def test_scaling(monkeypatch, level, dice):
    client = setup(monkeypatch, level=level)
    assert hold(client, "fireBolt", slot=1).status_code == 409
    assert hold(client, "fireBolt", slot=None).is_success
    assert release(client, targets=[GUARD, CASTER]).status_code == 409
    assert release(client, targets=[GUARD]).is_success
    assert hp() == 20 - dice * 2


@pytest.mark.parametrize("path", ["cast", "darts", "bolt", "inspiration", "expiry", "shield"])
def test_checkpoint(monkeypatch, path):
    client = setup(monkeypatch)
    room, _ = live()
    if path == "inspiration":
        room.resource_uses.setdefault(CASTER, {})["heroicInspiration"] = 1
        server.save_room_to_disk(room)
    if path == "shield":
        assert client.post(BASE + "/sheet/player-2/conditions/shielded?playerKey=dm&active=true").is_success
    cast = lambda: hold(client, "magicMissile", slot=1)
    attempt = lambda: release(client, targets=[GUARD, GUARD, CASTER])
    if path == "cast":
        attempt = cast
    elif path == "bolt":
        assert hold(client, "fireBolt", slot=None).is_success
        attempt = lambda: release(client, targets=[GUARD])
    else:
        assert cast().is_success
    if path == "expiry":
        assert advance(client).is_success
        attempt = lambda: advance(client)
    if path == "inspiration":
        assert attempt().is_success
        assert room.pending_inspiration and hp() == 20 and len(room.selection.projectiles) == 2
        url = BASE + "/inspiration/" + room.pending_inspiration.id + "?playerKey=player-1&dieIndex=0"
        attempt = lambda: client.post(url)
    def check_attempt():
        before = deepcopy(room.selection)
        result = attempt()
        if result.status_code == 503:
            assert room.selection == before
        return result
    checkpoint(monkeypatch, room, check_attempt)
    assert not live()[0].selection
    assert left(1) == (4 if path == "bolt" else 3)
    assert hp() == {"darts": 14, "inspiration": 14, "bolt": 16}.get(path, 20)
    assert hp(CASTER) == (27 if path in ("darts", "inspiration", "shield") else 30)


def test_review(monkeypatch):
    client = setup(monkeypatch)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = hold(client, "magicMissile").json()["proposal"]
    assert not live()[0].active_concentrations and left(2) == 3
    approve = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(approve, json={}).is_success and left(2) == 2
    assert release(client, targets=[GUARD] * 4).is_success
    assert not live()[0].proposals and hp() == 8


def test_sight(monkeypatch):
    client = setup(monkeypatch)
    assert hold(client, "fireBolt", slot=None).is_success and advance(client).is_success
    assert client.post(BASE + "/sheet/player-2/dodge", params=dict(playerKey=GUARD, turnId=live()[0].encounter.turnId)).is_success
    assert release(client, targets=[GUARD], defenderSeesAttacker=True).status_code == 409
    data = dict(id=plan().id, targets=[GUARD], confirmed=True)
    assert post(client, "release", data, playerKey="dm").status_code == 409
    dice = iter([15, 1])
    monkeypatch.setattr("random.randint", lambda a, b: next(dice) if b == 20 else 2)
    assert post(client, "release", dict(data, defenderSeesAttacker=True), playerKey="dm").is_success
    assert hp() == 20 and next(dice, None) is None


def test_resistance(monkeypatch):
    client = setup(monkeypatch)
    assert client.post(BASE + "/sheet/player-2/defenses/resistance/force?playerKey=dm&active=true").is_success
    assert hold(client, "magicMissile", slot=1).is_success
    assert release(client, targets=["missing"] * 3).status_code == 404
    assert release(client, targets=[GUARD] * 2, invalid=1).is_success
    assert hp() == 18 and left(1) == 3


@pytest.mark.parametrize("key,slot", [("fireBolt", None), ("magicMissile", 2)])
def test_interrupt(monkeypatch, key, slot):
    from dnd_board.character_sheet import PartyMemberSheet
    wizard = CharacterClassLevel(ClassType.WIZARD, 5)
    client = setup_caster([grant(spell, SpellSource.WIZARD) for spell in (SpellId.FIRE_BOLT, SpellId.MAGIC_MISSILE)])
    live()[0].party.members[0].sheet.classes = [wizard]
    start_turns(client, PartyMemberSheet(classes=[wizard], spells=[grant(SpellId.COUNTERSPELL, SpellSource.WIZARD)]))
    room, _ = live()
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    assert hold(client, key, slot=slot).json()["awaitingReaction"]
    prompt, = room.pending_resolution_prompts.values()
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey=player-2&use=true&choice={prompt.interruptSlots[0].id}"
    checkpoint(monkeypatch, room, lambda: client.post(url))
    assert left(2) == 3 and not live()[0].active_concentrations
    assert hold(client, key, slot=slot).status_code == 409


def test_zero_hp(monkeypatch):
    client = setup(monkeypatch)
    assert client.post(BASE + "/sheet/player-2/hp?playerKey=dm", json={"current": 2}).is_success
    assert hold(client, "magicMissile", slot=1).is_success
    assert release(client, targets=[GUARD] * 3).is_success
    server.rooms.clear()
    assert hp() == 0 and live()[0].death_saves[GUARD].failures == 2


def test_concentration(monkeypatch):
    from dnd_board.character_sheet import PartyMemberSheet
    from test_heroism import HERO, BARD, cast
    client = setup_caster([grant(SpellId.MAGIC_MISSILE, SpellSource.WIZARD)])
    start_turns(client, PartyMemberSheet(classes=[BARD], spells=[HERO], askBeforeSave=True))
    assert hold(client, "magicMissile", slot=1).is_success and advance(client).is_success
    assert cast(client, GUARD, caster=GUARD).is_success
    monkeypatch.setattr("random.randint", lambda a, b: 18 if b == 20 else 2)
    assert release(client, targets=[GUARD] * 3).is_success
    room, _ = live()
    for n in [2, 1, 0]:
        assert len(room.selection.projectiles) == n and room.pending_save
        path = f"{BASE}/save-choices/{room.pending_save.id}?playerKey={GUARD}&fail=false"
        if n:
            assert client.post(path).is_success
        else:
            before = deepcopy(room.selection)

            def finish():
                response = client.post(path)
                if response.status_code == 503:
                    assert room.selection == before
                return response

            checkpoint(monkeypatch, room, finish)
    assert GUARD in live()[0].active_concentrations and hp() == 11
    assert not live()[0].selection
