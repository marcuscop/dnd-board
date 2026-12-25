"""A server-side close ends the receive loop, even when it happens during a join."""
import asyncio
import json

import pytest
from starlette.websockets import WebSocket

from dnd_board import server


@pytest.mark.parametrize("full", [False, True])
def test_disconnect_during_join(monkeypatch, full):
    if full:
        monkeypatch.setattr(server, "MAX_PLAYERS", 0)
    messages = iter([
        {"type": "websocket.connect"},
        {"type": "websocket.receive", "text": json.dumps({"type": "join_room", "roomId": "socket-test"})},
    ])
    sent = []

    async def receive():
        return next(messages)

    async def send(message):
        sent.append(message)
        if message["type"] == "websocket.send" and json.loads(message["text"])["type"] != "hello":
            raise OSError("peer closed")

    asyncio.run(server.websocket_endpoint(WebSocket({"type": "websocket"}, receive, send)))
    if full:
        assert sent[-1]["code"] == 1008
    else:
        assert sent[-1]["type"] == "websocket.send" and "socket-test" not in server.rooms
