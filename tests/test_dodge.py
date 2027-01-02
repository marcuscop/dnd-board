"""SRD 5.2.1 p. 181. Use real turn payments, target drops and save responses."""
import pytest

from dnd_board import server
from test_cast_payment import checkpoint
from test_unarmed_actions import BASE, act, answer, client, party, room, sheet

ORDER = [dict(participantId=f"player-{i}", initiative=20-i) for i in (1, 2)]
ENCOUNTER = BASE + "/encounter"
FIRST = BASE + "/sheet/player-1"


def start():
    assert client.post(ENCOUNTER + "?playerKey=dm", json=ORDER).is_success


def turn():
    return room().encounter.turnId


def take(key="player-1", stamp=None):
    return client.post(FIRST + "/dodge", params=dict(playerKey=key, turnId=stamp or turn()))


def advance():
    return client.post(ENCOUNTER + "/advance", params=dict(playerKey="dm", turnId=turn()))


def condition(name, active=True, actor=1):
    return client.post(f"{BASE}/sheet/player-{actor}/conditions/{name}", params=dict(playerKey="dm", active=active))


def test_payment():
    assert take(stamp="outside").status_code == 409
    start()
    stamp = turn()
    assert take("player-2").status_code == 403
    assert take(stamp="old").status_code == 409
    assert take().is_success and sheet(1).dodging
    assert take().status_code == 409
    assert client.post(FIRST + "/resources/actionSurge/rolls/actionSurge?playerKey=player-1&turnId=" + stamp).is_success
    assert take("dm").is_success
    assert take().status_code == 409
    assert advance().is_success
    server.rooms.clear()
    assert sheet(1).dodging and not sheet().dodging
    assert take().status_code == 409
    assert advance().is_success and not sheet(1).dodging
    assert take(stamp=stamp).status_code == 409
    assert condition("incapacitated").is_success
    assert take().status_code == 400 and not sheet(1).dodging


@pytest.mark.parametrize("effect", ["grappled", "restrained", "stunned", "incapacitated", "paralyzed"])
def test_loss(effect):
    start()
    assert take().is_success
    assert condition(effect).is_success and not sheet(1).dodging
    assert condition(effect, False).is_success
    server.rooms.clear()
    assert not sheet(1).dodging


def test_zero():
    start()
    assert condition("restrained").is_success
    assert take().json()["dodging"] is False
    assert condition("restrained", False).is_success
    assert not sheet(1).dodging and take().status_code == 409


def test_saves():
    start()
    assert take().is_success and condition("blinded").is_success

    def roll(kind="saving-throw", ability="dexterity"):
        return client.post(FIRST + f"/rolls/{kind}?playerKey=player-1&ability={ability}").json()["roll"]

    for _ in range(2):
        assert roll()["d20Advantage"]
    assert len(roll(ability="strength")["dice"]) == len(roll("ability-check")["dice"]) == 1
    assert client.post(FIRST + "/circumstance?playerKey=dm&test=savingThrow&mode=disadvantage").is_success
    assert len(roll()["dice"]) == 1
    assert condition("restrained").is_success and roll()["d20Disadvantage"]
    assert condition("paralyzed").is_success and roll()["automaticSaveFailure"]


def attack():
    assert advance().is_success
    card = client.post(BASE + "/sheet/player-2/rolls/attack?attackId=unarmedStrike&playerKey=player-2&turnId=" + turn()).json()["roll"]
    return BASE + "/rolls/" + card["id"] + "/resolve?targetSheetId=player-1&playerKey=dm"


@pytest.mark.parametrize("effect,visible,hidden", [(None, 2, 2), ("invisible", 2, 2), ("blinded", 2, 1)])
def test_attacks(effect, visible, hidden):
    start()
    assert take().is_success
    if effect:
        assert condition(effect, actor=2).is_success
    url = attack()
    assert client.post(url).status_code == 409
    seen = client.post(url + "&defenderSeesAttacker=true&preserveRoll=true").json()["resolution"]["roll"]
    assert seen["d20Disadvantage"] and len(seen["dice"]) == visible
    unseen = client.post(url + "&defenderSeesAttacker=false").json()["resolution"]["roll"]
    assert len(unseen["dice"]) == hidden
    assert unseen["d20Advantage"] and bool(unseen["d20Disadvantage"]) == (hidden == 1)
    assert sheet(1).dodging


@pytest.mark.parametrize("ability", ["dexterity", "strength"])
def test_grapple(monkeypatch, ability):
    start()
    assert take().is_success and advance().is_success
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    assert act(source=2, target=1, turn="&turnId=" + turn()).is_success
    roll = answer("fail=false&ability=" + ability, key=1).json()["roll"]
    assert len(roll["dice"]) == (2 if ability == "dexterity" else 1)
    server.rooms.clear()
    assert sheet(1).speed == 0 and not sheet(1).dodging


@pytest.mark.parametrize("lose", [False, True])
def test_lightning(lose):
    import test_lightning as storm
    api = storm.setup()
    assert storm.use(api).is_success
    storm.clear(api)
    assert storm.advance(api).is_success
    path = storm.BASE + "/sheet/player-2"
    assert api.post(path + "/dodge?playerKey=player-2&turnId=" + storm.live()[0].encounter.turnId).is_success
    assert storm.advance(api).is_success
    if lose:
        assert api.post(path + "/conditions/grappled?playerKey=dm&active=true").is_success
    card = storm.use(api, "strike").json()["roll"]
    save = storm.resolve(api, card).json()["resolution"]["responseRolls"][0]
    assert len(save["dice"]) == (1 if lose else 2)


