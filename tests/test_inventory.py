import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from dnd_board.rules.equipment import EquipmentId
from dnd_board.rules.inventory import STOCK, balance, change, price

ROOM = "/api/rooms/test-campaign"
FIRST = ROOM + "/sheet/player-1"
SECOND = ROOM + "/sheet/player-2"


@pytest.fixture
def client():
    return TestClient(server.app)


def read(client, path=FIRST):
    return client.get(path + "?playerKey=dm").json()["sheet"]


def command(client, action, who="dm", status=200, **args):
    response = client.post(FIRST + "/inventory?playerKey=" + who, json=dict(action=action, **args))
    assert response.status_code == status, response.text


def test_stock_and_change():
    grants = {EquipmentId.CHIME_OF_OPENING, EquipmentId.SENTINEL_SHIELD}
    for key in grants:
        with pytest.raises(ValueError, match="DM grant"):
            price(key, 1)
    assert {k.name: price(k, 1) for k in STOCK if k not in grants} == {
        "ARROWS": 100,
        "BOLTS": 100,
        "ACID": 2500,
        "ALCHEMISTS_FIRE": 5000,
        "ALCHEMISTS_SUPPLIES": 5000,
        "BREWERS_SUPPLIES": 2000,
        "BULLSEYE_LANTERN": 1000,
        "CANDLES": 1,
        "CALLIGRAPHERS_SUPPLIES": 1000,
        "BAGPIPES": 3000,
        "DRUM": 600,
        "DULCIMER": 2500,
        "FLUTE": 200,
        "HORN": 300,
        "LUTE": 3500,
        "LYRE": 3000,
        "PAN_FLUTE": 1200,
        "SHAWM": 200,
        "VIOL": 3000,
        "THIEVES_TOOLS": 2500,
        "DICE_SET": 10,
        "DRAGONCHESS_SET": 100,
        "PLAYING_CARD_SET": 50,
        "THREE_DRAGON_ANTE_SET": 100,
        "DISGUISE_KIT": 2500,
        "FORGERY_KIT": 1500,
        "CARPENTERS_TOOLS": 800,
        "SMITHS_TOOLS": 2000,
        "CROWBAR": 200,
        "CARTOGRAPHERS_TOOLS": 1500,
        "COBBLERS_TOOLS": 500,
        "COOKS_UTENSILS": 100,
        "DAGGER": 200,
        "GLASSBLOWERS_TOOLS": 3000,
        "HEALERS_KIT": 500,
        "HERBALISM_KIT": 500,
        "HOLY_WATER": 2500,
        "HOODED_LANTERN": 500,
        "JEWELERS_TOOLS": 2500,
        "LAMP": 50,
        "LEATHERWORKERS_TOOLS": 500,
        "MAP": 100,
        "MASONS_TOOLS": 1000,
        "NAVIGATORS_TOOLS": 2500,
        "OIL": 10,
        "PAINTERS_SUPPLIES": 1000,
        "POISONERS_KIT": 5000,
        "POTTERS_TOOLS": 1000,
        "RATIONS": 50,
        "TINDERBOX": 50,
        "TINKERS_TOOLS": 5000,
        "TORCHES": 1,
        "WEAVERS_TOOLS": 100,
        "WOODCARVERS_TOOLS": 100,
    }
    assert balance(change(129)) == 129
    assert vars(change(129)) == dict(gold=1, silver=2, copper=9)
    with pytest.raises(ValueError):
        change(-1)


def merchant(client, name):
    npc = client.post(ROOM + "/npcs?playerKey=dm", json={"name": name}).json()["id"]
    assert client.post(ROOM + "/interactions/trade?playerKey=dm", json={"npc": npc, "opened": True}).is_success
    return npc


def test_payment_and_rejections(client):
    command(client, "set", quantity=129)
    command(client, "set", "player-1", 403, quantity=900)
    assert client.post(ROOM + "/interactions/trade?playerKey=player-1", json={"npc":"asset-1", "opened":True}).status_code == 403
    command(client, "grant", "player-1", 403, item="dagger")
    command(client, "buy", "player-1", 409, item="rations")
    npc = merchant(client, "Mira")
    command(client, "buy", "player-1", 409, item="dagger", merchant=npc)
    command(client, "buy", "player-1", 409, item="unknown")
    command(client, "buy", "player-1", 409, item="rations", quantity=-1)
    command(client, "pay", "player-2", 403, target="player-2")
    command(client, "pay", "player-1", 409, target="player-1")
    command(client, "pay", "player-1", 422, target="player-2", quantity=True)
    before = read(client, SECOND)["purse"]
    command(client, "pay", "player-1", target="player-2", quantity=17)
    server.rooms.clear()
    assert read(client)["purse"] == dict(gold=1, silver=1, copper=2)
    after = read(client, SECOND)["purse"]
    assert sum((after[k] - before[k]) * v for k, v in zip(("gold", "silver", "copper"), (100, 10, 1))) == 17


