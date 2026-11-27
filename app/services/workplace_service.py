"""Composes dashboard and workplace views into plain JSON payloads."""

from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    ActivityLog,
    Department,
    ManagerDecision,
    Message,
    Notification,
    PerformanceRecord,
    PortfolioEntry,
    Programme,
    Project,
    Task,
    Team,
    TeamMember,
    User,
    WorkplaceEvent,
)


def _iso(value):
    return value.isoformat() if value is not None else None


def _user(user: User) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "headline": user.headline,
        "avatar_url": user.avatar_url,
        "experience_level": user.experience_level,
        "skills": user.skills,
    }


def _programme(programme: Programme) -> dict:
    return {
        "id": programme.id,
        "title": programme.title,
        "stage": programme.stage,
        "stage_label": programme.stage_label,
        "progress": programme.progress,
        "status": programme.status,
        "duration_months": programme.duration_months,
        "collaboration_mode": programme.collaboration_mode,
        "started_at": _iso(programme.started_at),
        "ends_at": _iso(programme.ends_at),
        "career_track": programme.career_track.name if programme.career_track else None,
        "career_track_slug": programme.career_track.slug if programme.career_track else None,
    }


def _organisation(programme: Programme) -> dict | None:
    org = programme.organisation
    if not org:
        return None
    return {
        "id": org.id,
        "name": org.name,
        "tagline": org.tagline,
        "description": org.description,
        "industry": org.industry,
        "size": org.size,
        "accent_color": org.accent_color,
    }


def _project(project: Project) -> dict:
    return {
        "id": project.id,
        "title": project.title,
        "brief": project.brief,
        "difficulty": project.difficulty,
        "status": project.status,
        "stage": project.stage,
        "progress": project.progress,
        "start_date": _iso(project.start_date),
        "due_date": _iso(project.due_date),
        "skills": project.skills,
        "deliverables": project.deliverables,
        "manager_summary": project.manager_summary,
    }


def _task(task: Task) -> dict:
    return {
        "id": task.id,
        "project_id": task.project_id,
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "assignee_name": task.assignee_name,
        "assignee_user_id": task.assignee_user_id,
        "assignee_agent_id": task.assignee_agent_id,
        "due_date": _iso(task.due_date),
        "estimated_hours": task.estimated_hours,
        "created_by": task.created_by,
    }


def _activity(entry: ActivityLog) -> dict:
    return {
        "id": entry.id,
        "actor_type": entry.actor_type,
        "actor_name": entry.actor_name,
        "action": entry.action,
        "detail": entry.detail,
        "created_at": _iso(entry.created_at),
    }


def _notification(item: Notification) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "message": item.message,
        "type": item.type,
        "link": item.link,
        "is_read": item.is_read,
        "created_at": _iso(item.created_at),
    }


def _performance(record: PerformanceRecord | None) -> dict | None:
    if not record:
        return None
    return {
        "id": record.id,
        "overall_score": record.overall_score,
        "category_scores": record.category_scores,
        "strengths": record.strengths,
        "improvements": record.improvements,
        "evidence": record.evidence,
        "status": record.status,
        "summary": record.summary,
        "created_at": _iso(record.created_at),
    }


def _team(team: Team | None, members: list[TeamMember]) -> dict | None:
    if not team:
        return None
    return {
        "id": team.id,
        "name": team.name,
        "mission": team.mission,
        "invite_code": team.invite_code,
        "collaboration_mode": team.collaboration_mode,
        "members": [
            {
                "id": member.id,
                "display_name": member.display_name,
                "role_title": member.role_title,
                "is_lead": member.is_lead,
                "is_agent": member.agent_id is not None,
            }
            for member in members
        ],
    }


def _event(event: WorkplaceEvent) -> dict:
    return {
        "id": event.id,
        "type": event.type,
        "title": event.title,
        "description": event.description,
        "severity": event.severity,
        "status": event.status,
        "required_response": event.required_response,
        "trigger_condition": event.trigger_condition,
        "project_id": event.project_id,
        "created_at": _iso(event.created_at),
        "resolved_at": _iso(event.resolved_at),
    }


def _achievements(db: Session, user: User, programme: Programme, projects: list[Project], portfolio_count: int) -> list[dict]:
    completed = [p for p in projects if p.status == "completed"]
    has_submission = bool(
        db.scalar(
            select(func.count(Task.id))
            .join(Project, Project.id == Task.project_id)
            .where(
                Project.programme_id == programme.id,
                Task.status.in_(["under_review", "completed", "revision_required"]),
            )
        )
    )
    return [
        {"title": "Workplace activated", "detail": f"{programme.title} is active", "unlocked": True},
        {"title": "First submission", "detail": "Submit work and receive a review", "unlocked": has_submission},
        {"title": "Project delivered", "detail": "Complete every task in a project", "unlocked": bool(completed)},
        {"title": "Portfolio ready", "detail": "Publish a verified portfolio entry", "unlocked": portfolio_count > 0},
    ]


