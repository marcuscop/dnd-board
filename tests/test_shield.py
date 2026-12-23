"""Shield as a response to a live attack or targeting event, SRD 5.2.1 pp. 146, 161–162."""
from copy import deepcopy
import json

import pytest

import test_hit_spells as smite
from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, ConditionType, PartyMemberSheet, SpellId, SpellSource
from dnd_board.rules.encounter import UsageScope, participant_state, record_interaction_usage
from dnd_board.rules.shared.resources import ResourceId
from test_cast_payment import checkpoint
from test_held import BASE, CASTER, GUARD, advance, hold, release
from test_spell_interrupt import left, slots
from test_spell_sources import cast_turn, grant, setup_caster, start_turns

WARD = BASE + "/sheet/" + GUARD
WIZARD = CharacterClassLevel(ClassType.WIZARD, 5)
SHIELD = grant(SpellId.SHIELD, SpellSource.WIZARD)


def campaign():
    return server.get_or_create_room("spell-source")


def setup(monkeypatch, *, face=5, ac=10, counter=False):
    spells = [SpellId.FIRE_BOLT, SpellId.MAGIC_MISSILE, SpellId.BURNING_HANDS]
    if counter:
        spells.append(SpellId.COUNTERSPELL)
    client = setup_caster([grant(key, SpellSource.WIZARD) for key in spells])
    campaign().party.members[0].sheet.classes = [WIZARD]
    start_turns(client, PartyMemberSheet(classes=[WIZARD], spells=[SHIELD], armorClass=ac))
    monkeypatch.setattr("random.randint", lambda a, b: face if b == 20 else 2)
    return client


def guard():
    room = campaign()
    return server.token_to_sheet(room.tokens[GUARD], room.id, room.hit_points.get(GUARD))


def incoming(client, spell="fireBolt", *, target=GUARD, **params):
    result = cast_turn(client, spell, targets=json.dumps([target]), **params)
    assert result.is_success, result.text


def prompt_url():
    prompt, = campaign().pending_resolution_prompts.values()
    assert prompt.label == "Shield" and prompt.ownerSheetId == GUARD
    return f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={GUARD}&use=true&choice="


def retry(monkeypatch, attempt):
    room = campaign()
    def pending():
        return deepcopy((room.selection, {key: (p.active.execution, p.active.context.attackRollOutcomes,
                                                p.interactionEvent, p.outcomePrefixes)
                                          for key, p in room.pending_effect_executions.items()}))

    before = pending()

    def checked():
        response = attempt()
        if response.status_code == 503:
            assert pending() == before
        return response

    checkpoint(monkeypatch, room, checked)
    assert not campaign().selection and not campaign().pending_effect_executions


@pytest.mark.parametrize("face,ac,damage", [(5, 10, 0), (8, 10, 4), (20, 25, 8)])
def test_hit_boundary(monkeypatch, face, ac, damage):
    client = setup(monkeypatch, face=face, ac=ac)
    incoming(client)
    assert guard().hp.current == 20
    url = prompt_url() + "shield-2"
    retry(monkeypatch, lambda: client.post(url))
    room = campaign()
    assert guard().armorClass == ac + 5 and guard().hp.current == 20 - damage
    assert participant_state(room.encounter, GUARD).hitDefense == ConditionType.SHIELDED
    assert left(room, GUARD, ResourceId.REACTION) == 0
    assert slots(room, GUARD, 1) == 4 and slots(room, GUARD, 2) == 2
    assert not room.active_concentrations and client.post(url).status_code == 404
    assert advance(client).is_success
    server.rooms.clear()
    assert guard().armorClass == ac and left(campaign(), GUARD, ResourceId.REACTION) == 1


@pytest.mark.parametrize("face,spell", [(1, "fireBolt"), (2, "fireBolt"), (5, "burningHands")])
def test_no_trigger(monkeypatch, face, spell):
    client = setup(monkeypatch, face=face)
    incoming(client, spell)
    room = campaign()
    assert not room.pending_resolution_prompts and not room.selection
    assert guard().hp.current == (14 if spell == "burningHands" else 20)
    assert left(room, GUARD, ResourceId.REACTION) == 1


