"""SRD 5.2.1 pp. 49, 87, 184. Only completed Initiative rolls allow exchanges."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.application.encounter_service import initiative_scores, roll_initiatives
from dnd_board.character_sheet import ConditionType as C
from dnd_board.rules.classes.fighter.base import FighterSubclassType
from dnd_board.rules.feats import general_feat_feature
from test_cast_payment import checkpoint
from test_circumstance import fixed
from test_dodge import ENCOUNTER, advance, condition
from test_fighter_character_sheet import fighter_sheet
from test_unarmed_actions import BASE, client, party, room, sheet

DM = ENCOUNTER + "?playerKey=dm"
ROLL = ENCOUNTER + "/initiative?playerKey=dm"
A, B, D = ("player-1", "player-2", "player-3")


@pytest.mark.parametrize("level,conditions,surprised,faces,expected,adjust", [
    (2, [], False, [5], 5, 0), (3, [], False, [5, 13], 13, 5),
    (3, [C.INVISIBLE], False, [15, 4], 15, 5), (3, [], True, [9], 9, 0),
    (3, [C.POISONED, C.STUNNED], True, [4], 4, 0),
])
def test_champion(monkeypatch, level, conditions, surprised, faces, expected, adjust):
    actor = fighter_sheet(level, subclass=FighterSubclassType.CHAMPION)
    actor.conditions = conditions
    fixed(monkeypatch, *faces)
    options = {"surprised": {actor.id} if surprised else set()}
    assert initiative_scores([actor.id], [actor], **options)[0]["total"] == 10 + actor.initiativeBonus + adjust
    rolls = {}
    result = roll_initiatives([actor.id], [actor], rolls=rolls, **options)
    assert rolls[actor.id].dice == faces
    assert result[0]["total"] == expected + actor.initiativeBonus


def configure(*holders):
    for key in holders:
        feat = general_feat_feature("alert")
        # Frozen party snapshots have the original modifier but no swap grant.
        old = replace(feat, mechanics=replace(feat.mechanics, initiativeSwap=False))
        room().party.members[int(key[-1]) - 1].sheet.feats = [old, old]
    server.save_room_to_disk(room())
    server.rooms.clear()


def roll():
    return client.post(ROLL, json=[A, B, D]).json()["initiatives"]


def request(rows, *pairs):
    totals = {r["participantId"]: r["total"] for r in rows}
    for a, b in pairs:
        totals[a], totals[b] = totals[b], totals[a]
    return dict(draft=rows[0]["swap"]["draft"],
                swaps=[dict(holder=a, ally=b, willing=True) for a, b in pairs],
                participants=[dict(participantId=k, initiative=v)
                              for k, v in sorted(totals.items(), key=lambda p: -p[1])])


def test_proficiency_and_scores(monkeypatch):
    configure(A)
    assert sheet(1).initiativeBonus == 3
    fixed(monkeypatch, 8, 17, 10)
    rows = roll()
    assert rows[0]["total"] == 11 and rows[0]["swap"]["allies"] == [B, D]
    assert all("swap" not in r for r in rows[1:])
    scores = client.post(ROLL + "&fixed=true", json=[A, B, D]).json()["initiatives"]
    assert scores[0] == {"participantId": A, "total": 10}
    assert client.post(DM, json=request(rows, (A, B))).status_code == 409


def test_exchange(monkeypatch):
    configure(A, B)
    fixed(monkeypatch, 1, 12, 8, 4, 6)
    rows = roll()
    data = request(rows, (A, B), (B, D))
    assert client.post(ENCOUNTER + "?playerKey=player-1", json=data).status_code == 403
    checkpoint(monkeypatch, room(), lambda: client.post(DM, json=data))
    assert room().initiative_draft is None
    assert [(p.participantId, p.initiative) for p in room().encounter.participants] == [(A, 15), (B, 8), (D, 4)]
    assert sum("willing ally" in e.summary for e in room().events) == 2
    assert advance().is_success and room().encounter.currentParticipantId == B
    assert not any("swap" in r for r in client.post(ROLL, json=[A, B]).json()["initiatives"])
    assert client.delete(DM).is_success
    assert client.post(DM, json=data).status_code == 409


def test_denials():
    configure(A)
    rows = roll()
    data = request(rows, (A, B))
    for invalid in (request(rows, (A, A)), request(rows, (B, D)), request(rows, (A, B), (A, D)),
                    dict(data, swaps=[]), dict(data, participants=data["participants"][:-1]),
                    dict(data, swaps=[dict(holder=A, ally=B, willing=False)])):
        assert client.post(DM, json=invalid).status_code == 409
    data["participants"][0]["initiative"] += 1
    assert client.post(DM, json=data).status_code == 409
    fresh = roll()
    assert client.post(DM, json=request(rows, (A, B))).status_code == 409
    assert room().encounter is None and not any("willing ally" in e.summary for e in room().events)
    server.rooms.clear()
    assert client.post(DM, json=request(fresh, (A, B))).status_code == 409


@pytest.mark.parametrize("status", ["incapacitated", "paralyzed", "petrified", "stunned", "unconscious"])
@pytest.mark.parametrize("index", [1, 2])
def test_incapacity(status, index):
    configure(A)
    first = roll()
    assert condition(status, actor=index).is_success
    assert client.post(DM, json=request(first, (A, B))).status_code == 409
    again = roll()
    if index == 1:
        assert "swap" not in again[0]
    else:
        assert again[0]["swap"]["allies"] == [D]
        assert condition(status, False, actor=index).is_success
        assert client.post(DM, json=request(again, (A, B))).status_code == 409


@pytest.mark.parametrize("who", ["dm", A])
def test_final_inspiration(monkeypatch, who):
    configure(A)
    assert client.post(BASE + "/sheet/player-1/inspiration-award?playerKey=dm").is_success
    fixed(monkeypatch, 1, 10, 12, 20)
    choice = client.post(ROLL, json=[A, B, D]).json()["inspiration"]
    assert room().initiative_draft is None
    url = BASE + "/inspiration/" + choice["id"] + "?playerKey=" + who + "&dieIndex=0"
    result = client.post(url).json()
    assert room().initiative_draft.totals[A] == 23
    if who != "dm":
        assert "initiatives" not in result and room().initiative_draft.id not in str(result)
        return
    rows = result["initiatives"]
    assert rows[0]["total"] == 23
    assert client.post(DM, json=request(rows, (A, B))).is_success
    assert room().encounter.currentParticipantId == B


def test_declining_proficiency_keeps_swap(monkeypatch):
    configure(A)
    fixed(monkeypatch, 5, 14, 3, 5, 14, 3)
    assert client.post(ROLL + "&skipProficiency=" + B, json=[A, B]).status_code == 400
    assert client.post(ROLL + "&skipProficiency=" + A, json=[B]).status_code == 400
    assert client.post(ROLL + "&skipProficiency=" + A + "&fixed=true", json=[A]).status_code == 400
    rows = client.post(ROLL + "&skipProficiency=" + A, json=[A, B, D]).json()["initiatives"]
    assert rows[0]["total"] == 5 and rows[0]["swap"]["allies"] == [B, D]
    assert roll()[0]["total"] == 8
