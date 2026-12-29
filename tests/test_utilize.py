"""SRD 5.2.1 pp. 6–9, 64, 93, 191. Utilize and Alchemist's Supplies."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import EquipmentItem, ProficiencyLevel
from dnd_board.rules.feats import general_feat_feature
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import FIRST, advance, condition, start, turn
from test_ground_oil import change, patch
from test_jumping import configure
from test_lighting import A, B, grant, item
from test_ready_attack import left
from test_tinderbox import ground
from test_unarmed_actions import BASE, client, party, room

KIT = "alchemistsSupplies"


@pytest.fixture
def kit(party):
    return grant(KIT)


def check(key, task=0, **updates):
    args = dict(playerKey=A, tool=KIT, task=task, ability="intelligence", confirmed=True, item=key)
    if room().encounter:
        args["turnId"] = turn()
    if task == 1 and room().ground_oil:
        args.update(patch=patch().id, revision=patch().revision)
    else:
        args["subject"] = "Blue powder" if task == 0 else "Hearth"
    return client.post(FIRST + "/rolls/ability-check", params=args | updates)


@pytest.mark.parametrize("task", [0, 1])
@pytest.mark.parametrize("face", [14, 15])
def test_task(kit, monkeypatch, task, face):
    start()
    monkeypatch.setattr("random.randint", lambda *_: face)
    def attempt():
        result = check(kit, task)
        if result.is_success:
            roll = result.json()["roll"]
            assert roll["testDifficultyClass"] == 15 and roll["testSucceeded"] == (face >= 15)
            assert ("Hearth" if task else "Blue powder") in roll["label"]
            if not task:
                assert roll["label"].endswith("DM reveals the answer privately" if face >= 15 else "Inconclusive")
        return result
    checkpoint(monkeypatch, room(), attempt)
    assert not left(ResourceId.ACTION) and check(kit, task).status_code == 409
    assert item(kit).weight == 8 and item(kit).quantity == 1
    assert not room().ground_oil and not room().burning and not room().pending_rolls


def test_denials(kit):
    ground()
    start()
    assert check(kit, playerKey=B).status_code == 403
    assert check("missing").status_code == check("club").status_code == 409
    for bad in [dict(task=2), dict(task=[0, 1]), dict(confirmed=False), dict(ability="dexterity"), dict(subject=" "),
                dict(subject="A" * 81), dict(skill="bogus"), dict(difficultyClass=14), dict(bonus=True),
                dict(patch=patch().id, revision=patch().revision), dict(turnId="old")]:
        assert check(kit, **bad).status_code in (400, 409)
    assert check(kit, 1, revision="stale").status_code == 409
    assert condition("incapacitated").is_success and check(kit).status_code == 409
    assert left(ResourceId.ACTION) and not patch().lit
    assert advance().is_success and check(kit).status_code == 409


def test_legacy(party):
    room().party.members[0].sheet.equipment.append(EquipmentItem(KIT, "Alchemist's Supplies"))
    server.save_room_to_disk(room())
    server.rooms.clear()
    assert check(KIT).is_success


@pytest.mark.parametrize("trained,skill,dice,modifier", [
    (False, ProficiencyLevel.NONE, 1, 0),
    (True, ProficiencyLevel.NONE, 1, 3),
    (False, ProficiencyLevel.PROFICIENT, 1, 3),
    (True, ProficiencyLevel.PROFICIENT, 2, 3),
    (True, ProficiencyLevel.EXPERTISE, 2, 6),
])
def test_training(kit, trained, skill, dice, modifier):
    config = room().party.members[0].sheet
    config.proficiencies = ["Alchemist’s Supplies"] if trained else []
    config.baseSkills = {"arcana": skill}
    server.save_room_to_disk(room())
    roll = check(kit, skill="arcana").json()["roll"]
    assert len(roll["dice"]) == dice and roll["modifier"] == modifier
    assert condition("poisoned").is_success
    if dice == 2:
        assert len(check(kit, skill="arcana").json()["roll"]["dice"]) == 1


@pytest.mark.parametrize("level", [2, 3])
def test_fast_hands(kit, level, monkeypatch):
    configure(level=level)
    if level == 2:
        assert check(kit, bonus=True).status_code == 409
    else:
        checkpoint(monkeypatch, room(), lambda: check(kit, bonus=True))
        assert not left(ResourceId.BONUS_ACTION) and left(ResourceId.ACTION)
        assert check(kit, bonus=True).status_code == 409 and check(kit).is_success


@pytest.mark.parametrize("policy", ["approval", "adjudication"])
def test_review(kit, policy, monkeypatch):
    ground()
    start()
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=" + policy).is_success
    proposal = check(kit, 1, skill="arcana").json()["proposal"]
    assert all(word in proposal["label"] for word in ["East gate", "Start a fire", "Arcana", "DC 15"])
    assert left(ResourceId.ACTION) and not patch().lit
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={"targets":[B]}).status_code == 400
    monkeypatch.setattr("random.randint", lambda *_: 15)
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert not left(ResourceId.ACTION) and patch().lit and patch().anchor == A


@pytest.mark.parametrize("path", ["fail", "success", "inspiration", "lucky"])
def test_ignite(kit, path, monkeypatch):
    ground()
    assert change("enter").is_success
    if path == "lucky":
        room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    if path == "inspiration":
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda *_: 15 if path == "success" else 3)
    attempt = lambda: check(kit, 1)
    if path in ("inspiration", "lucky"):
        result = attempt().json()
        assert not patch().lit and change("light").status_code == 409
        if path == "inspiration":
            url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?dieIndex=0&playerKey="
        else:
            url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?use=true&playerKey="
        assert client.post(url + B).status_code == 403
        monkeypatch.setattr("random.randint", lambda *_: 15)
        attempt = lambda: client.post(url + A)
    checkpoint(monkeypatch, room(), attempt)
    assert patch().lit == (path != "fail") and not left(ResourceId.ACTION)
    assert sum("Start a fire" in e.summary for e in room().events) == 1
    assert advance().is_success and advance().is_success
    assert next(s for s in server.all_room_sheets(room()) if s.id == B).hp.current == (30 if path == "fail" else 25)


@pytest.mark.parametrize("change_type", ["hand", "transfer", "area"])
def test_stale_review(kit, change_type):
    ground()
    dagger = grant("dagger")
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    proposal = check(kit, 1).json()["proposal"]
    if change_type == "area":
        assert change("enter").is_success
    elif change_type == "transfer":
        assert client.post(FIRST + "/inventory?playerKey=" + A, json=dict(action="give", item=kit, target=B)).is_success
    else:
        assert client.post(FIRST + "/equipment/" + dagger + "/slot?playerKey=" + A + "&slot=offHand").is_success
    path = server.save_path(room().id)
    before = path.read_bytes()
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    assert client.post(url, json={}).status_code == 409 and path.read_bytes() == before and not patch().lit


def test_catalog(kit):
    from dnd_board.rules.equipment import EquipmentCategory, EquipmentId, equipment_definition
    from dnd_board.rules.shared.tool_types import ToolType
    from dnd_board.rules.tools import tool_definition
    stock = equipment_definition(EquipmentId.ALCHEMISTS_SUPPLIES)
    definition = tool_definition(ToolType.ALCHEMISTS_SUPPLIES)
    assert stock.category == EquipmentCategory.TOOL and stock.cost == definition.cost
    assert stock.weightLb == definition.weightLb == item(kit).weight


def test_other_tool(kit, monkeypatch):
    configure(level=3)
    assert client.post(BASE + "/action-policy?playerKey=dm&policy=approval").is_success
    params = dict(playerKey=A, ability="wisdom", tool="diceSet", task=1, turnId=turn(), bonus=True,
                  item="@shared", confirmed=True, subject="Tavern")
    proposal = client.post(FIRST + "/rolls/ability-check", params=params).json()["proposal"]
    assert all(s in proposal["label"] for s in ["Win the game", "DC 20", "Fast Hands"])
    url = BASE + "/proposals/" + proposal["id"] + "/approve?playerKey=dm"
    checkpoint(monkeypatch, room(), lambda: client.post(url, json={}))
    assert not left(ResourceId.BONUS_ACTION) and left(ResourceId.ACTION)