def dashboard(db: Session, user: User, programme: Programme) -> dict:
    today = date.today()
    projects = db.scalars(
        select(Project).where(Project.programme_id == programme.id).order_by(Project.created_at.desc())
    ).all()
    project_ids = [p.id for p in projects]
    tasks = (
        db.scalars(
            select(Task)
            .where(Task.project_id.in_(project_ids))
            .order_by(Task.due_date.asc().nulls_last(), Task.priority.desc())
            .limit(8)
        ).all()
        if project_ids
        else []
    )
    open_tasks = (
        db.scalar(
            select(func.count(Task.id)).where(Task.project_id.in_(project_ids), Task.status != "completed")
        )
        if project_ids
        else 0
    ) or 0
    due_soon = (
        db.scalar(
            select(func.count(Task.id)).where(
                Task.project_id.in_(project_ids),
                Task.status != "completed",
                Task.due_date <= today + timedelta(days=5),
            )
        )
        if project_ids
        else 0
    ) or 0
    notifications = db.scalars(
        select(Notification)
        .where(Notification.user_id == user.id)
        .order_by(Notification.created_at.desc())
        .limit(6)
    ).all()
    unread = (
        db.scalar(
            select(func.count(Notification.id)).where(
                Notification.user_id == user.id, Notification.is_read.is_(False)
            )
        )
        or 0
    )
    activity = db.scalars(
        select(ActivityLog)
        .where(ActivityLog.programme_id == programme.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(8)
    ).all()
    performance = db.scalars(
        select(PerformanceRecord)
        .where(PerformanceRecord.user_id == user.id)
        .order_by(PerformanceRecord.created_at.desc())
        .limit(1)
    ).first()
    portfolio_count = (
        db.scalar(select(func.count(PortfolioEntry.id)).where(PortfolioEntry.user_id == user.id)) or 0
    )
    team = db.scalar(select(Team).where(Team.programme_id == programme.id).limit(1))
    members = db.scalars(select(TeamMember).where(TeamMember.team_id == team.id)).all() if team else []

    return {
        "user": _user(user),
        "programme": _programme(programme),
        "organisation": _organisation(programme),
        "team": _team(team, members),
        "stats": {
            "open_tasks": open_tasks,
            "due_soon": due_soon,
            "active_projects": sum(1 for p in projects if p.status != "completed"),
            "completed_projects": sum(1 for p in projects if p.status == "completed"),
            "portfolio_entries": portfolio_count,
            "unread_notifications": unread,
            "performance_score": performance.overall_score if performance else None,
        },
        "tasks": [_task(t) for t in tasks],
        "projects": [_project(p) for p in projects],
        "notifications": [_notification(n) for n in notifications],
        "activity": [_activity(a) for a in activity],
        "performance": _performance(performance),
        "achievements": _achievements(db, user, programme, projects, portfolio_count),
    }


def workplace(db: Session, user: User, programme: Programme) -> dict:
    projects = db.scalars(select(Project).where(Project.programme_id == programme.id)).all()
    team = db.scalar(select(Team).where(Team.programme_id == programme.id).limit(1))
    members = db.scalars(select(TeamMember).where(TeamMember.team_id == team.id)).all() if team else []
    activity = db.scalars(
        select(ActivityLog)
        .where(ActivityLog.programme_id == programme.id)
        .order_by(ActivityLog.created_at.desc())
        .limit(30)
    ).all()
    events = db.scalars(
        select(WorkplaceEvent)
        .where(WorkplaceEvent.programme_id == programme.id)
        .order_by(WorkplaceEvent.created_at.desc())
        .limit(12)
    ).all()
    announcements = db.scalars(
        select(Message)
        .where(Message.programme_id == programme.id, Message.channel == "announcement")
        .order_by(Message.created_at.desc())
        .limit(8)
    ).all()
    departments = (
        db.scalars(select(Department).where(Department.organisation_id == programme.organisation_id)).all()
        if programme.organisation_id
        else []
    )
    decisions = db.scalars(
        select(ManagerDecision)
        .where(ManagerDecision.programme_id == programme.id)
        .order_by(ManagerDecision.created_at.desc())
        .limit(12)
    ).all()
    open_events = [e for e in events if e.status == "open"]

    return {
        "organisation": _organisation(programme),
        "departments": [
            {"id": d.id, "name": d.name, "description": d.description, "lead_name": d.lead_name}
            for d in departments
        ],
        "team": _team(team, members),
        "projects": [_project(p) for p in projects],
        "activity": [_activity(a) for a in activity],
        "events": [_event(e) for e in events],
        "announcements": [
            {
                "id": m.id,
                "sender_name": m.sender_name,
                "sender_role": m.sender_role,
                "body": m.body,
                "created_at": _iso(m.created_at),
            }
            for m in announcements
        ],
        "decisions": [
            {
                "id": d.id,
                "rule": d.rule,
                "kind": d.kind,
                "rationale": d.rationale,
                "severity": d.severity,
                "created_at": _iso(d.created_at),
            }
            for d in decisions
        ],
        "stats": {
            "team_members": len(members),
            "projects": len(projects),
            "open_events": len(open_events),
            "open_tasks": sum(
                1
                for project in projects
                for task in db.scalars(select(Task).where(Task.project_id == project.id)).all()
                if task.status != "completed"
            ),
        },
        "manager": {
            "name": "Ada Okonkwo",
            "role": "Delivery Manager",
            "summary": "Coordinates delivery, balances workload and reviews submitted work.",
        },
    }
