"""Authenticated WebSocket for live workplace updates."""

from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from app.core.security import decode_token
from app.database.connection import SessionLocal
from app.models import Programme, User
from app.websocket.connection_manager import manager

router = APIRouter()


@router.websocket("/ws/workplace")
async def workplace_socket(websocket: WebSocket) -> None:
    token = websocket.query_params.get("token")
    payload = decode_token(token, "access") if token else None
    if not payload:
        await websocket.close(code=1008)
        return

    with SessionLocal() as db:
        user = db.get(User, payload["sub"])
        if not user:
            await websocket.close(code=1008)
            return
        programme = db.scalar(
            select(Programme)
            .where(Programme.user_id == user.id, Programme.status == "active")
            .limit(1)
        )
        if not programme:
            await websocket.close(code=1008)
            return
        programme_id = programme.id
        user_name = user.full_name

    await manager.connect(websocket, programme_id)
    try:
        await websocket.send_json(
            {
                "type": "connected",
                "programme_id": programme_id,
                "user": user_name,
                "message": "Live workplace channel connected.",
            }
        )
        while True:
            message = await websocket.receive_text()
            if message.strip().lower() == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        await manager.disconnect(websocket, programme_id)
