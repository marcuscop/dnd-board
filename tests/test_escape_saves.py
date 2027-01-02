"""SRD 5.2.1 pp. 106, 130, 179. Check sight once at the end of the affected turn."""
import pytest

from dnd_board import server
from dnd_board.application.escape_saves import applicable
from test_cast_payment import checkpoint
from test_compulsory_dash import A, B, THIRD, C, begin, cast, finish, prepare
from test_dodge import ENCOUNTER, advance, condition, start, turn
from test_unarmed_actions import BASE, client, party, room, sheet


def saves():
    return sum(event.kind == "rollCreated" and "Fear · End turn" in event.summary for event in room().events)


def trapped():
    return finish("blocked", "dm", escapeSight=False)


def test_sight(monkeypatch):
    begin(monkeypatch)
    key = applicable(room(), A).movementSpell.castId
    for params in [{}, dict(escapeCast=key), dict(escapeSight=False), dict(escapeCast="old", escapeSight=True)]:
        assert client.post(ENCOUNTER + "/advance", params=dict(
            playerKey="dm", turnId=turn(), escapeRoute="blocked") | params).status_code == 409
    assert finish("blocked", "dm").is_success and not saves()
    assert advance().is_success and sheet(1).compulsoryDash


def test_failure(monkeypatch):
    begin(monkeypatch)
    original = applicable(room(), A).movementSpell.startedAt
    checkpoint(monkeypatch, room(), trapped)
    assert saves() == 1 and applicable(room(), A).movementSpell.startedAt == original
    assert advance().is_success and sheet(1).compulsoryDash
    assert trapped().is_success and saves() == 2


def test_recipient(monkeypatch):
    prepare(monkeypatch)
    assert cast(targets=(A, THIRD)).is_success
    start()
    dc = applicable(room(), A).movementSpell.saveDc
    monkeypatch.setattr("random.randint", lambda *_: dc)
    checkpoint(monkeypatch, room(), trapped)
    assert C.FRIGHTENED not in sheet(1).conditions and C.FRIGHTENED in sheet(3).conditions
    assert [s.targetSheetId for s in room().active_concentrations[B].conditionSources] == [THIRD]
    assert advance().is_success and not sheet(1).compulsoryDash


@pytest.mark.parametrize("stronger", [True, False])
def test_potency(monkeypatch, stronger):
    prepare(monkeypatch)
    assert cast().is_success and cast(THIRD).is_success
    first = room().active_concentrations[B].movementSpell
    second = room().active_concentrations[THIRD].movementSpell
    first.saveDc = second.saveDc + int(stronger)
    start()
    winner, other = (B, THIRD) if stronger else (THIRD, B)
    assert applicable(room(), A).casterSheetId == winner
    assert finish("blocked", "dm", escapeCast=room().active_concentrations[other].movementSpell.castId).status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), trapped)
    assert saves() == 1 and set(room().active_concentrations) == {other}
    assert advance().is_success and sheet(1).compulsoryDash
    assert trapped().is_success and saves() == 2 and not room().active_concentrations
    assert C.FRIGHTENED not in sheet(1).conditions


def test_prior(monkeypatch):
    prepare(monkeypatch)
    assert condition("frightened").is_success and cast().is_success
    start()
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), trapped)
    assert not room().active_concentrations and C.FRIGHTENED in sheet(1).conditions


@pytest.mark.parametrize("fail", [True, False])
def test_choice(monkeypatch, fail):
    begin(monkeypatch)
    room().party.members[0].sheet.askBeforeSave = True
    assert trapped().is_success and room().pending_save and not advance().is_success
    url = BASE + "/save-choices/" + room().pending_save.id
    assert client.post(url, params=dict(playerKey=B, fail=fail)).status_code == 403
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), lambda: client.post(url, params=dict(playerKey=A, fail=fail)))
    assert room().encounter.currentParticipantId == B and saves() == 1
    assert (C.FRIGHTENED in sheet(1).conditions) == fail


def test_inspiration(monkeypatch):
    begin(monkeypatch)
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    assert trapped().is_success and room().pending_inspiration and not saves()
    url = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=player-1&dieIndex=0"
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert room().encounter.currentParticipantId == B and saves() == 1
    assert not room().active_concentrations and C.FRIGHTENED not in sheet(1).conditions
