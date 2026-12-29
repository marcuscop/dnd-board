"""SRD 5.2.1 p. 195. DM reports completed minutes for each exposure separately."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C, DamageType, MovementRate, SpeedMode
from dnd_board.rules.feats import general_feat_feature
from test_breathing import A, air, level
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, start
from test_unarmed_actions import BASE, client, party, room, sheet


def record(minutes=60, hazard="deep", **params):
    state = room().exposures.get(A)
    args = dict(playerKey="dm", minutes=minutes, hazard=hazard, revision=state.revision if state else "initial")
    if minutes and hazard == "deep":
        args["depth"] = 101
    return client.post(FIRST + "/exposure", params=args | params)


def cold(minutes=1, **params):
    return record(minutes, "frigid", **params)


def test_depth(monkeypatch):
    assert record(playerKey=A).status_code == 403
    assert record(depth=100).status_code == record(adapted=True).status_code == 409
    assert cold(-1).status_code == cold(12).status_code == 409
    assert record(0).status_code == 409 and not room().exposures
    checkpoint(monkeypatch, room(), lambda: record(59))
    assert record(2).status_code == record(1, revision="initial").status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: record(1))
    assert sheet(1).exposure.deep == 60 and sheet(1).exhaustionLevel == 1
    monkeypatch.setattr("random.randint", lambda *_: 20)
    assert record().json()["roll"]["testSucceeded"]
    assert sheet(1).exposure.deep == 120 and sheet(1).exhaustionLevel == 1
    checkpoint(monkeypatch, room(), lambda: record(0))
    assert not sheet(1).exposure.deep and sheet(1).exhaustionLevel == 1
    assert record(revision="initial").status_code == 409


def test_frigid(monkeypatch):
    member = room().party.members[0]
    member.abilityScores = replace(member.abilityScores, constitution=14)
    server.save_room_to_disk(room())
    checkpoint(monkeypatch, room(), lambda: cold(14))
    assert not room().roll_history and cold(2).status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), cold)
    assert sheet(1).exposure.frigid == 15 and sheet(1).exhaustionLevel == 1
    assert cold().is_success and sheet(1).exhaustionLevel == 2
    assert cold(0).is_success and cold(14).is_success and sheet(1).exhaustionLevel == 2


@pytest.mark.parametrize("trait", ["swim", "resistance", "immunity", "adaptation"])
def test_exemptions(monkeypatch, trait):
    config = room().party.members[0].sheet
    config.askBeforeSave = True
    if trait == "swim":
        config.specialSpeeds = [MovementRate(SpeedMode.SWIM, 20)]
    elif trait == "resistance":
        config.damageResistances = [DamageType.COLD]
    elif trait == "immunity":
        config.damageImmunities = [DamageType.COLD]
    server.save_room_to_disk(room())
    swim = trait == "swim"
    checkpoint(monkeypatch, room(), record if swim else lambda: cold(11, adapted=trait == "adaptation"))
    assert not room().roll_history and not sheet(1).exhaustionLevel
    result = cold(11) if swim else record()
    assert result.json()["saveChoice"]["dc"] == 10


def test_mixed(monkeypatch):
    assert air("choke").is_success and air("elapse").is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert record().is_success and cold(11).is_success
    assert sheet(1).exhaustionLevel == 3 and sheet(1).breathing.levels == 1
    checkpoint(monkeypatch, room(), lambda: air("resume"))
    assert sheet(1).exhaustionLevel == 2 and cold(0).is_success
    assert sheet(1).exposure.deep == 60 and not sheet(1).exposure.frigid


@pytest.mark.parametrize("path", ["voluntary", "lucky", "inspiration"])
def test_interrupt(monkeypatch, path):
    config = room().party.members[0].sheet
    config.askBeforeSave = path == "voluntary"
    if path == "lucky":
        config.feats = [general_feat_feature("lucky")]
    if path == "inspiration":
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    result = record().json()
    assert not room().exposures and not sheet(1).exhaustionLevel
    assert advance().status_code == cold().status_code == 409
    if path == "voluntary":
        url = BASE + "/save-choices/" + result["saveChoice"]["id"] + "?playerKey=player-1&fail=true"
    elif path == "inspiration":
        url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
    else:
        url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?playerKey=player-1&use=true"
    monkeypatch.setattr("random.randint", lambda *_: 18)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet(1).exposure.deep == 60 and sheet(1).exhaustionLevel == int(path == "voluntary")
    assert not client.post(url).is_success


@pytest.mark.parametrize("immune", [True, False])
def test_death(monkeypatch, immune):
    if immune:
        room().party.members[0].sheet.conditionImmunities = [C.EXHAUSTION]
        server.save_room_to_disk(room())
    assert level(5).is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), record)
    assert sheet(1).exhaustionLevel == (5 if immune else 6)
    assert (C.DEAD in sheet(1).conditions) != immune
    if not immune:
        assert cold().status_code == 409 and record(0).is_success


def test_private():
    room().tokens["hidden"] = replace(room().tokens[A], id="hidden", kind=server.TokenKind.ASSET, owner="dm")
    path = BASE + "/sheet/hidden/exposure?hazard=deep&minutes=60&revision=initial&depth=105&playerKey="
    assert client.post(path + "dm").status_code == 409
    assert client.post(path + A).status_code == 404
    assert not room().exposures and not room().roll_history


def test_boundary_and_exhaustion_penalty(monkeypatch):
    # A level 5 Fighter with Constitution 10 adds 3 for proficiency.
    monkeypatch.setattr("random.randint", lambda *_: 7)
    roll = cold(11).json()["roll"]
    assert roll["total"] == roll["testDifficultyClass"] == 10 and roll["testSucceeded"]
    assert level(1).is_success
    roll = cold().json()["roll"]
    assert roll["total"] == 8 and not roll["testSucceeded"]
    assert sheet(1).exhaustionLevel == 2


def test_restart_before_choice(monkeypatch):
    room().party.members[0].sheet.askBeforeSave = True
    server.save_room_to_disk(room())
    assert record(59).is_success
    before = sheet(1).exposure
    result = record(1).json()
    path = BASE + "/save-choices/" + result["saveChoice"]["id"] + "?fail=true&playerKey="
    assert client.post(path + "player-2").status_code == 403
    server.rooms.clear()
    assert sheet(1).exposure == before and not client.post(path + A).is_success
    second = record(1).json()["saveChoice"]["id"]
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), lambda: client.post(BASE + "/save-choices/" + second + "?fail=false&playerKey=" + A))
    assert sheet(1).exposure.deep == 60 and not sheet(1).exhaustionLevel


@pytest.mark.parametrize("active", [True, False])
def test_level_change(monkeypatch, active):
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert record().is_success and record().is_success
    if not active:
        assert record(0).is_success
    checkpoint(monkeypatch, room(), lambda: client.post(FIRST + "/level?playerKey=dm&delta=-1"))
    assert sheet(1).exhaustionLevel == 2 and sheet(1).exposure.deep == (120 if active else 0)
