"""SRD 5.2.1 pp. 13, 64. Extra slots share the same actor and normal turn boundaries."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType
from dnd_board.rules.classes.rogue.base import RogueSubclassType as Rogue
from dnd_board.rules.encounter import InteractionUsage, UsageScope
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, advance, take, turn
from test_initiative_features import A, B, D, DM, ROLL, request as swap_order
from test_unarmed_actions import BASE, client, party, room, sheet


def configure(level=17, subclass=Rogue.THIEF, count=1):
    for m in room().party.members[:count]:
        m.sheet.classes = [CharacterClassLevel(ClassType.ROGUE, level, subclass=subclass)]
    server.save_room_to_disk(room())
    server.rooms.clear()


def roster(*scores):
    return [dict(participantId=key, initiative=score) for key, score in zip((A, B, D), scores)]


def begin(order, *sequence, who="dm"):
    return client.post(ENCOUNTER, params=dict(playerKey=who, openingOrder=list(sequence)), json=order)


def state():
    e = room().encounter
    return e.currentParticipantId, e.extraTurn, e.round


def step():
    assert advance().is_success
    return state()


@pytest.mark.parametrize("level,subclass", [(16, Rogue.THIEF), (17, Rogue.ASSASSIN)])
def test_progression(level, subclass):
    configure(level, subclass)
    assert begin(roster(5), A, A).status_code == 400
    assert not room().encounter


def test_optional_and_denials():
    configure()
    order = roster(18, 12)
    assert begin(order, A, B, A, who=A).status_code == 403
    for slots in ([A, A, B], [A, B, B], [B, A, A], [A, B, A, A], [A], [A, B, D]):
        assert begin(order, *slots).status_code == 400
        assert room().encounter is None
    assert begin(order).is_success
    assert step() == (B, False, 1)
    assert step() == (A, False, 2)


def test_boundaries(monkeypatch):
    configure()
    order = roster(8, 4, -4)
    checkpoint(monkeypatch, room(), lambda: begin(order, A, B, A, D))
    assert state() == (A, False, 1)
    first = turn()
    assert take().is_success
    assert sheet(1).dodging
    for resource in ("reaction", "bonusAction"):
        assert client.post(ENCOUNTER + "/participants/" + A + "/resources/" + resource,
                           params=dict(playerKey="dm", current=0, turnId=first)).is_success
    assert step() == (B, False, 1)
    assert sheet(1).dodging
    checkpoint(monkeypatch, room(), advance)
    assert state() == (A, True, 1)
    assert len(room().encounter.participantStates) == 3
    assert not sheet(1).dodging and turn() != first
    assert all(r.current == 1 for r in room().encounter.participantStates[0].resources)
    assert take(stamp=first).status_code == 409
    assert take().is_success
    server.rooms.clear()
    assert state() == (A, True, 1)
    assert room().rest_progress.trackedSeconds == 0
    assert not take().is_success
    assert step() == (D, False, 1)
    checkpoint(monkeypatch, room(), advance)
    assert state() == (A, False, 2)
    assert not room().encounter.openingTurns and not sheet(1).dodging
    assert room().rest_progress.trackedSeconds == 6
    assert [step()[0] for _ in range(3)] == [B, D, A]


def test_consecutive():
    configure()
    assert begin(roster(1), A, A).is_success
    e = room().encounter
    actor, = e.participantStates
    usage = InteractionUsage(ResourceId.SPELL_SLOT, UsageScope.ONCE_PER_ROUND, turn(), 1)
    actor = replace(actor, movementSpent=20, interactionUsages=(usage, replace(usage, scope=UsageScope.ONCE_ON_ANY_TURN)))
    room().encounter = replace(e, participantStates=(actor,))
    assert take().is_success
    assert step() == (A, True, 1)
    actor, = room().encounter.participantStates
    assert actor.interactionUsages == (usage,) and actor.movementSpent == 0
    assert take().is_success
    assert step() == (A, False, 2)
    assert not room().encounter.participantStates[0].interactionUsages


@pytest.mark.parametrize("sequence", [[A, A, B, B], [A, B, A, B]])
def test_tie(sequence):
    configure(count=2)
    response = begin(roster(13, 3), *sequence)
    assert response.json()["encounter"]["openingOrder"] == sequence
    assert [A, step()[0], step()[0], step()[0]] == sequence
    assert step() == (A, False, 2)


def test_edits(monkeypatch):
    configure()
    assert begin(roster(19, 14, 4), A, B, A, D).is_success
    assert step() == (B, False, 1)
    checkpoint(monkeypatch, room(), lambda: client.put(DM, json=[roster(19)[0], roster(19, 14, 4)[2]]))
    assert state() == (A, True, 1)
    assert take().is_success
    stamp = turn()
    assert client.put(DM, json=roster(19, 14, 4)).is_success
    assert turn() == stamp and state() == (A, True, 1) and not take().is_success
    # Even if the DM moves the current actor back before the extra slot, it cannot fire twice.
    assert step() == (D, False, 1)
    assert client.put(DM, json=roster(19, 14, 12)).is_success
    assert step() == (A, False, 2)


def test_remove_holder():
    configure()
    order = roster(18, 6)
    assert begin(order, A, A, B).is_success
    assert client.put(DM, json=order[1:]).is_success
    assert state() == (B, False, 1) and not room().encounter.openingTurns
    assert client.put(DM, json=order).is_success
    assert step() == (A, False, 2)


def test_exchange(monkeypatch):
    from dnd_board.rules.feats import general_feat_feature
    from test_circumstance import fixed

    configure()
    room().party.members[0].sheet.feats = [general_feat_feature("alert")]
    fixed(monkeypatch, 1, 20, 9)
    rows = client.post(ROLL, json=[A, B, D]).json()["initiatives"]
    order = swap_order(rows, (A, B))
    assert client.post(ENCOUNTER, params={"playerKey": "dm", "openingOrder": [A, D, B, A]}, json=order).status_code == 400
    assert client.post(ENCOUNTER, params={"playerKey": "dm", "openingOrder": [A, A, D, B]}, json=order).is_success
    assert step() == (A, True, 1)


def test_death_saves(monkeypatch):
    configure()
    first = BASE + "/sheet/player-1"
    assert client.post(first + "/hp?playerKey=dm", json={"current": 0}).is_success
    assert begin(roster(20, 5), A, A, B).is_success
    save = first + "/rolls/death-saving-throw?playerKey=player-1"
    monkeypatch.setattr("random.randint", lambda a, b: 12)
    assert client.post(save).is_success
    assert client.post(save).status_code == 409
    assert step() == (A, True, 1)
    assert client.post(save).is_success
    server.rooms.clear()
    assert sheet(1).deathSaves.successes == 2 and client.post(save).status_code == 409


def test_controlled_mount():
    from test_controlled_mounts import control, direct, left

    configure()
    assert begin(roster(20, 16, 5), A, B, A, D).is_success
    assert control().is_success and direct("dash").is_success and left(B) == 0
    assert step() == (A, True, 1)
    assert left(B) == 1 and not sheet(2).dashes
    assert step() == (D, False, 1)
    assert step() == (A, False, 2)


def test_no_second_initiative():
    from dnd_board.rules.feats import general_feat_feature

    configure(level=19)
    room().party.members[0].sheet.feats = [general_feat_feature("boonOfFate")]
    room().resource_uses[A] = {"boonOfFate": 0}
    assert begin(roster(14), A, A).is_success
    assert step() == (A, True, 1)
    assert room().resource_uses[A]["boonOfFate"] == 0
    assert client.delete(DM).is_success
    assert begin(roster(14), A, A).is_success
    assert step() == (A, True, 1)


def test_generic_grant():
    from dnd_board.application.initiative import opening_turns
    from dnd_board.rules.encounter import EncounterParticipant
    from dnd_board.rules.shared.effects import FeatureMechanics

    actor = sheet(1)
    grant = replace(actor.features[0], mechanics=FeatureMechanics(firstRoundTurnPenalty=3))
    participants = (EncounterParticipant(A, 11), EncounterParticipant(B, 7))
    turns = opening_turns(participants, {A: replace(actor, features=[grant]), B: sheet(2)}, [A, A, B])
    assert turns[0].penalty == 3 and turns[0].after == 1


@pytest.mark.parametrize("during_extra", [False, True])
def test_manual_placements_survive_removal(during_extra):
    configure(count=2)
    order = roster(19, 20, 1)
    # The table moved both extra turns after the third actor and chose their order.
    assert begin(order, A, B, D, A, B).is_success
    if not during_extra:
        assert client.put(DM, json=order[:2]).is_success
    assert step() == (B, False, 1)
    if during_extra:
        assert step() == (D, False, 1)
    assert step() == (A, True, 1)
    assert client.put(DM, json=order if during_extra else order[:2]).is_success
    assert client.put(DM, json=order[:2]).is_success
    assert state() == (A, True, 1)
    assert step() == (B, True, 1)
    assert step() == (A, False, 2)
