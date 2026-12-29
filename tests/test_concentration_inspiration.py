"""SRD 5.2.1 pp. 8, 179, 183. One owner choice before damage and loss."""
import pytest

from dnd_board import server
from dnd_board.application.room_state import ActiveConditionSource, ActiveConcentration
from dnd_board.character_sheet import ConditionType as C, DamageType, SpellId
from test_burning import begin, fire, sheet
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance
from test_falling import fall
from test_inspiration_saves import spell_save
from test_unarmed_actions import BASE, client, party, room

A, B = "player-1", "player-2"


def setup(monkeypatch, *dice, condition=None, ask=False, temporary=0, exhaustion=0):
    active = room()
    config = active.party.members[0].sheet
    config.askBeforeSave = ask
    sources = []
    if condition:
        config.conditions = [condition]
        active.condition_overrides[A] = [condition]
        if condition == C.BLESSED:
            sources.append(ActiveConditionSource(A, C.BLESSED, SpellId.BLESS, A))
    if temporary:
        active.temporary_hit_points[A] = temporary
    if exhaustion:
        active.exhaustion_levels[A] = exhaustion
    active.active_concentrations[A] = ActiveConcentration(A, SpellId.BLESS, "Bless", sources)
    active.resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(active)
    rolls = iter(dice)
    def draw(low, high):
        face = next(rolls)
        assert low <= face <= high
        return face
    monkeypatch.setattr("random.randint", draw)


def answer(index=None, owner=A, choice=None):
    params = dict(playerKey=owner)
    if index is not None:
        params["dieIndex"] = index
    return client.post(BASE + "/inspiration/" + (choice or room().pending_inspiration.id), params=params)


def balance():
    return room().resource_uses[A]["heroicInspiration"]


@pytest.mark.parametrize("initial,replacement,kept", [(1, 7, True), (20, 6, False), (7, None, True), (6, None, False)])
def test_decision(monkeypatch, initial, replacement, kept):
    setup(monkeypatch, 4, initial, replacement)
    assert fire().is_success and begin().is_success
    pending = room().pending_inspiration
    assert pending.roll.total == initial + 3 and pending.roll.testDifficultyClass == 10
    assert sheet(1).hp.current == 30 and balance() == 1 and A in room().active_concentrations
    assert not client.get(BASE + "/sheet?playerKey=" + B).json()["pendingInspiration"]
    assert answer(0, B).status_code == 403 and answer(1).status_code == 400
    assert advance().status_code == 409
    checkpoint(monkeypatch, room(), lambda: answer(0 if replacement else None))
    assert sheet(1).hp.current == 26 and (A in room().active_concentrations) == kept
    assert balance() == int(replacement is None)
    assert answer(choice=pending.id).status_code == 404 and advance().is_success


@pytest.mark.parametrize("mode,index,expected", [
    ("advantage", 0, 18), ("advantage", 1, 5),
    ("disadvantage", 0, 5), ("disadvantage", 1, 3),
])
def test_pair(monkeypatch, mode, index, expected):
    setup(monkeypatch, 4, 3, 18, 5)
    assert client.post(FIRST + "/circumstance?playerKey=dm&test=savingThrow&mode=" + mode).is_success
    choice = fall().json()["inspiration"]
    assert [d["value"] for d in choice["dice"]] == [3, 18]
    result = answer(index, "dm").json()["resolution"]
    save, = result["responseRolls"]
    assert save["dice"] == ([5, 18] if index == 0 else [3, 5])
    assert save["total"] == expected + 3 and save["testSucceeded"] == (expected + 3 >= 10)
    assert save["testDifficultyClass"] == 10 and not balance() and A not in room().circumstances


@pytest.mark.parametrize("condition,initial,new,expected", [
    (C.BLESSED, 4, 1, 8), (C.BLESSED, 1, 4, 11), (C.BANE, 1, 4, 3), (C.SYNAPTIC_STATIC, 1, 6, 1),
])
def test_modifier(monkeypatch, condition, initial, new, expected):
    setup(monkeypatch, 3, 6, initial, new, condition=condition, exhaustion=1)
    choice = fall().json()["inspiration"]
    assert [d["value"] for d in choice["dice"]] == [6, initial]
    save, = answer(1).json()["resolution"]["responseRolls"]
    assert save["dice"] == [6] and save["total"] == expected
    assert save["testSucceeded"] == (expected >= 10) and not balance()
    server.rooms.clear()
    if condition == C.BLESSED:
        assert (C.BLESSED in sheet(1).conditions) == (expected >= 10)
        assert (A in room().active_concentrations) == (expected >= 10)


