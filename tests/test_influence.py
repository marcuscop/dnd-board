"""SRD 5.2.1 pp. 177–178, 182–184. Only the DM judges an appeal."""
import pytest

from dnd_board import server
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_dodge import start, turn, condition
from test_first_aid import A, B
from test_hide import face
from test_ready_attack import left
from test_unarmed_actions import BASE, client, party, room


def npc(public=True):
    target = client.post(BASE + "/npcs?playerKey=dm", json={"name": "Guard"}).json()["id"]
    if public:
        assert client.post(BASE + "/interactions/trade?playerKey=dm", json=dict(npc=target, opened=False)).is_success
    return target


def ask(target, approach="Offer payment", actor=A, user=None, **extra):
    return client.post(f"{BASE}/sheet/{actor}/influence", params={"playerKey":user or actor, **({"turnId":turn()} if room().encounter else {})},
                       json=dict(target=target, approach=approach, **extra))


def propose(*args, **kwargs):
    result = ask(*args, **kwargs)
    assert result.is_success, result.text
    return result.json()["proposal"]["id"]


def decide(key, response="Hesitant", user="dm", **details):
    ruling = dict(response=response)
    if response == "Hesitant":
        ruling.update(ability="charisma", skill="intimidation")
    return client.post(f"{BASE}/proposals/{key}/approve?playerKey={user}", json={"influence": ruling | details})


@pytest.mark.parametrize("response", ["Willing", "Unwilling", "Hesitant"])
def test_willingness(monkeypatch, response):
    target = npc()
    start()
    prior = len(room().roll_history)
    key = propose(target)
    assert left(ResourceId.ACTION) and len(room().roll_history) == prior
    assert decide(key, response, user=A).status_code == 403
    assert client.post(f"{BASE}/proposals/{key}/approve?playerKey=dm").status_code == 409
    face(monkeypatch, 1)
    checkpoint(monkeypatch, room(), lambda: decide(key, response))
    assert not left(ResourceId.ACTION) and not room().proposals
    assert len(room().failed_appeals) == (response == "Hesitant")
    events = [e for e in room().events if "Offer payment" in e.summary]
    assert len(events) == 1 and response in events[0].summary
    assert (events[0].kind == "influence") == (response != "Hesitant")
    assert decide(key).status_code == 404
    assert decide(propose(target, "Sing"), "Willing").status_code == 409


def test_denials():
    target = npc()
    for victim in [npc(False), A, B, "missing"]:
        assert ask(victim).status_code == 409
    assert ask(target, user=B).status_code == 403
    assert ask(target, response="Willing").status_code == 422
    assert ask(target, "  ").status_code == 422
    assert ask(target, "_", _decision={"response":"Willing"}).status_code == 422
    start()
    assert condition("incapacitated").is_success
    key = propose(target)
    assert decide(key, "Willing").status_code == 400
    assert key in room().proposals and left(ResourceId.ACTION)


@pytest.mark.parametrize("score,dc", [(10, 15), (15, 15), (19, 19)])
def test_dc(monkeypatch, score, dc):
    target = npc()
    original = server.visible_sheets
    def sheets(*args):
        result = original(*args)
        for sheet in result:
            if sheet.id == target:
                sheet.abilityScores.intelligence = score
        return result
    monkeypatch.setattr(server, "visible_sheets", sheets)
    face(monkeypatch, dc)
    result = decide(propose(target))
    assert result.is_success, result.text
    roll = result.json()["roll"]
    assert roll["testSucceeded"] and roll["testDifficultyClass"] == dc and not room().failed_appeals
    assert "Complies" in roll["label"]
    assert decide(propose(target), dc=20).json()["roll"]["testSucceeded"] is False


@pytest.mark.parametrize("attitude", ["Friendly", "Indifferent", "Hostile"])
def test_attitude(attitude):
    result = decide(propose(npc()), attitude=attitude)
    assert result.is_success, result.text
    roll = result.json()["roll"]
    assert bool(roll.get("d20Advantage")) == (attitude == "Friendly")
    assert bool(roll.get("d20Disadvantage")) == (attitude == "Hostile")
    assert attitude in roll["label"]


@pytest.mark.parametrize("skill", ["deception", "persuasion", "intimidation", "performance", "animalHandling"])
def test_approach(skill):
    key = propose(npc())
    options = dict(skill=skill)
    if skill in ("deception", "persuasion", "animalHandling"):
        assert decide(key, **options).status_code == 409
        if skill == "animalHandling":
            options.update(ability="wisdom", beastOrMonstrosity=True)
        else:
            options.update(understood=True)
    result = decide(key, **options)
    assert result.is_success, result.text
    assert result.json()["roll"]["checkSkill"] == skill