def test_private_skip(monkeypatch):
    client = setup(monkeypatch)
    incoming(client)
    url = prompt_url()
    for key in (GUARD, CASTER, "dm"):
        prompts = client.get(BASE + "/sheet", params=dict(playerKey=key)).json()["pendingResolutionPrompts"]
        assert bool(prompts) == (key != CASTER)
        for prompt in prompts:
            assert set(prompt["sourceRoll"]) == set(prompt["pendingRoll"]) == {"id"}
            assert "responseRolls" not in prompt and "Fire Bolt" not in prompt["description"]
    assert client.post(url.replace(GUARD, CASTER) + "shield-1").status_code == 403
    assert client.post(url + "shield-4").status_code == 409
    assert client.delete(BASE + "/encounter?playerKey=dm").status_code == 409
    retry(monkeypatch, lambda: client.post(url + "skip"))
    room = campaign()
    assert guard().hp.current == 16 and guard().armorClass == 10
    assert slots(room, GUARD, 1) == 4 and left(room, GUARD, ResourceId.REACTION) == 1


@pytest.mark.parametrize("blocker", ["incapacitated", "slowed", "reaction", "slot"])
def test_ineligible(monkeypatch, blocker):
    client = setup(monkeypatch)
    room = campaign()
    if blocker == "slot":
        room.encounter = record_interaction_usage(room.encounter, GUARD, ResourceId.SPELL_SLOT, UsageScope.ONCE_ON_ANY_TURN)
    elif blocker == "reaction":
        assert client.post(f"{BASE}/encounter/participants/{GUARD}/resources/reaction?playerKey=dm&current=0").is_success
    else:
        assert client.post(f"{WARD}/conditions/{blocker}?playerKey=dm&active=true").is_success
    incoming(client)
    assert not room.pending_resolution_prompts and guard().hp.current == 16


@pytest.mark.parametrize("save", [1, 20])
def test_counterspell(monkeypatch, save):
    client = setup(monkeypatch, counter=True)
    incoming(client)
    assert client.post(prompt_url() + "shield-1").is_success
    room = campaign()
    prompt, = room.pending_resolution_prompts.values()
    assert prompt.ownerSheetId == CASTER and guard().hp.current == 20
    monkeypatch.setattr("random.randint", lambda a, b: save if b == 20 else 2)
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={CASTER}&use=true&choice={prompt.interruptSlots[0].id}"
    retry(monkeypatch, lambda: client.post(url))
    room = campaign()
    assert slots(room, CASTER, 3) == 1 and slots(room, GUARD, 1) == (3 if save == 20 else 4)
    assert all(left(room, key, ResourceId.REACTION) == 0 for key in (GUARD, CASTER))
    assert guard().hp.current == (20 if save == 20 else 16)
    assert guard().armorClass == (15 if save == 20 else 10)


@pytest.mark.parametrize("choice", ["skip", "shield-1"])
def test_before_smite(monkeypatch, choice):
    client = smite.setup(monkeypatch, face=10)
    room = smite.live()
    room.party.members[1].sheet.spells.append(SHIELD)
    server.save_room_to_disk(room)
    prompt = smite.attack(client)["prompt"]
    assert prompt["label"] == "Shield"
    result = smite.answer(client, prompt, choice, GUARD)
    assert result.is_success, result.text
    if choice == "skip":
        assert "prompt" not in result.json()
        prompt, = client.get(smite.BASE + "/sheet?playerKey=player-1").json()["pendingResolutionPrompts"]
        assert prompt["label"] == "Divine Smite"
        assert smite.answer(client, prompt, "divineSmite-free").is_success
        assert room.hit_points[GUARD] == 97
    else:
        assert result.json()["resolution"]["targetHp"]["current"] == 100
        assert not room.pending_resolution_prompts and smite.left(ResourceId.PALADINS_SMITE) == 1


def test_direct_darts(monkeypatch):
    client = setup(monkeypatch)
    def dart(index, target=GUARD):
        incoming(client, "magicMissile", target=target, level=1, instanceIndex=index)
    dart(0)
    assert guard().hp.current == 20
    url = prompt_url() + "shield-1"
    retry(monkeypatch, lambda: client.post(url))
    dart(1)
    dart(2, CASTER)
    server.rooms.clear()
    room = campaign()
    assert guard().hp.current == 20 and guard().armorClass == 15 and room.hit_points[CASTER] == 27
    assert slots(room, CASTER, 1) == slots(room, GUARD, 1) == 3
    assert not room.pending_resolution_prompts


@pytest.mark.parametrize("choice", ["skip", "shield-1"])
def test_split_volley(monkeypatch, choice):
    client = setup(monkeypatch)
    assert hold(client, "magicMissile", slot=1).is_success
    assert advance(client).is_success
    assert release(client, targets=[CASTER, GUARD, GUARD]).is_success
    # The first dart is assigned to the caster. All decisions precede even that damage.
    room = campaign()
    assert room.hit_points.get(CASTER, 30) == 30 and guard().hp.current == 20
    url = prompt_url() + choice
    retry(monkeypatch, lambda: client.post(url))
    room = campaign()
    assert room.hit_points[CASTER] == 27 and guard().hp.current == (14 if choice == "skip" else 20)
    assert slots(room, GUARD, 1) == (4 if choice == "skip" else 3)
    assert not room.active_concentrations
    if choice != "skip":
        # When cast on the defender's own turn, both protections survive the round boundary.
        assert advance(client).is_success and guard().armorClass == 15
        incoming(client)
        assert guard().hp.current == 20 and not campaign().pending_resolution_prompts
        assert advance(client).is_success and guard().armorClass == 10


