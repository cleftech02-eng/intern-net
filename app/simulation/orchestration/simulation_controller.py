"""Applies manager decisions, colleague actions and workplace events.

This module owns every side effect of the simulation. Rules themselves stay in
pure modules under ``simulation/manager`` and ``simulation/colleagues``.
"""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Agent,
    Project,
    Programme,
    Review,
    Submission,
    Task,
    TaskComment,
    User,
    WorkplaceEvent,
)
from app.services.notification_service import log_activity, notify
from app.services.performance_service import record_project_performance
from app.services.portfolio_service import create_entry_for_project
from app.simulation.events.event_engine import EventEngine
from app.simulation.events.event_handlers import apply_event
from app.simulation.manager.evaluation_engine import evaluate_submission
from app.simulation.manager.manager_agent import ManagerAgent
from app.simulation.manager.task_assignment import choose_agent
from app.simulation.memory.agent_memory import remember
from app.simulation.orchestration.agent_coordinator import AgentCoordinator
from app.simulation.state.workplace_state import WorkplaceSnapshot, build_snapshot

MANAGER_NAME = "Ada Okonkwo"


def _comment(db: Session, task: Task, body: str, author: str = MANAGER_NAME) -> None:
    db.add(TaskComment(task_id=task.id, author_name=author, body=body))


def recompute_progress(db: Session, project: Project) -> None:
    total = db.scalar(select(func.count(Task.id)).where(Task.project_id == project.id)) or 0
    done = db.scalar(
        select(func.count(Task.id)).where(Task.project_id == project.id, Task.status == "completed")
    ) or 0
    project.progress = round((done / total) * 100, 1) if total else 0.0
    if total and done == total:
        project.stage = "review" if project.status != "completed" else "completed"
    elif done:
        project.stage = "execution"
    else:
        project.stage = "planning"


def _recompute_programme(db: Session, programme: Programme) -> None:
    projects = db.scalars(select(Project).where(Project.programme_id == programme.id)).all()
    if not projects:
        return
    programme.progress = round(sum(p.progress for p in projects) / len(projects), 1)
    completed = sum(1 for p in projects if p.status == "completed")
    programme.stage = min(7, 2 + completed)
    programme.stage_label = (
        "Workplace onboarding"
        if programme.stage <= 2
        else ("Project execution" if completed == 0 else "Assessment and portfolio")
    )


def complete_project(db: Session, project: Project, programme: Programme, user: User) -> None:
    if project.status == "completed":
        return
    project.status = "completed"
    project.stage = "completed"
    project.progress = 100.0
    project.completed_at = date.today()
    project.manager_summary = (
        f"'{project.title}' passed review with {len(project.deliverables or [])} deliverable(s) "
        "recorded. An assessment has been generated from the submitted evidence."
    )
    record = record_project_performance(db, programme, project, user)
    create_entry_for_project(db, user.id, programme, project, record)
    notify(
        db,
        user.id,
        title="Project completed",
        message=f"'{project.title}' is complete. Your assessment scored {record.overall_score}/100 and a portfolio entry was created.",
        type="performance",
        link="/performance",
    )
    log_activity(
        db,
        programme.id,
        actor_type="manager",
        actor_name=MANAGER_NAME,
        action="Project completed and assessed",
        detail=f"{project.title} · {record.overall_score}/100",
        project_id=project.id,
    )


def review_task(db: Session, task: Task, programme: Programme, user: User) -> Review | None:
    submission = db.scalar(
        select(Submission)
        .where(Submission.task_id == task.id, Submission.status == "submitted")
        .order_by(Submission.submitted_at.desc())
        .limit(1)
    )
    if not submission:
        return None

    project = db.get(Project, task.project_id)
    revisions = (
        db.scalar(
            select(func.count(Submission.id)).where(
                Submission.task_id == task.id, Submission.status == "revision_required"
            )
        )
        or 0
    )
    outcome = evaluate_submission(submission, task, project, revisions)
    reviewer = (
        "Rachel Mensah"
        if any(word in task.title.lower() for word in ("qa", "review", "test"))
        else MANAGER_NAME
    )
    review = Review(
        submission_id=submission.id,
        reviewer_name=reviewer,
        reviewer_type="agent",
        decision=outcome.decision,
        score=outcome.score,
        feedback=outcome.feedback,
        criteria=outcome.criteria,
    )
    db.add(review)

    if outcome.decision == "accepted":
        submission.status = "accepted"
        task.status = "completed"
        task.completed_at = datetime.now(timezone.utc)
        if task.assignee_agent_id:
            agent = db.get(Agent, task.assignee_agent_id)
            if agent:
                agent.workload = max(0, agent.workload - 1)
    else:
        submission.status = "revision_required"
        task.status = "revision_required"

    _comment(db, task, outcome.feedback, reviewer)
    log_activity(
        db,
        programme.id,
        actor_type="manager",
        actor_name=reviewer,
        action=f"Reviewed '{task.title}' · {outcome.decision.replace('_', ' ')}",
        detail=f"Score {outcome.score}/100",
        project_id=project.id,
    )
    notify(
        db,
        user.id,
        title="Submission reviewed",
        message=f"'{task.title}' was {outcome.decision.replace('_', ' ')} ({outcome.score}/100).",
        type="review",
        link="/tasks",
        task_id=task.id,
    )
    recompute_progress(db, project)
    if all(t.status == "completed" for t in db.scalars(select(Task).where(Task.project_id == project.id)).all()):
        complete_project(db, project, programme, user)
    return review


