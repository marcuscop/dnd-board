"""SRD 5.2.1 p. 88. Improve Fate resets on a roll or a completed rest."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType
from dnd_board.rules.feats import general_feat_feature
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, FIRST, advance, start, turn
from test_initiative_features import A, B, D, DM, ROLL, request as swap_order
from test_unarmed_actions import BASE, client, party, room, sheet

FATE = "boonOfFate"
TABLE = dict(tableTotals={A: 21, B: -1, D: 3}, rolled=[A, B])


@pytest.fixture(autouse=True)
def spent(party):
    for member in room().party.members:
        member.sheet.classes = [CharacterClassLevel(ClassType.FIGHTER, 19)]
        member.sheet.feats = [general_feat_feature(FATE)]
        room().resource_uses.setdefault(member.id, {})[FATE] = 0
    room().party.members[0].sheet.feats.append(general_feat_feature("alert"))
    server.save_room_to_disk(room())
    server.rooms.clear()


def balances():
    return [next(r.currentUses for r in sheet(i).resources if r.id == FATE) for i in (1, 2, 3)]


def spend():
    assert client.post(FIRST + "/resources/" + FATE + "?playerKey=dm&currentUses=0").is_success


def test_roll_boundary(monkeypatch):
    assert client.post(ROLL + "&fixed=true", json=[A, B]).is_success
    start()
    assert advance().is_success
    server.rooms.clear()
    assert balances() == [0, 0, 0]
    checkpoint(monkeypatch, room(), lambda: client.post(ROLL, json=[D]))
    assert balances() == [0, 0, 1]
    assert client.delete(DM).is_success
    rows = client.post(ROLL, json=[A, D]).json()["initiatives"]
    assert rows[0]["recovered"] == ["Boon of Fate (1/1)"] and "recovered" not in rows[1]
    assert balances() == [1, 0, 1]
    spend()
    start()
    server.rooms.clear()
    assert balances() == [0, 0, 1]
    assert client.post(ROLL, json=[A]).is_success
    assert balances() == [1, 0, 1]


def test_table_rolls(monkeypatch):
    assert client.post(FIRST + "/circumstance?playerKey=dm&test=initiative&mode=advantage").is_success
    assert client.post(FIRST + "/inspiration-award?playerKey=dm").is_success
    monkeypatch.setattr("random.randint", lambda *_: pytest.fail("unexpected dice"))
    result = client.post(ROLL, json=TABLE).json()["initiatives"]
    assert [r["total"] for r in result] == [21, -1, 3]
    assert [r["tableRoll"] for r in result] == [True, True, False]
    assert result[0]["swap"]["allies"] == [B]
    assert sheet(1).circumstance and not room().pending_inspiration
    assert balances() == [1, 1, 0]
    spend()
    assert client.post(DM, json=swap_order(result, (A, D))).status_code == 409
    assert client.post(DM, json=swap_order(result, (A, B))).is_success
    server.rooms.clear()
    assert balances() == [0, 1, 0] and room().encounter.currentParticipantId == B
    assert not sheet(1).circumstance  # Session-only rulings expire on restart (007).


def test_invalid_rolls():
    assert client.post(ROLL, json=[A, "missing"]).status_code == 404
    for body in ([A, A], TABLE | {"rolled": []}, TABLE | {"rolled": [A, A]},
                 TABLE | {"rolled": [A, "missing"]}, TABLE | {"tableTotals": {A: 2}},
                 TABLE | {"tableTotals": {A: 1, B: False}}, TABLE | {"participants": [A], "groups": {}}):
        assert client.post(ROLL, json=body).status_code in (400, 422)
    for query in ("&fixed=true", "&surprised=" + A, "&skipProficiency=" + A):
        assert client.post(ROLL + query, json=TABLE).status_code == 400
    assert client.post(ENCOUNTER + "/initiative?playerKey=" + A, json=TABLE).status_code == 403
    start()
    assert client.post(ROLL, json=TABLE).status_code == 400
    assert balances() == [0, 0, 0]
    assert client.post(ROLL, json=TABLE | {"turnId": turn(), "rolled": [D]}).is_success
    assert balances() == [0, 0, 1]


def test_table_checkpoint(monkeypatch):
    checkpoint(monkeypatch, room(), lambda: client.post(ROLL, json=TABLE))
    assert balances() == [1, 1, 0]
    assert len([e for e in room().events if e.kind == "initiative"]) == 2


def test_final_decision(monkeypatch):
    assert client.post(BASE + "/sheet/player-2/inspiration-award?playerKey=dm").is_success
    choice = client.post(ROLL, json=[A, B]).json()["inspiration"]
    assert balances() == [0, 0, 0]
    assert client.post(ROLL, json=TABLE).status_code == 409
    url = BASE + "/inspiration/" + choice["id"] + "?playerKey=" + B + "&dieIndex=0"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert balances() == [1, 1, 0]


def test_corrections_blocked_before_keep():
    assert client.post(FIRST + "/resources/" + FATE + "?playerKey=dm&currentUses=1").is_success
    assert client.post(BASE + "/sheet/player-2/inspiration-award?playerKey=dm").is_success
    choice = client.post(ROLL, json=[A, B]).json()["inspiration"]
    assert client.post(FIRST + "/resources/" + FATE + "?playerKey=dm&currentUses=0").status_code == 409
    assert balances() == [1, 0, 0]
    assert client.post(BASE + "/inspiration/" + choice["id"] + "?playerKey=dm").is_success
    server.rooms.clear()
    assert balances() == [1, 1, 0]


@pytest.mark.parametrize("kind", ["short", "long"])
def test_rest(kind):
    assert client.post(BASE + "/sheet/rest?playerKey=dm&rest=" + kind).is_success
    server.rooms.clear()
    assert balances() == [1, 1, 1]
