"""SRD pp. 12 and 192. Overland stages share the campaign clock."""
import pytest

from dnd_board import server
from dnd_board.rules.journey import Pace, Stage, Terrain, Unit
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, ORDER, start
from test_elapsed import add, seconds
from test_navigation import survival
from test_rest_timing import A, B, report
from test_unarmed_actions import BASE, client, party, room, sheet


def change(who="dm", **data):
    return client.post(BASE + "/journey?playerKey=" + who, json={"revision": room().rest_progress.revision} | data)


def begin(**args):
    return change(**(dict(terrain="Grassland", pace="Fast", participants=[A]) | args))


def state():
    return client.get(BASE + "/sheet?playerKey=" + B).json()["restTiming"]


@pytest.mark.parametrize("pace,distances", [("Fast", (400, 4, 30)), ("Normal", (300, 3, 24)), ("Slow", (200, 2, 18))])
def test_rates(pace, distances):
    total = 0
    for unit, duration, distance in zip(Unit, (1, 60, 480), distances, strict=True):
        if total:
            assert change(newDay=True).is_success
        assert begin(pace=pace).is_success
        assert state()["stage"]["pace"] == pace
        assert seconds() == total
        result = change(unit=unit, count=1)
        assert f"{distance} {'ft' if duration == 1 else 'mi'}" in result.json()["summary"]
        total += duration * 60
        assert seconds() == total and not state()["stage"]


def test_route():
    for terrain in Terrain:
        def cap(**options):
            return Stage((A,), terrain, Pace.FAST, **options).maximum()
        if terrain == Terrain.WATERBORNE:
            assert cap() is None
            continue
        assert cap(halfSpeed=True, bypass=True, road=True) == Pace.SLOW
        assert cap(bypass=True) == Pace.FAST
        slow = terrain in (Terrain.MOUNTAIN, Terrain.SWAMP)
        assert cap() == (Pace.SLOW if slow else Pace.FAST if terrain == Terrain.GRASSLAND else Pace.NORMAL)
        assert cap(road=True) == (Pace.NORMAL if slow or terrain == Terrain.ARCTIC else Pace.FAST)
    assert begin(terrain="Arctic").status_code == 400
    assert begin(terrain="Arctic", equipped=True).is_success
    assert change(cancel=True).is_success
    assert begin(terrain="Mountain", pace="Normal").status_code == 400
    assert begin(terrain="Mountain", pace="Normal", road=True).is_success


def test_stage(monkeypatch):
    assert begin(who=A).status_code == 403
    for bad in (dict(participants=[]), dict(participants=[A,A]), dict(participants=["unknown"]),
                dict(terrain="Waterborne"), dict(halfSpeed=True), dict(road=1), dict(pace="rapid")):
        assert not begin(**bad).is_success
    assert change(cancel=True).status_code == 409
    checkpoint(monkeypatch, room(), begin)
    assert begin().status_code == 409
    assert not report("short").is_success and add(1).status_code == 409
    assert client.post(ENCOUNTER + "?playerKey=dm", json=ORDER).status_code == 409
    assert change(who=B, cancel=True).status_code == 403
    assert not change(cancel=False).is_success
    for count in (0, -1, True, 1.2, 9):
        assert not change(unit="hour", count=count).is_success
    checkpoint(monkeypatch, room(), lambda: change(cancel=True))
    assert not seconds() and not state()["stage"]
    assert report(cause="damage", minutes=30, resume=True).is_success
    assert begin().status_code == 409
    assert report(abandon=True, participants=[]).is_success
    start()
    assert begin().status_code == 409


@pytest.mark.parametrize("rest", ["short", "long"])
def test_mounts(monkeypatch, rest):
    assert begin(mounted=True).is_success
    assert not change(unit="day", count=1).is_success
    assert not change(unit="hour", count=2).is_success
    revision = state()["revision"]
    def finish():
        return change(revision=revision, unit="minute", count=20)
    checkpoint(monkeypatch, room(), finish)
    assert finish().status_code == 409
    assert "16000 ft" in room().events[-1].summary
    assert seconds() == 1200 and state()["mountMinutes"] == 40
    assert begin(mounted=True).is_success
    assert len(state()["rates"]) == 1
    assert not change(unit="minute", count=41).is_success
    assert change(unit="minute", count=40).is_success
    assert seconds() == 3600 and not state()["mountMinutes"]
    assert not report(rest, cause="damage", minutes=1, mountsRested=True).is_success
    assert report("short").is_success and not begin(mounted=True).is_success
    checkpoint(monkeypatch, room(), lambda: report(rest, mountsRested=True))
    assert state()["mountMinutes"] == 60 and begin(mounted=True).is_success
    assert "8 mi" in change(unit="hour", count=1).json()["summary"]


@pytest.mark.parametrize("pace,wis,dex", [("Fast",-1,-1), ("Normal",0,-1), ("Slow",1,0)])
def test_checks(pace, wis, dex):
    assert begin(pace=pace).is_success
    assert sheet(1).passiveChecks["perception"] == 10 + 5 * wis
    assert sheet(2).passiveChecks["perception"] == 10
    for ability, skill, mode in [("wisdom","perception",wis), ("wisdom","survival",wis),
                                 ("dexterity","stealth",dex), ("dexterity","survival",0), ("wisdom","insight",0)]:
        roll = survival(ability=ability, skill=skill).json()["roll"]
        assert len(roll["dice"]) == 1 + abs(mode)
        assert bool(roll["d20Advantage"]) == (mode > 0)
        assert bool(roll["d20Disadvantage"]) == (mode < 0)
        assert ("Travel pace" in roll["label"]) == bool(mode)
    other = client.post(BASE+f"/sheet/{B}/rolls/ability-check?playerKey={B}&ability=wisdom&skill=survival")
    assert len(other.json()["roll"]["dice"]) == 1
    assert change(cancel=True).is_success
    assert len(survival().json()["roll"]["dice"]) == 1
    assert sheet(1).passiveChecks["perception"] == 10


def test_passive():
    from test_held_gear import OFF, SHIELD, setup
    setup((SHIELD, OFF, None))
    assert begin(pace="Slow").is_success
    assert sheet(1).passiveChecks["perception"] == 15
    assert change(cancel=True).is_success and begin().is_success
    assert sheet(1).passiveChecks["perception"] == 10
    assert len(survival(skill="perception").json()["roll"]["dice"]) == 1


def test_review():
    assert begin().is_success
    assert client.post(BASE+"/sheet/player-1/circumstance?playerKey=dm&test=abilityCheck&mode=advantage").is_success
    assert client.post(BASE+"/action-policy?playerKey=dm&policy=approval").is_success
    proposal = survival().json()["proposal"]
    assert change(cancel=True).status_code == 409
    result = client.post(BASE+"/proposals/"+proposal["id"]+"/approve?playerKey=dm", json={})
    assert result.is_success
    roll = room().roll_history[-1].roll
    assert roll.d20Advantage and roll.d20Disadvantage and len(roll.dice) == 1
    assert change(cancel=True).is_success


def test_migration():
    import json
    path = server.save_path(room().id)
    data = json.loads(path.read_text())
    progress = data["runtime"]["rest_progress"]
    del progress["stage"], progress["mountMinutes"]
    path.write_text(json.dumps(data))
    server.rooms.clear()
    assert not state()["stage"] and state()["mountMinutes"] == 60
    assert begin(mounted=True).is_success
    server.rooms.clear()
    assert state()["stage"]["participants"] == [A]
    assert survival().json()["roll"]["d20Disadvantage"]
    assert change(unit="hour", count=1).is_success
