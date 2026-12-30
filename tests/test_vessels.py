"""SRD 5.2.1 pp. 12, 100–101, 192, 195. Waterborne stages."""
import json

import pytest

from dnd_board import server
from dnd_board.rules.vessels import SHIPS, Vessel
from test_cast_payment import checkpoint
from test_elapsed import seconds
from test_journey import begin, change, state
from test_march import finish, resolve
from test_navigation import survival
from test_precipitation import weather
from test_rest_timing import A, B, report
from test_travel_checks import check, distance
from test_unarmed_actions import BASE, client, party, room


def manifest(**updates):
    return dict(vessel="Warship", crew=60, passengers=0, private=False, cargo=0, dailyHours=24,
                current="No significant current", propulsion="Sail", wind="Ordinary") | updates


def sail(**updates):
    return change(participants=[A], terrain="Waterborne", voyage=manifest(**updates))


def test_catalog():
    assert set(SHIPS) == set(Vessel)
    assert {str(k): (v.mph, v.crew, v.passengers, v.tons) for k,v in SHIPS.items()} == {
        "Galley": (4,80,0,150), "Longship": (3,40,150,10), "Rowboat": (1.5,1,3,0),
        "Keelboat": (1,1,6,0.5), "Warship": (2.5,60,60,200), "Sailing Ship": (2,20,20,100),
    }


def test_capacity():
    for bad in [dict(crew=59), dict(crew=True), dict(passengers=-1), dict(passengers=61),
                dict(private=True, passengers=13), dict(cargo=-1), dict(cargo=201),
                dict(vessel="Galley",crew=80,passengers=1), dict(vessel="Rowboat",propulsion="Row",cargo=0.1),
                dict(vessel="Airship"), dict(dailyHours=0), dict(dailyHours=25), dict(dailyHours=1.5)]:
        assert not sail(**bad).is_success
    boat = manifest(vessel="Keelboat", crew=1, private=True, cargo=0.5)
    assert not change(participants=[A,B], terrain="Waterborne", voyage=boat).is_success
    assert not sail(**(boat | dict(passengers=2))).is_success
    assert change(participants=[A,B], terrain="Waterborne", voyage=boat | dict(passengers=1)).is_success
    assert change(cancel=True).is_success
    assert sail(passengers=12, private=True, cargo=200).is_success


def test_mode():
    assert change(who=A, participants=[A], terrain="Waterborne", voyage=manifest()).status_code == 403
    assert not begin(voyage=manifest()).is_success
    for bad in [dict(pace="Fast"), dict(mounted=True), dict(road=True), dict(equipped=True),
                dict(bypass=True), dict(halfSpeed=True), dict(sustainedSpeed=80,sustainedMinutes=60)]:
        assert not change(participants=[A], terrain="Waterborne", voyage=manifest(), **bad).is_success
    assert not change(participants=[A], terrain="Waterborne").is_success
    assert not change(participants=[A], terrain="Forest").is_success
    assert not state()["stage"] and not seconds()


def test_wind(monkeypatch):
    assert not sail(wind="Dead calm").is_success
    assert sail(wind="Dead calm", propulsion="Row").is_success
    assert finish().json()["summary"].endswith("2.5 mi · 60 min")
    checkpoint(monkeypatch, room(), lambda: sail(wind="Strong headwind"))
    assert state()["stage"]["pace"] is None
    assert [r["distance"] for r in state()["rates"]] == [110, 1.25]
    assert not change(unit="day", count=1).is_success
    checkpoint(monkeypatch, room(), lambda: finish(2))
    assert seconds() == 10800 and state()["waterMinutes"] == 180
    assert sum("Warship · Sail · 1.25 mph · 2.5 mi · 120 min" in e.summary for e in room().events) == 1
    assert sail(wind="Strong headwind", propulsion="Row").is_success
    assert state()["rates"][1]["distance"] == 2.5


