"""Programme-scoped WebSocket fan-out."""

from __future__ import annotations

from collections import defaultdict

from fastapi import WebSocket

from app.simulation.orchestration.message_bus import bus


class ConnectionManager:
    def __init__(self) -> None:
        self.connections: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, websocket: WebSocket, programme_id: str) -> None:
        await websocket.accept()
        self.connections[programme_id].add(websocket)

        async def forward(payload: dict) -> None:
            await self.broadcast(programme_id, payload)

        await bus.subscribe(programme_id, forward)

    async def disconnect(self, websocket: WebSocket, programme_id: str) -> None:
        self.connections[programme_id].discard(websocket)

    async def broadcast(self, programme_id: str, payload: dict) -> None:
        dead: list[WebSocket] = []
        for connection in list(self.connections.get(programme_id, set())):
            try:
                await connection.send_json(payload)
            except Exception:
                dead.append(connection)
        for connection in dead:
            self.connections[programme_id].discard(connection)


manager = ConnectionManager()
