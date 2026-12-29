"""SRD 5.2.1 pp. 15–16, 180–181. One shared turn, two resource pools."""
import pytest

from dnd_board import server
from dnd_board.application.encounter_service import encounter_to_dict
from dnd_board.character_sheet import ConditionType as Condition, ProficiencyLevel
from dnd_board.rules.encounter import participant_state
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import ENCOUNTER, FIRST, ORDER, advance, condition, start, take, turn
from test_prone_movement import travel
from test_riding import A, B, mounted, ride
from test_unarmed_actions import BASE, client, party, room, sheet

THIRD = dict(participantId="player-3", initiative=10)
SECOND = BASE + "/sheet/" + B


def setup():
    assert client.post(ENCOUNTER + "?playerKey=dm", json=[*ORDER, THIRD]).is_success


def control(**kwargs):
    return ride(controlled=True, trained=True, **kwargs)


def direct(action, **options):
    params = dict(playerKey=A, turnId=turn(), directMount=B)
    if action != "dodge":
        params["action"] = action
    return client.post(FIRST + ("/dodge" if action == "dodge" else "/movement"), params=params | options)


def walk(feet, **options):
    return travel("move", feet, **(dict(directMount=B, spent=sheet(2).movementSpent) | options))


def left(actor, resource=ResourceId.ACTION):
    return next(r.current for r in participant_state(room().encounter, actor).resources if r.resource == resource)


def test_mounting_turn(monkeypatch):
    setup()
    assert ride(controlled=True).status_code == ride(trained=True).status_code == 400
    assert direct("dash").status_code == walk(1).status_code == 409
    checkpoint(monkeypatch, room(), control)
    view = encounter_to_dict(room().encounter)
    assert view["participants"][1]["initiative"] == ORDER[0]["initiative"]
    assert view["participants"][1]["independentInitiative"] == ORDER[1]["initiative"]
    assert view["participantStates"][0]["controlling"]
    assert sheet(1).movementSpent == 15 and not sheet(2).movementSpent
    assert left(A) == left(B) == 1
    checkpoint(monkeypatch, room(), lambda: walk(20))
    assert walk(11).status_code == 409
    checkpoint(monkeypatch, room(), lambda: direct("dash"))
    assert left(A) == 1 and left(B) == 0
    assert walk(40).is_success and sheet(2).movementSpent == 60
    assert not sheet(1).dashes and sheet(1).movementSpent == 15
    assert take().is_success and direct("dodge").status_code == 409
    checkpoint(monkeypatch, room(), advance)
    assert room().encounter.currentParticipantId == "player-3"
    assert not sheet(2).movementSpent and not sheet(2).dashes and not left(B)
    assert direct("dash").status_code == walk(1).status_code == 409
    checkpoint(monkeypatch, room(), advance)
    assert room().encounter.currentParticipantId == A and room().encounter.round == 2
    assert left(A) == left(B) == 1


def test_restrictions():
    room().party.members[1].sheet.baseSkills = {"athletics": ProficiencyLevel.PROFICIENT}
    server.save_room_to_disk(room())
    setup()
    assert control().is_success
    assert direct("dash", bonus=True).status_code == 409
    assert direct("dash", directMount="player-3").status_code == 409
    assert direct("dash", playerKey=B).status_code == 403
    assert walk(5, turnId="stale").status_code == 409
    assert travel("move", 5).status_code == 409
    q = dict(playerKey=B, turnId=turn())
    assert client.post(SECOND + "/help", params=q, json=dict(target=A, skill="athletics", confirmed=True)).status_code == 409
    assert client.post(SECOND + "/ready", params=q, json=dict(response="move", trigger="door opens", perceivable=True)).status_code == 409
    assert client.post(SECOND + "/rolls/attack", params=q | {"attackId": "unarmedStrike"}).status_code == 409
    assert left(A) == left(B) == 1
    assert condition("stunned", actor=2).is_success
    assert direct("dodge").status_code in (400, 409)
    assert left(B) == 1


def test_dodge(monkeypatch):
    setup()
    assert control().is_success
    checkpoint(monkeypatch, room(), lambda: direct("dodge"))
    assert sheet(2).dodging and not sheet(1).dodging
    assert left(A) and not left(B)
    assert advance().is_success and sheet(2).dodging
    assert advance().is_success and not sheet(2).dodging
    assert direct("dodge").is_success
    assert condition("grappled", actor=2).is_success and not sheet(2).dodging
    assert walk(1).status_code == 409


