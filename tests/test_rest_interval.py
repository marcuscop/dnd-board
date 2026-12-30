"""SRD 5.2.1 pp. 13, 185. A creature waits from completion to the next start."""
import json

from dnd_board import server
from test_cast_payment import checkpoint
from test_dodge import advance, start
from test_first_aid import hp
from test_lighting import command, fill, grant, item
from test_rest_counter import REST
from test_rest_timing import A, B, prepare, report
from test_unarmed_actions import BASE, client, party, room


def correct(minutes, participants=(A,), player="dm", revision=None):
    return client.post(f"{BASE}/sheet/rest/interval?playerKey={player}", json={
        "revision": revision or room().rest_progress.revision,
        "participants": participants, "elapsedMinutes": minutes,
    })


def waits():
    return client.get(BASE + "/sheet?playerKey=" + B).json()["restTiming"]["waitSeconds"]


def test_interval(monkeypatch):
    prepare()
    checkpoint(monkeypatch, room(), report)
    assert waits() == {A: 57600}
    before = server.save_path(room().id).read_bytes()
    for request in (lambda: report(), lambda: report(participants=[A, B]),
                    lambda: report(minutes=90, cause="damage", resume=True),
                    lambda: client.post(REST + "long")):
        assert request().status_code == 400
    assert before == server.save_path(room().id).read_bytes()
    assert report(participants=[B]).is_success
    assert waits() == {A: 28800, B: 57600}
    assert room().hit_points[B] == 30
    assert report("short", participants=[B]).is_success
    assert waits() == {A: 25200, B: 54000}
    assert correct(959).is_success and report().status_code == 400
    checkpoint(monkeypatch, room(), lambda: report("short", cause="spell", minutes=1))
    assert waits() == {B: 53940}
    assert report().is_success and waits() == {A: 57600, B: 25140}


def test_corrections(monkeypatch):
    prepare()
    lamp = grant("lamp")
    assert fill(lamp, grant("oil")).is_success and command(lamp, "externalLight", player="dm").is_success
    revision = room().rest_progress.revision
    assert correct(0, player=A).status_code == 403
    for bad in (-1, 961, 1.5, True, "30"):
        assert not correct(bad).is_success
    for invalid in ([], [A, A], ["missing", B]):
        assert correct(7, invalid).status_code == 400
    assert not waits()
    checkpoint(monkeypatch, room(), lambda: correct(0, [A, B]))
    assert waits() == {A: 57600, B: 57600}
    assert room().hit_points == {A: 4, B: 6} and room().resource_uses[A]["secondWind"] == 0
    assert correct(960, revision=revision).status_code == 409
    assert report(revision=revision).status_code == 409
    assert correct(960).is_success and waits() == {B: 57600}
    assert item(lamp).lamp.seconds == 21600
    assert room().events[-1].kind == "restTiming" and "960 min" in room().events[-1].summary
    assert "Hero1" in room().events[-1].summary and "Hero2" not in room().events[-1].summary
    assert report().is_success


def test_interrupted(monkeypatch):
    prepare()
    assert correct(0, [B]).is_success
    assert report(cause="initiative", minutes=60, resume=True, sequential=True).is_success
    assert waits() == {B: 57600} and correct(960, [B]).status_code == 409
    path = BASE + "/sheet/rest/dice/" + room().pending_rest.diceChoice + "?playerKey=" + A
    checkpoint(monkeypatch, room(), lambda: client.post(path, json={"resource": None}))
    assert waits() == {B: 54000}
    assert correct(960, [B]).status_code == 409
    assert report(abandon=True, participants=[]).is_success and waits() == {B: 54000}
    assert report(cause="damage", minutes=30, resume=True).is_success
    assert waits() == {B: 52200}
    checkpoint(monkeypatch, room(), report)
    assert waits() == {A: 57600, B: 21600}


def test_round(monkeypatch):
    assert correct(959).is_success
    start()
    assert correct(960).status_code == 409
    assert advance().is_success and waits() == {A: 60}
    checkpoint(monkeypatch, room(), advance)
    assert waits() == {A: 54}


def test_older_save():
    assert client.post(REST + "long").is_success
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    assert data["runtime"]["rest_progress"].pop("waitSeconds")[A] == 57600
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert waits() == {}
    assert client.post(REST + "long").is_success
    assert waits()[A] == waits()[B] == 57600


def test_no_participants():
    assert correct(0, [A, B]).is_success
    for key in (A, B, "player-3"):
        assert hp(0, key).is_success
    before = server.save_path(room().id).read_bytes()
    for kind in ("short", "long"):
        assert client.post(REST + kind).status_code == 409
        assert report(kind).status_code == 409
    assert waits() == {A: 57600, B: 57600}
    assert not room().short_rests_taken and server.save_path(room().id).read_bytes() == before
