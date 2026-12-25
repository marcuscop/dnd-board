"""Heroic Inspiration timing, audience, persistence, and single-spend boundaries."""
import random

from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, PartyManifest, PartyMemberConfig, PartyMemberSheet

BASE = "/api/rooms/test-campaign"


def grant(client, player="player-1", room=BASE):
    path = f"{room}/sheet/{player}/resources/heroicInspiration"
    assert client.post(path, params=dict(playerKey=player, currentUses=1)).status_code == 403
    assert client.post(path, params=dict(playerKey="dm", currentUses=1)).is_success


def test_only_owner_or_dm_can_answer_once_and_no_early_commit(monkeypatch):
    client = TestClient(server.app)
    grant(client)
    rolled = iter([2, 5, 6, 1])
    monkeypatch.setattr(random, "randint", lambda a, b: next(rolled))
    path = server.save_path("test-campaign")
    checkpoint = path.read_bytes()
    url = BASE + "/dice?playerKey=player-1&dice=d6&count=3"
    pending = client.post(url).json()["inspiration"]
    assert [d["value"] for d in pending["dice"]] == [2, 5, 6]
    for key in ("dm", "player-1", "player-2"):
        state = client.get(BASE + "/sheet?playerKey=" + key).json()
        assert state["pendingInspiration"] == ([] if key == "player-2" else [pending])
    choice = BASE + "/inspiration/" + pending["id"]
    assert client.post(choice + "?playerKey=player-2&dieIndex=1").status_code == 403
    for suffix in ("-1", "3", "0&dieIndex=1"):
        assert client.post(choice + "?playerKey=player-1&dieIndex=" + suffix).status_code == 400
    assert client.post(url).status_code == 409
    assert client.post(BASE + "/save?playerKey=dm").status_code == 409
    assert path.read_bytes() == checkpoint
    response = client.post(choice + "?playerKey=player-1&dieIndex=1")
    roll = response.json()["roll"]
    assert roll["dice"] == [2, 1, 6] and roll["total"] == 9
    assert client.post(choice + "?playerKey=dm&dieIndex=0").status_code == 404
    server.rooms.clear()
    room = server.get_or_create_room("test-campaign")
    assert room.resource_uses["player-1"]["heroicInspiration"] == 0
    assert "Heroic Inspiration 5 → 1" in room.events[-1].summary
    assert room.pending_inspiration is None


def test_keeping_a_roll_does_not_spend_or_prevent_a_later_choice(monkeypatch):
    client = TestClient(server.app)
    grant(client)
    rolls = iter([20, 20, 1])
    monkeypatch.setattr(random, "randint", lambda a, b: next(rolls))
    url = BASE + "/sheet/player-1/rolls/ability-check?playerKey=player-1&ability=strength&difficultyClass=15"
    for keep in (True, False):
        decision = client.post(url).json()["inspiration"]
        result = client.post(BASE + "/inspiration/" + decision["id"] + "?playerKey=dm" + ("" if keep else "&dieIndex=0"))
        roll = result.json()["roll"]
        assert roll["dice"] == ([20] if keep else [1])
        assert roll["testSucceeded"] == keep
        assert bool(roll.get("dieReplacements")) != keep


def test_initiative_decisions_stay_with_each_roller(monkeypatch):
    client = TestClient(server.app)
    grant(client)
    grant(client, "player-2")
    dice = iter([18, 14, 7, 2])  # The second participant is Poisoned.
    monkeypatch.setattr(random, "randint", lambda a, b: next(dice))
    decision = client.post(BASE + "/encounter/initiative?playerKey=dm", json=["player-1", "player-2"]).json()["inspiration"]
    assert decision["sheetId"] == "player-1"
    result = client.post(BASE + "/inspiration/" + decision["id"] + "?playerKey=player-1&dieIndex=0").json()
    assert not result["pendingInspiration"]
    second = client.get(BASE + "/sheet?playerKey=player-2").json()["pendingInspiration"][0]
    assert [d["value"] for d in second["dice"]] == [14, 7]
    result = client.post(BASE + "/inspiration/" + second["id"] + "?playerKey=dm").json()
    assert [r["die"] for r in result["initiatives"]] == [2, 7]
    server.rooms.clear()
    uses = server.get_or_create_room("test-campaign").resource_uses
    assert [uses[key]["heroicInspiration"] for key in ("player-1", "player-2")] == [0, 1]


def test_level_up_roll_uses_replacement_and_preserves_spend(monkeypatch):
    client = TestClient(server.app)
    room = server.get_or_create_room("level-roll")
    room.party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Fighter", maxHp=10,
        sheet=PartyMemberSheet(classes=[CharacterClassLevel(ClassType.FIGHTER, 2)]),
    )])
    base = "/api/rooms/level-roll"
    grant(client, room=base)
    rolls = iter([8, 3])
    monkeypatch.setattr(random, "randint", lambda a, b: next(rolls))
    pending = client.post(base + "/sheet/player-1/choices/hitPointIncrease?playerKey=player-1",
                          json={"values": ["roll"]}).json()["inspiration"]
    assert pending["dice"][0]["value"] == 8
    result = client.post(base + "/inspiration/" + pending["id"] + "?playerKey=player-1&dieIndex=0")
    assert result.is_success
    server.rooms.clear()
    restored = server.get_or_create_room("level-roll")
    assert restored.resource_uses["player-1"]["heroicInspiration"] == 0
    grants = restored.party.members[0].sheet.progressionGrants
    assert any(getattr(grant, "hitDieResult", None) == 3 for r in grants for grant in r.grants)


def test_reaction_adding_advantage_reopens_either_die_without_double_payment(monkeypatch):
    from dnd_board.rules.feats import general_feat_feature

    client = TestClient(server.app)
    room = server.get_or_create_room("lucky")
    room.party = PartyManifest(members=[PartyMemberConfig(
        id="player-1", name="Rogue", maxHp=10, sheet=PartyMemberSheet(
            classes=[CharacterClassLevel(ClassType.ROGUE, 1)], feats=[general_feat_feature("lucky")],
        ),
    )])
    base = "/api/rooms/lucky"
    grant(client, room=base)
    rolls = iter([4, 16, 19])
    monkeypatch.setattr(random, "randint", lambda a, b: next(rolls))
    first = client.post(base + "/sheet/player-1/rolls/ability-check?playerKey=player-1&ability=dexterity").json()
    kept = client.post(base + "/inspiration/" + first["inspiration"]["id"] + "?playerKey=player-1").json()
    prompt = kept["pendingResolutionPrompts"][0]
    state = client.post(base + "/resolution-prompts/" + prompt["id"] + "/respond?playerKey=player-1&use=true").json()
    decision = state["pendingInspiration"][0]
    assert [d["value"] for d in decision["dice"]] == [4, 16]
    result = client.post(base + "/inspiration/" + decision["id"] + "?playerKey=player-1&dieIndex=0").json()
    assert result["roll"]["dice"] == [19, 16]
    server.rooms.clear()
    uses = server.get_or_create_room("lucky").resource_uses["player-1"]
    assert uses["heroicInspiration"] == 0 and uses["luckPoints"] == 1
