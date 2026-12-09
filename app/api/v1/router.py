"""Versioned API router."""

from fastapi import APIRouter

from app.core.config import settings

from app.api.v1.endpoints import (
    auth,
    auth_invite,
    auth_test,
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
# Register the development-only routes here, not in production: a production
# client must not see them in /openapi.json even though they would answer 404.
if settings.test_endpoints_enabled:
    api_router.include_router(auth_test.router)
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