def test_departure(monkeypatch):
    setup()
    assert control().is_success
    facts = dict(turnId=turn(), playerKey="dm", departure="own", leaves=True, visible=True)
    assert client.get(SECOND + "/departure", params=facts).json()["provokes"]
    checkpoint(monkeypatch, room(), lambda: direct("disengage"))
    assert not client.get(SECOND + "/departure", params=facts).json()["provokes"]
    assert client.get(FIRST + "/departure", params=facts).json()["provokes"]
    assert not client.get(FIRST + "/departure", params=facts | {"departure": "displaced"}).json()["provokes"]
    assert advance().is_success and not sheet(2).disengaged


@pytest.mark.parametrize("release", ["dismount", "clear", "forced"])
def test_release(monkeypatch, release):
    setup()
    assert control().is_success and direct("dash").is_success and walk(45).is_success
    monkeypatch.setattr("random.randint", lambda *_: 1)
    checkpoint(monkeypatch, room(), lambda: ride(release, key="dm"))
    assert not mounted() and direct("dash").status_code == 409
    assert (Condition.PRONE in sheet(1).conditions) == (release == "forced")
    assert encounter_to_dict(room().encounter)["participants"] == [*ORDER, THIRD]
    assert advance().is_success and room().encounter.currentParticipantId == "player-3"
    assert not sheet(2).movementSpent and not sheet(2).dashes
    assert advance().is_success and advance().is_success and room().encounter.currentParticipantId == B


def test_remount():
    start()
    assert control().is_success and direct("dodge").is_success and walk(15).is_success
    assert ride("dismount").is_success
    assert client.post(FIRST + "/movement", params=dict(turnId=turn(), playerKey=A, action="dash")).is_success
    assert control().is_success
    assert direct("dash").status_code == 409 and walk(16).status_code == 409
    assert walk(15).is_success
    assert advance().is_success and room().encounter.currentParticipantId == A
    assert room().encounter.round == 2 and not sheet(2).dodging and left(B)


@pytest.mark.parametrize("roster", [ORDER[:1], ORDER[1:], ORDER[::-1], [ORDER[1], THIRD]])
def test_roster(monkeypatch, roster):
    start()
    assert control().is_success
    checkpoint(monkeypatch, room(), lambda: client.put(ENCOUNTER + "?playerKey=dm", json=roster))
    assert room().encounter.currentParticipantId in {p["participantId"] for p in roster}
    assert bool(mounted()) == (roster == ORDER[::-1])
    assert advance().is_success


def test_review(monkeypatch):
    setup()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success

    def approve(proposal):
        return client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={})

    proposal = control().json()["proposal"]
    assert "controlled" in proposal["label"] and not mounted()
    checkpoint(monkeypatch, room(), lambda: approve(proposal))
    proposal = walk(10).json()["proposal"]
    assert "Direct Hero2" in proposal["label"] and not sheet(2).movementSpent
    checkpoint(monkeypatch, room(), lambda: approve(proposal))
    assert sheet(2).movementSpent == 10
    proposal = direct("dodge").json()["proposal"]
    assert left(B) and "Direct Hero2" in proposal["label"]
    assert ride("clear", key="dm").is_success
    assert approve(proposal).status_code == 409 and not sheet(2).dodging


def test_owner_and_removal():
    setup()
    assert control().is_success
    assert client.post(SECOND + "/travel", params=dict(step="move", spent=0, feet=1, playerKey=B, turnId=turn())).status_code == 409
    assert direct("dodge").is_success
    assert client.put(ENCOUNTER + "?playerKey=dm", json=[ORDER[1], THIRD]).is_success
    assert not mounted() and room().encounter.currentParticipantId == "player-3"
    assert advance().is_success and room().encounter.currentParticipantId == B
    assert not sheet(2).dodging


def test_boundaries():
    setup()
    assert control().is_success
    before = len(room().roll_history)
    assert advance().is_success and advance().is_success
    events = [(e.roll.sheetId, e.roll.sourceLabel) for e in room().roll_history[before:]]
    for label in ("Turn Ended", "Turn Started"):
        assert events.count((B, label)) == 1 and events.count((A, label)) == 1


def test_mount_dodge_not_rider(monkeypatch):
    setup()
    assert control().is_success and direct("dodge").is_success
    monkeypatch.setattr("random.randint", lambda *_: 9)
    check = ride("forced").json()["roll"]
    assert len(check["dice"]) == 1 and not check["testSucceeded"]
    assert not mounted() and sheet(2).dodging and Condition.PRONE in sheet(1).conditions


