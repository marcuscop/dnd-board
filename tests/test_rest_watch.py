"""SRD 5.2.1 pp. 85, 185, 187. DM-confirmed totals across an attempt."""
import json

from dnd_board import server
from test_cast_payment import checkpoint
from test_lighting import command, fill, grant, item
from test_rest_timing import A, B, prepare, report
from test_sleep import sleep
from test_unarmed_actions import BASE, client, party, room, sheet


def timing():
    return client.get(BASE + "/sheet?playerKey=dm").json()["restTiming"]


def test_activity(monkeypatch):
    prepare()
    assert sleep(actor=A).is_success
    saved = server.save_path(room().id).read_bytes()
    for invalid in ({}, {A: 121}, {A: -1}, {A: True}, {A: 1.5}, {B: 5}, {A: 0, B: 4}):
        assert not report(lightMinutes=invalid).is_success
    assert report("short", lightMinutes={A: 0}).status_code == 400
    assert report(lightMinutes={A: 60}, who=A).status_code == 403
    assert server.save_path(room().id).read_bytes() == saved
    checkpoint(monkeypatch, room(), lambda: report(participants=[A, B], lightMinutes={A: 120, B: 0}))
    event = next(e for e in room().events if e.kind == "restTiming")
    assert "360 min asleep, 120 min light activity" in event.summary
    assert "480 min asleep, 0 min light activity" in event.summary
    assert sheet(1).naturalSleep and not sheet(2).naturalSleep
    assert room().hit_points[A] == room().hit_points[B] == 30


def test_watch_across_interruptions(monkeypatch):
    prepare()
    first = dict(cause="spell", minutes=90, resume=True, participants=[A, B])
    assert report(**first, lightMinutes={A: 91, B: 0}).status_code == 400
    assert report(**first, lightMinutes={A: 85, B: 45}, sequential=True).is_success
    assert not timing()["lightMinutes"]
    for actor in (A, B):
        path = BASE + "/sheet/rest/dice/" + room().pending_rest.diceChoice + "?playerKey=" + actor
        assert client.post(path, json={"resource": None}).is_success
    server.rooms.clear()
    assert timing()["lightMinutes"] == {A: 85, B: 45}
    for value in (84, 116):
        assert report(cause="damage", minutes=30, resume=True, lightMinutes={A: value}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: report(cause="damage", minutes=30, resume=True, lightMinutes={A: 115}))
    assert timing()["lightMinutes"] == {A: 115} and timing()["remaining"] == 480
    assert report(lightMinutes={A: 121}).status_code == 400
    assert report(lightMinutes={A: 0}).status_code == 400
    assert report(lightMinutes={A: 120}).is_success
    assert not timing()["lightMinutes"]
    assert any("480 min asleep, 120 min light activity" in e.summary for e in room().events)


def test_fallback_and_migration():
    prepare()
    assert report(cause="damage", minutes=130, lightMinutes={A: 130}, resume=True).status_code == 400
    assert report(cause="damage", minutes=130, lightMinutes={A: 130}).is_success
    assert room().short_rests_taken == 1 and not timing()["lightMinutes"]
    assert report(cause="damage", minutes=470, resume=True).is_success
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    progress = data["runtime"]["rest_progress"]
    del progress["lightMinutes"], progress["meditationMinutes"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert timing()["remaining"] == 70 and report(lightMinutes={A: 120}).is_success


def test_meditation(monkeypatch):
    prepare()
    room().party.members[0].sheet.race = "Elf"
    room().party.members[1].sheet.race = "Human"
    key = grant("lamp")
    assert fill(key, grant("oil")).is_success and command(key, "externalLight", player="dm").is_success
    assert timing()["meditationOptions"].get(A) == 240
    assert report(meditate=True, participants=[A, B]).status_code == 400
    assert report(meditate=True, lightMinutes={A: 5}).status_code == 400
    assert report(meditate=True, minutes=240, cause="damage").status_code == 400
    assert report("short", meditate=True).status_code == 400
    checkpoint(monkeypatch, room(), lambda: report(meditate=True))
    assert item(key).lamp.seconds == 7200
    assert room().hit_points[A] == 30 and room().hit_points[B] == 6
    assert not sheet(1).naturalSleep and timing()["waitSeconds"][A] == 57600
    assert report(meditate=True).status_code == 400


def test_resumed_meditation(monkeypatch):
    prepare()
    room().party.members[0].sheet.race = "Elf"
    server.save_room_to_disk(room())
    checkpoint(monkeypatch, room(), lambda: report(meditate=True, cause="spell", minutes=90, resume=True))
    assert timing()["remaining"] == 210 and room().short_rests_taken == 1
    assert report().status_code == 400
    assert report(meditate=True).is_success
    assert any("300 min conscious meditation" in e.summary for e in room().events)
    assert timing()["remaining"] == 480
