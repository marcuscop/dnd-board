"""SRD pp. 17, 184–187. Confirm the original hour once, independently of sleep."""
from dnd_board import server
from dnd_board.character_sheet import ConditionType as C, RestType
from dnd_board.rules.shared.effects import RestEffect
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, advance, start
from test_elapsed import add, seconds
from test_first_aid import A, B, aid
from test_knockout import card, choose, hit, knock, setup
from test_rest_timing import report
from test_sleep import sleep
from test_unarmed_actions import BASE, client, party, room, sheet


def finish(elapsed, **changes):
    return report("short", participants=[B], knockoutSeconds=elapsed, **changes)


def test_balance(monkeypatch):
    assert add(5).is_success
    knock()
    start()
    assert advance().is_success and advance().is_success
    assert client.delete(ENCOUNTER + "?playerKey=dm").is_success
    checkpoint(monkeypatch, room(), lambda: add(59))
    server.rooms.clear()
    assert sheet().knockout.restSeconds == 3546
    revision = room().rest_progress.revision
    assert finish(3546, who=A).status_code == 403
    assert finish(3540).status_code == 409
    assert report("short", participants=[A, B], knockoutSeconds=3546).status_code == 409
    assert report("long", participants=[B], knockoutSeconds=3546).status_code == 400
    assert finish(3546, cause="damage", minutes=59).status_code == 400
    assert finish(3546, mountsRested=True).status_code == 400
    assert seconds() == 3846 and not room().short_rests_taken
    checkpoint(monkeypatch, room(), lambda: finish(3546))
    assert finish(3546, revision=revision).status_code == 409
    server.rooms.clear()
    assert seconds() == 3900 and room().short_rests_taken == 1
    assert sheet().conditions == [C.PRONE] and room().hit_points[B] == 1
    assert any("54 s added" in event.summary for event in room().events)


def test_overlap(monkeypatch):
    assert sleep(actor=B).is_success
    proposal = hit().json()["proposal"]
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"withinFiveFeet": True}).is_success
    assert choose().is_success
    assert report("short").is_success and add(2).is_success
    assert sheet().knockout.restSeconds == 3600
    checkpoint(monkeypatch, room(), lambda: finish(3600))
    server.rooms.clear()
    assert seconds() == 3720 and sheet().naturalSleep and not sheet().knockout
    assert C.UNCONSCIOUS in sheet().conditions
    assert sleep(False, actor=B).is_success and sheet().conditions == [C.PRONE]


def test_benefits(monkeypatch):
    knock()
    assert add(30).is_success
    checkpoint(monkeypatch, room(), card(RestEffect(RestType.SHORT_REST)))
    assert sheet().knockoutResting and sheet().knockout.restSeconds == 1800
    assert seconds() == 1800 and not room().short_rests_taken
    assert aid().is_success and finish(1800).status_code == 409


def test_stopped():
    knock()
    assert add(15).is_success
    assert report("short", participants=[B], cause="spell", minutes=0).is_success
    assert add(45).is_success and sheet().knockoutResting is False
    assert finish(900).status_code == 409
    assert report("short", participants=[B]).is_success
    assert sheet().knockoutResting is False and C.UNCONSCIOUS in sheet().conditions


def test_last_round(monkeypatch):
    from dnd_board.application.campaign_state import GroundPatch
    from dnd_board.character_sheet import DamageCoating, DamageType
    knock()
    start()
    for _ in range(18):
        assert advance().is_success
    assert client.delete(ENCOUNTER + "?playerKey=dm").is_success
    assert add(59).is_success
    room().ground_oil["pool"] = GroundPatch("v1", "Steps", lit=True)
    room().coatings[A] = DamageCoating("v2", A, 10, "Oil", DamageType.FIRE, 5)
    server.save_room_to_disk(room())
    checkpoint(monkeypatch, room(), lambda: finish(3594))
    server.rooms.clear()
    assert room().ground_oil["pool"].remaining == 1 and room().coatings[A].turns == 9
    assert add(1).is_success and not room().ground_oil and not room().coatings