def _apply_decision(db: Session, proposal, programme: Programme, user: User, snapshot: WorkplaceSnapshot) -> bool:
    project = db.get(Project, proposal.project_id) if proposal.project_id else None
    task = db.get(Task, proposal.task_id) if proposal.task_id else None

    if proposal.kind == "assign_task" and task:
        agent = choose_agent(snapshot.agents, snapshot.career_track_slug)
        if not agent:
            return False
        task.assignee_agent_id = agent.id
        task.assignee_name = agent.name
        task.status = "assigned"
        task.due_date = task.due_date or date.today() + timedelta(days=4)
        row = db.get(Agent, agent.id)
        if row:
            row.workload = row.workload + 1
            remember(db, row.id, f"Assigned '{task.title}' by the manager.", kind="assignment", project_id=project.id if project else None)
        log_activity(
            db,
            programme.id,
            actor_type="manager",
            actor_name=MANAGER_NAME,
            action=f"Assigned '{task.title}' to {agent.name}",
            detail=proposal.rule,
            project_id=proposal.project_id,
        )
        return True

    if proposal.kind in ("flag_task", "escalate_task") and task:
        task.priority = "high"
        _comment(db, task, proposal.rationale)
        log_activity(
            db,
            programme.id,
            actor_type="manager",
            actor_name=MANAGER_NAME,
            action=f"Flagged '{task.title}'",
            detail=proposal.rationale,
            project_id=proposal.project_id,
        )
        notify(
            db,
            user.id,
            title="Task needs attention",
            message=proposal.rationale,
            type="deadline",
            link="/tasks",
            task_id=task.id,
        )
        return True

    if proposal.kind == "nudge_task" and task:
        _comment(db, task, f"Check-in: {proposal.rationale}")
        log_activity(
            db,
            programme.id,
            actor_type="manager",
            actor_name=MANAGER_NAME,
            action=f"Check-in on '{task.title}'",
            detail=proposal.rationale,
            project_id=proposal.project_id,
        )
        return True

    if proposal.kind == "resolve_blocker" and task:
        task.status = "in_progress"
        task.blocked_reason = None
        _comment(db, task, "Blocker reviewed. Proceed with the agreed workaround and report back today.")
        log_activity(
            db,
            programme.id,
            actor_type="manager",
            actor_name=MANAGER_NAME,
            action=f"Unblocked '{task.title}'",
            detail=proposal.rationale,
            project_id=proposal.project_id,
        )
        notify(
            db,
            user.id,
            title="Blocker resolved",
            message=f"The manager unblocked '{task.title}'.",
            type="task",
            link="/tasks",
            task_id=task.id,
        )
        return True

    if proposal.kind == "review_submission" and task:
        return review_task(db, task, programme, user) is not None

    if proposal.kind == "complete_project" and project:
        complete_project(db, project, programme, user)
        return True

    if proposal.kind == "rebalance_workload":
        agent_id = proposal.payload.get("agent_id")
        row = db.get(Agent, agent_id) if agent_id else None
        if not row:
            return False
        movable = db.scalars(
            select(Task)
            .where(
                Task.assignee_agent_id == row.id,
                Task.status.in_(["assigned", "in_progress"]),
            )
            .order_by(Task.created_at.desc())
        ).all()
        if not movable:
            return False
        task_to_move = movable[0]
        others = [a for a in snapshot.agents if a.id != row.id and a.workload < a.capacity]
        if not others:
            return False
        target = min(others, key=lambda a: a.workload)
        task_to_move.assignee_agent_id = target.id
        task_to_move.assignee_name = target.name
        row.workload = max(0, row.workload - 1)
        target_row = db.get(Agent, target.id)
        if target_row:
            target_row.workload = target_row.workload + 1
        _comment(db, task_to_move, f"Reassigned to {target.name} to rebalance workload.")
        log_activity(
            db,
            programme.id,
            actor_type="manager",
            actor_name=MANAGER_NAME,
            action=f"Rebalanced '{task_to_move.title}'",
            detail=proposal.rationale,
            project_id=task_to_move.project_id,
        )
        return True

    return False


