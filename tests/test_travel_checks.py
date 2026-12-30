"""SRD 5.2.1 pp. 12, 192, 195. Travel Terrain."""
import pytest

from dnd_board import server
from dnd_board.rules.journey import TERRAIN, Terrain
from test_cast_payment import checkpoint
from test_journey import begin, change, state
from test_lighting import grant
from test_precipitation import weather
from test_unarmed_actions import BASE, client, party, room

A, B = "player-1", "player-2"


def check(name="Forage", actor=A, **updates):
    params = dict(playerKey=actor, ability="wisdom", skill="perception" if name == "Search" else "survival",
                  travelTask=name, revision=room().rest_progress.revision)
    return client.post(BASE + "/sheet/" + actor + "/rolls/ability-check", params=params | updates)


def distance(who="dm", revision=None):
    return client.post(BASE + "/journey/distance", params=dict(
        playerKey=who, revision=revision or room().rest_progress.revision))


def test_table():
    assert set(TERRAIN) == set(Terrain)
    assert {str(key): (row.distance, *row.checks().values()) for key, row in TERRAIN.items()} == {
        "Waterborne": ("6d6 × 10 ft", 15, 10, 15),
        "Arctic": ("6d6 × 10 ft", 20, 10, 10), "Coastal": ("2d10 × 10 ft", 10, 5, 15),
        "Desert": ("6d6 × 10 ft", 20, 10, 10), "Forest": ("2d8 × 10 ft", 10, 15, 15),
        "Grassland": ("6d6 × 10 ft", 15, 5, 15), "Hill": ("2d10 × 10 ft", 15, 10, 15),
        "Mountain": ("4d10 × 10 ft", 20, 15, 20), "Swamp": ("2d8 × 10 ft", 10, 15, 20),
        "Underdark": ("2d6 × 10 ft", 20, 10, 20), "Urban": ("2d6 × 10 ft", 20, 15, 15),
    }


def test_distance(monkeypatch):
    assert distance().status_code == 409
    assert begin(terrain="Mountain", pace="Normal", road=True, mounted=True).is_success
    assert distance(A).status_code == 403 and distance(revision="old").status_code == 409
    assert not state()["encounterDistance"]
    before = server.save_path(room().id).read_bytes()
    faces = iter([1, 4, 8, 10])
    def draw(low, high):
        assert (low, high) == (1, 10)
        return next(faces)
    monkeypatch.setattr("random.randint", draw)
    assert distance().json() == {"dice": [1, 4, 8, 10], "feet": 230}
    assert not room().encounter and server.save_path(room().id).read_bytes() == before


def test_stage():
    assert check().status_code == 409
    assert begin().is_success
    rev = state()["revision"]
    sheets = client.get(BASE + "/sheet?playerKey=dm").json()["sheets"]
    assert [s["id"] for s in sheets if s.get("travelChecks")] == [A]
    assert check(actor=B).status_code == 409
    for bad in [dict(ability="dexterity"), dict(skill="perception"), dict(difficultyClass=5),
                dict(task=1), dict(mapItem="map", wayfinding=True), dict(skill=["survival","nature"])]:
        assert check(**bad).status_code == 400
    assert change(cancel=True).is_success and begin().is_success
    assert check(revision=rev).status_code == 409


@pytest.mark.parametrize("task,dc", [("Forage", 15), ("Navigate", 5), ("Search", 15)])
def test_threshold(monkeypatch, task, dc):
    assert begin().is_success
    for face in [dc-1, dc]:
        monkeypatch.setattr("random.randint", lambda *_: face)
        roll = check(task).json()["roll"]
        assert roll["testDifficultyClass"] == dc and roll["testSucceeded"] == (face == dc)
        assert f"Grassland · {task}" in roll["label"]
        assert roll["d20Disadvantage"] and len(roll["dice"]) == 2


def test_weather():
    assert begin(terrain="Swamp", pace="Slow").is_success and weather().is_success
    roll = check("Search", lightlyObscured=True).json()["roll"]
    assert roll["testDifficultyClass"] == 20 and len(roll["dice"]) == 1
    assert roll["d20Advantage"] and roll["d20Disadvantage"]
    forage = check().json()["roll"]
    assert forage["testDifficultyClass"] == 10 and forage["d20Advantage"] and not forage["d20Disadvantage"]


def test_review(monkeypatch):
    key = grant("map")
    assert begin(terrain="Forest", pace="Normal").is_success
    assert client.post(BASE+"/action-policy?playerKey=dm&policy=approval").is_success
    proposal = check("Navigate", mapItem=key, wayfinding=True).json()["proposal"]
    assert "Forest · Navigate" in proposal["label"] and "DC 15" in proposal["label"]
    assert change(cancel=True).status_code == 409
    monkeypatch.setattr("random.randint", lambda *_: 10)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert sum("Forest · Navigate" in e.summary and "Map +5" in e.summary for e in room().events) == 1
    assert not client.post(url, json={}).is_success


def test_automatic(monkeypatch):
    assert begin().is_success
    checkpoint(monkeypatch, room(), check)
    assert sum("Grassland · Forage" in e.summary for e in room().events) == 1


def test_inspiration(monkeypatch):
    room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    assert begin(terrain="Urban", pace="Normal").is_success
    monkeypatch.setattr("random.randint", lambda *_: 2)
    result = check("Search").json()["inspiration"]
    assert change(cancel=True).status_code == 409
    path = BASE + "/inspiration/" + result["id"] + "?playerKey=player-1&dieIndex=0"
    monkeypatch.setattr("random.randint", lambda *_: 15)
    checkpoint(monkeypatch, room(), lambda: client.post(path))
    assert not client.post(path).is_success
    assert sum("Urban · Search" in e.summary for e in room().events) == 1
    assert room().resource_uses[A]["heroicInspiration"] == 0
