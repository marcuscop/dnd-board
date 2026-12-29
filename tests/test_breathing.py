"""SRD 5.2.1 pp. 13, 181, 189. Breath and the source of Exhaustion survive reload."""
from dataclasses import replace

import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C, MovementRate, SpeedMode, exhaustion_d20_modifier_breakdown
from test_cast_payment import checkpoint
from test_dodge import FIRST, ENCOUNTER, ORDER, start, advance
from test_unarmed_actions import BASE, client, party, room, sheet
from test_underwater import water

A, B = "player-1", "player-2"


def air(action, actor=A, **params):
    state = room().breathing.get(actor)
    args = dict(playerKey="dm", action=action)
    if state:
        args["revision"] = state.revision
    return client.post(BASE + "/sheet/" + actor + "/breathing", params=args | params)


def level(n):
    return client.post(FIRST + "/exhaustion?playerKey=dm&level=" + str(n))


@pytest.mark.parametrize("score,rounds", [(3, 5), (9, 5), (10, 10), (11, 10), (14, 30)])
def test_duration(score, rounds):
    member = room().party.members[0]
    member.abilityScores = replace(member.abilityScores, constitution=score)
    server.save_room_to_disk(room())
    assert air("hold").is_success and sheet(1).breathing.remaining == rounds
    assert air("elapse", rounds=rounds).is_success
    assert sheet(1).breathing.remaining == sheet(1).exhaustionLevel == 0
    assert air("elapse").is_success
    assert sheet(1).exhaustionLevel == sheet(1).breathing.levels == 1


def test_control(monkeypatch):
    assert air("hold", playerKey=A).status_code == 403
    assert air("resume").status_code == air("elapse").status_code == 409
    assert water(target=FIRST).is_success and not sheet(1).breathing
    checkpoint(monkeypatch, room(), lambda: air("hold"))
    stale = sheet(1).breathing.revision
    assert air("hold").status_code == air("elapse", rounds=0).status_code == 409
    checkpoint(monkeypatch, room(), lambda: air("elapse", rounds=9))
    assert sheet(1).breathing.remaining == 1
    assert air("resume", revision=stale).status_code == 409
    assert water(False, target=FIRST).is_success and sheet(1).breathing
    start()
    assert air("elapse").status_code == 409
    checkpoint(monkeypatch, room(), advance)
    assert sheet(1).breathing.remaining == sheet(1).exhaustionLevel == 0
    assert advance().is_success and sheet(1).exhaustionLevel == 0
    checkpoint(monkeypatch, room(), advance)
    assert sheet(1).exhaustionLevel == 1
    checkpoint(monkeypatch, room(), lambda: air("resume"))
    assert not sheet(1).breathing and not sheet(1).exhaustionLevel


def test_choking(monkeypatch):
    room().party.members[0].sheet.specialSpeeds = [MovementRate(SpeedMode.SWIM, 20)]
    server.save_room_to_disk(room())
    assert level(2).is_success and air("hold").is_success
    start()
    checkpoint(monkeypatch, room(), lambda: air("choke"))
    assert air("choke").status_code == air("hold").status_code == 409
    checkpoint(monkeypatch, room(), advance)
    actor = sheet(1)
    assert actor.exhaustionLevel == 3 and actor.breathing.levels == 1
    assert actor.speed == 15 and actor.specialSpeeds[0].feet == 5
    assert exhaustion_d20_modifier_breakdown(actor)[0].value == -6
    assert advance().is_success and advance().is_success
    assert sheet(1).breathing.levels == 2
    checkpoint(monkeypatch, room(), lambda: air("resume"))
    assert sheet(1).exhaustionLevel == 2 and sheet(1).speed == 20
    assert C.EXHAUSTION in sheet(1).conditions


@pytest.mark.parametrize("path", ["correction", "long", "short", "level"])
def test_mixed(monkeypatch, path):
    assert level(1).is_success and air("choke").is_success
    checkpoint(monkeypatch, room(), lambda: air("elapse", rounds=2))
    if path == "correction":
        change = lambda: level(2)
    elif path == "level":
        change = lambda: client.post(FIRST + "/level?playerKey=dm&delta=-1")
    else:
        change = lambda: client.post(BASE + "/sheet/rest?playerKey=dm&rest=" + path)
    checkpoint(monkeypatch, room(), change)
    assert sheet(1).breathing.levels == (1 if path in ("long", "correction") else 2)
    assert level(sheet(1).exhaustionLevel + 1).is_success
    assert air("resume").is_success
    assert sheet(1).exhaustionLevel == 2


def test_death(monkeypatch):
    assert level(4).is_success and air("choke").is_success
    checkpoint(monkeypatch, room(), lambda: air("elapse", rounds=20))
    assert C.DEAD in sheet(1).conditions and sheet(1).exhaustionLevel == 6
    assert sheet(1).breathing.levels == 2
    assert air("elapse").status_code == 409
    checkpoint(monkeypatch, room(), lambda: air("resume"))
    assert sheet(1).exhaustionLevel == 4 and C.DEAD in sheet(1).conditions
    assert air("hold").status_code == 409


