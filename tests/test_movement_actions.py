"""Mapless turns and DM departure rulings through the gameplay API."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, MovementRate, SpeedMode
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, FIRST, ORDER, advance, condition, start, take, turn
from test_unarmed_actions import client, party, room, sheet


def configure(rogue=0):
    config = room().party.members[0].sheet
    config.specialSpeeds = [MovementRate(SpeedMode.FLY, 50), MovementRate(SpeedMode.SWIM, 20)]
    if rogue:
        config.classes = [CharacterClassLevel(ClassType.ROGUE, rogue)]
    server.save_room_to_disk(room())
    server.rooms.clear()
    start()


def move(action="dash", **options):
    params = dict(action=action, playerKey="player-1", turnId=turn() if room().encounter else "outside")
    return client.post(FIRST + "/movement", params={**params, **options})


def check(**options):
    params = dict(playerKey="dm", turnId=turn(), departure="own", visible=True, leaves=True)
    return client.get(FIRST + "/departure", params={**params, **options})


def test_ordinary():
    assert move().status_code == 409
    start()
    stamp = turn()
    assert move(playerKey="player-2").status_code == 403
    assert move(turnId="old").status_code == 409
    assert move(bonus=True).status_code == 409
    assert move(mode="fly").status_code == 400
    assert move("disengage", mode="speed").status_code == 400
    assert move().json()["extraMovement"] == 30
    assert move("disengage").status_code == take().status_code == 409
    assert check().json()["provokes"]
    server.rooms.clear()
    assert sheet(1).speed == 30 and sheet(1).dashes == (MovementRate(SpeedMode.SPEED, 30),)
    assert advance().is_success and not sheet(1).dashes
    assert move().status_code == 409
    assert advance().is_success and move(turnId=stamp).status_code == 409
    assert move("disengage", playerKey="dm").json() == dict(roomId="wrestling", extraMovement=0, disengaged=True)
    server.rooms.clear()
    assert sheet(1).disengaged and not check().json()["provokes"]
    assert advance().is_success and check().json()["provokes"]


def test_surge():
    configure()
    assert move(mode="fly").json()["extraMovement"] == 50
    assert client.post(FIRST + "/resources/actionSurge/rolls/actionSurge?playerKey=player-1&turnId=" + turn()).is_success
    assert move(mode="swim").json()["extraMovement"] == 70
    server.rooms.clear()
    assert [r.feet for r in sheet(1).dashes] == [50, 20]
    assert sheet(1).speed == 30 and move().status_code == 409


@pytest.mark.parametrize("action", ["dash", "disengage"])
def test_cunning_action(action):
    configure(2)
    assert move(action, bonus=True).is_success
    server.rooms.clear()
    assert move("dash", bonus=True).status_code == 409
    result = move().json()
    assert result["extraMovement"] == (60 if action == "dash" else 30)
    assert check().json()["provokes"] == (action == "dash")
    assert advance().is_success
    assert not sheet(1).dashes and not sheet(1).disengaged


def test_restrictions():
    configure(1)
    assert move("disengage", bonus=True).status_code == 409
    assert condition("incapacitated").is_success
    assert move().status_code == move("disengage").status_code == 400
    assert condition("incapacitated", False).is_success
    assert condition("grappled").is_success
    assert sheet(1).speed == 0 and move(mode="fly").json()["extraMovement"] == 0
    assert condition("grappled", False).is_success
    assert sheet(1).speed == 30 and sheet(1).dashes[0].feet == 0


def test_speed_changes():
    configure(2)
    assert condition("hasted").is_success
    assert move(mode="fly").json()["extraMovement"] == 100
    assert condition("hasted", False).is_success
    assert client.post(FIRST + "/exhaustion?playerKey=dm&level=3").is_success
    assert sheet(1).speed == 15
    assert move(bonus=True).json()["extraMovement"] == 115
    assert [r.feet for r in sheet(1).specialSpeeds] == [35, 5]


def test_departure():
    start()
    assert check(playerKey="player-1").status_code == 403
    assert check(turnId="old").status_code == 409
    for facts in [dict(visible=False), dict(leaves=False), dict(departure="teleport"), dict(departure="displaced")]:
        assert not check(**facts).json()["provokes"]
    assert check().json()["provokes"]
    assert move("disengage").is_success
    assert not check().json()["provokes"]


@pytest.mark.parametrize("path", ["dash", "disengage", "bonus", "advance", "remove", "end"])
def test_checkpoint(monkeypatch, path):
    configure(2)
    if path in {"advance", "remove", "end", "bonus"}:
        assert move(mode="fly").is_success
    if path in {"advance", "remove", "end"}:
        assert move("disengage", bonus=True).is_success
        assert client.put(ENCOUNTER + "?playerKey=dm", json=ORDER).is_success
        assert sheet(1).disengaged and sheet(1).dashes
    attempt = {
        "dash": lambda: move(mode="swim"),
        "disengage": lambda: move("disengage"),
        "bonus": lambda: move("disengage", bonus=True),
        "advance": advance,
        "remove": lambda: client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[1:]),
        "end": lambda: client.delete(ENCOUNTER + "?playerKey=dm"),
    }[path]
    checkpoint(monkeypatch, room(), attempt)
    assert sheet(1).disengaged == (path in {"disengage", "bonus"})
    assert len(sheet(1).dashes) == int(path in {"dash", "bonus"})


def test_feature_specific_permission():
    from dnd_board.character_sheet import MovementAction, SheetFeature, TimeEconomy
    from dnd_board.rules.shared.effects import FeatureMechanics

    room().party.members[0].sheet.features = [
        SheetFeature("retreat", "Retreat", "Training", TimeEconomy.BONUS_ACTION, "Disengage only",
                     mechanics=FeatureMechanics(bonusMovementActions=(MovementAction.DISENGAGE,)))
    ]
    room().party.members[0].sheet.features *= 2
    server.save_room_to_disk(room())
    server.rooms.clear()
    start()
    assert client.get(FIRST + "?playerKey=dm").json()["sheet"]["bonusMovementActions"] == ["disengage"]
    assert move(bonus=True).status_code == 409
    assert move("disengage", bonus=True).is_success
    assert take().is_success
    assert sheet(1).dodging and sheet(1).disengaged
    assert advance().is_success and not sheet(1).disengaged and sheet(1).dodging


def test_single_participant():
    configure(2)
    assert client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[:1]).is_success
    assert condition("slowed").is_success
    assert move(mode="fly").json()["extraMovement"] == 25
    assert advance().is_success
    assert not sheet(1).dashes and sheet(1).speed == 15
    assert move("disengage", bonus=True).is_success
    assert advance().is_success and not sheet(1).disengaged