def test_failed_transfer_is_atomic(client, monkeypatch):
    command(client, "grant", item="rations", quantity=3)
    before = [read(client, path)["equipment"] for path in (FIRST, SECOND)]
    events = client.get(ROOM + "/events?playerKey=dm").json()
    args = dict(item=before[0][-1]["id"], target="player-2")
    command(client, "give", "player-1", 409, quantity=4, **args)

    def fail(*args):
        raise OSError("storage unavailable")

    monkeypatch.setattr(server, "save_room_to_disk", fail)
    command(client, "give", "player-1", 503, **args)
    for _ in range(2):
        assert [read(client, path)["equipment"] for path in (FIRST, SECOND)] == before
        assert client.get(ROOM + "/events?playerKey=dm").json() == events
        server.rooms.clear()


def test_kit_stabilizes_and_spends_action(client):
    command(client, "grant", item="healersKit")
    kit = read(client)["equipment"][-1]
    assert kit["charges"] == 10
    args = dict(item=kit["id"], target="player-3")
    command(client, "use", "player-1", 409, **args)
    assert client.post(ROOM + "/sheet/player-3/hp?playerKey=dm", json={"current": 0}).is_success
    order = [{"participantId": "player-1", "initiative": 16}, {"participantId": "player-3", "initiative": 9}]
    start = client.post(ROOM + "/encounter?playerKey=dm", json=order).json()["encounter"]
    command(client, "use", "player-1", 409, turnId="stale", **args)
    command(client, "use", "player-1", turnId=start["turnId"], **args)
    server.rooms.clear()
    assert read(client, ROOM + "/sheet/player-3")["deathSaves"]["stable"]
    assert read(client)["equipment"][-1]["charges"] == 9
    for hp in [1, 0]:
        assert client.post(ROOM + "/sheet/player-3/hp?playerKey=dm", json={"current": hp}).is_success
    command(client, "use", "player-1", 409, turnId=start["turnId"], **args)
    assert read(client)["equipment"][-1]["charges"] == 9


def test_weapon_needs_free_transfer_and_wielding(client):
    command(client, "grant", item="dagger")
    item = read(client)["equipment"][-1]["id"]
    slot = FIRST + "/equipment/" + item + "/slot?playerKey=player-1&slot="
    attack = FIRST + "/rolls/attack?playerKey=player-1&attackId=" + item
    assert not client.post(attack).is_success
    assert client.post(slot + "twoHands").status_code == 400
    assert client.post(slot + "mainHand").is_success
    command(client, "give", "player-1", 409, item=item, target="player-2")
    server.rooms.clear()
    assert client.post(attack).is_success
    assert client.post(slot + "carried").is_success
    command(client, "give", "player-1", item=item, target="player-2")
    assert all(a["id"] != item for a in read(client)["attacks"])
    assert read(client, SECOND)["equipment"][-1]["id"] == item


def test_empty_kit_stays_empty_after_transfer(client):
    command(client, "grant", item="healersKit")
    room = server.get_or_create_room("test-campaign")
    kit = room.party.members[0].sheet.equipment[-1]
    kit.charges = 0
    assert client.post(ROOM + "/sheet/player-3/hp?playerKey=dm", json={"current": 0}).is_success
    command(client, "use", "player-1", 409, item=kit.id, target="player-3")
    command(client, "give", "player-1", item=kit.id, target="player-2")
    server.rooms.clear()
    assert read(client, SECOND)["equipment"][-1]["charges"] == 0


def test_slot_save_failure_leaves_weapon_carried(client, monkeypatch):
    command(client, "grant", item="dagger")
    item = read(client)["equipment"][-1]["id"]

    def fail(*args):
        raise OSError("storage unavailable")

    monkeypatch.setattr(server, "save_room_to_disk", fail)
    slot = FIRST + "/equipment/" + item + "/slot?playerKey=player-1&slot=mainHand"
    assert client.post(slot).status_code == 503
    assert read(client)["equipment"][-1]["slot"] == "carried"