@pytest.mark.parametrize("minutes", [None, 2, 0])
def test_retry(monkeypatch, minutes):
    target, other = npc(), npc()
    face(monkeypatch, 1)
    assert decide(propose(target), **({} if minutes is None else dict(waitMinutes=minutes))).is_success
    server.rooms.clear()
    if minutes == 0:
        assert not room().failed_appeals and ask(target).is_success
        return
    assert ask(target, "OFFER   payment").status_code == 409
    assert decide(propose(other), "Willing").is_success
    assert decide(propose(target, actor=B), "Unwilling").is_success
    key = propose(target, "Ask for mercy")
    assert decide(key, "Willing").status_code == 409
    assert decide(key, "Willing", distinct=True).is_success
    server.elapse_time(room(), (minutes or 1440) * 60 - 1)
    assert ask(target).status_code == 409
    server.elapse_time(room(), 1)
    assert not room().failed_appeals and ask(target).is_success


@pytest.mark.parametrize("kind", ["inspiration", "lucky"])
def test_kept(monkeypatch, kind):
    from dnd_board.rules.feats import general_feat_feature
    target = npc()
    if kind == "lucky":
        room().party.members[0].sheet.feats = [general_feat_feature("lucky")]
    else:
        room().resource_uses.setdefault(A, {})["heroicInspiration"] = 1
    start()
    face(monkeypatch, 1)
    result = decide(propose(target), dc=15).json()
    assert not room().failed_appeals
    if kind == "inspiration":
        url = BASE + "/inspiration/" + result["inspiration"]["id"] + "?playerKey=player-1&dieIndex=0"
    else:
        url = BASE + "/resolution-prompts/" + result["prompt"]["id"] + "/respond?playerKey=player-1&use=true"
    face(monkeypatch, 19 if kind == "inspiration" else 2)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert bool(room().failed_appeals) == (kind == "lucky")
    assert not left(ResourceId.ACTION)


@pytest.mark.parametrize("attitude", ["Indifferent", "Hostile"])
def test_charmer(attitude):
    from dnd_board.application.room_state import ActiveConditionSource, ActiveConcentration
    from dnd_board.character_sheet import ConditionType, SpellId
    target = npc()
    room().condition_overrides[target] = [ConditionType.CHARMED]
    spell = SpellId.DOMINATE_PERSON
    room().active_concentrations[A] = ActiveConcentration(
        A, spell, "Dominate Person", [ActiveConditionSource(target, ConditionType.CHARMED, spell, A)])
    roll = decide(propose(target), attitude=attitude).json()["roll"]
    assert "Charmer" in roll["label"]
    assert len(roll["dice"]) == (1 if attitude == "Hostile" else 2)
    assert "Charmer" not in decide(propose(target, actor=B)).json()["roll"]["label"]


def test_expertise(monkeypatch):
    from dnd_board.character_sheet import ProficiencyLevel
    target = npc()
    room().party.members[0].sheet.baseSkills = {"persuasion": ProficiencyLevel.EXPERTISE}
    face(monkeypatch, 9)
    roll = decide(propose(target), dc=15, skill="persuasion", understood=True).json()["roll"]
    assert roll["total"] == 15 and roll["testSucceeded"]


def test_elapsed_checkpoint(monkeypatch):
    target = npc()
    face(monkeypatch, 1)
    assert decide(propose(target)).is_success
    payload = dict(revision=room().rest_progress.revision, minutes=1440)
    checkpoint(monkeypatch, room(), lambda: client.post(BASE + "/time?playerKey=dm", json=payload))
    assert not room().failed_appeals and ask(target).is_success


def test_delete_checkpoint(monkeypatch):
    import asyncio

    target = npc()
    face(monkeypatch, 1)
    assert decide(propose(target)).is_success
    saved = server.save_path(room().id)
    before = saved.read_bytes(), list(room().failed_appeals), list(room().events)
    dm = server.Player("dm", "DM", "dm", None, room().id)
    sent = []

    async def observe(_, message):
        sent.append(message["type"])

    def fail(*args):
        raise OSError("disk full")

    monkeypatch.setattr(server, "broadcast", observe)
    monkeypatch.setattr(server, "send", observe)
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        asyncio.run(server.delete_token(room(), dm, target))
    assert sent == ["token_delete_failed"] and target in room().tokens
    assert before == (saved.read_bytes(), room().failed_appeals, room().events)
    asyncio.run(server.delete_token(room(), dm, target))
    assert sent == ["token_delete_failed", "token_deleted"]
    assert target not in room().tokens and not room().failed_appeals
    server.rooms.clear()
    assert target not in room().tokens and not room().failed_appeals
