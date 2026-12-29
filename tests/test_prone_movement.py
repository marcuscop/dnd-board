"""SRD pp. 14, 179–182, 186, 188. Voluntary segments with no map dependency."""
import pytest

from dnd_board import server
from dnd_board.application.room_state import ActiveConcentration, ActiveConditionSource
from dnd_board.character_sheet import ConditionType as C, SpellId
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, FIRST, ORDER, advance, condition, start, take, turn
from test_movement_actions import check, configure, move
from test_ready import declare, react
from test_unarmed_actions import BASE, client, party, room, sheet


def travel(step, feet=0, **options):
    params = dict(playerKey="player-1", turnId=turn() if room().encounter else "outside",
                  step=step, feet=feet, spent=sheet(1).movementSpent)
    return client.post(FIRST + "/travel", params=params | options)


def test_budget(monkeypatch):
    start()
    checkpoint(monkeypatch, room(), lambda: travel("drop"))
    assert C.PRONE in sheet(1).conditions and not sheet(1).movementSpent
    assert travel("drop").status_code == travel("move", 1).status_code == 409
    checkpoint(monkeypatch, room(), lambda: travel("crawl", 5, difficult=True))
    assert sheet(1).movementSpent == 15 and C.PRONE in sheet(1).conditions
    assert travel("crawl", 1, spent=0).status_code == 409
    checkpoint(monkeypatch, room(), lambda: travel("stand"))
    assert sheet(1).movementSpent == 30 and C.PRONE not in sheet(1).conditions
    assert travel("move", 1).status_code == 409 and travel("drop").is_success
    assert travel("stand").status_code == travel("crawl", 1).status_code == 409
    assert move().is_success and travel("stand").is_success
    assert sheet(1).movementSpent == 45 and travel("move", 15).is_success
    assert travel("move", 1).status_code == 409


@pytest.mark.parametrize("difficult,drag,cost", [(False, False, 10), (True, False, 15), (False, True, 15), (True, True, 20)])
def test_crawl(difficult, drag, cost):
    start()
    assert travel("crawl", 5, difficult=difficult, drag=drag).json()["movementSpent"] == cost
    assert C.PRONE not in sheet(1).conditions and check().json()["provokes"]
    assert move("disengage").is_success and not check().json()["provokes"]
    assert travel("move", 31-cost).status_code == 409


def test_speed():
    configure(2)
    assert client.post(FIRST + "/exhaustion?playerKey=dm&level=1").is_success
    assert sheet(1).speed == 25 and travel("drop").is_success
    assert travel("move", 2, mode="fly").status_code == 409
    assert travel("crawl", 1, mode="fly").status_code == 400
    assert travel("stand").json()["movementSpent"] == 12
    assert travel("move", 13).is_success
    assert travel("move", 20, mode="fly").is_success
    assert travel("move", 1, mode="swim").status_code == 409
    assert move(bonus=True, mode="fly").is_success
    assert travel("move", 25).is_success
    assert travel("move", 1).status_code == 409 and take().is_success


@pytest.mark.parametrize("lock", ["grappled", "paralyzed", "petrified", "restrained", "unconscious"])
def test_zero(lock):
    start()
    assert move().is_success and condition(lock).is_success
    assert travel("drop").status_code == travel("move", 1).status_code == 409
    assert condition("prone").is_success
    assert travel("stand").status_code == travel("crawl", 1).status_code == 409
    assert sheet(1).movementSpent == 0


@pytest.mark.parametrize("effect", ["incapacitated", "stunned"])
def test_not_an_action(effect):
    start()
    assert condition(effect).is_success and travel("drop").is_success
    assert travel("crawl", 5).is_success and travel("stand").is_success
    assert condition(effect, False).is_success and take().is_success


def test_immunity():
    room().party.members[0].sheet.conditionImmunities = [C.PRONE]
    server.save_room_to_disk(room())
    start()
    assert travel("drop").status_code == 409 and C.PRONE not in sheet(1).conditions


def test_laughter():
    start()
    assert condition("prone").is_success and condition("incapacitated").is_success
    spell = SpellId.TASHA_S_HIDEOUS_LAUGHTER
    room().active_concentrations["player-2"] = ActiveConcentration("player-2", spell, "Laughter", [
        ActiveConditionSource("player-1", C.PRONE, spell, "player-2")])
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert sheet(1).cannotStand and travel("stand").status_code == 409
    assert travel("crawl", 5).is_success and C.PRONE in sheet(1).conditions


