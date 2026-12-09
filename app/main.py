"""Intern-Net FastAPI application."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.database.connection import SessionLocal
from app.database.init_db import init_db
from app.models import Programme, User
from app.simulation.orchestration.message_bus import bus
from app.simulation.orchestration.simulation_controller import run_tick
from app.websocket.workplace_events import router as websocket_router

logger = logging.getLogger("internnet")
simulation_task: asyncio.Task | None = None


async def simulation_loop() -> None:
    """Advance every active simulated workplace on a fixed cadence."""
    while True:
        await asyncio.sleep(settings.simulation_interval_seconds)
        try:
            with SessionLocal() as db:
                programmes = list(
                    db.scalars(select(Programme).where(Programme.status == "active")).all()
                )
                for programme in programmes:
                    user = db.get(User, programme.user_id)
                    if not user:
                        continue
                    result = run_tick(db, programme, user)
                    db.commit()
                    await bus.publish(
                        programme.id,
                        {
                            "type": "simulation.tick",
                            "programme_id": programme.id,
                            "decisions": [
                                {
                                    "kind": d["kind"],
                                    "rule": d["rule"],
                                    "rationale": d["rationale"],
                                }
                                for d in result["decisions"]
                            ],
                            "agent_actions": result["agent_actions"],
                        },
                    )
        except Exception:  # never kill the loop on a single bad tick
            logger.exception("Simulation tick failed")


@asynccontextmanager
async def lifespan(app: FastAPI):
    global simulation_task
    init_db()
    if settings.simulation_interval_seconds > 0:
        simulation_task = asyncio.create_task(simulation_loop())
    yield
    if simulation_task:
        simulation_task.cancel()
        try:
            await simulation_task
        except asyncio.CancelledError:
            pass


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=(
        "Intern-Net simulated workplace API. Rule-based manager, colleagues and events; "
        "no external AI models are used."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_origin_regex=settings.cors_origin_regex.strip() or None,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)
app.include_router(api_router, prefix=settings.api_prefix)
app.include_router(websocket_router)


@app.get("/api/health", tags=["system"])
def health() -> dict:
    return {"status": "ok", "service": settings.app_name, "environment": settings.environment}


@app.get("/health", tags=["system"], include_in_schema=False)
def health_alias() -> dict:
    """Short alias required by the API contract (guide, page 17)."""
    return {"status": "ok"}

