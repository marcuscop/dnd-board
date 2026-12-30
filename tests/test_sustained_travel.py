"""SRD 5.2.1 pp. 5, 12, 174, 192, 195, 215. Sustained group Speed."""
import json

import pytest

from dnd_board import server
from test_cast_payment import checkpoint
from test_elapsed import seconds
from test_journey import begin, change, state
from test_march import finish, resolve
from test_rest_timing import A, B, report
from test_travel_checks import check
from test_unarmed_actions import party, room


def special(speed=80, available=480, **params):
    return begin(sustainedSpeed=speed, sustainedMinutes=available, **params)


@pytest.mark.parametrize("speed,pace,miles", [
    (300, "Fast", 320), (300, "Normal", 240), (300, "Slow", 160),
    (65, "Normal", 48), (65, "Fast", 64), (65, "Slow", 32),
    (80, "Fast", 85), (80, "Slow", 42), (40, "Slow", 21),
])
def test_day(speed, pace, miles):
    assert special(speed, pace=pace, terrain="Mountain", bypass=True).is_success
    minute, hour, day = state()["rates"]
    assert minute["totals"][479] == hour["totals"][7] == day["distance"] == miles
    result = change(unit="day", count=1)
    assert f"{miles} mi · 480 min" in result.json()["summary"]
    assert state()["mountMinutes"] == 60 and seconds() == 28800


def test_eligibility():
    assert special(who=A).status_code == 403
    for args in [dict(speed=None), dict(speed=0), dict(speed=9), dict(speed=-1), dict(speed=True),
                 dict(speed=2**53), dict(available=2**53), dict(available=None), dict(available=0), dict(available=1.5), dict(available=False),
                 dict(mounted=True), dict(terrain="Mountain"), dict(terrain="Arctic"),
                 dict(halfSpeed=True, bypass=True), dict(participants=[A,A])]:
        assert not special(**args).is_success
    assert not state()["stage"] and not seconds()
    assert special(40, halfSpeed=True, pace="Slow").is_success
    assert check("Search").json()["roll"]["d20Advantage"]
    assert finish(3).json()["summary"].endswith("8 mi · 180 min")


def test_duration(monkeypatch):
    checkpoint(monkeypatch, room(), lambda: special(300, 91, terrain="Swamp", bypass=True))
    assert state()["stage"]["sustainedMinutes"] == 91
    assert [(r["unit"], r["limit"]) for r in state()["rates"]] == [("minute",91), ("hour",1)]
    assert check("Navigate").json()["roll"]["d20Disadvantage"]
    assert not finish(2).is_success and not change(unit="minute", count=92).is_success
    assert not change(unit="day", count=1).is_success
    checkpoint(monkeypatch, room(), lambda: change(unit="minute", count=91))
    assert seconds() == 5460 and state()["sustainedTravel"]["minutes"] == 91
    assert sum("60 mi · 91 min" in e.summary for e in room().events) == 1


def test_carry(monkeypatch):
    assert special(participants=[A,B]).is_success
    assert finish(1).json()["summary"].endswith("10 mi · 60 min")
    checkpoint(monkeypatch, room(), lambda: report("short"))
    assert special(300).is_success
    checkpoint(monkeypatch, room(), lambda: change(cancel=True))
    assert state()["sustainedTravel"]["minutes"] == 60
    assert special(participants=[B,A], terrain="Desert", road=True).is_success
    assert finish(2).json()["summary"].endswith("22 mi · 120 min")
    assert state()["sustainedTravel"]["minutes"] == 180
    checkpoint(monkeypatch, room(), lambda: change(newDay=True))
    assert not state()["sustainedTravel"] and not state()["travelMinutes"]
    assert seconds() == 14400


def test_separate():
    for args in [{}, dict(speed=60), dict(speed=60, pace="Normal"), dict(speed=60, pace="Normal", participants=[B])]:
        assert special(**args).is_success and finish().is_success
        assert state()["sustainedTravel"]["minutes"] == 60
    assert begin().is_success and finish().is_success
    assert not state()["sustainedTravel"]


def test_altitude(monkeypatch):
    assert special(80, altitude=10000).is_success
    assert not finish(5).is_success
    assert change(unit="minute", count=270).json()["summary"].endswith("48 mi · 270 min")
    assert state()["marchDC"] == 11 and seconds() == 16200
    assert not special().is_success
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), resolve)
    assert special(80, altitude=10000).is_success
    assert state()["rates"][0]["limit"] == 30
    assert change(unit="minute", count=30).json()["summary"].endswith("5 mi · 30 min")
    assert state()["marchDC"] == 12 and state()["sustainedTravel"]["minutes"] == 300


def test_legacy():
    assert begin().is_success
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    progress = data["runtime"]["rest_progress"]
    del progress["sustainedTravel"], progress["stage"]["sustainedSpeed"], progress["stage"]["sustainedMinutes"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert not state()["sustainedTravel"] and not state()["stage"]["sustainedSpeed"]
    assert finish().json()["summary"].endswith("4 mi · 60 min")
