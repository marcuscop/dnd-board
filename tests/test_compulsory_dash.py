"""SRD pp. 130, 179–182. A source can compel Dash without granting an action."""
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, ConditionType as C, SpellId
from dnd_board.rules.shared.resources import ResourceId as R
from dnd_board.rules.spells import wizard_spell_entry
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, FIRST, advance, condition, start, turn
from test_fall_reaction import A, B, C as THIRD, decide, policy
from test_movement_actions import check, move
from test_prone_movement import travel
from test_ready_attack import left, retry
from test_timed_fall import minute
from test_unarmed_actions import BASE, client, party, room, sheet


def prepare(monkeypatch, face=1):
    for member in room().party.members[1:]:
        member.sheet.classes = [CharacterClassLevel(ClassType.WIZARD, 5)]
        member.sheet.spells = [wizard_spell_entry(SpellId.FEAR)]
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: face)


def cast(actor=B, targets=(A,)):
    return client.post(f"{BASE}/sheet/{actor}/spells/fear/rolls/effect", params=dict(
        playerKey=actor, spellSlotLevel=3, targets=json.dumps(targets)))


def finish(route, owner=A, **params):
    if sheet(1).compulsoryDash:
        from dnd_board.application.escape_saves import applicable
        params.setdefault("escapeCast", applicable(room(), A).movementSpell.castId)
        params.setdefault("escapeSight", True)
    return client.post(ENCOUNTER + "/advance", params=dict(
        playerKey=owner, turnId=turn(), escapeRoute=route) | params)


def end(actor=B):
    grant = room().active_concentrations[actor].movementSpell
    return client.post(f"{BASE}/sheet/{actor}/movement-spell/end", params=dict(
        playerKey=actor, startedAt=grant.startedAt))


def begin(monkeypatch):
    prepare(monkeypatch)
    checkpoint(monkeypatch, room(), cast)
    start()
    assert sheet(1).compulsoryDash and left(R.ACTION)


def test_flee(monkeypatch):
    begin(monkeypatch)
    assert advance().status_code == 409 and finish("fled").status_code == 409
    assert move(bonus=True).status_code == 409
    assert move().json()["extraMovement"] == 30 and not left(R.ACTION)
    assert finish("fled").status_code == 409 and check().json()["provokes"]
    assert travel("move", 40).is_success
    assert finish("fled", turnId="stale").status_code == 409
    checkpoint(monkeypatch, room(), lambda: finish("fled"))
    assert advance().is_success and sheet(1).compulsoryDash
    assert not sheet(1).dashes and finish("fled").status_code == 409


@pytest.mark.parametrize("route", ["blocked", "adjudicated"])
def test_exception(monkeypatch, route):
    begin(monkeypatch)
    assert finish(route).status_code == 403
    assert client.post(FIRST + "/conditions/frightened?playerKey=player-1&active=false").status_code == 409
    checkpoint(monkeypatch, room(), lambda: finish(route, "dm"))
    assert C.FRIGHTENED in sheet(1).conditions and not sheet(1).dashes
    assert advance().is_success and sheet(1).compulsoryDash


def test_other_fear(monkeypatch):
    prepare(monkeypatch, 20)
    assert condition("frightened").is_success
    assert cast().is_success
    start()
    assert C.FRIGHTENED in sheet(1).conditions and not sheet(1).compulsoryDash
    assert finish("fled").status_code == 409 and advance().is_success


def test_overlap(monkeypatch):
    prepare(monkeypatch)
    assert cast().is_success and cast(THIRD).is_success
    start()
    assert end().is_success and sheet(1).compulsoryDash
    checkpoint(monkeypatch, room(), lambda: end(THIRD))
    assert C.FRIGHTENED not in sheet(1).conditions and advance().is_success


def test_prior(monkeypatch):
    prepare(monkeypatch)
    assert condition("frightened").is_success and cast().is_success
    start()
    assert sheet(1).compulsoryDash
    assert condition("incapacitated", actor=2).is_success
    assert not sheet(1).compulsoryDash and C.FRIGHTENED in sheet(1).conditions
    assert advance().is_success


def test_expiry(monkeypatch):
    prepare(monkeypatch)
    assert cast(targets=(A, THIRD)).is_success
    assert all(C.FRIGHTENED in sheet(i).conditions for i in (1, 3))
    checkpoint(monkeypatch, room(), minute)
    assert not room().active_concentrations
    assert all(C.FRIGHTENED not in sheet(i).conditions for i in (1, 3))


def test_review(monkeypatch):
    begin(monkeypatch)
    policy("approval")
    key = move().json()["proposal"]["id"]
    assert left(R.ACTION) and not sheet(1).dashes
    retry(monkeypatch, lambda: decide(key))
    assert not left(R.ACTION) and sheet(1).dashes
    assert advance().status_code == 409


def test_stand(monkeypatch):
    begin(monkeypatch)
    assert move().is_success and travel("drop").is_success and travel("stand").is_success
    assert sheet(1).movementSpent == 15 and finish("fled").status_code == 409
    assert travel("move", 5).is_success
    server.rooms.clear()
    assert finish("fled").is_success


def test_suppression(monkeypatch):
    begin(monkeypatch)
    room().suppressed_conditions[A] = [C.FRIGHTENED]
    server.save_room_to_disk(room())
    assert not sheet(1).compulsoryDash and advance().is_success
    room().suppressed_conditions.pop(A)
    assert advance().is_success and sheet(1).compulsoryDash
    checkpoint(monkeypatch, room(), lambda: condition("frightened", False))
    assert not sheet(1).compulsoryDash and advance().is_success


def test_correct(monkeypatch):
    begin(monkeypatch)
    assert move().is_success and travel("drop").is_success and travel("stand").is_success
    assert travel("move", 5).is_success and sheet(1).traveled
    checkpoint(monkeypatch, room(), lambda: travel("correct", 15, playerKey="dm"))
    assert not sheet(1).traveled and finish("fled").status_code == 409
    assert travel("correct", 20, playerKey="dm").is_success and not sheet(1).traveled
    assert travel("move", 5).is_success and finish("fled").is_success


def test_resume(monkeypatch):
    prepare(monkeypatch)
    room().party.members[0].sheet.askBeforeSave = True
    server.save_room_to_disk(room())
    assert cast(targets=(THIRD, A)).is_success and room().pending_save
    url = f"{BASE}/save-choices/{room().pending_save.id}?playerKey={A}&fail=true"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    sources = room().active_concentrations[B].conditionSources
    assert sorted(s.targetSheetId for s in sources) == [A, THIRD]
    assert not room().pending_save and not room().selection
    start()
    assert sheet(1).compulsoryDash