def test_prior_turn_and_no_duplicate_reaction():
    assert client.post(ENCOUNTER + "?playerKey=dm", json=ORDER[::-1]).is_success
    assert client.post(SECOND + "/dodge", params=dict(playerKey=B, turnId=turn())).is_success
    assert client.post(ENCOUNTER + "/participants/player-2/resources/reaction?playerKey=dm&current=0").is_success
    assert advance().is_success and control().is_success
    assert not left(B, ResourceId.REACTION)
    assert direct("disengage").is_success
    assert advance().is_success and room().encounter.currentParticipantId == A
    assert room().encounter.round == 2 and left(B, ResourceId.REACTION) == 1


@pytest.mark.parametrize("actor,trigger", [(1, "riderProne"), (2, "mountProne")])
def test_knockdown(monkeypatch, actor, trigger):
    setup()
    assert control().is_success
    assert condition("prone", actor=actor).is_success
    monkeypatch.setattr("random.randint", lambda *_: 10)
    assert ride(trigger).json()["roll"]["testSucceeded"]
    assert mounted() and Condition.PRONE in sheet(actor).conditions
    monkeypatch.setattr("random.randint", lambda *_: 9)
    checkpoint(monkeypatch, room(), lambda: ride("forced"))
    assert Condition.PRONE in sheet(1).conditions and not mounted()
    assert "unoccupied space within 5 ft" in room().events[-1].summary
    assert room().encounter.controlled_mount(A) is None


def test_competing_controller():
    setup()
    assert control().is_success
    assert advance().is_success
    assert control(actor="player-3").status_code == 409
    assert room().encounter.controlled_mount(A) == B
    assert advance().is_success and direct("dash").is_success


@pytest.mark.parametrize("choice", ["inspiration", "lucky"])
def test_private_choice(monkeypatch, choice):
    from dnd_board.rules.feats import general_feat_feature
    if choice == "lucky":
        room().party.members[1].sheet.feats = [general_feat_feature("lucky")]
    else:
        room().resource_uses.setdefault(B, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    setup()
    assert control().is_success
    monkeypatch.setattr("random.randint", lambda *_: 2)
    response = travel("long", 5, landing=True, spent=0, directMount=B)
    assert response.json() == {"roomId": room().id, "pending": True}
    if choice == "lucky":
        key = next(iter(room().pending_resolution_prompts))
        url = BASE + "/resolution-prompts/" + key + "/respond?use=false&playerKey="
    else:
        key = room().pending_inspiration.id
        url = BASE + "/inspiration/" + key + "?playerKey="
    assert key not in client.get(BASE + "/sheet?playerKey=" + A).text
    assert key in client.get(BASE + "/sheet?playerKey=" + B).text
    assert client.post(url + A).status_code == 403 and advance().status_code == 409
    checkpoint(monkeypatch, room(), lambda: client.post(url + B))
    assert sheet(2).movementSpent == 5 and Condition.PRONE in sheet(2).conditions


def test_released_boundaries(monkeypatch):
    setup()
    assert control().is_success and direct("dash").is_success and walk(35).is_success
    assert ride("dismount").is_success
    assert client.post(FIRST + "/movement", params=dict(turnId=turn(), playerKey=A, action="dash")).is_success
    assert control(mount="player-3").is_success and ride("dismount", mount="player-3").is_success
    active = room()
    before = len(active.roll_history)
    checkpoint(monkeypatch, active, advance)
    assert room().encounter.currentParticipantId == A and room().encounter.round == 2
    assert [e.roll.sheetId for e in active.roll_history[before:] if e.roll.sourceLabel == "Turn Ended"] == [A, B, "player-3"]


def test_shared_death_save(monkeypatch):
    setup()
    assert control().is_success and advance().is_success
    assert client.post(SECOND + "/hp?playerKey=dm", json={"current": 0}).is_success
    save = SECOND + "/rolls/death-saving-throw?playerKey="
    assert client.post(save + B).status_code == 409
    assert advance().is_success
    assert client.post(save + A).status_code == 403
    monkeypatch.setattr("random.randint", lambda *_: 12)
    checkpoint(monkeypatch, room(), lambda: client.post(save + B))
    assert room().death_saves[B].successes == 1
    assert client.post(save + B).status_code == 409


def test_shared_heroism(monkeypatch):
    from dnd_board.application.room_state import ActiveConcentration
    from dnd_board.character_sheet import SpellId, TurnProtection

    setup()
    assert control().is_success and advance().is_success
    grant = TurnProtection([A, B], Condition.FRIGHTENED, 3, 10, 2, 1)
    room().active_concentrations[B] = ActiveConcentration(B, SpellId.HEROISM, "Heroism", [], protection=grant)
    server.save_room_to_disk(room())
    checkpoint(monkeypatch, room(), advance)
    assert sheet(1).hp.temporary == sheet(2).hp.temporary == 3
    assert room().active_concentrations[B].protection.remaining == 9
