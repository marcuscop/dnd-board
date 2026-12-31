"""Ordinary Grapple and Shove eligibility, SRD 5.2.1 p. 190."""
from copy import deepcopy

import pytest

from dnd_board import server
from dnd_board.application import unarmed
from dnd_board.character_sheet import CreatureSize as Size, ConditionType
from test_cast_payment import checkpoint
from test_dodge import start, turn
from test_opportunity import react, remaining
from test_ready_attack import prepare, strike
from test_unarmed_actions import BASE, act, answer, client, party, room, sheet


def sizes(actor, target):
    room().party.members[0].sheet.creatureSize = actor
    room().party.members[1].sheet.creatureSize = target
    server.save_room_to_disk(room())


def test_categories():
    actor, target = sheet(1), sheet()
    maxima = [Size.SMALL, Size.MEDIUM, Size.LARGE, Size.HUGE, Size.GARGANTUAN, Size.GARGANTUAN]
    for source, maximum in zip(Size, maxima, strict=True):
        actor.creatureSize = source
        for other in Size:
            target.creatureSize = other
            if other.value <= maximum.value:
                assert unarmed.strike_size(actor, target)
            else:
                with pytest.raises(unarmed.ActionServiceError):
                    unarmed.strike_size(actor, target)


@pytest.mark.parametrize("action", ["grapple", "push", "prone"])
def test_ordinary(action, monkeypatch):
    room().party.members[0].sheet.race = "Goliath"
    sizes(Size.MEDIUM, Size.HUGE)
    start()
    stamp = "&turnId=" + turn()
    before = deepcopy((room().encounter, room().events))
    assert act(action, turn=stamp).status_code == 409
    assert not room().pending_save and (room().encounter, room().events) == before
    sizes(Size.MEDIUM, Size.LARGE)
    assert act(action, turn=stamp).is_success
    checkpoint(monkeypatch, room(), answer)
    if action == "grapple":
        sizes(Size.SMALL, Size.HUGE)
        assert sheet().grapples
        checkpoint(monkeypatch, room(), lambda: act("release"))
        assert not sheet().grapples


def test_automatic_failure(monkeypatch):
    room().condition_overrides["player-2"] = [ConditionType.STUNNED]
    sizes(Size.TINY, Size.MEDIUM)
    assert act("prone").status_code == 409
    assert ConditionType.PRONE not in sheet().conditions
    sizes(Size.TINY, Size.SMALL)
    checkpoint(monkeypatch, room(), lambda: act("prone"))
    assert ConditionType.PRONE in sheet().conditions


@pytest.mark.parametrize("action", ["grapple", "push", "prone"])
def test_readied(action):
    sizes(Size.SMALL, Size.MEDIUM)
    plan = prepare()
    sizes(Size.SMALL, Size.LARGE)
    before = deepcopy(room().encounter)
    assert strike(plan, control=action, sizeAllowed=True).status_code == 409
    assert room().encounter == before and sheet(1).readied and not room().pending_save
    sizes(Size.MEDIUM, Size.LARGE)
    assert strike(plan, control=action, sizeAllowed=True).is_success and answer().is_success


@pytest.mark.parametrize("action", ["grapple", "push", "prone"])
def test_opportunity(action):
    sizes(Size.LARGE, Size.SMALL)
    start()
    assert react(control=action, sizeAllowed=True).status_code == 409
    assert remaining() == 1 and not room().pending_save
    sizes(Size.MEDIUM, Size.SMALL)
    assert react(control=action, sizeAllowed=True).is_success and answer(key=1).is_success
    assert remaining() == 0


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(policy, monkeypatch):
    sizes(Size.SMALL, Size.LARGE)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    assert act().status_code == 409 and not room().proposals
    sizes(Size.SMALL, None)
    proposal = act().json()["proposal"]
    assert "Hero2" in proposal["label"] and "Confirm at most one size larger" in proposal["label"]
    assert not room().pending_save
    approve = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    sizes(Size.SMALL, Size.LARGE)
    assert client.post(approve, json={}).status_code == 409
    assert not room().pending_save and not room().grapples
    sizes(Size.MEDIUM, None)
    assert client.post(approve, json={}).status_code == 409
    sizes(Size.SMALL, None)
    assert client.post(approve, json={}).is_success
    checkpoint(monkeypatch, room(), answer)
    assert len(sheet().grapples) == 1


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_duplicate_names(policy):
    for i in (2, 3):
        room().party.members[i-1].name = room().tokens[f"player-{i}"].name = "Guard"
    server.save_room_to_disk(room())
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    for i in (2, 3):
        proposal = act(target=i).json()["proposal"]
        assert f"Guard (player-{i})" in proposal["label"]
        assert client.post(BASE + "/proposals/" + proposal["id"] + "/decline?playerKey=dm").is_success
    assert not room().pending_save and not room().grapples