@pytest.mark.parametrize("path", ["cast", "dismiss", "expire", "remove", "end"])
def test_manual_checkpoint(monkeypatch, path):
    client = setup(monkeypatch)
    room = campaign()
    turn = room.encounter.turnId

    def cast(**params):
        return client.post(WARD + "/spells/shield/rolls/effect", params=dict(playerKey=GUARD, turnId=turn, **params))

    assert cast(targets=json.dumps([CASTER])).status_code == 400
    if path != "cast":
        assert cast().is_success and guard().armorClass == 15
        assert not room.pending_rolls
    if path == "dismiss":
        url = f"{WARD}/dismiss-defense?playerKey={GUARD}&turnId={turn}"
        assert client.post(url.replace("playerKey=" + GUARD, "playerKey=" + CASTER)).status_code == 403
        assert client.post(url + "old").status_code == 409
        cond = WARD + "/conditions/incapacitated?playerKey=dm&active="
        assert client.post(cond + "true").is_success
        assert client.post(url).status_code == 409 and guard().armorClass == 15
        assert client.post(cond + "false").is_success
    order = [dict(participantId=CASTER, initiative=19)]
    attempt = {
        "cast": cast,
        "dismiss": lambda: client.post(url),
        "expire": lambda: advance(client),
        "remove": lambda: client.put(BASE + "/encounter?playerKey=dm", json=order),
        "end": lambda: client.delete(BASE + "/encounter?playerKey=dm"),
    }[path]
    retry(monkeypatch, attempt)
    assert guard().armorClass == (15 if path == "cast" else 10)
    assert slots(campaign(), GUARD, 1) == 3
    if path == "dismiss":
        assert left(campaign(), GUARD, ResourceId.REACTION) == 0


def test_standalone_attack(monkeypatch):
    client = setup(monkeypatch)
    roll = cast_turn(client, "fireBolt", kind="attack").json()["roll"]
    url = f"{BASE}/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId={GUARD}"
    assert client.post(url).is_success
    answer = prompt_url() + "shield-1"
    retry(monkeypatch, lambda: client.post(answer))
    room = campaign()
    assert guard().armorClass == 15 and not room.pending_rolls
    assert left(room, GUARD, ResourceId.REACTION) == 0 and slots(room, GUARD, 1) == 3


@pytest.mark.parametrize("free", [True, False])
def test_grant_and_pact(monkeypatch, free):
    from dnd_board.character_builder import background_spell_entries, background_spell_resources
    from dnd_board.rules.backgrounds import BackgroundType
    from test_pact_magic import WARLOCK

    client = setup(monkeypatch)
    room = campaign()
    config = room.party.members[1].sheet
    config.classes = [WIZARD, WARLOCK]
    config.spells = background_spell_entries(BackgroundType.SAGE, (SpellId.SHIELD,))
    config.resources = background_spell_resources(BackgroundType.SAGE, (SpellId.SHIELD,))
    if free:
        room.encounter = record_interaction_usage(room.encounter, GUARD, ResourceId.SPELL_SLOT, UsageScope.ONCE_ON_ANY_TURN)
    server.save_room_to_disk(room)
    incoming(client)
    prompt, = room.pending_resolution_prompts.values()
    choices = [o.id for o in prompt.choiceOptions]
    if free:
        assert choices == ["shield-free", "skip"]
    else:
        assert "shield-pact-3" in choices and "shield-3" in choices
    assert client.post(prompt_url() + ("shield-free" if free else "shield-pact-3")).is_success
    server.rooms.clear()
    balances = {r.resource: r.currentUses for r in guard().resources}
    assert balances[ResourceId.MAGIC_INITIATE_FREE_CAST] == int(not free)
    assert balances[ResourceId.PACT_MAGIC_SLOTS] == (2 if free else 1)
    assert balances[ResourceId.THIRD_LEVEL_SPELL_SLOTS] == 2 and guard().armorClass == 15


