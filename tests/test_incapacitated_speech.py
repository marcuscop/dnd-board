"""SRD pp. 13, 105, 184–186, 189, 191, 206. Voice and action availability are independent."""
import pytest

import test_declarations as actions
import test_held as held
import test_hit_spells as smite
import test_marks as marks
import test_shield as shield
import test_table_spells as table
from dnd_board import server
from dnd_board.character_sheet import ConditionType as C
from test_cast_payment import checkpoint
from test_declarations import client
from test_dodge import FIRST, condition
from test_fall_reaction import A, B, cast, setup, slots
from test_unarmed_actions import party, room
from test_unarmed_actions import client as api


def voice(c=api, path=FIRST, active=True, who="dm"):
    return c.post(path + "/voice-blocked", params=dict(playerKey=who, active=active))


def view():
    return api.get(FIRST + "?playerKey=" + A).json()["sheet"]


TRIGGERS = ["incapacitated", "paralyzed", "petrified", "stunned", "unconscious"]


@pytest.mark.parametrize("name", TRIGGERS)
def test_inherited(party, name):
    setup()
    before = slots()
    assert condition(name).is_success
    server.rooms.clear()
    assert view()["speechless"] and not view()["voiceBlocked"]
    assert cast().status_code == 400 and slots() == before
    assert condition(name, False).is_success and not view()["speechless"]
    assert cast().is_success


@pytest.mark.parametrize("name", TRIGGERS)
@pytest.mark.parametrize("immune", [True, False])
def test_protection(party, name, immune):
    setup()
    trigger = C[name.upper()]
    if immune:
        room().party.members[0].sheet.conditionImmunities = [trigger]
    else:
        room().suppressed_conditions[A] = [trigger]
    server.save_room_to_disk(room())
    assert condition(name).is_success
    assert not view()["speechless"] and cast().is_success


@pytest.mark.parametrize("name", ["deafened", "grappled", "restrained", "prone"])
def test_distinct(party, name):
    setup()
    assert condition(name).is_success
    assert not view()["speechless"] and cast().is_success


def test_overlapping(party, monkeypatch):
    setup()
    assert voice(who=A).status_code == 403
    checkpoint(monkeypatch, room(), voice)
    assert voice().status_code == 409
    assert condition("stunned").is_success and condition("incapacitated").is_success
    assert condition("stunned", False).is_success and view()["speechless"]
    assert condition("incapacitated", False).is_success
    assert not view()["speechless"] and view()["voiceBlocked"]
    assert cast().status_code == 409
    checkpoint(monkeypatch, room(), lambda: voice(active=False))
    assert cast().is_success


@pytest.mark.parametrize("block", ["voice-blocked", "conditions/paralyzed"])
def test_approval(client, block):
    assert actions.policy(client).is_success
    key = actions.fire(client).json()["proposal"]["id"]
    url = actions.PATH + "/" + block + "?playerKey=dm&active="
    assert client.post(url + "true").is_success
    assert actions.fire(client).status_code == actions.decide(client, key).status_code == (409 if block == "voice-blocked" else 400)
    assert list(actions.room().proposals) == [key] and actions.payment() == 2
    assert client.post(url + "false").is_success and actions.decide(client, key).is_success
    assert actions.payment() == 1


@pytest.mark.parametrize("block", ["voice-blocked", "conditions/stunned"])
def test_item(block):
    c = table.setup()
    assert c.post(table.PATH + "/" + block + "?playerKey=dm&active=true").is_success
    before = table.slots()
    assert table.cast(c, table.SLOT, 1).status_code == table.cast(c, table.RITUAL).status_code == (409 if block == "voice-blocked" else 400)
    assert table.cast(c, table.ITEM).is_success == (block == "voice-blocked")
    assert table.slots() == before


def test_ritual():
    c = table.setup()
    assert table.cast(c, table.RITUAL).is_success
    assert c.delete(table.BASE + "/encounter?playerKey=dm").is_success
    assert voice(c, table.PATH).is_success and table.cast(c, "continue").status_code == 409
    assert table.live()[1].activeConcentration.ritualActionsLeft == 100
    assert table.cast(c, "stop").is_success


def test_mark(monkeypatch):
    c = marks.setup(monkeypatch, encounter=False)
    assert voice(c, marks.PATH).is_success
    before = marks.left()
    assert marks.mark(c).status_code == 409 and marks.left() == before
    assert voice(c, marks.PATH, False).is_success and marks.mark(c).is_success
    assert voice(c, marks.PATH).is_success and marks.sheet().activeConcentration
    assert marks.mark(c, "end").is_success


def test_trigger(monkeypatch):
    c = smite.setup(monkeypatch)
    assert voice(c, smite.BASE + "/sheet/player-1").is_success
    assert "prompt" not in smite.attack(c)
    c = shield.setup(monkeypatch)
    assert voice(c, shield.WARD).is_success
    shield.incoming(c)
    assert not shield.campaign().pending_resolution_prompts and shield.guard().hp.current == 16


def test_ready():
    c = held.setup()
    assert voice(c, held.PATH).is_success
    assert held.hold(c).status_code == 409 and not held.live()[0].active_concentrations
    assert voice(c, held.PATH, False).is_success and held.hold(c).is_success
    assert voice(c, held.PATH).is_success and held.plan()
    assert held.advance(c).is_success and held.release(c).is_success
    assert held.live()[1].activeConcentration.protection


def test_somatic(party):
    setup(counter=True)
    assert voice(path=FIRST.replace(A, B)).is_success
    assert cast().json()["awaitingReaction"]
    assert voice().status_code == 409
    prompt, = room().pending_resolution_prompts.values()
    assert prompt.ownerSheetId == B


def test_paid():
    import test_spell_sources as spells
    from dnd_board.character_sheet import SpellId, SpellSource

    c = spells.setup_caster([spells.grant(SpellId.MAGIC_MISSILE, SpellSource.WIZARD)])
    path = spells.PATH + "/spells/magicMissile/rolls/damage?playerKey=player-1&spellSlotLevel=1&instanceIndex="
    assert c.post(path + "0").is_success
    assert voice(c, spells.PATH).is_success
    assert c.post(path + "1").is_success and c.post(path + "2").is_success
    assert c.post(path + "0").status_code == 409
