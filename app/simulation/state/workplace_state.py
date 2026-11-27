"""Immutable snapshots the simulation reasons over.

The engine never queries the database while deciding: a snapshot is built from
persisted rows, decisions run as pure functions over that snapshot, and a
controller applies the results. This keeps the rules unit-testable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Agent, Project, Submission, Task
from app.simulation.project_library import PROJECT_LIBRARY


@dataclass(frozen=True)
class TaskSnapshot:
    id: str
    project_id: str
    title: str
    status: str
    priority: str
    due_date: date | None
    estimated_hours: float
    assignee_kind: str | None
    assignee_id: str | None
    assignee_name: str | None
    age_days: int
    has_submission: bool


@dataclass(frozen=True)
class ProjectSnapshot:
    id: str
    title: str
    status: str
    difficulty: str
    progress: float
    due_date: date | None
    tasks: tuple[TaskSnapshot, ...] = ()

    @property
    def open_tasks(self) -> tuple[TaskSnapshot, ...]:
        return tuple(t for t in self.tasks if t.status != "completed")


@dataclass(frozen=True)
class AgentSnapshot:
    id: str
    slug: str
    name: str
    role: str
    capacity: int
    workload: int
    reliability: float


@dataclass(frozen=True)
class WorkplaceSnapshot:
    programme_id: str
    user_id: str
    user_name: str
    career_track_slug: str
    today: date
    projects: tuple[ProjectSnapshot, ...] = ()
    agents: tuple[AgentSnapshot, ...] = field(default_factory=tuple)

    def agent(self, agent_id: str | None) -> AgentSnapshot | None:
        return next((a for a in self.agents if a.id == agent_id), None)

    def task(self, task_id: str) -> tuple[ProjectSnapshot, TaskSnapshot] | None:
        for project in self.projects:
            for task in project.tasks:
                if task.id == task_id:
                    return project, task
        return None


def _age_days(updated_at: datetime | None, today: date) -> int:
    if not updated_at:
        return 0
    if updated_at.tzinfo is None:
        updated_at = updated_at.replace(tzinfo=timezone.utc)
    return max(0, (datetime.now(timezone.utc) - updated_at).days)


def build_snapshot(db: Session, programme, user) -> WorkplaceSnapshot:
    projects = db.scalars(
        select(Project).where(Project.programme_id == programme.id).order_by(Project.created_at.desc())
    ).all()
    submitted_task_ids = set(
        db.scalars(select(Submission.task_id).where(Submission.status.in_(["submitted", "accepted"]))).all()
    )
    agents = db.scalars(select(Agent).where(Agent.is_active.is_(True))).all()

    project_snapshots = []
    for project in projects:
        tasks = db.scalars(select(Task).where(Task.project_id == project.id)).all()
        task_snaps = tuple(
            TaskSnapshot(
                id=t.id,
                project_id=t.project_id,
                title=t.title,
                status=t.status,
                priority=t.priority,
                due_date=t.due_date,
                estimated_hours=t.estimated_hours,
                assignee_kind="user" if t.assignee_user_id else ("agent" if t.assignee_agent_id else None),
                assignee_id=t.assignee_user_id or t.assignee_agent_id,
                assignee_name=t.assignee_name,
                age_days=_age_days(t.updated_at, date.today()),
                has_submission=t.id in submitted_task_ids,
            )
            for t in tasks
        )
        project_snapshots.append(
            ProjectSnapshot(
                id=project.id,
                title=project.title,
                status=project.status,
                difficulty=project.difficulty,
                progress=project.progress,
                due_date=project.due_date,
                tasks=task_snaps,
            )
        )

    return WorkplaceSnapshot(
        programme_id=programme.id,
        user_id=user.id,
        user_name=user.full_name,
        career_track_slug=programme.career_track.slug if programme.career_track else "frontend",
        today=date.today(),
        projects=tuple(project_snapshots),
        agents=tuple(
            AgentSnapshot(
                id=a.id,
                slug=a.slug,
                name=a.name,
                role=a.role_title,
                capacity=a.capacity,
                workload=a.workload,
                reliability=a.reliability,
            )
            for a in agents
        ),
    )


def project_library_entry(slug: str) -> dict | None:
    return next((p for p in PROJECT_LIBRARY if p["slug"] == slug), None)
