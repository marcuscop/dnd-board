"""SRD 5.2.1 pp. 10, 104–106, 120, 130. One Reaction with independently selected recipients."""
from copy import deepcopy
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, SpellId
from dnd_board.rules.shared.resources import ResourceId as R
from dnd_board.rules.spells import wizard_spell_entry
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_falling import fall
from test_ready_attack import left, retry
from test_unarmed_actions import BASE, client, party, room, sheet

A, B, C = ("player-1", "player-2", "player-3")


def setup(*, counter=False, count=3, encounter=True):
    members = room().party.members
    for i in range(4, count + 1):
        other = deepcopy(members[-1])
        other.id, other.name = f"player-{i}", f"Hero{i}"
        members.append(other)
    for member in members[:2 if counter else 1]:
        member.sheet.classes = [CharacterClassLevel(ClassType.WIZARD, 5)]
        member.sheet.spells = [wizard_spell_entry(SpellId.COUNTERSPELL)] if counter else []
    members[0].sheet.spells.append(wizard_spell_entry(SpellId.FEATHER_FALL))
    server.save_room_to_disk(room())
    server.rooms.clear()
    if encounter:
        start()


def cast(targets=(A, C), **kwargs):
    return client.post(FIRST + "/spells/featherFall/rolls/effect", params=dict(
        playerKey=A, **({"turnId": turn()} if room().encounter else {}), triggerId=B, confirmed=True,
        targets=json.dumps(targets), spellSlotLevel=1) | kwargs)


def slots(actor=1, level=1):
    return next(r.currentUses for r in sheet(actor).resources if r.spellSlotLevel == level)


def recipients():
    return set(room().descents)


def policy(value="adjudication"):
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + value).is_success


def decide(key, decision="approve", owner="dm", **kwargs):
    return client.post(f"{BASE}/proposals/{key}/{decision}?playerKey={owner}", json=kwargs)


def test_group(monkeypatch):
    setup(count=6)
    assert advance().is_success
    chosen = (A, C, "player-4", "player-5", "player-6")
    checkpoint(monkeypatch, room(), lambda: cast(chosen, spellSlotLevel=2))
    assert recipients() == set(chosen) and slots(level=2) == 2 and slots() == 4
    assert not left(R.REACTION) and left(R.REACTION, B)
    assert not room().selection and not room().pending_rolls
    assert cast().status_code == 409
    assert fall(20, "protected").is_success and recipients() == set(chosen) - {A}
    assert advance().is_success and sheet(3).descent.rounds == 9


def test_self_trigger(monkeypatch):
    setup(encounter=False)
    assert condition("blinded").is_success
    checkpoint(monkeypatch, room(), lambda: cast((B, C), triggerId=A))
    assert recipients() == {B, C} and slots() == 3


def test_invalid():
    setup(count=6)
    for ids in ([], [A, A], ["unknown"], [f"player-{i}" for i in range(1, 7)]):
        assert cast(ids, spellSlotLevel=3).status_code == 400
    for options in (dict(confirmed=False), dict(triggerId="missing"), dict(triggerId="")):
        assert cast(**options).status_code == 400
    assert cast(turnId="old").status_code == 409
    assert cast(playerKey=B).status_code == 403
    assert condition("stunned").is_success
    denied = cast()
    assert denied.status_code == 400 and "Reactions" in denied.json()["detail"]
    assert not recipients() and left(R.REACTION) and slots() == 4 and slots(level=3) == 2


@pytest.mark.parametrize("review", ["approval", "adjudication"])
def test_review(monkeypatch, review):
    setup(count=6)
    policy(review)
    proposal = cast().json()["proposal"]
    key = proposal["id"]
    assert proposal["maximum"] == 5 and "Hero2" in proposal["label"] and "60" in proposal["label"]
    assert not recipients() and left(R.REACTION) and slots() == 4
    assert decide(key, targets=[f"player-{i}" for i in range(1, 7)]).status_code == 400
    assert decide(key, targets=[C, C]).status_code == 400
    assert decide(key, targets=[]).status_code == 400
    retry(monkeypatch, lambda: decide(key, targets=[B, C]))
    assert recipients() == {B, C} and not left(R.REACTION) and slots() == 3


@pytest.mark.parametrize("decision", ["withdraw", "decline", "advance", "restart"])
def test_cancel(decision):
    setup()
    policy()
    key = cast().json()["proposal"]["id"]
    if decision == "advance":
        assert advance().is_success
    elif decision == "restart":
        server.rooms.clear()
    else:
        assert decide(key, decision, A if decision == "withdraw" else "dm").is_success
    assert not room().proposals and not recipients() and left(R.REACTION) and slots() == 4