@pytest.mark.parametrize("fail", [True, False])
def test_before_roll(monkeypatch, fail):
    setup(monkeypatch, 4, 1, 20, ask=True, temporary=6)
    assert fall().json()["saveChoice"]["dc"] == 10
    assert not room().pending_inspiration
    path = BASE + "/save-choices/" + room().pending_save.id
    assert client.post(path, params=dict(playerKey=A, fail=fail)).is_success
    if not fail:
        assert sheet(1).hp.temporary == 6 and room().pending_inspiration
        checkpoint(monkeypatch, room(), lambda: answer(0))
    assert not room().pending_inspiration and sheet(1).hp.temporary == 2 and sheet(1).hp.current == 30
    assert balance() == int(fail) and (A in room().active_concentrations) != fail


@pytest.mark.parametrize("immune", [True, False])
def test_no_roll(monkeypatch, immune):
    setup(monkeypatch, 4)
    if immune:
        room().damage_immunities[A] = [DamageType.BLUDGEONING]
    else:
        room().hit_points[A] = 2
    assert fall().is_success and not room().pending_inspiration and balance() == 1
    assert (A in room().active_concentrations) == immune


def test_restart(monkeypatch):
    setup(monkeypatch, 4, 10, 2, 4, 18)
    choice = fall().json()["inspiration"]["id"]
    server.rooms.clear()
    assert answer(choice=choice).status_code == 404
    assert sheet(1).hp.current == 30 and balance() == 1
    assert fall().is_success and answer(0).is_success
    assert sheet(1).hp.current == 28 and not balance() and A in room().active_concentrations


@pytest.mark.parametrize("spend", [True, False])
def test_multiple_hits(monkeypatch, spend):
    import test_volley as volley

    game = volley.setup(monkeypatch)
    active = volley.campaign()
    target = volley.GUARD
    active.active_concentrations[target] = ActiveConcentration(target, SpellId.BLESS, "Bless", [])
    active.resource_uses.setdefault(target, {})["heroicInspiration"] = 1
    server.save_room_to_disk(active)
    # Keep the first success. Replace the second die or keep it for a later hit.
    faces = iter([19, 18, 1 if spend else 17])
    monkeypatch.setattr("random.randint", lambda a, b: next(faces) if b == 20 else 2)
    assert volley.volley(game).is_success

    def decide(use=False):
        url = volley.BASE + "/inspiration/" + active.pending_inspiration.id
        return game.post(url, params={"playerKey": target, **({"dieIndex": 0} if use else {})})

    assert volley.hp() == 20 and decide().is_success
    assert volley.hp() == 17 and active.pending_inspiration
    if not spend:
        assert decide().is_success and volley.hp() == 14
    checkpoint(monkeypatch, active, lambda: decide(spend))
    assert volley.hp() == 11 and not volley.campaign().selection
    assert (target in volley.campaign().active_concentrations) != spend
    assert volley.campaign().resource_uses[target]["heroicInspiration"] == int(not spend)
    assert volley.slots(volley.campaign(), volley.CASTER, 1) == 3


def test_save_spent_first(spell_save):
    game, url, cast = spell_save
    active = server.get_or_create_room("inspired-save")
    active.active_concentrations[B] = ActiveConcentration(B, SpellId.BLESS, "Bless", [])
    first = cast([1, 2, 19], C.FRIGHTENED)["inspiration"]
    result = game.post(url + "/inspiration/" + first["id"] + "?playerKey=player-2&dieIndex=0")
    assert result.is_success and not active.pending_inspiration
    saves = result.json()["resolution"]["responseRolls"]
    assert sorted(r["dice"] for r in saves) == [[2], [19]]
    assert B in active.active_concentrations


@pytest.mark.parametrize("amount,dc", [(21, 10), (22, 11), (59, 29), (60, 30), (100, 30)])
def test_damage_dc(monkeypatch, amount, dc):
    faces = [6] * (amount // 6) + ([amount % 6] if amount % 6 else [])
    setup(monkeypatch, *faces, 20, temporary=100)
    assert fall(10 * len(faces)).is_success
    assert room().pending_inspiration.roll.testDifficultyClass == dc
    assert sheet(1).hp.temporary == 100 and A in room().active_concentrations
    assert answer().is_success
    assert sheet(1).hp.temporary == 100 - amount and sheet(1).hp.current == 30
    assert (A in room().active_concentrations) == (23 >= dc)


def test_mitigated_damage(monkeypatch):
    setup(monkeypatch, 6, 6, 6, 6, 7)
    room().damage_resistances[A] = [DamageType.BLUDGEONING]
    assert fall(40).is_success
    assert room().pending_inspiration.roll.testDifficultyClass == 10
    assert answer().is_success and sheet(1).hp.current == 18
    assert A in room().active_concentrations
