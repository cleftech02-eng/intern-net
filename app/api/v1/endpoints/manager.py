"""Manager status, decisions and manual simulation ticks."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_programme, get_current_user
from app.database.connection import get_db
from app.models import Agent, ManagerDecision, Programme, Task, User, WorkplaceEvent
from app.schemas.simulation import AgentOut, DecisionOut, ManagerStatusOut, TickResultOut
from app.simulation.orchestration.message_bus import bus
from app.simulation.orchestration.simulation_controller import run_tick
from app.simulation.state.workplace_state import build_snapshot
from app.models import Project

router = APIRouter(prefix="/manager", tags=["manager"])


@router.get("/status", response_model=ManagerStatusOut)
def manager_status(
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    snapshot = build_snapshot(db, programme, user)
    open_flags = db.scalar(
        select(func.count(ManagerDecision.id)).where(
            ManagerDecision.programme_id == programme.id,
            ManagerDecision.severity == "high",
        )
    ) or 0
    pending_reviews = (
        db.scalar(
            select(func.count(Task.id))
            .join(Project, Project.id == Task.project_id)
            .where(Project.programme_id == programme.id, Task.status == "under_review")
        )
        or 0
    )
    workload_alerts = sum(1 for a in snapshot.agents if a.workload > a.capacity)
    open_events = db.scalar(
        select(func.count(WorkplaceEvent.id)).where(
            WorkplaceEvent.programme_id == programme.id, WorkplaceEvent.status == "open"
        )
    ) or 0
    agenda = []
    if pending_reviews:
        agenda.append(f"Review {pending_reviews} pending submission(s).")
    overdue = [
        t
        for p in snapshot.projects
        for t in p.tasks
        if t.due_date and t.due_date < snapshot.today and t.status != "completed"
    ]
    if overdue:
        agenda.append(f"{len(overdue)} task(s) are past due.")
    if open_events:
        agenda.append(f"{open_events} workplace event(s) need a response.")
    if not agenda:
        agenda.append("No escalations right now; monitoring delivery.")
    last_decision = db.scalar(
        select(ManagerDecision)
        .where(ManagerDecision.programme_id == programme.id)
        .order_by(ManagerDecision.created_at.desc())
        .limit(1)
    )
    return {
        "manager_name": "Ada Okonkwo",
        "role": "Delivery Manager",
        "open_flags": open_flags,
        "pending_reviews": pending_reviews,
        "workload_alerts": workload_alerts,
        "last_tick_at": last_decision.created_at if last_decision else None,
        "today_agenda": agenda,
    }


@router.get("/decisions", response_model=list[DecisionOut])
def decisions(
    limit: int = 30,
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> list[ManagerDecision]:
    return list(
        db.scalars(
            select(ManagerDecision)
            .where(ManagerDecision.programme_id == programme.id)
            .order_by(ManagerDecision.created_at.desc())
            .limit(min(limit, 100))
        ).all()
    )


@router.get("/agents", response_model=list[AgentOut])
def agents(user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> list[Agent]:
    return list(db.scalars(select(Agent).where(Agent.is_active.is_(True))).all())


@router.post("/tick", response_model=TickResultOut)
async def tick(
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    result = run_tick(db, programme, user)
    db.commit()
    payload = {
        "type": "simulation.tick",
        "programme_id": programme.id,
        "decisions": [
            {
                "rule": d["rule"],
                "kind": d["kind"],
                "rationale": d["rationale"],
                "severity": d["severity"],
            }
            for d in result["decisions"]
        ],
        "agent_actions": result["agent_actions"],
    }
    await bus.publish(programme.id, payload)
    return {
        "programme_id": programme.id,
        # The stored rows, not the rule dicts: TickResultOut needs id, payload,
        # status and created_at, which only the database record has.
        "decisions": result["decision_rows"],
        "events": result["events"],
        "agent_actions": result["agent_actions"],
        "broadcast_at": result["broadcast_at"],
    }


@router.post("/review")
async def review_now(
    user: User = Depends(get_current_user),
    programme: Programme = Depends(get_current_programme),
    db: Session = Depends(get_db),
) -> dict:
    """Ask the manager for a review pass without waiting for the next tick."""
    result = run_tick(db, programme, user, allow_events=False)
    db.commit()
    await bus.publish(
        programme.id,
        {"type": "simulation.review", "programme_id": programme.id, "decisions": result["decisions"]},
    )
    return {"decisions": result["decisions"], "agent_actions": result["agent_actions"]}
