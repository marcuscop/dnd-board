"""Ordinary combat order, SRD 5.2.1 pp. 13–14 and decisions 014, 015, 087."""
import pytest

from dnd_board import server
from test_cast_payment import checkpoint
from test_encounter_order import BASE, DM, ORDER, client
from test_group_initiative import table


def live():
    return server.get_or_create_room("turn-order")


@pytest.mark.parametrize("operation", ["start", "edit", "budget", "advance", "end"])
def test_checkpoint(client, monkeypatch, operation):
    if operation != "start":
        assert client.post(DM, json=ORDER).is_success
    room = live()
    attempt = {
        "start": lambda: client.post(DM, json=ORDER),
        "edit": lambda: client.put(DM, json=ORDER[::-1]),
        "budget": lambda: client.post(BASE + "/participants/player-2/resources/action?playerKey=dm&current=0"),
        "advance": lambda: client.post(BASE + "/advance?playerKey=dm&turnId=" + room.encounter.turnId),
        "end": lambda: client.delete(DM),
    }[operation]
    checkpoint(monkeypatch, room, attempt)
    if operation == "budget":
        assert sum("adjusted to 0" in e.summary for e in live().events) == 1
    else:
        assert sum(e.kind == "encounter" for e in live().events) == (1 if operation == "start" else 2)


def test_mapless_order(client):
    # Order entered after the table establishes positions. No coordinates are required.
    assert client.post(BASE + "?playerKey=player-1", json=ORDER).status_code == 403
    assert client.post(DM, json=[dict(participantId="missing", initiative=7)]).status_code == 400
    assert live().encounter is None
    order = [ORDER[0], dict(ORDER[1], initiative=-1)]
    assert client.post(DM, json=order).json()["encounter"]["participants"] == order
    assert client.post(DM, json=order).status_code == 409


@pytest.mark.parametrize("first", ["monster", "player"])
def test_mixed_ties(table, monkeypatch, first):
    api, (a, b, c, d) = table
    path = "/api/rooms/group-order/encounter"
    tied = [a, b, "player-1"] if first == "monster" else ["player-1", b, a]
    order = [dict(participantId=actor, initiative=value)
             for actor, value in zip([c, *tied, d], [20, 9, 9, 9, -1])]
    assert api.post(path + "?playerKey=player-1", json=order).status_code == 403
    assert api.post(path + "?playerKey=dm", json=order).is_success
    elapsed = []
    original = server.elapse_items

    def tick(room, seconds):
        elapsed.append(seconds)
        return original(room, seconds)

    monkeypatch.setattr(server, "elapse_items", tick)
    for index, expected in enumerate(order * 2):
        server.rooms.clear()
        current = server.get_or_create_room("group-order").encounter
        assert current.currentParticipantId == expected["participantId"]
        assert current.round == index // len(order) + 1
        assert elapsed == [6] * (current.round - 1)
        assert api.post(path + "/advance?playerKey=dm&turnId=" + current.turnId).is_success
    assert elapsed == [6, 6]


def test_stale_setup(client):
    initial = client.post(DM, json=ORDER).json()["encounter"]
    stamp = "&turnId=" + initial["turnId"]
    assert client.post(BASE + "/advance?playerKey=dm" + stamp).is_success
    current = live().encounter
    assert client.put(DM + stamp, json=ORDER[::-1]).status_code == 409
    assert client.post(BASE + "/participants/player-1/resources/action?playerKey=dm&current=0" + stamp).status_code == 409
    assert live().encounter == current
    assert client.put(DM + "&turnId=" + current.turnId, json=ORDER[::-1]).is_success
    assert live().encounter.turnId == current.turnId


def test_end_mid_round(client, monkeypatch):
    current = client.post(DM, json=ORDER).json()["encounter"]
    assert client.delete(BASE + "?playerKey=player-2").status_code == 403
    monkeypatch.setattr(server, "elapse_items", lambda *_: pytest.fail("No round elapsed"))
    old = DM + "&encounterId=" + current["encounterId"]
    checkpoint(monkeypatch, live(), lambda: client.delete(old))
    assert live().encounter is None and live().events[-1].summary == "Encounter ended"
    assert client.post(DM, json=ORDER).is_success
    new = live().encounter
    assert client.delete(old).status_code == 409 and live().encounter == new


def test_initiative_rollback(client, monkeypatch):
    room = live()
    path = "/api/rooms/turn-order/sheet/player-1/circumstance?playerKey=dm&test=initiative&mode=advantage"
    assert client.post(path).is_success
    before = server.save_path(room.id).read_bytes()
    ruling = dict(room.circumstances)
    events = list(room.events)
    url = BASE + "/initiative?playerKey=dm&surprised=player-1"

    def fail(*args):
        raise OSError("disk full")

    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        assert client.post(url, json=["player-1"]).status_code == 503
    assert room.circumstances == ruling and room.events == events
    assert server.save_path(room.id).read_bytes() == before
    assert client.post(url, json=["player-1"]).is_success
    assert not room.circumstances
    server.rooms.clear()
    assert live().events[-1].kind == "initiative" and "canceled by Advantage" in live().events[-1].summary


@pytest.mark.parametrize("active", [False, True])
def test_pending_check_blocks_combat_writes(client, active):
    from dnd_board.rules.feats import general_feat_feature

    room = live()
    room.party.members[0].sheet.feats = [general_feat_feature("lucky")]
    server.save_room_to_disk(room)
    if active:
        assert client.post(DM, json=ORDER).is_success
    path = "/api/rooms/turn-order/sheet/player-1/rolls/ability-check?ability=strength&playerKey=player-1"
    choice = client.post(path).json()["prompt"]
    before = room.encounter, list(room.events), server.save_path(room.id).read_bytes()
    preview = BASE + "/initiative?playerKey=dm"
    assert client.post(preview + "&fixed=true", json=["player-1"]).is_success
    assert client.post(preview + "&surprised=player-1", json=["player-1"]).status_code == 409
    if active:
        assert client.put(DM, json=ORDER[::-1]).status_code == 409
        assert client.post(BASE + "/participants/player-2/resources/action?playerKey=dm&current=0").status_code == 409
        assert client.post(BASE + "/advance?playerKey=dm&turnId=" + room.encounter.turnId).status_code == 409
        assert client.delete(DM).status_code == 409
    else:
        assert client.post(DM, json=ORDER).status_code == 409
    assert before == (room.encounter, room.events, server.save_path(room.id).read_bytes())
    assert client.post("/api/rooms/turn-order/resolution-prompts/" + choice["id"] +
                       "/respond?playerKey=player-1&use=false").is_success
    assert (client.delete(DM) if active else client.post(DM, json=ORDER)).is_success
