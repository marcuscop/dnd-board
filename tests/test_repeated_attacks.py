"""SRD 5.2.1 pp. 165, 171. One payment, new targets under Concentration."""
import json
import pytest

from dnd_board import server
from dnd_board.character_sheet import SpellId, enum_key
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_first_aid import A, B, hp
from test_spell_knockout import prepare_spell
from test_unarmed_actions import BASE, client, party, room, sheet

TOUCH, WEAPON = SpellId.VAMPIRIC_TOUCH, SpellId.SPIRITUAL_WEAPON
THIRD = "player-3"


def state():
    active = room().active_concentrations.get(A)
    return active.repeatedAttack if active else None


def slots(level=3):
    return next(r.currentUses for r in sheet(1).resources if r.spellSlotLevel == level)


def cast(spell, target=B, level=3, prefix=""):
    params = dict(playerKey=A, spellSlotLevel=level)
    if room().encounter:
        params.update(turnId=turn())
    if target:
        params.update(targets=json.dumps([target]))
    return client.post(FIRST + "/spells/" + prefix + enum_key(spell) + "/rolls/damage", params=params)


def use(action="strike", target=B, **options):
    params = dict(playerKey=A, confirmed=True)
    if action == "place":
        params.update(castKey="spiritualWeapon", spellSlotLevel=3)
    elif active := state():
        params.update(startedAt=active.startedAt, revision=active.revision)
    if room().encounter:
        params.update(turnId=turn())
    if action == "strike" and target:
        params.update(targets=json.dumps([target]))
    return client.post(FIRST + "/repeat/" + action, params={k: v for k, v in (params | options).items() if v is not None})


@pytest.mark.parametrize("spell", [TOUCH, WEAPON])
def test_cast_miss_repeat_and_expiry(monkeypatch, spell, party):
    prepare_spell(spell)
    assert hp(10, A).is_success
    start()
    before = slots()
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    checkpoint(monkeypatch, room(), lambda: cast(spell))
    assert room().hit_points.get(B, 30) == 30 and state().remaining == 10 and slots() == before - 1
    stamp = state().startedAt
    assert use().status_code == 409
    assert advance().is_success and use().status_code == 409 and advance().is_success
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 3)
    checkpoint(monkeypatch, room(), lambda: use(target=THIRD))
    assert room().hit_points.get(THIRD, 30) == (21 if spell == TOUCH else 24)
    assert room().hit_points[A] == (14 if spell == TOUCH else 10)
    assert state().startedAt == stamp and state().remaining == 9 and state().revision == 1
    assert slots() == before - 1 and use().status_code == 409
    for _ in range(8):
        assert advance().is_success and advance().is_success
    assert state().remaining == 1 and advance().is_success
    checkpoint(monkeypatch, room(), advance)
    assert not state() and use().status_code == 409


def test_optional_attack_and_move(monkeypatch, party):
    prepare_spell(WEAPON)
    start()
    before = slots()
    with monkeypatch.context() as patch:
        patch.setattr("random.randint", lambda *_: pytest.fail("unexpected roll"))
        checkpoint(monkeypatch, room(), lambda: use("place"))
        assert state() and not room().pending_rolls and slots() == before - 1
        assert use("move").status_code == 409 and use().status_code == 409
        assert advance().is_success and advance().is_success
        checkpoint(monkeypatch, room(), lambda: use("move"))
        assert state().revision == 1 and use().status_code == 409
    assert advance().is_success and advance().is_success
    monkeypatch.setattr("random.randint", lambda a, b: 20 if b == 20 else 2)
    assert use().is_success and room().hit_points.get(B, 30) == 22 and slots() == before - 1
    checkpoint(monkeypatch, room(), lambda: use("end"))
    assert not state()


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_retarget_and_decline_stale(monkeypatch, policy, party):
    prepare_spell(TOUCH)
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 2)
    assert cast(TOUCH).is_success
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    with monkeypatch.context() as patch:
        patch.setattr("random.randint", lambda *_: pytest.fail("premature attack"))
        assert use(target=None).status_code == 409
        assert use(confirmed=False).status_code == 409
        proposal = use().json()["proposal"]
    assert proposal["targets"] == [B] and state().revision == 0
    path = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(path, json={"targets": [THIRD]}))
    assert room().hit_points.get(THIRD, 30) == 24 and state().revision == 1
    assert use(revision=0).status_code == 409


