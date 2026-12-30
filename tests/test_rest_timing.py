"""SRD pp. 185, 187. DM reports elapsed minutes and the interruption."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ToolType
from dnd_board.rules.feats import general_feat_feature
from test_cast_payment import checkpoint
from test_dodge import start
from test_lighting import command, fill, grant, item
from test_rest_counter import REST, read
from test_unarmed_actions import BASE, client, party, room

A, B = "player-1", "player-2"
DIE = dict(sheetId=A, resourceId="hitDieD10", count=1)


def report(kind="long", who="dm", **changes):
    data = dict(revision=room().rest_progress.revision, participants=[A])
    return client.post(REST.replace("dm", who) + kind, json=data | changes)


def prepare():
    room().hit_points = {A: 4, B: 6}
    room().resource_uses = {key: {"secondWind": 0} for key in (A, B)}
    server.save_room_to_disk(room())


@pytest.mark.parametrize("cause", ["damage", "initiative", "spell"])
def test_short_interrupted(monkeypatch, cause):
    prepare()
    checkpoint(monkeypatch, room(), lambda: report("short", cause=cause, minutes=59))
    assert not room().resource_uses[A]["secondWind"] and room().hit_points[A] == 4
    assert not read()["taken"] and not room().rest_progress.interruptions
    assert room().events[-1].kind == "restTiming"
    assert "Hero1" in room().events[-1].summary and "Hero2" not in room().events[-1].summary


@pytest.mark.parametrize("cause", ["damage", "initiative", "spell", "exertion"])
@pytest.mark.parametrize("minutes", [59, 60])
def test_threshold(monkeypatch, cause, minutes):
    prepare()
    checkpoint(monkeypatch, room(), lambda: report(cause=cause, minutes=minutes, resume=True))
    assert read()["taken"] == int(minutes == 60)
    assert room().rest_progress.remaining == 540 - minutes
    assert room().hit_points == {A: 4, B: 6}
    assert room().resource_uses[A]["secondWind"] == int(minutes == 60)
    assert not room().resource_uses[B]["secondWind"]


def test_resume(monkeypatch):
    prepare()
    key = grant("lamp")
    assert fill(key, grant("oil")).is_success and command(key, "externalLight", player="dm").is_success
    assert report(cause="spell", minutes=75, resume=True).is_success
    assert item(key).lamp.seconds == (360 - 75) * 60
    assert report(cause="damage", minutes=25, resume=True).is_success
    assert item(key).lamp.seconds == (360 - 100) * 60
    assert read()["taken"] == 1
    assert report(cause="initiative", minutes=60, resume=True).is_success
    assert read()["taken"] == 2
    state = client.get(BASE + "/sheet?playerKey=" + B).json()["restTiming"]
    assert state["remaining"] == 480 + 180 - 160 and state["interruptions"] == 3
    assert report(participants=[A, B]).status_code == 409
    checkpoint(monkeypatch, room(), report)
    assert not room().rest_progress.interruptions and not read()["taken"]
    assert room().hit_points[A] == 30 and room().hit_points[B] == 6
    assert not item(key).lamp.seconds
    assert report(revision=state["revision"]).status_code == 409


def test_stop(monkeypatch):
    prepare()
    assert report(cause="damage", minutes=60).is_success
    assert read()["taken"] == 1 and not room().rest_progress.interruptions
    assert report(abandon=True).status_code == 400
    assert report(cause="initiative", minutes=0, resume=True).is_success
    assert report("short").status_code == 400
    assert report(abandon=True, participants=["bogus"]).status_code == 400
    assert client.post(REST + "long").status_code == 409
    checkpoint(monkeypatch, room(), lambda: report(abandon=True, participants=[]))
    assert read()["taken"] == 1 and room().hit_points[A] == 4
    assert not room().rest_progress.interruptions and client.post(REST + "long").is_success


def test_denials():
    prepare()
    before = server.save_path(room().id).read_bytes()
    assert report(who=A).status_code == 403
    for fields in [dict(cause="cantrip"), dict(cause="damage", minutes=-1), dict(resume=True),
                   dict(cause="initiative", minutes=480), dict(cause="damage", minutes=1.5),
                   dict(cause="spell", minutes=True), dict(cause="spell"), dict(minutes=5),
                   dict(revision="old"), dict(participants=[]), dict(participants=[A, A]),
                   dict(participants=["missing"]), dict(cause="damage", minutes=59, hitDice=[DIE]),
                   dict(cause="damage", minutes=60, hitDice=[DIE | dict(sheetId=B)])]:
        assert not report(**fields).is_success
    for fields in [dict(cause="exertion"), dict(cause="spell", resume=True), dict(cause="damage", minutes=60)]:
        assert not report("short", **(dict(minutes=1) | fields)).is_success
    assert server.save_path(room().id).read_bytes() == before
    assert not room().rest_progress.minutes and not read()["taken"]
    start()
    assert report(cause="damage", minutes=60).status_code == 409


def test_dice_and_inspiration(monkeypatch):
    prepare()
    room().resource_uses[A]["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 4)
    path = server.save_path(room().id)
    saved = path.read_bytes()

    def pause():
        response = report(cause="damage", minutes=90, resume=True, hitDice=[DIE])
        assert response.is_success, response.text
        assert room().hit_points[A] == 4 and not read()["taken"] and not room().rest_progress.minutes
        assert report().status_code == 409 and path.read_bytes() == saved
        return BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=" + A

    url = pause()
    server.rooms.clear()
    assert client.post(url).status_code == 404
    url = pause()
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert room().hit_points[A] == 8 and read()["taken"] == 1
    assert room().rest_progress.remaining == 450
    assert client.post(url).status_code == 404


def test_grant(monkeypatch):
    prepare()
    room().tokens["player-3"].name = "Hero2"
    room().party.members[2].name = "Hero2"
    musician = room().party.members[0].sheet
    musician.feats = [general_feat_feature("musician")]
    musician.proficiencies = [ToolType.LUTE.value]
    server.save_room_to_disk(room())
    response = report(cause="spell", minutes=60, resume=True, participants=[A])
    prompt, = response.json()["pendingRestPrompts"]
    assert {t["name"] for t in prompt["targets"]} == {"Hero2 (player-2)", "Hero2 (player-3)"}
    assert not read()["taken"] and not room().rest_progress.minutes
    url = BASE + "/sheet/rest/prompts/" + prompt["id"] + "/respond?playerKey=" + A
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={"targetSheetIds": [B]}))
    assert room().resource_uses[B]["heroicInspiration"] == 1 and read()["taken"] == 1
    assert not room().resource_uses[B]["secondWind"]
    assert room().rest_progress.interruptions == 1 and room().rest_progress.remaining == 480


@pytest.mark.parametrize("kind", ["long", "short"])
def test_knockout_interrupted(monkeypatch, kind):
    from dnd_board.rules.dying import Knockout
    from dnd_board.character_sheet import ConditionType as C
    for key in (A, B):
        room().hit_points[key] = 1
        room().condition_overrides[key] = [C.UNCONSCIOUS, C.PRONE]
        room().knockouts[key] = Knockout(addedUnconscious=True)
    server.save_room_to_disk(room())
    checkpoint(monkeypatch, room(), lambda: report(kind, cause="initiative", minutes=30))
    assert not room().knockouts[A].resting and room().knockouts[B].resting
    assert client.post(REST + "short").is_success
    assert A in room().knockouts and B not in room().knockouts
    assert C.UNCONSCIOUS in room().condition_overrides[A]