@pytest.mark.parametrize("face", [0, 1, 20])
def test_counter(monkeypatch, face):
    setup(counter=True)
    monkeypatch.setattr("random.randint", lambda *_: face or 1)
    assert cast().json()["awaitingReaction"]
    assert not recipients() and slots() == 4
    prompt, = room().pending_resolution_prompts.values()
    choice = prompt.interruptSlots[0].id
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={B}&use={bool(face)}&choice={choice}"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert not room().selection and not room().pending_cast and not room().pending_rolls
    assert recipients() == (set() if face == 1 else {A, C})
    assert slots() == (4 if face == 1 else 3) and not left(R.REACTION)
    assert slots(2, 3) == (1 if face else 2) and left(R.REACTION, B) == int(not face)


def test_hidden_trigger():
    setup()
    npc = client.post(BASE + "/npcs?playerKey=dm", json={"name": "Hidden"}).json()["id"]
    assert cast(triggerId=npc).status_code == cast([npc]).status_code == 400
    assert not recipients() and slots() == 4 and left(R.REACTION)


def test_review_before_interrupt():
    setup(counter=True)
    policy()
    key = cast().json()["proposal"]["id"]
    assert not room().pending_resolution_prompts and not room().selection
    assert decide(key, targets=[C, B]).json()["awaitingReaction"]
    assert room().selection.remaining == [C, B]
    assert not recipients() and slots() == 4
    server.rooms.clear()
    assert not room().selection and not recipients() and not room().proposals
    assert slots() == 4 and left(R.REACTION)


def test_manual():
    setup()
    policy()
    response = client.post(FIRST + "/spells/featherFall/rolls/effect", params=dict(
        playerKey=A, turnId=turn(), spellSlotLevel=1))
    proposal = response.json()["proposal"]
    assert proposal["mode"] == "single"
    assert decide(proposal["id"], targets=[B, C]).status_code == 400
    assert decide(proposal["id"], targets=[C]).is_success
    assert recipients() == {C} and slots() == 3


def test_drag(monkeypatch):
    setup()
    response = client.post(FIRST + "/spells/featherFall/rolls/effect", params=dict(
        playerKey=A, turnId=turn(), spellSlotLevel=1))
    key = response.json()["roll"]["id"]
    url = f"{BASE}/rolls/{key}/resolve?playerKey=dm&targetSheetId={B}"
    assert client.post(url + "&preserveRoll=true").status_code == 409
    assert not recipients()
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert recipients() == {B} and not room().pending_rolls


def test_save_choice(monkeypatch):
    setup(counter=True)
    room().party.members[0].sheet.askBeforeSave = True
    server.save_room_to_disk(room())
    assert cast().json()["awaitingReaction"]
    prompt, = room().pending_resolution_prompts.values()
    choice = prompt.interruptSlots[0].id
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={B}&use=true&choice={choice}"
    assert client.post(url).is_success and room().pending_save and not recipients()
    url = f"{BASE}/save-choices/{room().pending_save.id}?playerKey={A}&fail=true"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert not recipients() and not room().selection and slots() == 4 and not left(R.REACTION)


@pytest.mark.parametrize("face", [1, 20])
def test_nested(monkeypatch, face):
    setup(counter=True, encounter=False)
    room().party.members[2].sheet = deepcopy(room().party.members[1].sheet)
    server.save_room_to_disk(room())
    order = [dict(participantId=actor, initiative=20-i) for i, actor in enumerate((A, B, C))]
    assert client.post(BASE + "/encounter?playerKey=dm", json=order).is_success
    monkeypatch.setattr("random.randint", lambda *_: face)
    policy()
    key = cast().json()["proposal"]["id"]
    assert decide(key, targets=[B, C]).json()["awaitingReaction"]

    def counter(actor):
        prompt, = room().pending_resolution_prompts.values()
        assert prompt.ownerSheetId == actor
        choice = prompt.interruptSlots[0].id
        return client.post(f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={actor}&use=true&choice={choice}")

    assert counter(B).json()["awaitingReaction"]
    assert room().selection.remaining == [B, C] and not recipients()
    retry(monkeypatch, lambda: counter(C))
    assert recipients() == {B, C} and not room().selection
    assert slots() == 3 and slots(3, 3) == 1 and slots(2, 3) == (2 if face == 1 else 1)
    assert all(not left(R.REACTION, actor) for actor in (A, B, C))


def test_target_rule():
    from dataclasses import replace
    from fastapi import HTTPException
    from dnd_board.application.declarations import reaction_group
    from dnd_board.character_sheet import ReactionGroup

    setup()
    actor = sheet(1)
    rule = ReactionGroup(2, "Who moved?", "moving creatures", "Confirm the movement.")
    spell = wizard_spell_entry(SpellId.FEATHER_FALL)
    spell = replace(spell, targeting=replace(spell.targeting, reactionGroup=rule))
    args = dict(triggerId=A, confirmed=True, turnId=turn())
    visible = {s.id: s for s in server.all_room_sheets(room())}
    label, maximum = reaction_group(spell, args, actor, visible, [B, C], turn())
    assert maximum == 2 and "Who moved?" in label
    with pytest.raises(HTTPException) as error:
        reaction_group(spell, args, actor, visible, [A, B, C], turn())
    assert error.value.status_code == 400