def test_controls_and_termination(monkeypatch, party):
    prepare_spell(TOUCH)
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert use("place", castKey="vampiricTouch").status_code == 409
    assert cast(TOUCH).is_success
    assert use("move").status_code == 409
    assert use(playerKey=B).status_code == 403
    assert use(spellSlotLevel=3).status_code == 409
    assert use(target="nonexistent").status_code == 400
    assert use(startedAt=1).status_code == 409
    assert use(confirmed=False).status_code == 409
    assert use(target=None).status_code == 409
    assert use(turnId="old").status_code == 409
    assert use(targets=json.dumps([A, B])).status_code == 400
    assert use().is_success and state().revision == 1
    assert condition("incapacitated").is_success and not state()
    assert use().status_code == 409


@pytest.mark.parametrize("spell,place", [(TOUCH, False), (WEAPON, False), (WEAPON, True)])
@pytest.mark.parametrize("legacy", [False, True])
def test_empty_costs(monkeypatch, party, spell, place, legacy):
    from dataclasses import replace
    from dnd_board.character_sheet import AbilityType, SpellStatus
    prepare_spell(spell)
    config = room().party.members[0].sheet
    original = config.spells[0]
    status = SpellStatus(castingAbility=AbilityType.WISDOM) if legacy else original.status
    config.spells = [replace(original, status=status, resourceCosts=())]
    server.save_room_to_disk(room())
    server.rooms.clear()
    before = slots()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert (use("place") if place else cast(spell)).is_success
    assert slots() == before - 1
    assert use().is_success and slots() == before - 1


def test_combined_only_and_private_target(party, monkeypatch):
    from dataclasses import replace
    from dnd_board.character_sheet import TokenKind
    prepare_spell(TOUCH)
    before = slots()
    for path in ("healing", "attack", "effect"):
        assert client.post(FIRST + "/spells/vampiricTouch/rolls/" + path + "?playerKey=player-1&spellSlotLevel=3").status_code == 409
    assert slots() == before and not state()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert cast(TOUCH).is_success
    room().tokens["secret"] = replace(room().tokens[B], id="secret", owner="dm", kind=TokenKind.ASSET)
    server.save_room_to_disk(room())
    for player in (A, "dm"):
        assert use(target="secret", playerKey=player).status_code == 400
    assert cast(TOUCH, "secret").status_code == 400
    assert client.post(FIRST + "/spells/vampiricTouch/rolls/damage", params=dict(
        playerKey="dm", spellSlotLevel=3, targets=json.dumps(["secret"]))).status_code == 400
    assert state().revision == 0 and slots() == before - 1


@pytest.mark.parametrize("recast", [False, True])
def test_pending_opening_survives_new_attack(monkeypatch, party, recast):
    from test_spell_knockout import drop
    prepare_spell(TOUCH)
    monkeypatch.setattr("random.randint", lambda *_: 1)
    initial = cast(TOUCH, None).json()["roll"]
    assert (cast(TOUCH) if recast else use()).is_success
    stamp, revision = state().startedAt, state().revision
    assert drop(initial["id"]).is_success
    assert (state().startedAt, state().revision) == (stamp, revision)
    assert drop(initial["id"]).status_code == 404


def test_quickened_and_pact(monkeypatch, party):
    from dnd_board.character_sheet import MetamagicOption, SpellSource
    from test_pact_magic import SORCERER, WARLOCK, PACT, POINTS
    from test_spell_sources import grant
    config = room().party.members[0].sheet
    config.classes = [SORCERER, WARLOCK]
    config.spells = [grant(TOUCH, SpellSource.WARLOCK)]
    config.metamagic = [MetamagicOption.QUICKENED_SPELL]
    server.save_room_to_disk(room())
    start()
    def left(pool):
        return next(r.currentUses for r in sheet(1).resources if r.resource == pool)
    pact, points, normal = left(PACT), left(POINTS), slots()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    response = cast(TOUCH, prefix="pact-quickened-")
    assert response.is_success, response.text
    checkpoint(monkeypatch, room(), use)
    assert state().revision == 1 and use().status_code == 409
    assert left(PACT) == pact - 1 and left(POINTS) == points - 2 and slots() == normal


