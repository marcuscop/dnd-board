"""SRD 5.2.1 pp. 64, 93–94, 98. Listed Thieves' Tools checks."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentItem, ProficiencyLevel
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start
from test_jumping import configure
from test_lighting import A, B, grant, item
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room
from test_utilize import check

KIT = "thievesTools"
SKILL = "sleightOfHand"


def use(key, task=0, **changes):
    args = dict(tool=KIT, ability="dexterity", subject="West gate", qualified=True)
    if task == 0:
        args["detail"] = "Standard Lock"
    return check(key, task, **(args | changes))


@pytest.mark.parametrize("lock", ["Standard Lock", "Manacles", "Other mundane lock", None])
@pytest.mark.parametrize("face", [14, 15])
def test_result(party, monkeypatch, lock, face):
    key = grant(KIT)
    start()
    monkeypatch.setattr("random.randint", lambda *_: face)
    roll = use(key, int(not lock), **(dict(detail=lock) if lock else {})).json()["roll"]
    assert roll["testDifficultyClass"] == 15 and roll["testSucceeded"] == (face == 15)
    assert roll["checkTool"] == KIT and roll["modifier"] == 0
    assert roll.get("checkSkill") == (SKILL if lock in ("Standard Lock", "Manacles") else None)
    assert item(key).quantity == item(key).weight == 1
    assert not left(ResourceId.ACTION) and use(key).status_code == 409
    server.rooms.clear()
    event, = [e for e in room().events if "West gate" in e.summary]
    assert not event.dmOnly and event.subjectId == A
    assert ("Success" if face == 15 else "Failure") in event.summary
    assert (lock or "Disarm a trap") in event.summary


def test_denials(party):
    key = grant(KIT)
    start()
    for bad in [dict(qualified=False), dict(task=1, qualified=False), dict(subject=" "), dict(confirmed=False),
                dict(wearer=B), dict(task=1, detail="Manacles"), dict(difficultyClass=20), dict(ability="wisdom"),
                dict(detail="Arcane Lock"), dict(detail=""), dict(skill="stealth"), dict(item="@shared"),
                dict(item="club"), dict(bonus=True)]:
        assert use(key, **bad).status_code in (400, 409)
    assert left(ResourceId.ACTION) and not any("West gate" in e.summary for e in room().events)


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
@pytest.mark.parametrize("task,skill", [(0, None), (1, SKILL), (1, None)])
def test_review(party, monkeypatch, policy, task, skill):
    key = grant(KIT)
    configure(level=3)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = use(key, task, bonus=True, **(dict(skill=skill) if skill else {})).json()["proposal"]
    route = "Sleight of Hand" if task == 0 or skill else "Use an Object"
    assert all(s in proposal["label"] for s in ("West gate", "Fast Hands", route, "Dexterity", "DC 15"))
    assert left(ResourceId.BONUS_ACTION)
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets":[B]}).status_code == 400
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert left(ResourceId.ACTION) and not left(ResourceId.BONUS_ACTION)
    assert not client.post(url, json={}).is_success
    event, = [e for e in room().events if "West gate" in e.summary]
    assert route in event.summary


@pytest.mark.parametrize("change", ["transfer", "turn", "hands"])
def test_stale(party, change):
    key = grant(KIT)
    if change != "transfer":
        start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=adjudication").is_success
    proposal = use(key, detail="Manacles").json()["proposal"]
    if change == "transfer":
        assert client.post(FIRST + "/inventory?playerKey=" + A, json=dict(action="give", item=key, target=B)).is_success
    elif change == "turn":
        assert advance().is_success
    else:
        assert client.post(FIRST + "/equipment/dagger/slot?playerKey=" + A + "&slot=offHand").is_success
    assert not client.post(BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm", json={}).is_success
    assert not any("West gate" in e.summary for e in room().events)


def test_legacy(party, monkeypatch):
    config = room().party.members[0].sheet
    config.proficiencies = ["Thieves’ Tools"]
    config.baseSkills = {SKILL: ProficiencyLevel.EXPERTISE}
    config.equipment.append(EquipmentItem(KIT, "Thieves' Tools"))
    server.save_room_to_disk(room())
    server.rooms.clear()
    monkeypatch.setattr("random.randint", lambda *_: 9)
    for count in (2, 1):
        if count == 1:
            assert condition("poisoned").is_success
        roll = use(KIT, detail="Manacles").json()["roll"]
        assert len(roll["dice"]) == count and roll["modifier"] == 6 and roll["testSucceeded"]
    assert use(KIT, 1).json()["roll"]["modifier"] == 3