def test_current():
    boat = dict(vessel="Rowboat", crew=1, propulsion="Row")
    up = "Against significant current"
    for bad in [dict(vessel="Rowboat"), dict(current="Downstream",currentMph=3), dict(towMph=1),
                boat | dict(current=up), boat | dict(currentMph=3), boat | dict(current="Downstream"),
                boat | dict(current="Downstream", currentMph=-1), boat | dict(current="Downstream", currentMph=0.1),
                boat | dict(propulsion="Tow", current=up), boat | dict(propulsion="Tow",towMph=2)]:
        assert not sail(**bad).is_success
    assert sail(**boat, current="Downstream", currentMph=3).is_success
    assert change(unit="minute", count=10).json()["summary"].endswith("3960 ft · 10 min")
    assert sail(vessel="Keelboat", current=up, propulsion="Tow", towMph=1.75).is_success
    assert finish(2).json()["summary"].endswith("3.5 mi · 120 min")
    assert sail(vessel="Keelboat", current="Downstream", currentMph=2.5, wind="Strong headwind").is_success
    assert finish().json()["summary"].endswith("3 mi · 60 min")


def test_hours(monkeypatch):
    assert sail(dailyHours=10).is_success
    assert not finish(10).is_success
    checkpoint(monkeypatch, room(), lambda: finish(9))
    assert state()["marchDC"] == 11 and state()["waterMinutes"] == 540
    assert not sail().is_success
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), resolve)
    assert not sail(dailyHours=9).is_success
    assert sail(dailyHours=10).is_success
    checkpoint(monkeypatch, room(), lambda: change(cancel=True))
    checkpoint(monkeypatch, room(), lambda: report("short"))
    assert state()["waterMinutes"] == 540
    assert change(participants=[B], terrain="Waterborne", voyage=manifest(dailyHours=10)).is_success
    assert not finish(2).is_success and finish().is_success
    assert state()["travelMinutes"] == {A:540,B:60}
    assert state()["waterMinutes"] == 600 and state()["mountMinutes"] == 60
    checkpoint(monkeypatch, room(), lambda: change(newDay=True))
    assert not state()["waterMinutes"] and seconds() == 39600


def test_terrain(monkeypatch):
    assert sail().is_success
    assert distance(A).status_code == 403
    monkeypatch.setattr("random.randint", lambda low, high: high)
    assert distance().json() == {"feet":360, "dice":[6]*6}
    for name, dc in [("Forage",15),("Navigate",10),("Search",15)]:
        roll = check(name).json()["roll"]
        assert f"Waterborne · {name}" in roll["label"] and roll["testDifficultyClass"] == dc
        assert len(roll["dice"]) == 1
    assert len(survival(skill="stealth",ability="dexterity").json()["roll"]["dice"]) == 1
    assert weather().is_success and check("Search").json()["roll"]["d20Disadvantage"]
    assert client.post(BASE+"/action-policy?playerKey=dm&policy=approval").is_success
    proposal = check("Navigate").json()["proposal"]
    assert "Waterborne · Navigate" in proposal["label"] and not finish().is_success
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert finish().is_success


def test_legacy():
    assert begin().is_success
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    progress = data["runtime"]["rest_progress"]
    del progress["waterMinutes"], progress["stage"]["voyage"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert not state()["waterMinutes"] and not state()["stage"]["voyage"]
    assert finish().json()["summary"].endswith("4 mi · 60 min")
    assert sail().is_success and state()["waterMinutes"] == 0


def test_full_day(monkeypatch):
    monkeypatch.setattr("random.randint", lambda *_: 20)
    assert sail().is_success and finish(8).is_success
    for hour in range(9, 25):
        assert sail().is_success and finish().is_success
        assert state()["marchDC"] == 10 + hour - 8
        assert resolve(A).is_success
    assert state()["waterMinutes"] == 1440 and seconds() == 86400
    assert not sail().is_success
    assert change(newDay=True).is_success and sail().is_success
