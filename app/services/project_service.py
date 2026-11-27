"""Creates projects, tasks and dependencies from the curated library."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Agent, Project, Programme, Task, TaskDependency, Team
from app.services.notification_service import log_activity, notify
from app.simulation.project_library import templates_for

ROLE_TO_AGENT = {
    "frontend": "maya-frontend",
    "backend": "daniel-backend",
    "designer": "sarah-designer",
    "qa": "rachel-qa",
}

DIFFICULTY_ORDER = ["beginner", "intermediate", "advanced"]


def next_difficulty(db: Session, programme: Programme) -> str:
    completed = db.scalar(
        select(Project).where(Project.programme_id == programme.id, Project.status == "completed")
    )
    if not completed:
        return "beginner"
    count = len(
        db.scalars(
            select(Project).where(Project.programme_id == programme.id, Project.status == "completed")
        ).all()
    )
    return DIFFICULTY_ORDER[min(count, len(DIFFICULTY_ORDER) - 1)]


def choose_template(db: Session, programme: Programme, difficulty: str | None = None) -> dict | None:
    track_slug = programme.career_track.slug if programme.career_track else "frontend"
    used = {
        p.title
        for p in db.scalars(select(Project).where(Project.programme_id == programme.id)).all()
    }
    difficulty = difficulty or next_difficulty(db, programme)
    candidates = templates_for(track_slug, difficulty)
    for template in candidates:
        if template["title"] not in used:
            return template
    fallback = [t for t in templates_for(track_slug) if t["title"] not in used]
    return fallback[0] if fallback else None


def create_project(db: Session, programme: Programme, user, template: dict | None = None) -> Project | None:
    template = template or choose_template(db, programme)
    if not template:
        return None

    team = db.scalar(select(Team).where(Team.programme_id == programme.id).limit(1))
    start = date.today()
    due = start + timedelta(days=template["duration_days"])

    project = Project(
        programme_id=programme.id,
        team_id=team.id if team else None,
        organisation_id=programme.organisation_id,
        title=template["title"],
        brief=template["brief"],
        career_track_slug=template["track"],
        difficulty=template["difficulty"],
        status="active",
        stage="planning",
        objectives=list(template["objectives"]),
        requirements=list(template["requirements"]),
        deliverables=list(template["deliverables"]),
        rubric=list(template["rubric"]),
        skills=list(template["skills"]),
        start_date=start,
        due_date=due,
        progress=0.0,
    )
    db.add(project)
    db.flush()

    agents = {a.slug: a for a in db.scalars(select(Agent)).all()}
    tasks_by_key: dict[str, Task] = {}
    total_tasks = max(len(template["tasks"]), 1)
    spacing = max(1, template["duration_days"] // total_tasks)

    for index, spec in enumerate(template["tasks"]):
        assignee = None
        is_user = spec.get("role") == "user"
        if not is_user:
            assignee = agents.get(ROLE_TO_AGENT.get(spec.get("role", ""), ""))

        task = Task(
            project_id=project.id,
            title=spec["title"],
            description=spec["description"],
            assignee_user_id=user.id if is_user else None,
            assignee_agent_id=assignee.id if assignee else None,
            assignee_name=user.full_name if is_user else (assignee.name if assignee else None),
            created_by="manager",
            priority=spec.get("priority", "medium"),
            status="assigned",
            start_date=start + timedelta(days=index * spacing),
            due_date=min(due, start + timedelta(days=(index + 1) * spacing)),
            estimated_hours=spec.get("hours", 4),
            requirements=list(spec.get("requirements", [])),
            deliverables=list(spec.get("deliverables", [])),
        )
        db.add(task)
        db.flush()
        tasks_by_key[spec["key"]] = task

        if assignee:
            assignee.workload = (assignee.workload or 0) + 1

    for spec in template["tasks"]:
        for dependency_key in spec.get("depends_on", []):
            dependency = tasks_by_key.get(dependency_key)
            if dependency:
                db.add(
                    TaskDependency(
                        task_id=tasks_by_key[spec["key"]].id,
                        depends_on_task_id=dependency.id,
                    )
                )

    log_activity(
        db,
        programme.id,
        actor_type="manager",
        actor_name="Ada Okonkwo",
        action="New project assigned",
        detail=f"{project.title} · {project.difficulty} · {len(tasks_by_key)} tasks",
        project_id=project.id,
    )
    notify(
        db,
        user.id,
        title="New project assigned",
        message=f"'{project.title}' has been added to your workplace with {len(tasks_by_key)} tasks.",
        type="project",
        link=f"/projects/{project.id}",
    )
    return project