def test_kit_cannot_be_used_on_another_turn(client):
    command(client, "grant", item="healersKit")
    item = read(client)["equipment"][-1]["id"]
    assert client.post(ROOM + "/sheet/player-3/hp?playerKey=dm", json={"current": 0}).is_success
    order = [{"participantId": "player-3", "initiative": 16}, {"participantId": "player-1", "initiative": 9}]
    start = client.post(ROOM + "/encounter?playerKey=dm", json=order).json()["encounter"]
    command(client, "use", "player-1", 409, turnId=start["turnId"], target="player-3", item=item)
    assert read(client)["equipment"][-1]["charges"] == 10
    assert not read(client, ROOM + "/sheet/player-3")["deathSaves"]["stable"]


def test_trade_is_bound_to_a_living_public_npc(client):
    command(client, "set", quantity=100)
    api = ROOM + "/interactions/trade?playerKey=dm"
    assert client.post(ROOM + "/npcs?playerKey=player-1", json={"name": "Ari"}).status_code == 403
    closed = client.post(ROOM + "/npcs?playerKey=dm", json={"name": "Ari"}).json()["id"]
    assert server.get_or_create_room("test-campaign").tokens[closed].inScene
    assert client.get(ROOM + "/sheet/" + closed + "?playerKey=player-1").status_code == 404
    npc = merchant(client, "Lin")
    server.rooms.clear()
    path = ROOM + "/sheet/" + npc
    sheet = client.get(path + "?playerKey=player-1").json()["sheet"]
    assert sheet["name"] == "Lin" and sheet["tradeOpen"] and sheet["armorClass"] > 0
    assert sheet["attacks"] and sheet["hp"]["current"] > 0
    assert client.post(api, json={"npc": "player-1", "opened": True}).status_code == 404
    for invalid in ("player-1", closed, "missing", ""):
        command(client, "buy", "player-1", 409, item="rations", merchant=invalid)
    command(client, "buy", "player-1", item="rations", merchant=npc)
    assert client.post(path + "/hp?playerKey=dm", json={"current": 0}).is_success
    command(client, "buy", "player-1", 409, item="rations", merchant=npc)
    assert read(client)["purse"]["silver"] == 5


def test_legacy_shop_migrates_once(client):
    room = server.get_or_create_room("test-campaign")
    room.merchant_open = True
    for _ in range(2):
        server.save_room_to_disk(room)
        server.rooms.clear()
        room = server.get_or_create_room("test-campaign")
        assert len([t for t in room.tokens.values() if t.tradeOpen]) == 1


def test_existing_npc_can_trade_and_fight_under_dm_control(client):
    room = server.get_or_create_room("test-campaign")
    npc = server.Token(id="asset-30", kind=server.TokenKind.ASSET, owner="dm", name="Guard",
                       x=10, y=20, radius=15, inScene=True, color=server.DEFAULT_TOKEN_COLOR)
    room.tokens[npc.id] = npc
    path = ROOM + "/sheet/" + npc.id
    assert client.get(path + "?playerKey=player-1").status_code == 404
    api = ROOM + "/interactions/trade?playerKey=dm"
    assert client.post(api, json={"npc": npc.id, "opened": True}).is_success
    sheet = client.get(path + "?playerKey=player-1").json()["sheet"]
    assert sheet["name"] == "Guard" and sheet["tradeOpen"]
    attack = path + "/rolls/attack?attackId=" + sheet["attacks"][0]["id"]
    assert client.post(attack + "&playerKey=player-1").status_code == 403
    assert client.post(attack + "&playerKey=dm").is_success
    assert client.post(api, json={"npc": npc.id, "opened": False}).is_success
    server.rooms.clear()
    assert client.get(path + "?playerKey=player-1").json()["sheet"]["tradeOpen"] is False


def test_chime_is_grant_only_and_cracks_after_ten_uses(client):
    npc = merchant(client, "Mira")
    command(client, "set", quantity=10000000)
    command(client, "buy", "player-1", 409, item="chimeOfOpening", merchant=npc)
    command(client, "grant", item="chimeOfOpening")
    chime = read(client)["equipment"][-1]
    assert chime["charges"] == 10
    command(client, "use", "player-1", 409, item=chime["id"], objectName=" ")
    data = dict(action="use", item=chime["id"], objectName="Vault door")
    for remaining in range(9, -1, -1):
        result = client.post(FIRST + "/inventory?playerKey=player-1", json=data)
        assert result.is_success, result.text
        assert "Knock on Vault door" in result.json()["summary"]
        assert read(client)["equipment"][-1]["charges"] == remaining
    assert "cracked" in result.json()["summary"]
    server.rooms.clear()
    assert client.post(FIRST + "/inventory?playerKey=player-1", json=data).status_code == 409
    command(client, "give", "player-1", item=chime["id"], target="player-2")
    assert read(client, SECOND)["equipment"][-1]["charges"] == 0
