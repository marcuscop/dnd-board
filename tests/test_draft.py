"""Drawn vehicles. SRD 5.2.1 pp. 5, 12, 100, 192."""
import json

import pytest

from dnd_board import server
from dnd_board.rules.draft import Animal, CAPACITY, Vehicle, WEIGHT
from test_cast_payment import checkpoint
from test_elapsed import seconds
from test_journey import begin, change, state
from test_march import finish, resolve
from test_rest_timing import A, B
from test_travel_checks import check
from test_unarmed_actions import BASE, client, party, room
from test_vessels import manifest


def wagon(**updates):
    return dict(vehicle="Wagon", team={"Draft Horse": 2}, payload=5000) | updates


def test_catalog():
    assert set(WEIGHT) == set(Vehicle) and set(CAPACITY) == set(Animal)
    assert WEIGHT == {"Carriage":600, "Cart":200, "Chariot":100, "Sled":300, "Wagon":400}
    assert CAPACITY == {"Camel":450, "Elephant":1320, "Draft Horse":540, "Riding Horse":480,
                        "Mastiff":195, "Mule":420, "Pony":225, "Warhorse":540}


@pytest.mark.parametrize("vehicle,team,limit", [
    ("Wagon", {"Draft Horse":2}, 5000),
    ("Carriage", {"Mule":1}, 1500),
    ("Chariot", {"Warhorse":1, "Riding Horse":1}, 5000),
    ("Cart", {"Pony":1, "Elephant":1}, 7525),
    ("Sled", {"Mastiff":2, "Camel":1}, 3900),
])
def test_limit(vehicle, team, limit):
    load = wagon(vehicle=vehicle, team=team, payload=limit)
    assert begin(draft=load | dict(payload=limit + 0.01)).status_code == 400
    assert not state()["stage"] and not seconds()
    assert begin(draft=load).is_success
    assert f"{limit}/{limit} lb payload" in state()["draftLabel"]
    assert state()["stage"]["draft"]["team"] == team


def test_denials():
    assert begin(who=A, draft=wagon()).status_code == 403
    for bad in [{}, {"Mule":0}, {"Mule":-1}, {"Mule":True}, {"Mule":1.5}, {"Mule":2**53}, {"Dragon":1}]:
        assert not begin(draft=wagon(team=bad, payload=0)).is_success
    for bad in [dict(vehicle="Rowboat"),dict(payload=-1),dict(payload=True),dict(limit=6000)]:
        assert not begin(draft=wagon(**bad)).is_success
    assert not begin(draft=wagon(), mounted=True).is_success
    assert not begin(draft=wagon(), sustainedSpeed=80, sustainedMinutes=60).is_success
    assert not change(participants=[A], terrain="Waterborne", voyage=manifest(), draft=wagon()).is_success
    assert not change(participants=[A], terrain="Forest", draft=wagon()).is_success
    assert not state()["draftLabel"] and not seconds()


@pytest.mark.parametrize("pace,distances", [("Fast",[400,4,30]),("Normal",[300,3,24]),("Slow",[200,2,18])])
def test_pace(pace, distances):
    assert begin(draft=wagon(), pace=pace).is_success
    assert [r["distance"] for r in state()["rates"]] == distances
    assert change(unit="day", count=1).json()["summary"].endswith(f"{distances[-1]} mi · 480 min")
    assert seconds() == 28800 and state()["mountMinutes"] == 60 and not state()["waterMinutes"]


def test_checks(monkeypatch):
    assert not begin(draft=wagon(), terrain="Forest").is_success
    assert not begin(draft=wagon(), halfSpeed=True).is_success
    assert begin(draft=wagon(), terrain="Forest", road=True).is_success
    assert client.post(BASE+"/action-policy?playerKey=dm&policy=approval").is_success
    proposal = check("Navigate").json()["proposal"]
    assert not finish().is_success
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert sum("Forest · Navigate" in e.summary and "Travel pace" in e.summary for e in room().events) == 1
    assert finish().is_success


def test_checkpoint(monkeypatch):
    load = wagon(team={"Riding Horse":1,"Mule":1}, payload=4099.5)
    checkpoint(monkeypatch, room(), lambda: begin(draft=load))
    assert state()["stage"]["draft"] == load and "4099.5/4100 lb" in state()["draftLabel"]
    checkpoint(monkeypatch, room(), lambda: finish(8))
    assert state()["travelMinutes"] == {A:480} and not state()["draftLabel"]
    assert begin(draft=load, participants=[A,B]).is_success
    checkpoint(monkeypatch, room(), finish)
    assert state()["marchSaves"] == [A] and state()["marchDC"] == 11
    monkeypatch.setattr("random.randint", lambda *_: 20)
    checkpoint(monkeypatch, room(), resolve)
    assert seconds() == 32400 and state()["mountMinutes"] == 60
    assert sum("Wagon" in e.summary and "4 mi · 60 min" in e.summary for e in room().events) == 1


def test_legacy(monkeypatch):
    assert begin().is_success
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    del data["runtime"]["rest_progress"]["stage"]["draft"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert not state()["draftLabel"] and not state()["stage"]["draft"]
    assert finish().is_success
    assert begin(draft=wagon()).is_success
    checkpoint(monkeypatch, room(), lambda: change(cancel=True))
    assert not state()["stage"] and seconds() == 3600