@pytest.mark.parametrize("path", ["take", "advance", "edit", "end", "condition", "hp", "hp_holding", "exhaustion", "attack", "grapple"])
def test_checkpoint(monkeypatch, path):
    if path == "hp_holding":
        assert act().is_success and answer().is_success
        assert sheet().speed == 0
    if path == "exhaustion":
        room().party.members[0].sheet.speed = 25
        server.save_room_to_disk(room())
    start()
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    if path != "take":
        assert take().is_success
    if path in ("advance", "edit", "grapple"):
        assert advance().is_success
    if path == "attack":
        url = attack()
    if path == "grapple":
        assert act(source=2, target=1, turn="&turnId=" + turn()).is_success
    def correct_hp():
        return client.post(FIRST + "/hp?playerKey=dm", json={"current": 0})

    attempt = {
        "take": take, "advance": advance,
        "edit": lambda: client.put(ENCOUNTER + "?playerKey=dm", json=ORDER[1:]),
        "end": lambda: client.delete(ENCOUNTER + "?playerKey=dm"),
        "condition": lambda: condition("stunned"),
        "hp": correct_hp, "hp_holding": correct_hp,
        "exhaustion": lambda: client.post(FIRST + "/exhaustion?playerKey=dm&level=5"),
        "attack": lambda: client.post(url + "&defenderSeesAttacker=true"),
        "grapple": lambda: answer("fail=false&ability=dexterity", key=1),
    }[path]
    checkpoint(monkeypatch, room(), attempt)
    assert sheet(1).dodging == (path in {"take", "attack"})
    if path == "hp_holding":
        assert not room().grapples and sheet().speed > 0


@pytest.mark.parametrize("view", ["seen", "absent"])
def test_nested_spell(view, monkeypatch):
    from dataclasses import replace
    from dnd_board.character_sheet import AbilityType, RollResolutionMode, build_attack_roll_payload
    from dnd_board.rules.shared.effects import AttackRoll, AttackRollEffect, AttackRollType

    start()
    assert take().is_success and advance().is_success
    source = sheet()
    trigger = replace(
        build_attack_roll_payload(source, source.owner, source.attacks[0]),
        resolution=RollResolutionMode.NONE, dice=[], die="", total=0,
        pendingEffect=AttackRollEffect(AttackRoll(AttackRollType.SPELL, AbilityType.INTELLIGENCE)),
    )
    room().pending_rolls[server.roll_queue_key(trigger)] = trigger
    url = BASE + "/rolls/" + trigger.id + "/resolve?targetSheetId=player-1&playerKey=dm"
    assert client.post(url).status_code == 409
    monkeypatch.setattr("random.randint", lambda a, b: b)
    attack_roll, = client.post(url + "&defenderSeesAttacker=true&targetSight=" + view).json()["resolution"]["responseRolls"]
    assert attack_roll["attackHit"] == (view == "seen")
    assert attack_roll["d20Disadvantage"] and len(attack_roll["dice"]) == 2


def test_fire_bolt(monkeypatch):
    import test_action_surge as fighter
    api, battle = fighter.party(caster=True)
    fighter.advance(api, battle)
    path = fighter.BASE + "/sheet/player-2"
    assert api.post(path + "/dodge?playerKey=dm&turnId=" + battle.encounter.turnId).is_success
    fighter.advance(api, battle)
    faces = iter([20, 1])
    monkeypatch.setattr("random.randint", lambda low, high: next(faces) if high == 20 else 1)
    card = fighter.use(api, battle, fighter.MAGIC).json()["roll"]
    url = fighter.BASE + "/rolls/" + card["id"] + "/resolve?targetSheetId=player-2&defenderSeesAttacker=true"
    assert api.post(url + "&playerKey=player-1").status_code == 403
    result = api.post(url + "&playerKey=dm").json()["resolution"]
    resolved = result["roll"]
    assert resolved["dice"] == [20, 1] and result["targetHp"]["current"] == 25
    assert sum(part["source"] == "Dodge" for part in resolved["modifierBreakdown"]) == 1


def test_grapple_reroll(monkeypatch):
    start()
    assert take().is_success and advance().is_success
    room().resource_uses.setdefault("player-1", {})["heroicInspiration"] = 1
    server.save_room_to_disk(room())
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    assert act(source=2, target=1, turn="&turnId=" + turn()).is_success
    assert answer("fail=false&ability=dexterity", key=1).is_success
    url = BASE + "/inspiration/" + room().pending_inspiration.id + "?playerKey=player-1&dieIndex=1"
    monkeypatch.setattr("random.randint", lambda a, b: 20)
    checkpoint(monkeypatch, room(), lambda: client.post(url))
    assert sheet(1).dodging and not room().grapples
    assert room().resource_uses["player-1"]["heroicInspiration"] == 0


def test_blindsight():
    start()
    assert take().is_success and condition("blinded").is_success
    url = attack()
    result = client.post(url + "&defenderSeesAttacker=true").json()["resolution"]["roll"]
    assert result["d20Advantage"] and result["d20Disadvantage"]
    assert len(result["dice"]) == 1
