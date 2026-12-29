"""SRD 5.2.1 pp. 30, 51–52. Resolve Initiative and all related dice atomically."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, ConditionType
from dnd_board.rules.dying import DeathSaves, Knockout
from test_cast_payment import checkpoint
from test_circumstance import fixed
from test_dodge import start, turn
from test_initiative_features import A, B, ROLL
from test_unarmed_actions import BASE, client, party, room, sheet

RAGE = "&recover=player-1/persistentRage"
FOCUS = "&recover=player-2/uncannyMetabolism"
TABLE = dict(tableTotals={A: 4, B: 12}, rolled=[A, B])
REST = BASE + "/sheet/rest?playerKey=dm&rest="


def prepare(barbarian=15, monk=15, focus=1, rage=1, hp=5):
    for member, kind, level in zip(room().party.members, (ClassType.BARBARIAN, ClassType.MONK), (barbarian, monk)):
        member.sheet.classes = [CharacterClassLevel(kind, level)]
        if level < 20:
            member.sheet.classes.append(CharacterClassLevel(ClassType.FIGHTER, 20-level))
    room().resource_uses[A] = {"rage": rage}
    room().resource_uses[B] = {"focusPoints": focus}
    room().hit_points[B] = hp
    room().temporary_hit_points[B] = 4
    server.save_room_to_disk(room())
    server.rooms.clear()


def monk_sheet():
    return next(actor for actor in server.all_room_sheets(room()) if actor.id == B)


def state():
    pools = {r.id: r.currentUses for i in (1, 2) for r in sheet(i).resources}
    return (pools["rage"], pools["persistentRage"], pools["focusPoints"],
            pools["uncannyMetabolism"], monk_sheet().hp.current)


def test_rage_and_lockout(monkeypatch):
    prepare()
    assert client.post(ROLL + "&fixed=true", json=[A, B]).is_success
    assert state() == (1, 1, 1, 1, 5)
    checkpoint(monkeypatch, room(), lambda: client.post(ROLL + RAGE + FOCUS, json=[A, B]))
    assert state()[:4] == (5, 0, 15, 0)
    assert 21 <= state()[-1] <= 30
    assert monk_sheet().hp.temporary == 4
    for actor, tracker in ((A, "rage"), (B, "focusPoints")):
        assert client.post(f"{BASE}/sheet/{actor}/resources/{tracker}?playerKey=dm&currentUses=0").is_success
    for option in (RAGE, FOCUS):
        assert client.post(ROLL + option, json=TABLE).status_code == 400
    assert client.post(ROLL, json=TABLE).is_success
    assert state()[:4] == (0, 0, 4, 0)
    assert client.post(REST + "short").is_success
    assert state()[:4] == (1, 0, 15, 0)
    assert client.post(REST + "long").is_success
    server.rooms.clear()
    assert state()[:4] == (5, 1, 15, 1)


@pytest.mark.parametrize("monk,focus,after", [(14, 0, 0), (15, 0, 4), (15, 3, 4), (15, 4, 4), (20, 7, 7)])
def test_perfect_focus(monk, focus, after):
    prepare(monk=monk, focus=focus)
    assert client.post(ROLL, json=TABLE | {"rolled": [A]}).is_success
    assert state() == (1, 1, focus, 1, 5)
    results = client.post(ROLL, json=TABLE).json()["initiatives"]
    assert ("recovered" in results[1]) == (focus < after)
    server.rooms.clear()
    assert state() == (1, 1, after, 1, 5)


@pytest.mark.parametrize("level,sides", [(2, 6), (4, 6), (5, 8), (10, 8), (11, 10), (16, 10), (17, 12), (20, 12)])
def test_healing(monkeypatch, level, sides):
    prepare(monk=level)
    monkeypatch.setattr("random.randint", lambda low, high: high)
    result = client.post(ROLL + FOCUS, json=TABLE).json()["initiatives"][1]
    assert f"d{sides} rolled {sides} + {level}" in result["recovered"][1]
    server.rooms.clear()
    assert state() == (1, 1, level, 0, min(30, 5 + level + sides))
    assert monk_sheet().hp.temporary == 4


def test_denials(monkeypatch):
    prepare()
    monkeypatch.setattr("random.randint", lambda *_: pytest.fail("denial should precede rolling"))
    for query, body in [(RAGE + RAGE, [A]), (RAGE, [B]), (FOCUS, TABLE | {"rolled": [A]}),
                        (FOCUS + "&fixed=true", [B]), ("&recover=player-2/persistentRage", [B])]:
        assert client.post(ROLL + query, json=body).status_code == 400
    assert client.post(ROLL.replace("=dm", "=" + B) + FOCUS, json=TABLE).status_code == 403
    assert state() == (1, 1, 1, 1, 5)
    prepare(barbarian=14, monk=1)
    for query in (FOCUS, RAGE):
        assert client.post(ROLL + query, json=TABLE).status_code == 400
    prepare(focus=15, rage=5)
    for query in (FOCUS, RAGE):
        assert client.post(ROLL + query, json=TABLE).status_code == 400


def test_reroll_checkpoint(monkeypatch):
    prepare()
    assert client.post(BASE + "/sheet/player-2/inspiration-award?playerKey=dm").is_success
    fixed(monkeypatch, 8, 2, 7)
    choice = client.post(ROLL + FOCUS, json=[B]).json()["inspiration"]
    assert state() == (1, 1, 1, 1, 5)
    kept = client.post(BASE + "/inspiration/" + choice["id"] + "?playerKey=dm").json()["inspiration"]
    assert kept["label"] == "Uncanny Metabolism"
    assert state() == (1, 1, 1, 1, 5)
    url = BASE + "/inspiration/" + kept["id"] + "?playerKey=" + B + "&dieIndex=0"
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert state() == (1, 1, 15, 0, 27)
    assert room().resource_uses[B]["heroicInspiration"] == 0


@pytest.mark.parametrize("mode", ["dying", "knockout", "independent", "dead", "full"])
def test_health(monkeypatch, mode):
    prepare(hp=30 if mode == "full" else 1 if mode == "knockout" else 0)
    if mode != "full":
        room().condition_overrides[B] = [ConditionType.DEAD if mode == "dead" else ConditionType.UNCONSCIOUS]
    if mode == "knockout":
        room().knockouts[B] = Knockout(True)
    if mode in ("dying", "knockout", "independent"):
        room().party.members[1].sheet.conditions = [ConditionType.UNCONSCIOUS]
    if mode in ("dying", "independent"):
        room().death_saves[B] = DeathSaves(1, 2, addedUnconscious=mode == "dying")
    server.save_room_to_disk(room())
    if mode == "dead":
        assert client.post(ROLL + FOCUS, json=TABLE).status_code == 400
        assert state() == (1, 1, 1, 1, 0)
        return
    checkpoint(monkeypatch, room(), lambda: client.post(ROLL + FOCUS, json=TABLE))
    assert state()[2:4] == (15, 0) and monk_sheet().hp.current > 0
    assert B not in room().death_saves and B not in room().knockouts
    assert (ConditionType.UNCONSCIOUS in sheet(2).conditions) == (mode == "independent")
    assert client.post(BASE + "/sheet/player-2/level?playerKey=dm&delta=-1&className=fighter").is_success
    server.rooms.clear()
    assert (ConditionType.UNCONSCIOUS in sheet(2).conditions) == (mode == "independent")
    assert state()[3] == 0


def test_blocked_healing():
    prepare()
    start()
    first, *others = room().encounter.participantStates
    room().encounter = replace(room().encounter, participantStates=[
        replace(first, healingBlockedNextTurn=(B,)), *others])
    assert client.post(ROLL + FOCUS, json=[B]).status_code == 409
    result = client.post(ROLL + FOCUS + "&turnId=" + turn(), json=[B]).json()
    assert "healing blocked" in result["initiatives"][0]["recovered"][1]
    server.rooms.clear()
    assert state() == (1, 1, 15, 0, 5)


def test_combined_choices(monkeypatch):
    prepare()
    actor = room().party.members[0]
    actor.sheet.classes = [CharacterClassLevel(ClassType.BARBARIAN, 15), CharacterClassLevel(ClassType.MONK, 5)]
    room().resource_uses[A]["focusPoints"] = 0
    room().hit_points[A] = 1
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert client.post(BASE + "/sheet/player-2/inspiration-award?playerKey=dm").is_success
    fixed(monkeypatch, 8, 3)
    choice = client.post(ROLL + RAGE + FOCUS + "&recover=player-1/uncannyMetabolism", json=TABLE).json()["inspiration"]
    assert room().hit_points[A] == 1 and room().resource_uses[A]["rage"] == 1
    assert client.post(BASE + "/inspiration/" + choice["id"] + "?playerKey=" + A).status_code == 403
    result = client.post(BASE + "/inspiration/" + choice["id"] + "?playerKey=dm").json()
    assert len(result["initiatives"][0]["recovered"]) == 4
    server.rooms.clear()
    assert room().hit_points[A] == 14 and room().hit_points[B] == 23
    assert room().resource_uses[A]["focusPoints"] == 5 and room().resource_uses[A]["rage"] == 5
    assert room().resource_uses[A]["persistentRage"] == room().resource_uses[A]["uncannyMetabolism"] == 0
    assert room().resource_uses[B]["heroicInspiration"] == 1


def test_increased_maximum(monkeypatch):
    from dnd_board.application.room_state import ActiveMaxHitPointIncrease
    from dnd_board.character_sheet import RollSource, SheetSectionType

    prepare(hp=18)
    source = RollSource(SheetSectionType.ABILITY_SCORES, B, "roll")
    room().max_hit_point_increases[B] = [ActiveMaxHitPointIncrease(10, source, "Aid")]
    server.save_room_to_disk(room())
    fixed(monkeypatch, 10)
    assert client.post(ROLL + FOCUS, json=TABLE).is_success
    server.rooms.clear()
    hp = client.get(BASE + "/sheet/player-2?playerKey=player-2").json()["sheet"]["hp"]
    assert hp["current"] == hp["max"] == room().hit_points[B] == 40


def test_correction_publishes_sheet_after_save(monkeypatch):
    prepare()
    published = []

    async def publish(active):
        published.append(active.resource_uses[B]["focusPoints"])

    monkeypatch.setattr(server, "broadcast_sheet_state", publish)
    url = BASE + "/sheet/player-2/resources/focusPoints?currentUses=0&playerKey=dm"
    with monkeypatch.context() as patch:
        def fail(*_):
            raise OSError("disk full")

        patch.setattr(server, "write_room_save", fail)
        assert client.post(url).status_code == 503
    assert not published and state()[2] == 1
    assert client.post(url).is_success
    assert published == [0]
    server.rooms.clear()
    assert state()[2] == 0
