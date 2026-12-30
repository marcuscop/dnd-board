import json

import pytest
from fastapi.testclient import TestClient

from dnd_board import server
from scripts import seed_dev_sandbox as sandbox


def test_sandbox_targets(monkeypatch):
    root = server.CAMPAIGN_DIR / "campaigns"
    monkeypatch.setattr(sandbox, "REPO_ROOT", root.parent)
    monkeypatch.setattr(sandbox, "SANDBOX_DIR", root / sandbox.SANDBOX_CAMPAIGN_ID)
    monkeypatch.setattr(server, "CAMPAIGN_DIR", root)
    legacy = server.LEGACY_SAVE_DIR / (sandbox.SANDBOX_CAMPAIGN_ID + ".json")
    legacy.parent.mkdir()
    legacy.write_text("invalid legacy save")
    sandbox.main()
    assert legacy.read_text() == "invalid legacy save"
    server.rooms.clear()
    sandbox.seed_npcs()
    server.rooms.clear()
    room = server.get_or_create_room(sandbox.SANDBOX_CAMPAIGN_ID)
    npcs = [t for t in room.tokens.values() if t.kind == server.TokenKind.ASSET]
    assert len(npcs) == len({(t.x, t.y) for t in npcs}) == 3
    assert all(t.inScene and t.owner == "dm" and t.tradeOpen is False for t in npcs)
    client = TestClient(server.app)
    base = "/api/rooms/" + room.id
    for key in ("dm", "player-1"):
        sheets = client.get(base + "/sheet?playerKey=" + key).json()["sheets"]
        assert {s["name"] for s in sheets} == {"Test Fighter", "Test Rogue", "Test Wizard", *sandbox.NPC_NAMES}
        assert all(s["id"] != "player-4" for s in sheets)
        assert len({s["hp"]["max"] for s in sheets if s["kind"] == "asset"}) == 3
    attack = base + "/sheet/player-1/rolls/attack"
    assert client.post(attack, params={"playerKey": "player-1", "targets": json.dumps([npcs[0].id])}).is_success


def test_reject_linked_sandbox(monkeypatch, tmp_path):
    monkeypatch.setattr(sandbox, "REPO_ROOT", tmp_path)
    path = tmp_path / "campaigns" / sandbox.SANDBOX_CAMPAIGN_ID
    path.parent.mkdir()
    path.symlink_to(tmp_path)
    with pytest.raises(RuntimeError):
        sandbox.assert_sandbox_path(path)
