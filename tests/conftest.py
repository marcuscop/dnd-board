from pathlib import Path

import pytest

from dnd_board import server


@pytest.fixture(autouse=True)
def isolate_autosaves(tmp_path_factory, monkeypatch):
    """Never reuse or overwrite a developer's saves during backend tests."""
    root = tmp_path_factory.mktemp("rooms")
    for name in ("test-campaign", "spell-test-campaign", "test-campaign-2"):
        source = Path("campaigns") / name
        target = root / name
        target.mkdir()
        for item in source.iterdir():
            if item.name != "saves":
                (target / item.name).symlink_to(item.resolve())
    monkeypatch.setattr(server, "CAMPAIGN_DIR", root)
    monkeypatch.setattr(server, "LEGACY_SAVE_DIR", root / "legacy")
    monkeypatch.setattr(server, "SAVE_DIR", root / "legacy")
    server.rooms.clear()
    yield
    server.rooms.clear()