def test_roster(monkeypatch):
    assert air("choke").is_success
    start()
    checkpoint(monkeypatch, room(), lambda: client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[1:]))
    assert sheet(1).exhaustionLevel == 1
    assert advance().is_success and sheet(1).exhaustionLevel == 1
    assert air("elapse").is_success and sheet(1).exhaustionLevel == 2


def test_shared_turn(monkeypatch):
    from test_controlled_mounts import control

    assert air("hold", B).is_success
    assert client.post(ENCOUNTER + "?playerKey=dm", json=ORDER[::-1]).is_success
    assert advance().is_success and sheet(2).breathing.remaining == 9
    assert control().is_success
    checkpoint(monkeypatch, room(), advance)
    assert sheet(2).breathing.remaining == 9
    assert advance().is_success and sheet(2).breathing.remaining == 8


def test_private():
    room().tokens["hidden"] = replace(room().tokens[A], id="hidden", kind=server.TokenKind.ASSET, owner="dm")
    assert air("choke", "hidden").is_success
    assert air("elapse", "hidden").is_success
    assert air("resume", "hidden", playerKey=A).status_code == 404
    assert "Suffocating" in client.get(BASE + "/events?playerKey=dm").text
    assert "Suffocating" not in client.get(BASE + "/events?playerKey=" + A).text


def test_two_suffocating_turns():
    from test_controlled_mounts import control

    assert air("choke", B).is_success
    assert client.post(ENCOUNTER + "?playerKey=dm", json=ORDER[::-1]).is_success
    assert advance().is_success and sheet(2).exhaustionLevel == 1
    assert control().is_success
    assert advance().is_success and sheet(2).exhaustionLevel == 2


def test_immune():
    room().party.members[0].sheet.conditionImmunities = [C.EXHAUSTION]
    server.save_room_to_disk(room())
    assert air("choke").is_success and air("elapse", rounds=10).is_success
    assert sheet(1).breathing.levels == sheet(1).exhaustionLevel == 0
    assert C.DEAD not in sheet(1).conditions


def test_interrupted_end(monkeypatch):
    import asyncio
    from dnd_board.application.encounter_service import resume_turn_transition
    from dnd_board.rules.shared.effects import ResolutionEventType

    async def interrupt(room, participant, event):
        return {"prompt": True} if event == ResolutionEventType.TURN_ENDED else {}

    assert air("choke").is_success
    start()
    ops = replace(server.encounter_operations(), resolve_turn_boundary=interrupt)
    monkeypatch.setattr(server, "encounter_operations", lambda: ops)
    assert advance().is_success and sheet(1).exhaustionLevel == 0
    assert air("resume").status_code == 409
    for _ in range(2):
        asyncio.run(resume_turn_transition(room(), [sheet(1), sheet(2)], ops))
        assert sheet(1).exhaustionLevel == 1 and room().encounter.currentParticipantId == B


def test_fatal_turn_ends_concentration(monkeypatch):
    from dnd_board.application.room_state import ActiveConcentration, ActiveConditionSource
    from dnd_board.character_sheet import SpellId

    assert level(5).is_success and air("choke").is_success
    room().party.members[0].sheet.conditions = [C.EXHAUSTION, C.INVISIBLE]
    room().condition_overrides[A] = [C.EXHAUSTION, C.INVISIBLE]
    source = ActiveConditionSource(A, C.INVISIBLE, SpellId.INVISIBILITY, A)
    room().active_concentrations[A] = ActiveConcentration(A, SpellId.INVISIBILITY, "Invisibility", [source])
    start()
    assert A in room().active_concentrations
    checkpoint(monkeypatch, room(), advance)
    assert C.DEAD in sheet(1).conditions and A not in room().active_concentrations
    assert C.INVISIBLE not in sheet(1).conditions
    assert C.INVISIBLE not in room().party.members[0].sheet.conditions
    checkpoint(monkeypatch, room(), lambda: client.post(FIRST + "/level?playerKey=dm&delta=-1"))
    assert C.DEAD in sheet(1).conditions and C.INVISIBLE not in sheet(1).conditions


def test_manual_death(monkeypatch):
    from dnd_board.application.room_state import ActiveConcentration
    from dnd_board.character_sheet import SpellId
    from test_dodge import condition

    checkpoint(monkeypatch, room(), lambda: condition("exhaustion"))
    room().active_concentrations[A] = ActiveConcentration(A, SpellId.BLESS, "Bless", [])
    server.save_room_to_disk(room())
    checkpoint(monkeypatch, room(), lambda: level(6))
    assert C.DEAD in sheet(1).conditions and A not in room().active_concentrations