@pytest.mark.parametrize("spell", [TOUCH, WEAPON])
def test_knockout(monkeypatch, party, spell):
    from test_knockout import choose
    prepare_spell(spell)
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert cast(spell).is_success and hp(1).is_success and hp(10, A).is_success
    monkeypatch.setattr("random.randint", lambda a, b: 15 if b == 20 else 3)
    assert use().is_success and room().pending_save.public()["knockout"]
    checkpoint(monkeypatch, room(), choose)
    assert B in room().knockouts and state().revision == 1
    assert room().hit_points[A] == (14 if spell == TOUCH else 10)


@pytest.mark.parametrize("face", [1, 20])
def test_interruption(monkeypatch, party, face):
    from dnd_board.character_sheet import CharacterClassLevel, ClassType
    from dnd_board.rules.spells import wizard_spell_entry
    prepare_spell(WEAPON)
    other = room().party.members[1].sheet
    other.classes = [CharacterClassLevel(ClassType.WIZARD, 5)]
    other.spells = [wizard_spell_entry(SpellId.COUNTERSPELL)]
    server.save_room_to_disk(room())
    start()
    before = slots()
    monkeypatch.setattr("random.randint", lambda a, b: min(face, b))
    assert use("place").json()["awaitingReaction"] and not state()
    prompt, = room().pending_resolution_prompts.values()
    path = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={B}&use=true&choice={prompt.interruptSlots[0].id}"
    checkpoint(monkeypatch, room(), lambda: client.post(path))
    assert slots() == before - int(face == 20)
    assert bool(state()) == (face == 20)
    if state():
        assert advance().is_success and advance().is_success
        monkeypatch.setattr("random.randint", lambda *_: 1)
        assert use().is_success and not room().pending_resolution_prompts


@pytest.mark.parametrize("path", ["rest", "replacement", "failure", "success", "lost", "preparation"])
def test_concentration(monkeypatch, party, path):
    from test_knockout import rest
    from test_spell_knockout import drop
    prepare_spell(TOUCH)
    monkeypatch.setattr("random.randint", lambda *_: 1)
    before = slots()
    attack = cast(TOUCH, None).json()["roll"]
    stamp = state().startedAt
    if path == "preparation":
        room().party.members[0].sheet.spells = []
        server.save_room_to_disk(room())
        assert use().status_code == 404
        checkpoint(monkeypatch, room(), lambda: use("end"))
    elif path in ("success", "failure"):
        monkeypatch.setattr("random.randint", lambda a, b: 1 if path == "failure" and b == 20 else b)
        damage = client.post(FIRST + "/rolls/damage?playerKey=player-1&attackId=" + sheet(1).attacks[0].id).json()["roll"]
        checkpoint(monkeypatch, room(), lambda: client.post(
            BASE + "/rolls/" + damage["id"] + "/resolve?targetSheetId=player-1&playerKey=dm"))
    elif path == "rest":
        checkpoint(monkeypatch, room(), rest)
    else:
        if path == "lost":
            assert use("end").is_success
        else:
            assert cast(TOUCH).is_success and state().startedAt != stamp
            assert slots() == before - 2
            assert use(startedAt=stamp).status_code == 409
            return
        assert drop(attack["id"]).is_success
    assert bool(state()) == (path == "success")


def test_private_and_stale_review(monkeypatch, party):
    from dataclasses import replace
    from dnd_board.character_sheet import TokenKind
    prepare_spell(WEAPON)
    monkeypatch.setattr("random.randint", lambda *_: 1)
    room().tokens["secret"] = replace(room().tokens[B], id="secret", owner="dm", kind=TokenKind.ASSET)
    server.save_room_to_disk(room())
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = use("place").json()["proposal"]
    assert not state()
    approve = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(approve, json={}))
    proposal = use().json()["proposal"]
    approve = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(approve, json={"targets": ["secret"]}).status_code == 400
    assert state().revision == 0 and use("end").is_success
    assert client.post(approve, json={}).status_code == 409


@pytest.mark.parametrize("close", [False, True])
def test_prone_weapon_repeat(monkeypatch, party, close):
    prepare_spell(WEAPON)
    assert use("place").is_success and condition("prone", actor=2).is_success
    proposal = use().json()["proposal"]
    approve = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(approve, json={}).status_code == 409 and state().revision == 0
    faces = iter([1, 15] if close else [15, 1])
    monkeypatch.setattr("random.randint", lambda a, b: next(faces) if b == 20 else 1)
    assert client.post(approve, json={"withinFiveFeet": close}).is_success
    assert (room().hit_points.get(B, 30) < 30) == close
