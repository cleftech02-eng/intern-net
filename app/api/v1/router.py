"""Versioned API router."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    auth,
    auth_invite,
    career_tracks,
    internship,
    manager,
    messages,
    notifications,
    performance,
    placement,
    portfolio,
    programmes,
    projects,
    tasks,
    teams,
    users,
    workplace,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(auth_invite.router)
api_router.include_router(internship.router)
api_router.include_router(users.router)
api_router.include_router(career_tracks.router)
api_router.include_router(programmes.router)
api_router.include_router(projects.router)
api_router.include_router(tasks.router)
api_router.include_router(teams.router)
api_router.include_router(workplace.router)
api_router.include_router(manager.router)
api_router.include_router(messages.router)
api_router.include_router(notifications.router)
api_router.include_router(performance.router)
api_router.include_router(portfolio.router)
api_router.include_router(placement.router)