def test_ready():
    configure()
    assert declare().is_success and advance().is_success
    assert condition("prone").is_success
    assert react(mode="fly").status_code == 409
    assert "Crawl up to 15 ft" in react().json()["outcome"]


@pytest.mark.parametrize("path", ["advance", "remove", "end"])
def test_cleanup(monkeypatch, path):
    start()
    assert travel("drop").is_success and travel("crawl", 5).is_success
    attempt = dict(advance=advance, remove=lambda: client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[1:]),
                   end=lambda: client.delete(ENCOUNTER + "?playerKey=dm"))[path]
    checkpoint(monkeypatch, room(), attempt)
    assert not sheet(1).movementSpent and C.PRONE in sheet(1).conditions


def test_correction(monkeypatch):
    start()
    assert travel("move", 10).is_success
    assert travel("correct", 5).status_code == 403
    count = len(room().events)
    assert travel("correct", 10, playerKey="dm").json()["unchanged"] and len(room().events) == count
    checkpoint(monkeypatch, room(), lambda: travel("correct", 5, playerKey="dm"))
    assert sheet(1).movementSpent == 5 and travel("move", 25).is_success


def test_denials():
    assert travel("drop").status_code == 409
    start()
    assert client.post(FIRST + "/conditions/prone?playerKey=player-1&active=true").status_code == 409
    assert travel("drop", playerKey="player-2").status_code == 403
    assert travel("drop", turnId="stale").status_code == 409
    assert travel("stand").status_code == 409
    for step, feet in (("stand", 5), ("move", -1), ("crawl", 0), ("correct", -5)):
        assert travel(step, feet).status_code == 400
    assert travel("move", 5, mode="fly").status_code == 400
    assert advance().is_success and travel("drop").status_code == 409


def test_approval(monkeypatch):
    start()
    assert condition("prone").is_success
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = travel("crawl", 4, difficult=True, drag=True).json()["proposal"]
    assert "Difficult Terrain" in proposal["label"] and "16 ft" in proposal["label"]
    assert sheet(1).movementSpent == 0
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert sheet(1).movementSpent == 16 and travel("stand").status_code == 409
    proposal = travel("crawl", 1).json()["proposal"]
    assert travel("correct", 0, playerKey="dm").is_success
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={}).status_code == 409 and sheet(1).movementSpent == 0


def test_live_laughter(monkeypatch):
    from dnd_board.character_sheet import CharacterClassLevel, ClassType
    from dnd_board.rules.spells import wizard_spell_entry
    wizard = room().party.members[1].sheet
    wizard.classes = [CharacterClassLevel(ClassType.WIZARD, 5)]
    wizard.spells = [wizard_spell_entry(SpellId.TASHA_S_HIDEOUS_LAUGHTER)]
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda *_: 1)
    path = BASE + "/sheet/player-2/spells/tashaSHideousLaughter/rolls/effect"
    roll = client.post(path, params=dict(playerKey="player-2", spellSlotLevel=1)).json()["roll"]
    assert client.post(BASE + "/rolls/" + roll["id"] + "/resolve?playerKey=dm&targetSheetId=player-1").is_success
    server.rooms.clear()
    start()
    assert C.PRONE in sheet(1).conditions and sheet(1).cannotStand
    assert travel("stand").status_code == 409
    assert client.post(FIRST + "/conditions/prone?playerKey=player-1&active=false").status_code == 409
    assert condition("prone", False).is_success and not sheet(1).cannotStand


def test_single_and_mixed_cost():
    configure()
    assert client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[:1]).is_success
    assert travel("move", 8, difficult=True).json()["movementSpent"] == 16
    assert travel("move", 34, mode="fly").json()["movementSpent"] == 50
    assert travel("move", 1, mode="fly").status_code == 409
    assert advance().is_success and not sheet(1).movementSpent


def test_split_attacks(monkeypatch):
    start()
    monkeypatch.setattr("random.randint", lambda *_: 1)
    for _ in range(2):
        assert travel("move", 10).is_success
        assert client.post(FIRST + "/rolls/attack", params=dict(playerKey="player-1", turnId=turn(),
                           attackId="unarmedStrike", targets='["player-2"]')).is_success
    assert travel("move", 10).is_success and sheet(1).movementSpent == 30


def test_manual_checkpoint(monkeypatch):
    start()
    assert travel("move", 3).is_success
    for active in (True, False):
        checkpoint(monkeypatch, room(), lambda: condition("prone", active))
        assert (C.PRONE in sheet(1).conditions) == active and sheet(1).movementSpent == 3
