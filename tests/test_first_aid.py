"""SRD 5.2.1 pp. 10, 17–18. First aid applies the final Wisdom (Medicine) check."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.application.assistance import active
from dnd_board.character_sheet import ConditionType, ProficiencyLevel
from dnd_board.rules.feats import general_feat_feature
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_unarmed_actions import BASE, client, party, room, sheet

A, B, C = "player-1", "player-2", "player-3"
PATIENT = BASE + "/sheet/" + B


def hp(value=0, actor=B):
    return client.post(BASE + "/sheet/" + actor + "/hp?playerKey=dm", json={"current": value})


def aid(actor=A, target=B, **params):
    values = dict(playerKey=actor, targetSheetId=target, confirmed=True)
    if room().encounter:
        values["turnId"] = turn()
    return client.post(BASE + "/sheet/" + actor + "/first-aid", params=values | params)


@pytest.mark.parametrize("face,trained,success", [(9, False, False), (10, False, True), (7, True, True)])
def test_medicine(monkeypatch, face, trained, success, party):
    if trained:
        room().party.members[0].sheet.baseSkills = {"medicine": ProficiencyLevel.PROFICIENT}
    assert hp().is_success
    room().death_saves[B] = replace(room().death_saves[B], successes=2, failures=2)
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda a, b: face)
    roll = aid().json()["roll"]
    assert roll["checkSkill"] == "medicine" and roll["testDifficultyClass"] == 10
    assert roll["total"] == face + (3 if trained else 0) and roll["testSucceeded"] is success
    assert "Hero2" in roll["label"] and not room().pending_rolls
    server.rooms.clear()
    patient = next(s for s in server.all_room_sheets(room()) if s.id == B)
    assert patient.hp.current == 0 and ConditionType.UNCONSCIOUS in patient.conditions
    state = patient.deathSaves
    assert state.stable is success
    assert (state.successes, state.failures) == ((0, 0) if success else (2, 2))
    if success:
        assert aid().status_code == 409
        assert client.post(PATIENT + "/rolls/death-saving-throw?playerKey=player-2").status_code == 409
        assert hp(1).is_success
        assert not sheet().deathSaves and ConditionType.UNCONSCIOUS not in sheet().conditions


def test_eligibility(party):
    assert aid().status_code == 409
    assert condition("unconscious", actor=2).is_success and hp(1).is_success
    assert aid().status_code == 409 and ConditionType.UNCONSCIOUS in sheet().conditions
    assert hp().is_success
    assert aid(actor=B).status_code == 409
    assert aid(playerKey=C).status_code == 403
    assert aid(confirmed=False).status_code == 400
    assert aid(target="unknown").status_code == 409
    assert aid(turnId="expired").status_code == 409
    assert condition("incapacitated").is_success
    assert aid().status_code == 400
    assert condition("incapacitated", False).is_success
    assert condition("dead", actor=2).is_success
    assert aid().status_code == 409


def test_cost_on_failure(monkeypatch, party):
    assert hp().is_success
    start()
    assert aid(turnId="stale").status_code == 409
    assert aid(actor=C).status_code == 409
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    assert not aid().json()["roll"]["testSucceeded"]
    assert not sheet().deathSaves.stable and sheet().deathSaves.failures == 0
    assert aid().status_code == 409
    assert advance().is_success and aid().status_code == 409


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(monkeypatch, party, policy):
    assert hp().is_success
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    monkeypatch.setattr("random.randint", lambda a, b: pytest.fail("Premature roll"))
    missing = client.post(FIRST + "/first-aid", params=dict(playerKey=A, targetSheetId=B, confirmed=True))
    assert missing.status_code == 409 and not room().proposals
    proposal = aid().json()["proposal"]
    assert "Hero2" in proposal["label"] and "Medicine" in proposal["label"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets": [C]}).status_code == 400
    assert hp(1).is_success and client.post(url, json={}).status_code == 409
    assert hp().is_success
    monkeypatch.setattr("random.randint", lambda a, b: 10)
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert sheet().deathSaves.stable


def test_help(monkeypatch, party):
    room().party.members[0].sheet.baseSkills = {"medicine": ProficiencyLevel.PROFICIENT}
    assert hp(actor=C).is_success
    start()
    assert client.post(FIRST + "/help", params=dict(playerKey=A, turnId=turn()),
                       json=dict(target=B, skill="medicine", confirmed=True)).is_success
    assert advance().is_success
    faces = iter([2, 10, 2, 10])
    monkeypatch.setattr("random.randint", lambda a, b: next(faces))
    checkpoint(monkeypatch, room(), lambda: aid(B, C))
    assert sheet(3).deathSaves.stable and not active(room().encounter)


@pytest.mark.parametrize("path", ["success", "failure", "inspiration", "lucky"])
def test_checkpoint(monkeypatch, party, path):
    if path == "lucky":
        room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    if path == "inspiration":
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    assert hp().is_success
    start()
    monkeypatch.setattr("random.randint", lambda a, b: 10 if path == "success" else 2)
    attempt = aid
    if path in ("inspiration", "lucky"):
        result = aid().json()
        assert not sheet().deathSaves.stable
        assert hp(1).status_code == 409
        if path == "inspiration":
            url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
        else:
            url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?playerKey=player-1&use=true"
        monkeypatch.setattr("random.randint", lambda a, b: 18)
        attempt = lambda: client.post(url)
    checkpoint(monkeypatch, room(), attempt)
    assert sheet().deathSaves.stable == (path != "failure")
    assert not room().pending_rolls
    assert sum("First aid for Hero2" in e.summary for e in room().events) == 1


@pytest.mark.parametrize("manual", [False, True])
def test_legacy_zero_hp(monkeypatch, party, manual):
    room().hit_points[B] = 0
    server.save_room_to_disk(room())
    assert B not in room().condition_overrides and B not in room().death_saves
    monkeypatch.setattr("random.randint", lambda a, b: 10)
    attempt = (lambda: client.post(PATIENT + "/stabilize?playerKey=dm")) if manual else aid
    checkpoint(monkeypatch, room(), attempt)
    assert sheet().deathSaves.stable and sheet().deathSaves.addedUnconscious
    assert hp(1).is_success and ConditionType.UNCONSCIOUS not in sheet().conditions


def test_independent_unconsciousness(monkeypatch, party):
    assert condition("unconscious", actor=2).is_success and hp().is_success
    monkeypatch.setattr("random.randint", lambda a, b: 10)
    assert aid().is_success and sheet().deathSaves.stable
    assert hp(1).is_success
    server.rooms.clear()
    assert ConditionType.UNCONSCIOUS in sheet().conditions


def test_legacy_medic(monkeypatch, party):
    assert hp().is_success
    room().hit_points[A] = 0
    assert A not in room().condition_overrides
    server.save_room_to_disk(room())
    server.rooms.clear()
    monkeypatch.setattr("random.randint", lambda a, b: pytest.fail("Cannot act at zero HP"))
    assert aid().status_code == 409 and not sheet().deathSaves.stable
