"""Daily nutrition and source-specific recovery, SRD 5.2.1 pp. 52, 181–182, 186."""
import json

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, ConditionType as C, CreatureSize
from dnd_board.rules.feats import general_feat_feature
from test_breathing import A, B, air, level
from test_cast_payment import checkpoint
from test_dodge import FIRST, start
from test_journey import begin, change
from test_rest_interval import correct
from test_rest_timing import report
from test_unarmed_actions import BASE, client, party, room, sheet


def intake():
    return room().intake.get(A)


def submit(who="dm", **data):
    body = dict(revision=intake().revision if intake() else "initial", size="medium")
    return client.post(FIRST + "/supplies?playerKey=" + who, json=body | data)


def day(food=1, water=1, **options):
    return submit(food=food, water=water, **options)


@pytest.mark.parametrize("size,need", [("tiny", .25), ("small", 1), ("medium", 1), ("large", 4),
                                       ("huge", 16), ("gargantuan", 64)])
def test_needs(size, need, monkeypatch):
    assert day(need / 2, need / 2, size=size).is_success
    assert not room().roll_history and not sheet(1).exhaustionLevel
    assert day(need, need / 2 - .01, size=size).is_success
    assert not room().roll_history and intake().dehydration == 1
    assert day(need, need - .01, size=size).is_success and intake().protected == 1
    assert day(need, need, size=size).is_success and not intake().protected
    assert sheet(1).exhaustionLevel == 1
    monkeypatch.setattr("random.randint", lambda *_: 9)
    roll = day(need / 2 - .01, need, size=size).json()["roll"]
    assert roll["testDifficultyClass"] == roll["total"] == 10 and roll["testSucceeded"]
    assert not intake().malnutrition


def test_streak(monkeypatch):
    for i in range(4):
        assert day(0).is_success and not sheet(1).exhaustionLevel
    assert intake().foodless == 4 and not room().roll_history
    checkpoint(monkeypatch, room(), lambda: day(0))
    assert sheet(1).exhaustionLevel == intake().malnutrition == 1 and not room().roll_history
    assert day(0).is_success and sheet(1).exhaustionLevel == 2
    assert day(.5).is_success and not intake().foodless and intake().malnutrition == 2
    assert day(0).is_success and intake().foodless == 1
    monkeypatch.setattr("random.randint", lambda *_: 1)
    assert not day(.1).json()["roll"]["testSucceeded"]
    assert not intake().foodless and intake().malnutrition == 3
    assert day().is_success and not intake().protected and sheet(1).exhaustionLevel == 3


def test_recovery(monkeypatch):
    assert level(1).is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: day(.2, 0))
    assert sheet(1).exhaustionLevel == 3 and intake().protected == 2
    assert report().is_success and sheet(1).exhaustionLevel == 2
    assert correct(960).is_success and report().is_success
    assert sheet(1).exhaustionLevel == 2 and level(1).status_code == 409
    assert client.post(FIRST + "/exhaustion?playerKey=player-1&level=0").status_code == 409
    checkpoint(monkeypatch, room(), lambda: submit(provided="water"))
    assert not intake().dehydration and intake().malnutrition == 1
    assert sheet(1).exhaustionLevel == 2
    assert not submit(provided="water").is_success and not day(1, 0).is_success
    assert level(1).is_success and not level(0).is_success
    checkpoint(monkeypatch, room(), lambda: submit(provided="food"))
    assert not intake().protected and not day(0).is_success
    assert day().is_success and not intake().fed and not intake().hydrated
    assert correct(960).is_success and report().is_success
    assert not sheet(1).exhaustionLevel and C.EXHAUSTION not in sheet(1).conditions


def test_breath():
    assert air("choke").is_success and air("elapse").is_success
    assert day(water=0).is_success and sheet(1).exhaustionLevel == 2
    assert air("resume").is_success and intake().dehydration == sheet(1).exhaustionLevel == 1


@pytest.mark.parametrize("trait", ["immune", "monk", "ordinary"])
def test_exemptions(monkeypatch, trait):
    config = room().party.members[0].sheet
    if trait == "immune":
        config.conditionImmunities = [C.EXHAUSTION]
    else:
        config.classes = [CharacterClassLevel(ClassType.MONK, 10 if trait == "monk" else 9)]
    server.save_room_to_disk(room())
    assert level(5).is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: day(.1, 0))
    lethal = trait == "ordinary"
    assert (C.DEAD in sheet(1).conditions) == lethal
    assert sheet(1).exhaustionLevel == (6 if lethal else 5)
    assert intake().protected == int(lethal)
    assert any("Malnutrition · DC 10" in event.summary for event in room().events) == lethal
    assert day().is_success != lethal


def test_validation(monkeypatch):
    config = room().party.members[0].sheet
    config.creatureSize = CreatureSize.MEDIUM
    server.save_room_to_disk(room())
    assert day(who=A).status_code == 403
    for invalid in (dict(food=-1), dict(water=True), dict(food="1"), dict(water=None), dict(provided="food"),
                    dict(size="tiny"), dict(size="bogus"), dict(other="x")):
        assert not day(**invalid).is_success
    assert not submit().is_success and not intake()
    assert begin().is_success and day().status_code == 409 and change(cancel=True).is_success
    checkpoint(monkeypatch, room(), lambda: day(water=0))
    assert day(revision="initial").status_code == 409
    assert not sheet(2).intake and not sheet(2).exhaustionLevel
    start()
    assert day().status_code == 409


@pytest.mark.parametrize("path", ["voluntary", "lucky", "inspiration"])
def test_interrupt(monkeypatch, path):
    config = room().party.members[0].sheet
    config.askBeforeSave = path == "voluntary"
    if path == "lucky":
        config.feats = [general_feat_feature("lucky")]
    if path == "inspiration":
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 1)
    result = day(.1, 0).json()
    assert not intake() and not sheet(1).exhaustionLevel and not day().is_success
    if path == "voluntary":
        server.rooms.clear()
        assert not intake()
        result = day(.1, 0).json()
        url = BASE + "/save-choices/" + result["saveChoice"]["id"] + "?playerKey=player-1&fail=true"
    elif path == "inspiration":
        url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
    else:
        url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?playerKey=player-1&use=true"
    monkeypatch.setattr("random.randint", lambda *_: 18)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert intake().dehydration == 1 and intake().malnutrition == int(path == "voluntary")
    assert intake().days == 1 and sheet(1).exhaustionLevel == intake().protected
    assert not client.post(url).is_success


def test_legacy():
    assert level(2).is_success
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    del data["runtime"]["intake"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert not intake() and report().is_success and sheet(1).exhaustionLevel == 1


def test_manual_revival():
    for _ in range(6):
        assert day(water=0).is_success
    assert C.DEAD in sheet(1).conditions and intake().protected == 6
    assert client.post(FIRST + "/conditions/dead?playerKey=dm&active=false").is_success
    assert day(water=0).is_success and intake().protected == sheet(1).exhaustionLevel == 6
    assert submit(provided="water").is_success and level(5).is_success


def test_pending_review():
    from test_navigation import survival
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    assert survival().json()["proposal"]
    assert day(water=0).status_code == 409 and not intake()
