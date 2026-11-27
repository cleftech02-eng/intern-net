"""Rule-based management decisions as pure functions.

Every rule states the facts it used, so a decision can be explained and audited.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from app.simulation.state.workplace_state import ProjectSnapshot, TaskSnapshot, WorkplaceSnapshot


@dataclass(frozen=True)
class DecisionProposal:
    rule: str
    kind: str
    rationale: str
    severity: str = "info"
    project_id: str | None = None
    task_id: str | None = None
    payload: dict = field(default_factory=dict)


def days_left(due: date | None, today: date) -> int | None:
    if due is None:
        return None
    return (due - today).days


def rule_overdue(task: TaskSnapshot, today: date) -> DecisionProposal | None:
    left = days_left(task.due_date, today)
    if task.status == "completed" or left is None or left >= 0:
        return None
    return DecisionProposal(
        rule="overdue_task",
        kind="escalate_task",
        rationale=f"'{task.title}' is {-left} day(s) overdue and still {task.status.replace('_', ' ')}.",
        severity="high",
        project_id=task.project_id,
        task_id=task.id,
    )


def rule_deadline_risk(task: TaskSnapshot, today: date) -> DecisionProposal | None:
    left = days_left(task.due_date, today)
    if task.status in ("completed", "under_review") or left is None or not (0 <= left <= 2):
        return None
    return DecisionProposal(
        rule="deadline_risk",
        kind="flag_task",
        rationale=(
            f"'{task.title}' is due in {left} day(s) with status {task.status.replace('_', ' ')}; "
            "raising its priority so it lands on time."
        ),
        severity="medium",
        project_id=task.project_id,
        task_id=task.id,
    )


def rule_stalled(task: TaskSnapshot) -> DecisionProposal | None:
    if task.status != "in_progress" or task.age_days < 4:
        return None
    return DecisionProposal(
        rule="stalled_progress",
        kind="nudge_task",
        rationale=(
            f"'{task.title}' has had no update for {task.age_days} days while marked in progress."
        ),
        severity="medium",
        project_id=task.project_id,
        task_id=task.id,
    )


def rule_assign(task: TaskSnapshot) -> DecisionProposal | None:
    if task.status != "pending" or task.assignee_id:
        return None
    return DecisionProposal(
        rule="unassigned_task",
        kind="assign_task",
        rationale=f"'{task.title}' is waiting with no owner; assigning it to the best available teammate.",
        severity="info",
        project_id=task.project_id,
        task_id=task.id,
    )


def rule_review(task: TaskSnapshot) -> DecisionProposal | None:
    if task.status != "under_review" or not task.has_submission:
        return None
    return DecisionProposal(
        rule="submission_review",
        kind="review_submission",
        rationale=f"A submission for '{task.title}' is waiting for review.",
        severity="info",
        project_id=task.project_id,
        task_id=task.id,
    )


def rule_project_complete(project: ProjectSnapshot) -> DecisionProposal | None:
    if project.status == "completed" or not project.tasks:
        return None
    if any(t.status != "completed" for t in project.tasks):
        return None
    return DecisionProposal(
        rule="project_completion",
        kind="complete_project",
        rationale=f"All {len(project.tasks)} tasks in '{project.title}' are complete; closing the project and assessing the work.",
        severity="info",
        project_id=project.id,
    )


def rule_workload(snapshot: WorkplaceSnapshot) -> list[DecisionProposal]:
    proposals: list[DecisionProposal] = []
    for agent in snapshot.agents:
        if agent.workload > agent.capacity:
            proposals.append(
                DecisionProposal(
                    rule="workload_imbalance",
                    kind="rebalance_workload",
                    rationale=(
                        f"{agent.name} is carrying {agent.workload} active tasks against a capacity of "
                        f"{agent.capacity}; redistributing the excess."
                    ),
                    severity="medium",
                    payload={"agent_id": agent.id},
                )
            )
    return proposals


def rule_blocked(task: TaskSnapshot) -> DecisionProposal | None:
    if task.status != "blocked":
        return None
    return DecisionProposal(
        rule="blocked_task",
        kind="resolve_blocker",
        rationale=f"'{task.title}' is blocked and needs a decision to move forward.",
        severity="high",
        project_id=task.project_id,
        task_id=task.id,
    )


RULES = (
    rule_overdue,
    rule_deadline_risk,
    rule_review,
    rule_blocked,
    rule_stalled,
    rule_assign,
)
