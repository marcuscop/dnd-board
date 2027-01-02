"""SRD pp. 17, 184–187, 191. Awareness is separate from an action or a sense."""
import pytest

from dnd_board import server
from dnd_board.character_sheet import ConditionType as C
from test_cast_payment import checkpoint
from test_dodge import FIRST, condition
from test_fall_reaction import decide, policy
from test_first_aid import A, B, hp
from test_journey import begin
from test_precipitation import notice, weather
from test_sleep import sleep
from test_travel_checks import check as travel
from test_unarmed_actions import BASE, client, party, room, sheet
from test_utilize import check, kit


def test_sleep(monkeypatch):
    assert weather().is_success
    checkpoint(monkeypatch, room(), sleep)
    for who in (A, B, "dm"):
        public = client.get(FIRST + "?playerKey=" + who).json()["sheet"]
        assert public["unaware"] and "perception" not in public["passiveChecks"]
        assert public.get("obscuredPassive") is None
        row = next(s for s in public["skills"] if s["name"] == "perception")
        assert row.get("passive") is None and row["modifier"] == 0
    assert not sheet(2).unaware and sheet(2).passiveChecks["perception"] == 10
    checkpoint(monkeypatch, room(), lambda: sleep(False))
    assert not sheet(1).unaware and sheet(1).passiveChecks["perception"] == 5
    assert sheet(1).obscuredPassive == 5 and notice().is_success


@pytest.mark.parametrize("who,ability,sight", [(A, "wisdom", False), ("dm", "wisdom", True), (A, "intelligence", False)])
def test_block(monkeypatch, who, ability, sight):
    assert condition("unconscious").is_success
    assert client.post(FIRST + "/circumstance?playerKey=dm&test=abilityCheck&mode=advantage").is_success
    before = (len(room().roll_history), len(room().events), server.save_path(room().id).read_bytes())
    monkeypatch.setattr("random.randint", lambda *_: pytest.fail("rolled without awareness"))
    result = notice(ability=ability, playerKey=who, lightlyObscured=sight)
    assert result.status_code == 409 and "Unaware" in result.json()["detail"]
    assert room().circumstances and not room().proposals
    assert before == (len(room().roll_history), len(room().events), server.save_path(room().id).read_bytes())


def test_review(monkeypatch):
    policy("approval")
    key = notice().json()["proposal"]["id"]
    assert condition("unconscious").is_success
    assert notice().status_code == 409 and decide(key).status_code == 409
    assert list(room().proposals) == [key] and not room().roll_history
    assert condition("unconscious", False).is_success
    checkpoint(monkeypatch, room(), lambda: decide(key))
    assert not room().proposals and sum(e.kind == "rollCreated" for e in room().events) == 1


def test_travel():
    assert begin(pace="Slow").is_success and sheet(1).passiveChecks["perception"] == 15
    assert condition("unconscious").is_success
    assert travel("Search").status_code == 409 and "perception" not in sheet(1).passiveChecks
    assert condition("unconscious", False).is_success
    assert travel("Search").is_success and sheet(1).passiveChecks["perception"] == 15


def test_tool(kit):
    assert condition("unconscious").is_success
    for mode in ("automatic", "approval"):
        policy(mode)
        response = check(kit, skill="perception")
        assert response.status_code == 409 and "Unaware" in response.json()["detail"]
        assert not room().proposals and not room().roll_history


@pytest.mark.parametrize("name", ["incapacitated", "stunned", "prone", "blinded", "deafened"])
def test_distinct(name):
    assert condition(name).is_success
    assert not sheet(1).unaware and "perception" in sheet(1).passiveChecks


@pytest.mark.parametrize("suppressed", [False, True])
def test_protection(suppressed):
    if suppressed:
        room().suppressed_conditions[A] = [C.UNCONSCIOUS]
    else:
        room().party.members[0].sheet.conditionImmunities = [C.UNCONSCIOUS]
    server.save_room_to_disk(room())
    assert condition("unconscious").is_success and notice().is_success
    assert not sheet(1).unaware and sheet(1).passiveChecks["perception"] == 10


def test_zero(monkeypatch):
    checkpoint(monkeypatch, room(), lambda: hp(0, A))
    assert sheet(1).unaware and notice().status_code == 409
    assert client.post(FIRST + "/rolls/saving-throw?playerKey=player-1&ability=wisdom").is_success
    checkpoint(monkeypatch, room(), lambda: hp(1, A))
    assert not sheet(1).unaware and notice().is_success


def test_assignment_refresh(monkeypatch):
    from dnd_board.character_sheet import EquipmentSlot
    from test_knockout import card
    from test_ordered_hp import damage, heal

    for item in room().party.members[1].sheet.equipment:
        item.slot = EquipmentSlot.CARRIED
    assert hp(1).is_success
    updates = []

    async def receive(player, message):
        if message["type"] == "sheet_state":
            updates.append(next(s for s in message["sheets"] if s["id"] == B))

    monkeypatch.setattr(server, "send", receive)
    room().players[A] = server.Player(A, A, A, None, room().id)
    for effect, unaware in [(damage(1), True), (heal(1), False)]:
        updates.clear()
        assert card(effect)().is_success
        assert updates and updates[-1]["unaware"] == unaware
        assert ("perception" not in updates[-1]["passiveChecks"]) == unaware