def _apply_events(db: Session, snapshot: WorkplaceSnapshot, programme: Programme, user: User) -> list[WorkplaceEvent]:
    open_types = set(
        db.scalars(
            select(WorkplaceEvent.type).where(
                WorkplaceEvent.programme_id == programme.id, WorkplaceEvent.status == "open"
            )
        ).all()
    )
    engine = EventEngine()
    events: list[WorkplaceEvent] = []
    for proposal in engine.evaluate(snapshot, open_types):
        event = apply_event(db, programme.id, proposal)
        events.append(event)
        notify(
            db,
            user.id,
            title=proposal.title,
            message=proposal.description,
            type="event",
            link="/workplace",
        )
    return events


def _apply_agent_actions(
    db: Session, snapshot: WorkplaceSnapshot, programme: Programme, user: User, seed: int | None = None
) -> list[str]:
    agent_rows = list(db.scalars(select(Agent).where(Agent.is_active.is_(True))).all())
    coordinator = AgentCoordinator(agent_rows, seed=seed)
    result = coordinator.run(snapshot)

    for action in result.actions:
        task = db.get(Task, action.task_id)
        if not task:
            continue
        project = db.get(Project, task.project_id)
        agent = db.get(Agent, action.agent_id)

        if action.kind == "submit_work":
            db.add(
                Submission(
                    task_id=task.id,
                    agent_id=action.agent_id,
                    submitted_by_name=agent.name if agent else "Teammate",
                    summary=action.deliverable or action.detail,
                    content=action.deliverable,
                    status="submitted",
                )
            )
            task.status = "under_review"
            remember(
                db,
                action.agent_id,
                f"Submitted work for '{task.title}'.",
                kind="submission",
                project_id=project.id,
            )
            log_activity(
                db,
                programme.id,
                actor_type="agent",
                actor_name=agent.name if agent else "Teammate",
                action=f"Submitted '{task.title}' for review",
                detail=action.deliverable,
                project_id=project.id,
            )
            db.flush()
            review_task(db, task, programme, user)
        elif action.kind == "report_blocker":
            task.status = "blocked"
            task.blocked_reason = action.detail
            log_activity(
                db,
                programme.id,
                actor_type="agent",
                actor_name=agent.name if agent else "Teammate",
                action=f"Reported a blocker on '{task.title}'",
                detail=action.detail,
                project_id=project.id,
            )
            notify(
                db,
                user.id,
                title="Teammate reported a blocker",
                message=f"{agent.name if agent else 'A teammate'}: {action.detail}",
                type="blocker",
                link="/workplace",
                task_id=task.id,
            )
        elif action.kind == "request_clarification":
            task.status = "blocked"
            _comment(db, task, action.detail, agent.name if agent else MANAGER_NAME)
            _comment(db, task, "I have reviewed the dependency. Proceed with the documented assumption and log the decision.")
            notify(
                db,
                user.id,
                title="Teammate needs a decision",
                message=f"{agent.name if agent else 'A teammate'} asked for clarity on '{task.title}'.",
                type="blocker",
                link="/tasks",
                task_id=task.id,
            )
        if project:
            recompute_progress(db, project)
    return result.messages


def run_tick(
    db: Session,
    programme: Programme,
    user: User,
    *,
    seed: int | None = None,
    allow_events: bool = True,
) -> dict:
    """Run one simulation tick. The caller commits the session."""
    rng = random.Random(seed)
    snapshot = build_snapshot(db, programme, user)
    manager = ManagerAgent()

    events: list[WorkplaceEvent] = []
    decisions = []
    decision_rows: list[ManagerDecision] = []
    agent_messages: list[str] = []

    if allow_events:
        events = _apply_events(db, snapshot, programme, user)

    for proposal in manager.evaluate(snapshot):
        applied = _apply_decision(db, proposal, programme, user, snapshot)
        if not applied:
            continue
        decisions.append(
            {
                "rule": proposal.rule,
                "kind": proposal.kind,
                "rationale": proposal.rationale,
                "severity": proposal.severity,
                "project_id": proposal.project_id,
                "task_id": proposal.task_id,
            }
        )
        from app.models import ManagerDecision

        row = ManagerDecision(
            programme_id=programme.id,
            project_id=proposal.project_id,
            rule=proposal.rule,
            kind=proposal.kind,
            rationale=proposal.rationale,
            severity=proposal.severity,
            payload=proposal.payload,
        )
        db.add(row)
        decision_rows.append(row)

    agent_messages = _apply_agent_actions(db, snapshot, programme, user, seed=rng.randint(0, 10_000))

    for project in db.scalars(select(Project).where(Project.programme_id == programme.id)).all():
        recompute_progress(db, project)
    _recompute_programme(db, programme)
    db.flush()

    return {
        "programme_id": programme.id,
        # Plain dicts for the websocket broadcast and for callers that do not
        # load the rows; decision_rows are the persisted records themselves.
        "decisions": decisions,
        "decision_rows": decision_rows,
        "events": events,
        "agent_actions": agent_messages,
        "broadcast_at": datetime.now(timezone.utc),
    }
