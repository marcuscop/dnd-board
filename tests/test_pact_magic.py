"""SRD 5.2.1 pp. 25–26, 66, 70–72, 105. Shared levels, independent payments."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import CharacterClassLevel, ClassType, PartyMemberSheet, SpellId, SpellSource
from dnd_board.rules.pact_magic import pact_pool
from dnd_board.rules.shared.resources import ResourceId
from test_spell_sources import BASE, PATH, cast_turn, grant, live, setup_caster, start_turns
from test_table_spells import cast, participant

PACT = ResourceId.PACT_MAGIC_SLOTS
ORDINARY = ResourceId.THIRD_LEVEL_SPELL_SLOTS
POINTS = ResourceId.SORCERY_POINTS
KEY = "pact-comprehendLanguages-3"
WARLOCK = CharacterClassLevel(ClassType.WARLOCK, 5)
SORCERER = CharacterClassLevel(ClassType.SORCERER, 5)


def setup(source=SpellSource.SORCERER, *, ward=False, recall=False):
    client = setup_caster([grant(SpellId.COMPREHEND_LANGUAGES, source),
                           grant(SpellId.HEALING_WORD, SpellSource.CLERIC)])
    room, _ = live()
    config = room.party.members[0].sheet
    config.classes = [SORCERER, WARLOCK]
    if recall:
        from dnd_board.rules.feats import general_feat_feature
        config.feats = [general_feat_feature("boonOfSpellRecall")]
    start_turns(client, PartyMemberSheet(
        classes=[WARLOCK, CharacterClassLevel(ClassType.WIZARD, 5)],
        spells=[grant(SpellId.COUNTERSPELL, SpellSource.WIZARD)],
    ) if ward else None)
    return client


def left(resource, actor="player-1"):
    room, sheet = live()
    if actor != sheet.id:
        sheet = server.token_to_sheet(room.tokens[actor], room.id)
    return next(r.currentUses for r in sheet.resources if r.resource == resource)


def convert(client):
    return client.post(PATH + "/exchange/fontOfMagic-pactMagicSlots-sorceryPoints",
                       params={"playerKey": "player-1", "turnId": live()[0].encounter.turnId})


@pytest.mark.parametrize("level", range(1, 21))
def test_pool(level):
    assert not pact_pool([SORCERER])
    pool = pact_pool([SORCERER, CharacterClassLevel(ClassType.WARLOCK, level)])
    assert pool.maxUses == pool.currentUses == ([1] + [2]*9 + [3]*6 + [4]*4)[level-1]
    assert pool.spellSlotLevel == ([1, 1, 2, 2, 3, 3, 4, 4] + [5]*12)[level-1]


@pytest.mark.parametrize("paid_first", [True, False])
def test_turn_allowance(paid_first):
    client = setup()
    assert left(ORDINARY) == left(PACT) == 2
    assert cast(client, KEY, 2).status_code == 409
    assert cast(client, KEY.replace("-3", "-2"), 2).status_code == 409
    def bonus():
        return cast_turn(client, "healingWord", kind="healing")
    def action():
        return cast(client, KEY, 3)
    first, second = (bonus, action) if paid_first else (action, bonus)
    assert first().is_success
    server.rooms.clear()
    assert second().status_code == 409
    assert left(ORDINARY) == 2 and left(PACT) == 1 + paid_first
    assert len(participant().interactionUsages) == 1


@pytest.mark.parametrize("rest", ["short", "long"])
def test_conversion_and_recovery(rest, monkeypatch):
    client = setup(SpellSource.WARLOCK)
    assert convert(client).status_code == 409
    assert client.post(PATH + "/resources/sorceryPoints?playerKey=dm&currentUses=0").is_success
    room, _ = live()
    data = server.save_path(room.id).read_bytes()
    events = list(room.events)
    def fail(*args):
        raise OSError("disk full")
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        assert convert(client).status_code == 503
    assert left(POINTS) == 0 and left(PACT) == 2
    assert room.events == events and server.save_path(room.id).read_bytes() == data
    assert convert(client).is_success
    server.rooms.clear()
    assert left(POINTS) == 3 and left(PACT) == 1 and left(ORDINARY) == 2
    assert not participant().interactionUsages and not participant().levelledCastTurn
    assert cast(client, "slot-comprehendLanguages-3", 3).is_success
    assert convert(client).is_success
    server.rooms.clear()
    assert left(POINTS) == 5 and left(PACT) == 0 and left(ORDINARY) == 1
    assert client.delete(BASE + "/encounter?playerKey=dm").is_success
    assert cast(client, KEY, 3).status_code == 409
    assert client.post(BASE + f"/sheet/rest?playerKey=dm&rest={rest}").is_success
    server.rooms.clear()
    assert left(PACT) == 2 and left(ORDINARY) == (2 if rest == "long" else 1)


@pytest.mark.parametrize("table", [True, False])
def test_counterspell_and_retry(monkeypatch, table):
    client = setup(ward=True)
    monkeypatch.setattr("random.randint", lambda a, b: 1)
    response = cast(client, KEY, 3) if table else cast_turn(client, "healingWord", kind="healing")
    assert response.json()["awaitingReaction"]
    room, _ = live()
    prompt, = room.pending_resolution_prompts.values()
    assert len(prompt.interruptSlots) == 2
    choice = next(o.id for o in prompt.interruptSlots if o.pact)
    url = f"{BASE}/resolution-prompts/{prompt.id}/respond?playerKey=player-2&use=true&choice={choice}"
    def fail(*args):
        raise OSError("disk full")
    with monkeypatch.context() as patch:
        patch.setattr(server, "write_room_save", fail)
        assert client.post(url).status_code == 503
    assert left(PACT, "player-2") == 2 and prompt.id in room.pending_resolution_prompts
    assert client.post(url).is_success
    server.rooms.clear()
    assert left(PACT, "player-2") == 1 and left(ORDINARY, "player-2") == 2
    assert left(PACT) == 2 and not participant().interactionUsages


def test_recall_uses_actual_level(monkeypatch):
    client = setup(recall=True)
    monkeypatch.setattr("random.randint", lambda a, b: 3)
    assert cast(client, KEY, 3).is_success
    server.rooms.clear()
    assert left(PACT) == 2 and not participant().interactionUsages


def test_first_level_spellcasting_and_pact_magic():
    client = setup_caster([grant(SpellId.COMPREHEND_LANGUAGES, SpellSource.WARLOCK)])
    live()[0].party.members[0].sheet.classes = [CharacterClassLevel(ClassType.SORCERER, 1), WARLOCK]
    start_turns(client)
    assert left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 2 and left(PACT) == 2
    assert cast(client, "slot-comprehendLanguages-1", 1).is_success
    server.rooms.clear()
    assert left(ResourceId.FIRST_LEVEL_SPELL_SLOTS) == 1 and left(PACT) == 2
    assert convert(client).status_code == 409
