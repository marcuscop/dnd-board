"""One shared time increment across all turns, item timers, waits and marks."""
import json

import pytest

import test_heroism as hero
import test_marks as marks
from dnd_board import server
from dnd_board.application import scrap
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, ORDER, advance, start
from test_lighting import command, fill, grant, item
from test_rest_interval import correct
from test_rest_timing import A, B, report
from test_unarmed_actions import BASE, client, party, room


def add(minutes, who="dm", revision=None):
    return client.post(BASE + "/time?playerKey=" + who,
                       json=dict(minutes=minutes, revision=revision or room().rest_progress.revision))


def seconds():
    return client.get(BASE + "/sheet?playerKey=" + A).json()["restTiming"]["trackedSeconds"]


def test_shared_time(monkeypatch):
    lamp = grant("lamp")
    assert fill(lamp, grant("oil")).is_success
    assert command(lamp, "externalLight", player="dm").is_success
    scrap.assemble(room().party.members[0].sheet, "test")
    assert correct(0, [B]).is_success
    revision = room().rest_progress.revision
    assert add(1, A).status_code == 403
    for bad in (0, -1, 1441, 1.5, True, "3"):
        assert not add(bad).is_success
    assert seconds() == 0 and item(lamp).lamp.seconds == 21600
    assert list(scrap.active(room()))
    checkpoint(monkeypatch, room(), lambda: add(59, revision=revision))
    assert add(59, revision=revision).status_code == 409
    assert not list(scrap.active(room()))
    assert sum(e.kind == "time" for e in room().events) == 1
    assert seconds() == 3540 and item(lamp).lamp.seconds == 18060
    assert room().rest_progress.waitSeconds == {B: 54060}
    assert not room().short_rests_taken
    assert report("short", cause="damage", minutes=0).is_success and seconds() == 3540
    assert report(cause="initiative", minutes=61, resume=True).is_success
    assert add(1).status_code == 409
    assert seconds() == 7200 and item(lamp).lamp.seconds == 14400
    assert room().rest_progress.waitSeconds == {B: 50400}
    assert report(abandon=True, participants=[]).is_success and seconds() == 7200
    assert add(1440).is_success and seconds() == 93600
    assert not room().rest_progress.waitSeconds and not item(lamp).lamp.lit


@pytest.mark.parametrize("edit", [False, True])
def test_wrap(monkeypatch, edit):
    start()
    assert add(3).status_code == 409
    assert advance().is_success and seconds() == 0
    stamp = room().encounter.turnId
    path = ENCOUNTER + "?playerKey=dm&turnId=" + stamp
    checkpoint(monkeypatch, room(), lambda: client.put(path, json=ORDER[:1]) if edit else advance())
    assert seconds() == 6
    assert client.put(path, json=ORDER).status_code == 409
    assert client.delete(ENCOUNTER + "?playerKey=dm").is_success and seconds() == 6
    progress = room().rest_progress
    for i in range(9):
        progress = progress.advance(6, str(i))
    assert progress.trackedSeconds == 60


def test_mark(monkeypatch):
    api = marks.setup(monkeypatch, 9, hp=2)
    assert marks.mark(api, slot=3).is_success
    assert marks.attack(api, knockout=False)["targetHp"]["current"] == 0
    for _ in range(2):
        assert api.post(marks.BASE + "/encounter/advance",
                        params=dict(playerKey="dm", turnId=marks.live().encounter.turnId)).is_success
    assert marks.mark(api, "move", A).is_success
    assert api.delete(marks.BASE + "/encounter?playerKey=dm").is_success
    assert api.post(marks.BASE + "/sheet/player-2/hp?playerKey=dm", json={"current": 2}).is_success
    server.rooms.clear()
    assert marks.sheet().activeConcentration.markSeconds == 28800 - 6
    rest = marks.BASE + "/sheet/rest?playerKey=dm&rest=long"
    def interrupt():
        return api.post(rest, json=dict(revision=marks.live().rest_progress.revision,
                                        participants=[B], cause="spell", minutes=90))
    checkpoint(monkeypatch, marks.live(), interrupt)
    assert marks.sheet().activeConcentration.markSeconds == 23394
    def skip(minutes):
        return api.post(marks.BASE + "/time?playerKey=dm",
                        json=dict(minutes=minutes, revision=marks.live().rest_progress.revision))
    assert skip(389).is_success and marks.sheet().activeConcentration.markSeconds == 54
    checkpoint(monkeypatch, marks.live(), lambda: skip(1))
    assert not marks.sheet().activeConcentration


def test_old_mark(monkeypatch):
    api = marks.setup(monkeypatch, encounter=False)
    assert marks.mark(api).is_success
    path = server.save_path(marks.live().id)
    data = json.loads(path.read_text())
    del data["activeConcentrations"][A]["markSpentSeconds"], data["runtime"]["rest_progress"]["trackedSeconds"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert marks.live().rest_progress.trackedSeconds == 0
    assert marks.sheet().activeConcentration.markSeconds == 3600
    assert api.post(marks.BASE + "/sheet/rest?playerKey=dm&rest=short").is_success
    assert not marks.sheet().activeConcentration


def test_caster_anchor(monkeypatch):
    api = hero.setup()
    assert hero.cast(api, B).is_success
    assert hero.advance(api).is_success and hero.advance(api).is_success
    game = hero.live()[0]
    assert game.rest_progress.trackedSeconds == 6
    assert game.active_concentrations[A].protection.remaining == 9
    assert api.delete(hero.BASE + "/encounter?playerKey=dm").is_success
    checkpoint(monkeypatch, game, lambda: api.post(hero.BASE + "/time?playerKey=dm",
               json=dict(revision=game.rest_progress.revision, minutes=1)))
    assert A not in hero.live()[0].active_concentrations


def test_deferred_rest(monkeypatch):
    assert report("short", sequential=True).is_success
    assert add(10).status_code == 409 and seconds() == 0
    path = BASE + "/sheet/rest/dice/" + room().pending_rest.diceChoice + "?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(path, json={"resource": None}))
    assert seconds() == 3600
    assert report(participants=[B]).is_success
    assert seconds() == 32400