def test_overlapping_defenses(monkeypatch):
    client = setup(monkeypatch)
    for condition in ["shielded", "shieldOfFaith"]:
        assert client.post(f"{WARD}/conditions/{condition}?playerKey=dm&active=true").is_success
    assert guard().armorClass == 17
    assert client.post(WARD + "/spells/shield/rolls/effect", params=dict(playerKey=GUARD, turnId=campaign().encounter.turnId)).is_success
    assert guard().armorClass == 17
    incoming(client, "magicMissile", level=1, instanceIndex=0)
    assert guard().hp.current == 20 and not campaign().pending_resolution_prompts
    assert advance(client).is_success
    assert guard().armorClass == 17 and not guard().hitDefense


@pytest.mark.parametrize("manual", [False, True])
def test_ends_invisibility(monkeypatch, manual):
    client = setup(monkeypatch, face=20)
    assert client.post(f"{WARD}/conditions/invisible?playerKey=dm&active=true").is_success
    if manual:
        url = f"{WARD}/spells/shield/rolls/effect?playerKey={GUARD}&turnId={campaign().encounter.turnId}"
    else:
        incoming(client)
        url = prompt_url() + "shield-1"
    retry(monkeypatch, lambda: client.post(url))
    assert ConditionType.INVISIBLE not in guard().conditions and guard().armorClass == 15
    assert guard().hp.current == (20 if manual else 12)


def test_external_trigger_self_only(monkeypatch):
    client = setup(monkeypatch)
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    roll = client.post(WARD + "/spells/shield/rolls/effect", params=dict(playerKey=GUARD)).json()["roll"]
    url = f"{BASE}/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId="
    assert client.post(url + CASTER).status_code == 409
    retry(monkeypatch, lambda: client.post(url + GUARD))
    assert guard().armorClass == 15


def test_private_attacker(monkeypatch):
    from dataclasses import replace
    from dnd_board.character_sheet import TokenKind

    client = setup(monkeypatch)
    roll = cast_turn(client, "fireBolt", kind="attack").json()["roll"]
    room = campaign()
    room.tokens["hidden"] = replace(room.tokens[CASTER], id="hidden", kind=TokenKind.ASSET, owner="dm")
    pending, = room.pending_rolls.values()
    pending.sheetId = pending.tokenId = "hidden"
    pending.sourceLabel = "Secret"
    sent = {}

    async def capture(player, message):
        if message["type"] == "resolution_prompt_created":
            sent[player.player_key] = message["prompt"]

    monkeypatch.setattr(server, "send", capture)
    for key in ("dm", GUARD, CASTER):
        room.players[key] = server.Player(key, key, key, None, room.id)
    assert client.post(f"{BASE}/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId={GUARD}").is_success
    prompt, = client.get(BASE + "/sheet?playerKey=" + GUARD).json()["pendingResolutionPrompts"]
    assert set(sent) == {"dm", GUARD} and prompt == sent[GUARD]
    assert "Secret" not in json.dumps(prompt) and "hidden" not in json.dumps(prompt)
    assert set(prompt["sourceRoll"]) == set(prompt["pendingRoll"]) == {"id"}


def test_two_defenders(monkeypatch):
    from dataclasses import replace

    client = setup(monkeypatch)
    room = campaign()
    third = "player-3"
    room.party.members.append(replace(deepcopy(room.party.members[1]), id=third, name="Sage"))
    server.save_room_to_disk(room)
    server.rooms.clear()
    order = [dict(participantId=key, initiative=20-i) for i, key in enumerate([CASTER, GUARD, third])]
    assert client.put(BASE + "/encounter?playerKey=dm", json=order).is_success
    assert hold(client, "magicMissile", slot=1).is_success
    assert advance(client).is_success
    assert release(client, targets=[GUARD, GUARD, third]).is_success
    assert client.post(prompt_url() + "skip").is_success
    assert guard().hp.current == 20
    prompt, = campaign().pending_resolution_prompts.values()
    assert prompt.ownerSheetId == third
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey={third}&choice=shield-1"
    retry(monkeypatch, lambda: client.post(url))
    assert guard().hp.current == 14 and campaign().hit_points.get(third, 20) == 20
    assert participant_state(campaign().encounter, third).hitDefense == ConditionType.SHIELDED


def test_blocked_dart_card(monkeypatch):
    client = setup(monkeypatch)
    assert client.post(f"{WARD}/conditions/shielded?playerKey=dm&active=true").is_success
    roll = cast_turn(client, "magicMissile", level=1, instanceIndex=0).json()["roll"]
    url = f"{BASE}/rolls/{roll['id']}/resolve?playerKey=dm&targetSheetId={GUARD}"
    retry(monkeypatch, lambda: client.post(url))
    assert guard().hp.current == 20 and not campaign().pending_rolls
